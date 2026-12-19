"""Ajudantes de interface: tratamento de erros, tabelas, cartões e formulários."""

from __future__ import annotations

import logging
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ...nucleo.entidades import FormaPagamento, Tabela
from ...nucleo.excecoes import AcessoNegado, ErroDeDominio

FORMAS_ROTULOS = [f.rotulo for f in FormaPagamento]


def forma_por_rotulo(rotulo: str) -> FormaPagamento | None:
    for forma in FormaPagamento:
        if forma.rotulo == rotulo:
            return forma
    return None


def executar(janela, funcao, *args, **kwargs):
    """Executa uma operação e mostra mensagens claras em caso de erro.

    Devolve (True, resultado) em caso de sucesso e (False, None) se falhou.
    """
    try:
        return True, funcao(*args, **kwargs)
    except AcessoNegado as erro:
        messagebox.showerror("Acesso negado", str(erro), parent=janela)
    except ErroDeDominio as erro:
        messagebox.showwarning("Atenção", str(erro), parent=janela)
    except Exception:  # noqa: BLE001 - última barreira: nunca derrubar a janela
        logging.exception("Erro inesperado")
        messagebox.showerror(
            "Erro inesperado",
            "Ocorreu um erro inesperado. Os detalhes foram gravados no arquivo de log.",
            parent=janela,
        )
    return False, None


def cartao(pai, titulo: str | None = None, **opcoes) -> ttk.Frame:
    """Cartão branco com borda fina. Devolve o quadro interno, já com margem."""
    externo = ttk.Frame(pai, style="Cartao.TFrame", padding=opcoes.pop("padding", 16), **opcoes)
    if titulo:
        ttk.Label(externo, text=titulo, style="CartaoTitulo.TLabel").grid(
            row=0, column=0, columnspan=99, sticky="w", pady=(0, 10))
    return externo


def rotulo(pai, texto: str, estilo: str = "Cartao.TLabel", **opcoes) -> ttk.Label:
    return ttk.Label(pai, text=texto, style=estilo, **opcoes)


def criar_tabela(pai, colunas, altura: int = 10):
    """colunas: lista de (id, título, largura, âncora). Devolve (quadro, treeview)."""
    quadro = ttk.Frame(pai, style="Cartao.TFrame", padding=1)
    tv = ttk.Treeview(quadro, columns=[c[0] for c in colunas], show="headings", height=altura)
    for ident, titulo, largura, ancora in colunas:
        tv.heading(ident, text=titulo, anchor=ancora if ancora != "e" else "e")
        tv.column(ident, width=largura, anchor=ancora, stretch=True)
    barra = ttk.Scrollbar(quadro, orient="vertical", command=tv.yview)
    tv.configure(yscrollcommand=barra.set)
    tv.grid(row=0, column=0, sticky="nsew")
    barra.grid(row=0, column=1, sticky="ns")
    quadro.rowconfigure(0, weight=1)
    quadro.columnconfigure(0, weight=1)
    tv.tag_configure("alerta", foreground="#b91c1c")
    tv.tag_configure("inativo", foreground="#94a3b8")
    tv.tag_configure("ok", foreground="#15803d")
    tv.tag_configure("zebra", background="#f8fafc")
    return quadro, tv


def preencher(tv: ttk.Treeview, linhas, tags=None, iids=None) -> None:
    selecionado = tv.selection()
    tv.delete(*tv.get_children())
    for i, linha in enumerate(linhas):
        etiquetas = list(tags[i]) if tags and tags[i] else []
        if i % 2:
            etiquetas.append("zebra")
        kwargs = {"iid": str(iids[i])} if iids else {}
        tv.insert("", "end", values=linha, tags=etiquetas, **kwargs)
    if iids and selecionado and selecionado[0] in tv.get_children():
        tv.selection_set(selecionado[0])


def campo(pai, texto: str, variavel: tk.StringVar, linha: int, coluna: int = 0, largura: int = 18,
          estilo_rotulo: str = "Cartao.TLabel", mascara: str | None = None, **opcoes) -> ttk.Entry:
    """Rótulo acima do campo (ocupa 1 coluna e 2 linhas da grade). Alinhamento consistente.

    `mascara`: "data", "telefone", "cpf", "documento", "cep" ou "maiusculas" (formata enquanto digita)."""
    ttk.Label(pai, text=texto, style=estilo_rotulo).grid(row=linha, column=coluna, sticky="w", padx=(0, 12))
    entrada = ttk.Entry(pai, textvariable=variavel, width=largura, **opcoes)
    if mascara:
        mascarar(variavel, mascara, entrada)
    entrada.grid(row=linha + 1, column=coluna, sticky="we", padx=(0, 12), pady=(2, 10))
    return entrada


def maiusculas(variavel: tk.StringVar) -> None:
    """Converte para maiúsculas enquanto o usuário digita (placas)."""
    def _ajustar(*_):
        atual = variavel.get()
        if atual != atual.upper():
            variavel.set(atual.upper())
    variavel.trace_add("write", _ajustar)


def _area_util(janela) -> tuple[int, int, int, int]:
    """(esquerda, topo, largura, altura) da área de trabalho: a tela sem a barra de tarefas."""
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):   # SPI_GETWORKAREA
            return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception:  # noqa: BLE001 - fora do Windows
        pass
    return 0, 0, janela.winfo_screenwidth(), janela.winfo_screenheight() - 48


