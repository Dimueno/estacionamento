"""Impressão de recibos: ESC/POS (térmica), impressora comum do Windows e arquivo de texto.

* ESC/POS: envia os comandos direto ao spooler do Windows (modo RAW), sem dependências extras.
  Funciona com a maioria das térmicas de 58/80 mm (Epson, Elgin, Bematech, Daruma, Tanca...).
* Windows (texto): imprime o recibo em texto pelo Bloco de Notas, em qualquer impressora instalada.
* Arquivo: grava o recibo em .txt (útil para testar sem impressora).
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from ..nucleo.entidades import ConfigImpressao, ModoImpressao
from ..nucleo.excecoes import ErroDeRegra
from ..nucleo.regras.recibo import Recibo, renderizar_texto

ESC, GS = b"\x1b", b"\x1d"
CODIFICACAO = "cp860"            # português nas impressoras ESC/POS (tabela de caracteres 3)
SEM_JANELA = 0x08000000          # CREATE_NO_WINDOW


# ----------------------------------------------------------------- QR Code
class GeradorQr:
    """Gera a imagem PNG do QR Code (usada na prévia do recibo)."""

    def png(self, texto: str, escala: int = 6) -> bytes:
        import segno
        buffer = io.BytesIO()
        segno.make(texto, error="m").save(buffer, kind="png", scale=escala, border=1)
        return buffer.getvalue()


# ------------------------------------------------------------------ ESC/POS
def _texto(valor: str) -> bytes:
    return valor.encode(CODIFICACAO, errors="replace")


def _par(rotulo: str, valor: str, colunas: int) -> list[str]:
    if len(rotulo) + len(valor) + 1 <= colunas:
        return [rotulo + " " * (colunas - len(rotulo) - len(valor)) + valor]
    return textwrap.wrap(f"{rotulo}: {valor}", colunas)


def salvar_logo(origem: Path, pasta: Path, nome: str = "logo.png") -> str:
    """Normaliza a imagem escolhida (PNG, fundo branco, até 360x160) e guarda na pasta de dados."""
    from PIL import Image
    try:
        imagem = Image.open(origem)
        imagem.load()
    except Exception as erro:  # noqa: BLE001
        raise ErroDeRegra("Não foi possível abrir a imagem. Use PNG, JPG ou BMP.") from erro
    imagem = imagem.convert("RGBA")
    fundo = Image.new("RGBA", imagem.size, (255, 255, 255, 255))
    fundo.alpha_composite(imagem)
    final = fundo.convert("RGB")
    final.thumbnail((360, 160))
    pasta.mkdir(parents=True, exist_ok=True)
    final.save(pasta / nome, format="PNG")
    return nome


def logo_escpos(caminho: str, colunas: int = 48) -> bytes:
    """Imagem em raster monocromático (GS v 0), centralizada, limitada à largura do papel."""
    try:
        from PIL import Image
        imagem = Image.open(caminho).convert("L")
    except Exception:  # noqa: BLE001 - sem Pillow/arquivo: o recibo sai sem a logo
        return b""
    largura_papel = 576 if colunas >= 40 else 384
    imagem.thumbnail((int(largura_papel * 0.7), 150))
    largura = (imagem.width + 7) // 8 * 8
    base = Image.new("L", (largura, imagem.height), 255)
    base.paste(imagem, (0, 0))
    mono = base.point(lambda v: 0 if v < 140 else 255).convert("1")
    bytes_linha = largura // 8
    dados = bytearray()
    for y in range(mono.height):
        for x in range(0, largura, 8):
            byte = 0
            for bit in range(8):
                if mono.getpixel((x + bit, y)) == 0:         # preto
                    byte |= 0x80 >> bit
            dados.append(byte)
    cab = GS + b"v0\x00" + bytes([bytes_linha % 256, bytes_linha // 256, mono.height % 256, mono.height // 256])
    return ESC + b"a\x01" + cab + bytes(dados) + b"\n" + ESC + b"a\x00"


def qr_escpos(dados: str, modulo: int = 8) -> bytes:
    """Comandos nativos de QR Code (modelo 2, correção M)."""
    conteudo = dados.encode("ascii", errors="replace")
    tamanho = len(conteudo) + 3
    return (
        GS + b"(k\x04\x001A2\x00"                                   # modelo 2
        + GS + b"(k\x03\x001C" + bytes([modulo])                     # tamanho do módulo
        + GS + b"(k\x03\x001E1"                                      # correção de erro M
        + GS + b"(k" + bytes([tamanho % 256, tamanho // 256]) + b"1P0" + conteudo
        + GS + b"(k\x03\x001Q0"                                      # imprime
    )


def codigo_barras_escpos(dados: str) -> bytes:
    """Código de barras CODE128 (subconjunto B) com o texto legível embaixo."""
    conteudo = b"{B" + dados.encode("ascii", errors="replace")
    return (GS + b"h\x50" + GS + b"w\x02" + GS + b"H\x02"
            + GS + b"kI" + bytes([len(conteudo)]) + conteudo)


def gerar_escpos(recibo: Recibo, colunas: int = 48) -> bytes:
    """Converte o recibo em bytes ESC/POS."""
    b = bytearray()
    b += ESC + b"@" + ESC + b"t\x03"                                 # inicializa + página de códigos 860
    if recibo.logo:
        b += logo_escpos(recibo.logo, colunas)
    for l in recibo.linhas:
        if l.estilo == "separador":
            b += _texto("-" * colunas) + b"\n"
        elif l.estilo in ("par", "par_negrito"):
            negrito = l.estilo == "par_negrito"
            if negrito:
                b += ESC + b"E\x01"
            for linha in _par(l.texto, l.valor, colunas):
                b += _texto(linha) + b"\n"
            if negrito:
                b += ESC + b"E\x00"
        elif l.estilo == "placa":
            b += ESC + b"a\x01" + GS + b"!\x22" + ESC + b"E\x01"
            b += _texto(l.texto) + b"\n" + GS + b"!\x00" + ESC + b"E\x00" + ESC + b"a\x00"
        elif l.estilo in ("titulo", "negrito", "centro"):
            b += ESC + b"a\x01"
            if l.estilo != "centro":
                b += ESC + b"E\x01"
            if l.estilo == "titulo":
                b += GS + b"!\x10"                                   # largura dupla
            for linha in textwrap.wrap(l.texto, colunas // (2 if l.estilo == "titulo" else 1)) or [""]:
                b += _texto(linha) + b"\n"
            b += GS + b"!\x00" + ESC + b"E\x00" + ESC + b"a\x00"
        else:
            for linha in textwrap.wrap(l.texto, colunas) or [""]:
                b += _texto(linha) + b"\n"
    if recibo.qr:
        b += b"\n" + ESC + b"a\x01" + qr_escpos(recibo.qr, 8 if colunas >= 40 else 6) + b"\n" + ESC + b"a\x00"
    if recibo.codigo_barras:
        b += ESC + b"a\x01" + codigo_barras_escpos(recibo.codigo_barras) + b"\n" + ESC + b"a\x00"
    b += b"\n\n\n" + GS + b"VB\x00"                                  # avança e corta (parcial)
    return bytes(b)


# ----------------------------------------------------------- spooler Windows
def _enviar_raw(impressora: str, dados: bytes) -> None:
    if sys.platform != "win32":
        raise ErroDeRegra("A impressão ESC/POS direta só está disponível no Windows.")
    import ctypes
    from ctypes import wintypes

    winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)

    class DocInfo(ctypes.Structure):
        _fields_ = [("pDocName", wintypes.LPWSTR), ("pOutputFile", wintypes.LPWSTR), ("pDatatype", wintypes.LPWSTR)]

    winspool.OpenPrinterW.argtypes = [wintypes.LPWSTR, ctypes.POINTER(wintypes.HANDLE), ctypes.c_void_p]
    winspool.StartDocPrinterW.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p]
    winspool.WritePrinter.argtypes = [wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    for nome in ("StartPagePrinter", "EndPagePrinter", "EndDocPrinter", "ClosePrinter"):
        getattr(winspool, nome).argtypes = [wintypes.HANDLE]

    alca = wintypes.HANDLE()
    if not winspool.OpenPrinterW(impressora, ctypes.byref(alca), None):
        raise ErroDeRegra(f"Não foi possível abrir a impressora “{impressora}”. Verifique o nome em Configurações.")
    try:
        doc = DocInfo("Recibo", None, "RAW")
        if not winspool.StartDocPrinterW(alca, 1, ctypes.byref(doc)):
            raise ErroDeRegra(f"A impressora “{impressora}” recusou o documento.")
        try:
            winspool.StartPagePrinter(alca)
            escrito = wintypes.DWORD()
            if not winspool.WritePrinter(alca, dados, len(dados), ctypes.byref(escrito)):
                raise ErroDeRegra(f"Falha ao enviar os dados para “{impressora}”.")
            winspool.EndPagePrinter(alca)
        finally:
            winspool.EndDocPrinter(alca)
    finally:
        winspool.ClosePrinter(alca)


class ImpressoraSistema:
    def __init__(self, pasta_recibos: Path, relogio) -> None:
        self._pasta = Path(pasta_recibos)
        self._relogio = relogio

    def imprimir(self, recibo: Recibo, config: ConfigImpressao) -> str:
        if config.modo is ModoImpressao.ARQUIVO:
            return self._salvar_arquivo(recibo, config)
        if not config.impressora and config.modo is ModoImpressao.ESCPOS:
            raise ErroDeRegra("Nenhuma impressora escolhida. Selecione uma em Configurações > Impressão.")
        if config.modo is ModoImpressao.ESCPOS:
            _enviar_raw(config.impressora, gerar_escpos(recibo, config.colunas))
            return f"Recibo enviado para “{config.impressora}”."
        return self._imprimir_pelo_windows(recibo, config)

    def _salvar_arquivo(self, recibo: Recibo, config: ConfigImpressao) -> str:
        self._pasta.mkdir(parents=True, exist_ok=True)
        caminho = self._pasta / f"recibo_{self._relogio.agora():%Y%m%d_%H%M%S}.txt"
        n = 1
        while caminho.exists():
            caminho = caminho.with_name(f"{caminho.stem.split('-')[0]}-{n}.txt")
            n += 1
        caminho.write_text(renderizar_texto(recibo, config.colunas), encoding="utf-8")
        return f"Recibo salvo em {caminho}"

    def _imprimir_pelo_windows(self, recibo: Recibo, config: ConfigImpressao) -> str:
        caminho = Path(self._salvar_arquivo(recibo, config).removeprefix("Recibo salvo em "))
        if sys.platform != "win32":
            raise ErroDeRegra("Impressão pelo Windows só está disponível no Windows.")
        if config.impressora:
            subprocess.run(["notepad.exe", "/pt", str(caminho), config.impressora], check=False,
                           creationflags=SEM_JANELA)
            return f"Recibo enviado para “{config.impressora}”."
        subprocess.run(["notepad.exe", "/p", str(caminho)], check=False, creationflags=SEM_JANELA)  # impressora padrão
        return "Recibo enviado para a impressora padrão do Windows."

    def listar_impressoras(self) -> list[str]:
        if sys.platform != "win32":
            return []
        try:
            saida = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Printer | Select-Object -ExpandProperty Name"],
                capture_output=True, text=True, encoding="utf-8", timeout=15, creationflags=SEM_JANELA)
        except (OSError, subprocess.SubprocessError):
            return []
        return [linha.strip() for linha in saida.stdout.splitlines() if linha.strip()]

    def impressora_padrao(self) -> str:
        if sys.platform != "win32":
            return ""
        import ctypes
        from ctypes import wintypes
        tamanho = wintypes.DWORD(0)
        winspool = ctypes.WinDLL("winspool.drv")
        winspool.GetDefaultPrinterW(None, ctypes.byref(tamanho))
        if tamanho.value == 0:
            return ""
        buffer = ctypes.create_unicode_buffer(tamanho.value)
        return buffer.value if winspool.GetDefaultPrinterW(buffer, ctypes.byref(tamanho)) else ""
