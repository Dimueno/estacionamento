"""Instalador e desinstalador do Estacionamento.

* ``Instalar_Estacionamento.exe`` (entrada: ``instalador/instalar.py``) -> assistente de instalação
  (boas-vindas, licença, pasta, opções, progresso com orientações de uso, conclusão).
* ``Desinstalar.exe``: uma cópia do próprio ``Estacionamento.exe`` feita na instalação; ``iniciar.py`` percebe
  o nome e chama este módulo em modo desinstalar (remove arquivos, atalhos, registro e, se o usuário deixar
  marcado, também os dados). Assim o instalador carrega só uma cópia do Python.

Instalação por usuário (não exige administrador): %LOCALAPPDATA%\\Programs\\Estacionamento.
Só biblioteca padrão (tkinter, winreg, ctypes, subprocess).
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
import winreg
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

NOME = "Estacionamento"
VERSAO = "1.0.0"
AUTOR = "Fernando Cruz"
SITE = "https://github.com/Dimueno/estacionamento"
EXE = "Estacionamento.exe"
DESINSTALADOR = "Desinstalar.exe"
CHAVE_DESINSTALAR = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Estacionamento"
CHAVE_APP = r"Software\Estacionamento"
CHAVE_INICIAR = r"Software\Microsoft\Windows\CurrentVersion\Run"
CREATE_NO_WINDOW = 0x08000000

AZUL, FUNDO, TEXTO, SUTIL = "#2563eb", "#f1f5f9", "#0f172a", "#64748b"

ORIENTACOES = [
    ("Primeiro acesso", "Entre com o usuário  admin  e a senha  admin123. Troque a senha logo no primeiro uso "
                        "(Configurações › Usuários) e cadastre um usuário para cada operador."),
    ("Abra o caixa", "Antes de registrar vagas, abra o caixa informando o troco inicial. Ao encerrar o turno, "
                     "feche o caixa: o sistema compara o valor contado com o esperado."),
    ("Entrada e saída", "No Pátio, digite a placa (ou use o leitor) e clique em Registrar entrada; escolha Horista, "
                        "Diarista ou Mensalista. Na saída, escolha dinheiro (com troco), Pix (QR Code) ou cartão."),
    ("Nota fiscal e 2ª via", "Marque 'Emitir nota fiscal' na saída para guardar o cliente. Em Caixa › 2ª via você "
                             "reimprime recibos e notas buscando por nome ou placa."),
    ("Seus dados estão seguros", "Tudo fica em %LOCALAPPDATA%\\Estacionamento. Ao fechar o programa é gerado um backup "
                                 "automático, e as atualizações nunca apagam o banco."),
    ("Precisa de ajuda?", "Em Configurações há preços, descontos, impressão, logotipo, pagamentos e backup. "
                          "O guia completo está no README do projeto: " + SITE),
]


# ------------------------------------------------------------------ utilidades
def recurso(nome: str) -> Path:
    base = Path(sys._MEIPASS) if hasattr(sys, "_MEIPASS") else Path(__file__).resolve().parents[2] / "instalador" / "payload"
    return base / nome


def pasta_padrao() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Programs" / NOME


def pasta_dados() -> Path:
    return Path(os.environ.get("ESTACIONAMENTO_DADOS") or Path(os.environ.get("LOCALAPPDATA", "")) / NOME)


def pasta_especial(nome: str) -> Path:
    """Desktop / Programs (Menu Iniciar) do usuário, respeitando pastas redirecionadas (OneDrive)."""
    try:
        chave = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                               r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        valor, _ = winreg.QueryValueEx(chave, nome)
        return Path(os.path.expandvars(valor))
    except OSError:
        padrao = {"Desktop": Path.home() / "Desktop",
                  "Programs": Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs"}
        return padrao[nome]


def ps(comando: str) -> subprocess.CompletedProcess:
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                           comando], capture_output=True, text=True, creationflags=CREATE_NO_WINDOW)


def criar_atalho(caminho: Path, alvo: Path, descricao: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    comando = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{c}');$s.TargetPath='{a}';"
               "$s.WorkingDirectory='{w}';$s.IconLocation='{a},0';$s.Description='{d}';$s.Save()").format(
        c=str(caminho).replace("'", "''"), a=str(alvo).replace("'", "''"),
        w=str(alvo.parent).replace("'", "''"), d=descricao)
    ps(comando)


def programa_em_execucao() -> bool:
    saida = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE}", "/NH"], capture_output=True, text=True,
                           creationflags=CREATE_NO_WINDOW).stdout
    return EXE.lower() in saida.lower()


def avisar_explorer() -> None:
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)      # atualiza ícones/atalhos


def tamanho_kb(pasta: Path) -> int:
    return sum(f.stat().st_size for f in pasta.rglob("*") if f.is_file()) // 1024


def estilo(raiz: tk.Tk) -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    raiz.tk.call("tk", "scaling", raiz.winfo_fpixels("1i") / 72)
    s = ttk.Style(raiz)
    s.theme_use("clam")
    s.configure(".", font=("Segoe UI", 10), background="white", foreground=TEXTO)
    s.configure("Lado.TFrame", background=AZUL)
    s.configure("Lado.TLabel", background=AZUL, foreground="white")
    s.configure("T.TLabel", font=("Segoe UI", 16, "bold"), background="white")
    s.configure("S.TLabel", foreground=SUTIL, background="white")
    s.configure("TCheckbutton", background="white")
    s.configure("TRadiobutton", background="white")
    s.configure("Barra.TFrame", background=FUNDO)
    s.configure("TButton", padding=(14, 6))
    s.configure("P.TButton", background=AZUL, foreground="white", padding=(16, 6))
    s.map("P.TButton", background=[("active", "#1d4ed8"), ("disabled", "#94a3b8")])
    s.configure("Horizontal.TProgressbar", troughcolor=FUNDO, background=AZUL, thickness=14)


def centralizar(janela: tk.Tk, largura: int, altura: int) -> None:
    janela.update_idletasks()
    x, y = (janela.winfo_screenwidth() - largura) // 2, (janela.winfo_screenheight() - altura) // 2 - 20
    janela.geometry(f"{largura}x{altura}+{max(x, 0)}+{max(y, 0)}")


def icone(janela: tk.Tk) -> None:
    for caminho in (recurso("icone.ico"), Path(__file__).resolve().parent / "interface" / "recursos" / "icone.ico"):
        if caminho.exists():
            try:
                janela.iconbitmap(str(caminho))
            except tk.TclError:
                pass


# ------------------------------------------------------------------ instalação
class Instalador(tk.Tk):
    PAGINAS = ("boas_vindas", "licenca", "pasta", "opcoes", "instalando", "fim")

    def __init__(self) -> None:
        super().__init__()
        estilo(self)
        self.title(f"Instalação do {NOME} {VERSAO}")
        self.resizable(False, False)
        icone(self)
        centralizar(self, 760, 520)
        self.destino = tk.StringVar(value=str(pasta_padrao()))
        self.v_desktop, self.v_menu = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        self.v_iniciar, self.v_abrir = tk.BooleanVar(value=False), tk.BooleanVar(value=True)
        self.indice, self.concluido = 0, False

        lado = ttk.Frame(self, style="Lado.TFrame", width=190)
        lado.pack(side="left", fill="y")
        lado.pack_propagate(False)
        tk.Label(lado, text="P", bg="white", fg=AZUL, font=("Segoe UI", 38, "bold"), width=2).pack(pady=(34, 10))
        ttk.Label(lado, text=NOME, style="Lado.TLabel", font=("Segoe UI", 15, "bold")).pack()
        ttk.Label(lado, text=f"versão {VERSAO}", style="Lado.TLabel").pack(pady=(2, 0))
        ttk.Label(lado, text="Gestão de pátio,\ncaixa e clientes", style="Lado.TLabel", justify="center").pack(pady=24)
        ttk.Label(lado, text=f"© 2026 {AUTOR}", style="Lado.TLabel", font=("Segoe UI", 8)).pack(side="bottom", pady=12)

        direita = ttk.Frame(self)
        direita.pack(side="left", fill="both", expand=True)
        self.corpo = ttk.Frame(direita, padding=(26, 22, 26, 8))
        self.corpo.pack(fill="both", expand=True)
        barra = ttk.Frame(direita, style="Barra.TFrame", padding=(14, 10))
        barra.pack(fill="x", side="bottom")
        self.b_cancelar = ttk.Button(barra, text="Cancelar", command=self.cancelar)
        self.b_cancelar.pack(side="right")
        self.b_prox = ttk.Button(barra, text="Avançar  ›", style="P.TButton", command=self.avancar)
        self.b_prox.pack(side="right", padx=8)
        self.b_volta = ttk.Button(barra, text="‹  Voltar", command=self.voltar)
        self.b_volta.pack(side="right")
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.mostrar()

    # ---- navegação
    def mostrar(self) -> None:
        for w in self.corpo.winfo_children():
            w.destroy()
        getattr(self, "_p_" + self.PAGINAS[self.indice])()
        pagina = self.PAGINAS[self.indice]
        self.b_volta.state(["!disabled" if pagina in ("licenca", "pasta", "opcoes") else "disabled"])
        self.b_prox.configure(text={"opcoes": "Instalar", "fim": "Concluir", "instalando": "Instalando…"}.get(
            pagina, "Avançar  ›"))
        self.b_prox.state(["disabled" if pagina == "instalando" else "!disabled"])
        self.b_cancelar.state(["disabled" if pagina in ("instalando", "fim") else "!disabled"])
        if pagina == "licenca":
            self.b_prox.configure(text="Eu aceito  ›")

    def _titulo(self, titulo: str, sub: str = "") -> None:
        ttk.Label(self.corpo, text=titulo, style="T.TLabel").pack(anchor="w")
        if sub:
            ttk.Label(self.corpo, text=sub, style="S.TLabel", wraplength=500, justify="left").pack(anchor="w", pady=(4, 14))

    def avancar(self) -> None:
        pagina = self.PAGINAS[self.indice]
        if pagina == "pasta" and not self._validar_pasta():
            return
        if pagina == "fim":
            if self.v_abrir.get() and self.concluido:
                os.startfile(str(Path(self.destino.get()) / EXE))
            self.destroy()
            return
        self.indice += 1
        self.mostrar()
        if self.PAGINAS[self.indice] == "instalando":
            self.after(300, self.instalar)

    def voltar(self) -> None:
        self.indice -= 1
        self.mostrar()

    def cancelar(self) -> None:
        if self.PAGINAS[self.indice] == "instalando":
            return
        if messagebox.askyesno("Cancelar", "Deseja realmente sair da instalação?", parent=self):
            self.destroy()

    # ---- páginas
    def _p_boas_vindas(self) -> None:
        self._titulo(f"Bem-vindo ao {NOME}", "Este assistente instala o sistema de gerenciamento de estacionamento "
                     "neste computador, em poucos passos.")
        texto = ("•  Controle de entrada e saída (horista, diarista e mensalista)\n"
                 "•  Caixa com abertura, fechamento e histórico\n"
                 "•  Pagamento em dinheiro, Pix e cartão, com recibo e 2ª via\n"
                 "•  Cadastro de clientes e emissão de nota fiscal (simulada)\n"
                 "•  Backup automático ao fechar o programa\n\n"
                 "Não é necessário ser administrador: a instalação é feita só para o seu usuário.\n"
                 "Feche o programa, se ele estiver aberto, antes de continuar.")
        ttk.Label(self.corpo, text=texto, justify="left", wraplength=520).pack(anchor="w")

    def _p_licenca(self) -> None:
        self._titulo("Contrato de licença", "Leia e aceite para continuar.")
        caixa = tk.Text(self.corpo, height=14, wrap="word", font=("Segoe UI", 9), relief="solid", borderwidth=1, padx=8, pady=6)
        arquivo = recurso("LICENSE")
        caixa.insert("1.0", arquivo.read_text(encoding="utf-8") if arquivo.exists() else "Licença MIT — © 2026 " + AUTOR)
        caixa.configure(state="disabled")
        caixa.pack(fill="both", expand=True)

    def _p_pasta(self) -> None:
        self._titulo("Pasta de destino", f"O {NOME} será instalado na pasta abaixo. Para usar outra, clique em Procurar.")
        linha = ttk.Frame(self.corpo)
        linha.pack(fill="x")
        ttk.Entry(linha, textvariable=self.destino).pack(side="left", fill="x", expand=True, ipady=3)
        ttk.Button(linha, text="Procurar…", command=self._procurar).pack(side="left", padx=(8, 0))
        ttk.Label(self.corpo, text="Espaço necessário: cerca de 30 MB.\n\nSeus dados (banco, backups e recibos) ficam em "
                  "%LOCALAPPDATA%\\Estacionamento, separados do programa: reinstalar ou atualizar não apaga nada.",
                  style="S.TLabel", wraplength=520, justify="left").pack(anchor="w", pady=18)

    def _procurar(self) -> None:
        escolhida = filedialog.askdirectory(parent=self, initialdir=self.destino.get(), title="Escolha a pasta")
        if escolhida:
            caminho = Path(escolhida)
            self.destino.set(str(caminho if caminho.name.lower() == NOME.lower() else caminho / NOME))

    def _validar_pasta(self) -> bool:
        caminho = Path(self.destino.get().strip())
        if not caminho.is_absolute():
            messagebox.showwarning("Pasta inválida", "Informe um caminho completo, como C:\\Programas\\Estacionamento.", parent=self)
            return False
        try:
            caminho.mkdir(parents=True, exist_ok=True)
            teste = caminho / ".teste"
            teste.write_text("ok")
            teste.unlink()
        except OSError as erro:
            messagebox.showwarning("Sem permissão", f"Não foi possível gravar nesta pasta:\n{erro}", parent=self)
            return False
        self.destino.set(str(caminho))
        return True

    def _p_opcoes(self) -> None:
        self._titulo("Opções", "Escolha como deseja instalar.")
        for var, texto in ((self.v_desktop, "Criar um atalho na Área de Trabalho"),
                           (self.v_menu, "Criar atalhos no Menu Iniciar (programa e desinstalador)"),
                           (self.v_iniciar, "Iniciar o programa junto com o Windows"),
                           (self.v_abrir, "Abrir o Estacionamento ao concluir a instalação")):
            ttk.Checkbutton(self.corpo, text=texto, variable=var).pack(anchor="w", pady=5)
        ttk.Label(self.corpo, text=f"Destino: {self.destino.get()}", style="S.TLabel", wraplength=520).pack(anchor="w", pady=(20, 0))
        ttk.Label(self.corpo, text="O programa também aparecerá em Configurações › Aplicativos, onde pode ser desinstalado.",
                  style="S.TLabel", wraplength=520, justify="left").pack(anchor="w", pady=(6, 0))

    def _p_instalando(self) -> None:
        self._titulo("Instalando…", "Aguarde enquanto os arquivos são copiados. Aproveite para ler as orientações abaixo.")
        self.barra = ttk.Progressbar(self.corpo, maximum=100)
        self.barra.pack(fill="x")
        self.status = tk.StringVar(value="Preparando…")
        ttk.Label(self.corpo, textvariable=self.status, style="S.TLabel").pack(anchor="w", pady=(6, 14))
        quadro = tk.Frame(self.corpo, bg="#eff6ff", highlightbackground="#bfdbfe", highlightthickness=1)
        quadro.pack(fill="both", expand=True)
        self.dica_t = tk.Label(quadro, bg="#eff6ff", fg=AZUL, font=("Segoe UI", 12, "bold"), anchor="w")
        self.dica_t.pack(fill="x", padx=16, pady=(14, 4))
        self.dica = tk.Label(quadro, bg="#eff6ff", fg=TEXTO, font=("Segoe UI", 10), justify="left", wraplength=480, anchor="nw")
        self.dica.pack(fill="both", expand=True, padx=16)
        self.dica_n = tk.Label(quadro, bg="#eff6ff", fg=SUTIL, font=("Segoe UI", 8))
        self.dica_n.pack(anchor="e", padx=12, pady=6)
        self._i_dica = 0
        self._girar_dica()

    def _girar_dica(self) -> None:
        if self.PAGINAS[self.indice] != "instalando":
            return
        titulo, texto = ORIENTACOES[self._i_dica % len(ORIENTACOES)]
        self.dica_t.configure(text=titulo)
        self.dica.configure(text=texto)
        self.dica_n.configure(text=f"Dica {self._i_dica % len(ORIENTACOES) + 1} de {len(ORIENTACOES)}")
        self._i_dica += 1
        self.after(2600, self._girar_dica)

    def _p_fim(self) -> None:
        if self.concluido:
            self._titulo("Instalação concluída", f"O {NOME} foi instalado com sucesso.")
            ttk.Label(self.corpo, text=("Primeiro acesso:  usuário  admin   ·   senha  admin123\n"
                                        "(troque a senha em Configurações › Usuários).\n\n"
                                        "Para desinstalar: Configurações do Windows › Aplicativos › Estacionamento, "
                                        "ou o atalho “Desinstalar Estacionamento” no Menu Iniciar."),
                      justify="left", wraplength=520).pack(anchor="w")
            ttk.Checkbutton(self.corpo, text="Abrir o Estacionamento agora", variable=self.v_abrir).pack(anchor="w", pady=22)
        else:
            self._titulo("A instalação não terminou", "")
            ttk.Label(self.corpo, text=self.erro, foreground="#b91c1c", wraplength=520, justify="left").pack(anchor="w")

    # ---- trabalho
    def instalar(self) -> None:
        destino = Path(self.destino.get())
        etapas = [("Copiando o programa…", self._copiar), ("Criando o desinstalador…", self._desinstalador),
                  ("Criando atalhos…", self._atalhos), ("Registrando no Windows…", self._registrar)]
        try:
            if programa_em_execucao():
                raise RuntimeError("O Estacionamento está aberto. Feche-o e execute o instalador novamente.")
            for i, (texto, funcao) in enumerate(etapas):
                self.status.set(texto)
                self.barra["value"] = i / len(etapas) * 100
                self.update()
                inicio = time.time()
                funcao(destino)
                while time.time() - inicio < 1.8:          # dá tempo de ler as orientações
                    self.update()
                    time.sleep(0.05)
            self.barra["value"] = 100
            self.status.set("Concluído.")
            self.concluido = True
        except Exception as erro:  # noqa: BLE001 - mostra ao usuário em vez de fechar
            self.erro = f"{erro}\n\nNada foi apagado. Corrija o problema e rode o instalador de novo."
        self.update()
        self.after(1500, self._ir_para_fim)

    def _ir_para_fim(self) -> None:
        self.indice = self.PAGINAS.index("fim")
        self.mostrar()

    def _copiar(self, destino: Path) -> None:
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copy2(recurso(EXE), destino / EXE)
        for extra in ("LICENSE", "LEIA-ME.txt"):
            if recurso(extra).exists():
                shutil.copy2(recurso(extra), destino / extra)

    def _desinstalador(self, destino: Path) -> None:
        shutil.copy2(destino / EXE, destino / DESINSTALADOR)      # mesmo programa, em modo desinstalar (pelo nome)

    def _atalhos(self, destino: Path) -> None:
        exe = destino / EXE
        if self.v_desktop.get():
            criar_atalho(pasta_especial("Desktop") / f"{NOME}.lnk", exe, "Sistema de gerenciamento de estacionamento")
        if self.v_menu.get():
            menu = pasta_especial("Programs") / NOME
            criar_atalho(menu / f"{NOME}.lnk", exe, "Sistema de gerenciamento de estacionamento")
            criar_atalho(menu / f"Desinstalar {NOME}.lnk", destino / DESINSTALADOR, "Remove o programa e seus registros")
        if self.v_iniciar.get():
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_INICIAR) as k:
                winreg.SetValueEx(k, NOME, 0, winreg.REG_SZ, f'"{exe}"')

    def _registrar(self, destino: Path) -> None:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_DESINSTALAR) as k:
            valores = {"DisplayName": NOME, "DisplayVersion": VERSAO, "Publisher": AUTOR,
                       "InstallLocation": str(destino), "DisplayIcon": str(destino / EXE),
                       "UninstallString": f'"{destino / DESINSTALADOR}"', "URLInfoAbout": SITE}
            for nome, valor in valores.items():
                winreg.SetValueEx(k, nome, 0, winreg.REG_SZ, valor)
            winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, tamanho_kb(destino))
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_APP) as k:
            winreg.SetValueEx(k, "Instalacao", 0, winreg.REG_SZ, str(destino))
            winreg.SetValueEx(k, "Versao", 0, winreg.REG_SZ, VERSAO)
        avisar_explorer()


# ------------------------------------------------------------------ desinstalação
def apagar_chave(raiz, caminho: str) -> None:
    try:
        winreg.DeleteKey(raiz, caminho)
    except FileNotFoundError:
        pass


def remover_valor(raiz, caminho: str, nome: str) -> None:
    try:
        with winreg.OpenKey(raiz, caminho, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, nome)
    except OSError:
        pass


def local_instalado() -> Path:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_DESINSTALAR) as k:
            return Path(winreg.QueryValueEx(k, "InstallLocation")[0])
    except OSError:
        return Path(sys.executable).resolve().parent


class Desinstalador(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        estilo(self)
        self.title(f"Desinstalar {NOME}")
        self.resizable(False, False)
        icone(self)
        centralizar(self, 620, 470)
        self.configure(background="white")
        self.local = local_instalado()
        self.v_dados = tk.BooleanVar(value=True)
        corpo = ttk.Frame(self, padding=26)
        corpo.pack(fill="both", expand=True)
        ttk.Label(corpo, text=f"Desinstalar o {NOME}", style="T.TLabel").pack(anchor="w")
        ttk.Label(corpo, text=f"Será removido de:  {self.local}", style="S.TLabel", wraplength=540).pack(anchor="w", pady=(4, 14))
        ttk.Label(corpo, text=("Serão apagados: o programa, o desinstalador, os atalhos (Área de Trabalho e Menu Iniciar), "
                               "a inicialização com o Windows e todos os registros do sistema."),
                  wraplength=540, justify="left").pack(anchor="w")
        quadro = tk.Frame(corpo, bg="#fef2f2", highlightbackground="#fecaca", highlightthickness=1)
        quadro.pack(fill="x", pady=16)
        ttk.Checkbutton(quadro, text="Apagar também meus dados (banco, backups, recibos, logotipo e configurações)",
                        variable=self.v_dados).pack(anchor="w", padx=12, pady=(10, 2))
        tk.Label(quadro, text=f"Pasta: {pasta_dados()}\nIsso NÃO pode ser desfeito. Desmarque para guardar os dados "
                 "e reaproveitá-los numa próxima instalação.", bg="#fef2f2", fg="#991b1b", justify="left",
                 wraplength=520, font=("Segoe UI", 9)).pack(anchor="w", padx=34, pady=(0, 10))
        self.status = tk.StringVar()
        ttk.Label(corpo, textvariable=self.status, style="S.TLabel", wraplength=540).pack(anchor="w")
        self.barra = ttk.Progressbar(corpo, maximum=100)
        self.barra.pack(fill="x", pady=(6, 0))
        botoes = ttk.Frame(corpo)
        botoes.pack(side="bottom", fill="x")
        self.b_ok = ttk.Button(botoes, text="Desinstalar", style="P.TButton", command=self.executar)
        self.b_ok.pack(side="right")
        self.b_cancel = ttk.Button(botoes, text="Cancelar", command=self.destroy)
        self.b_cancel.pack(side="right", padx=8)

    def executar(self, silencioso: bool = False) -> None:
        if programa_em_execucao():
            if not silencioso:
                messagebox.showwarning("Programa aberto", "Feche o Estacionamento antes de desinstalar.", parent=self)
            return
        if not silencioso and self.v_dados.get() and not messagebox.askyesno(
                "Apagar dados", "Os dados (clientes, caixas, recibos e backups) serão apagados DEFINITIVAMENTE.\n\nContinuar?",
                icon="warning", parent=self):
            return
        self.b_ok.state(["disabled"])
        self.b_cancel.state(["disabled"])
        erros: list[str] = []
        passos = [
            ("Removendo atalhos…", self._atalhos), ("Removendo registros do Windows…", self._registro),
            ("Removendo dados…", self._dados), ("Removendo programa…", self._programa)]
        for i, (texto, funcao) in enumerate(passos):
            self.status.set(texto)
            self.barra["value"] = i / len(passos) * 100
            self.update()
            try:
                funcao()
            except OSError as erro:
                erros.append(str(erro))
        self.barra["value"] = 100
        self.status.set("Concluído.")
        avisar_explorer()
        if not silencioso:
            messagebox.showinfo("Desinstalação concluída", f"O {NOME} foi removido deste computador."
                                + (f"\n\nAlguns itens não puderam ser apagados:\n{erros[0]}" if erros else ""), parent=self)
        self._apagar_pasta_depois()
        self.destroy()

    def _atalhos(self) -> None:
        (pasta_especial("Desktop") / f"{NOME}.lnk").unlink(missing_ok=True)
        shutil.rmtree(pasta_especial("Programs") / NOME, ignore_errors=True)

    def _registro(self) -> None:
        apagar_chave(winreg.HKEY_CURRENT_USER, CHAVE_DESINSTALAR)
        apagar_chave(winreg.HKEY_CURRENT_USER, CHAVE_APP)
        remover_valor(winreg.HKEY_CURRENT_USER, CHAVE_INICIAR, NOME)

    def _dados(self) -> None:
        if self.v_dados.get():
            shutil.rmtree(pasta_dados(), ignore_errors=False) if pasta_dados().exists() else None

    def _programa(self) -> None:
        """Apaga tudo, exceto o próprio desinstalador (em uso); este é removido depois, por um script."""
        for item in self.local.iterdir() if self.local.exists() else []:
            if item.resolve() == Path(sys.executable).resolve():
                continue
            shutil.rmtree(item) if item.is_dir() else item.unlink()

    def _apagar_pasta_depois(self) -> None:
        # script separado: espera este executável fechar e então apaga o desinstalador e a pasta
        import tempfile
        bat = Path(tempfile.gettempdir()) / "desinstalar_estacionamento.bat"
        bat.write_text("@echo off\r\nping 127.0.0.1 -n 4 >nul\r\n"
                       f'del /f /q "{sys.executable}"\r\n'
                       f'rmdir /s /q "{self.local}"\r\n'
                       f'if exist "{self.local}" (ping 127.0.0.1 -n 6 >nul & rmdir /s /q "{self.local}")\r\n'
                       '(goto) 2>nul & del /f /q "%~f0"\r\n', encoding="ascii", errors="replace")
        base = dict(close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            subprocess.Popen(["cmd", "/c", str(bat)], creationflags=CREATE_NO_WINDOW | 0x200 | 0x01000000, **base)
        except OSError:                      # o job do Windows não permite sair dele: segue sem esse sinalizador
            subprocess.Popen(["cmd", "/c", str(bat)], creationflags=CREATE_NO_WINDOW | 0x200, **base)


def principal() -> None:
    nome = Path(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]).stem.lower()
    modo_desinstalar = "--desinstalar" in sys.argv or nome.startswith("desinstal")
    if modo_desinstalar and "--silencioso" in sys.argv:          # desinstalação sem janelas (scripts/TI)
        app = Desinstalador()
        app.withdraw()
        app.v_dados.set("--manter-dados" not in sys.argv)
        app.executar(silencioso=True)
        return
    (Desinstalador() if modo_desinstalar else Instalador()).mainloop()


if __name__ == "__main__":
    principal()