def centralizar(janela, pai, largura: int, altura: int) -> None:
    """Centraliza a janela na área útil da tela (sem a barra de tarefas), sempre inteira visível.

    `largura` e `altura` são do conteúdo; a barra de título e as bordas são somadas na conta."""
    janela.update_idletasks()
    esquerda, topo, area_l, area_a = _area_util(janela)
    escala = max(1.0, janela.winfo_fpixels("1i") / 96)
    decoracao = round(46 * escala)                      # barra de título + bordas
    largura = min(largura, area_l - 20)
    altura = min(altura, area_a - decoracao - 10)
    x = esquerda + max(0, (area_l - largura) // 2)
    y = topo + max(0, (area_a - altura - decoracao) // 2)
    janela.geometry(f"{largura}x{altura}+{x}+{y}")


# ------------------------------------------------------------------ máscaras
def _digitos(texto: str) -> str:
    return "".join(c for c in texto if c.isdigit())


def _mascara_data(texto: str) -> str:
    d = _digitos(texto)[:8]
    return "/".join(p for p in (d[:2], d[2:4], d[4:]) if p) if len(d) > 2 else d


def _mascara_telefone(texto: str) -> str:
    from ...nucleo.regras.validacao import formatar_telefone
    d = _digitos(texto)[:11]
    if len(d) == 11:
        return formatar_telefone(d)
    if len(d) == 10:
        return formatar_telefone(d)
    if len(d) > 6:
        return f"({d[:2]}) {d[2:7]}-{d[7:]}" if len(d) > 7 else f"({d[:2]}) {d[2:]}"
    if len(d) > 2:
        return f"({d[:2]}) {d[2:]}"
    return f"({d}" if d else ""


def _mascara_cpf(texto: str) -> str:
    d = _digitos(texto)[:11]
    partes = [d[:3], d[3:6], d[6:9]]
    base = ".".join(p for p in partes if p)
    return base + (f"-{d[9:]}" if len(d) > 9 else "")


def _mascara_documento(texto: str) -> str:
    d = _digitos(texto)[:14]
    if len(d) <= 11:
        return _mascara_cpf(d)
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}" + (f"-{d[12:]}" if len(d) > 12 else "")


def _mascara_cep(texto: str) -> str:
    d = _digitos(texto)[:8]
    return f"{d[:5]}-{d[5:]}" if len(d) > 5 else d


def _caixa_alta(texto: str) -> str:
    return texto.upper()


MASCARAS = {"data": _mascara_data, "telefone": _mascara_telefone, "cpf": _mascara_cpf, "documento": _mascara_documento,
            "cep": _mascara_cep, "maiusculas": _caixa_alta}


def mascarar(variavel: tk.StringVar, tipo: str, entrada: tk.Entry | None = None) -> None:
    """Formata o campo enquanto o usuário digita (data, telefone, CPF, CEP...) ou força CAIXA ALTA."""
    funcao = MASCARAS[tipo]

    def _ajustar(*_):
        atual = variavel.get()
        novo = funcao(atual)
        if novo != atual:
            variavel.set(novo)
            if entrada is not None:
                entrada.after_idle(lambda: entrada.icursor("end"))
    variavel.trace_add("write", _ajustar)


def exportar_tabela(janela, contexto, tabela: Tabela, nome_sugerido: str) -> None:
    caminho = filedialog.asksaveasfilename(
        parent=janela, title="Exportar relatório", initialfile=nome_sugerido,
        defaultextension=".csv",
        filetypes=[("CSV (abre no Excel)", "*.csv"), ("Planilha Excel", "*.xlsx")],
    )
    if not caminho:
        return
    ok, _ = executar(janela, contexto.exportador.exportar, Path(caminho), tabela)
    if ok:
        messagebox.showinfo("Exportação concluída", f"Arquivo salvo em:\n{caminho}", parent=janela)


# --------------------------------------------------------------------- senha
class CampoSenha(ttk.Frame):
    """Campo de senha com o ícone de olho para mostrar/ocultar o que foi digitado."""

    def __init__(self, pai, variavel: tk.StringVar, largura: int = 30, **opcoes) -> None:
        super().__init__(pai, style="Cartao.TFrame")
        from ..recursos import caminho
        self._img_ver = tk.PhotoImage(file=str(caminho("olho.png")))
        self._img_ocultar = tk.PhotoImage(file=str(caminho("olho_off.png")))
        self.entrada = ttk.Entry(self, textvariable=variavel, show="•", width=largura, **opcoes)
        self.entrada.pack(fill="x", expand=True)
        self._botao = tk.Label(self, image=self._img_ver, background="#ffffff", cursor="hand2", borderwidth=0)
        self._botao.place(relx=1.0, x=-8, rely=0.5, anchor="e")
        self._botao.bind("<Button-1>", lambda _e: self.alternar())
        self.columnconfigure(0, weight=1)

    def alternar(self) -> None:
        mostrando = self.entrada.cget("show") == ""
        self.entrada.configure(show="•" if mostrando else "")
        self._botao.configure(image=self._img_ver if mostrando else self._img_ocultar)

    def focus_set(self) -> None:
        self.entrada.focus_set()

    def select_range(self, ini, fim) -> None:
        self.entrada.select_range(ini, fim)


def indicador_confirmacao(pai, linha: int, principal: tk.StringVar, confirmacao: tk.StringVar) -> ttk.Label:
    """Linha que avisa, enquanto digita, se a confirmação é igual à senha."""
    texto = tk.StringVar()
    rotulo = ttk.Label(pai, textvariable=texto, style="CartaoSutil.TLabel")
    rotulo.grid(row=linha, column=0, sticky="w")

    def atualizar(*_):
        if not confirmacao.get():
            texto.set("")
        elif confirmacao.get() == principal.get():
            texto.set("✔ As senhas conferem")
            rotulo.configure(foreground="#15803d")
        else:
            texto.set("✖ A confirmação ainda não é igual à nova senha")
            rotulo.configure(foreground="#b91c1c")
    principal.trace_add("write", atualizar)
    confirmacao.trace_add("write", atualizar)
    return rotulo
