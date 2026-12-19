"""Diálogos reutilizáveis: base modal, trocar senha, pedir texto e leitor de código."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from .util import CampoSenha, centralizar, executar, indicador_confirmacao


class Modal(tk.Toplevel):
    """Janela de diálogo modal, centralizada na janela principal."""

    def __init__(self, pai, titulo: str, largura: int, altura: int) -> None:
        super().__init__(pai)
        self.pai_janela = pai.winfo_toplevel()
        self.title(titulo)
        self.configure(background="#f1f5f9")
        self.transient(self.pai_janela)
        self.resizable(False, False)
        centralizar(self, self.pai_janela, largura, altura)
        self.bind("<Escape>", lambda _e: self.destroy())
        self._largura_min, self._altura_min = largura, 0
        self.foco_inicial = None          # campo que já abre selecionado para digitação

    def ajustar(self) -> None:
        """Dimensiona a janela pelo conteúdo (nada cortado) e centraliza na janela principal."""
        self.update_idletasks()
        largura = max(self.winfo_reqwidth(), self._largura_min)
        centralizar(self, self.pai_janela, largura, self.winfo_reqheight() + 4)   # centralizar limita à área útil

    def abrir(self) -> None:
        """Torna a janela modal e espera ela fechar."""
        self.ajustar()
        self.wait_visibility()
        self.grab_set()
        self.focus_force()
        if self.foco_inicial is not None:
            self.foco_inicial.focus_set()
            if hasattr(self.foco_inicial, "select_range"):
                self.foco_inicial.select_range(0, "end")
        self.pai_janela.wait_window(self)


class DialogoTrocarSenha(Modal):
    """Troca de senha. Com obrigatorio=True o usuário não pode pular a etapa."""

    def __init__(self, pai, contexto, usuario, obrigatorio: bool = False) -> None:
        super().__init__(pai, "Trocar senha", 440, 330 if obrigatorio else 300)
        self.contexto, self.usuario = contexto, usuario
        self.concluido = False
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=20)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(0, weight=1)
        linha = 0
        if obrigatorio:
            ttk.Label(quadro, text="Por segurança, defina uma nova senha para continuar.",
                      style="CartaoAlerta.TLabel", wraplength=330).grid(row=0, column=0, sticky="w", pady=(0, 10))
            linha = 1
        self.atual, self.nova, self.conf = tk.StringVar(), tk.StringVar(), tk.StringVar()
        entradas = []
        for texto, var in (("Senha atual", self.atual), ("Nova senha (mín. 6 caracteres)", self.nova),
                           ("Repita a nova senha", self.conf)):
            ttk.Label(quadro, text=texto, style="Cartao.TLabel").grid(row=linha, column=0, sticky="w")
            e = CampoSenha(quadro, var)
            e.grid(row=linha + 1, column=0, sticky="we", pady=(2, 8))
            entradas.append(e)
            linha += 2
        indicador_confirmacao(quadro, linha, self.nova, self.conf)
        linha += 1
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=linha, column=0, sticky="e", pady=(6, 0))
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botoes, text="Salvar", style="Primario.TButton", command=self._salvar).pack(side="left")
        self.bind("<Return>", lambda _e: self._salvar())
        self.foco_inicial = entradas[0]

    def _salvar(self) -> None:
        if self.nova.get() != self.conf.get():
            messagebox.showwarning("Atenção", "A confirmação não confere com a nova senha.", parent=self)
            return
        ok, _ = executar(self, self.contexto.autenticacao.alterar_propria_senha,
                         self.usuario, self.atual.get(), self.nova.get())
        if ok:
            self.concluido = True
            messagebox.showinfo("Senha alterada", "Sua senha foi alterada com sucesso.", parent=self)
            codigo = self.contexto.autenticacao.emitir_codigo_se_faltar(self.usuario)
            if codigo:
                DialogoCodigoRecuperacao(self, codigo).abrir()
            self.destroy()


class DialogoCodigoRecuperacao(Modal):
    """Mostra o código de recuperação UMA vez; só libera o Fechar depois que o usuário confirma que anotou."""

    def __init__(self, pai, codigo: str, titulo: str = "Código de recuperação de senha") -> None:
        super().__init__(pai, titulo, 520, 0)
        self.codigo = codigo
        self.protocol("WM_DELETE_WINDOW", lambda: None)          # não fecha sem confirmar
        self.bind("<Escape>", lambda _e: None)
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=24)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(0, weight=1)
        ttk.Label(quadro, text="Guarde este código", style="CartaoTitulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(quadro, style="CartaoSutil.TLabel", wraplength=450, justify="left",
                  text="Se esquecer a senha, use “Esqueci minha senha” na tela de login com este código. "
                       "Ele aparece só agora e não pode ser consultado depois (se perder, gere outro). "
                       "Anote em papel e guarde em local seguro, longe do balcão.").grid(row=1, column=0, sticky="w", pady=(6, 14))
        caixa = tk.Label(quadro, text=codigo, font=("Consolas", 20, "bold"), bg="#eff6ff", fg="#1d4ed8", pady=16)
        caixa.grid(row=2, column=0, sticky="we")
        self.var_ok = tk.BooleanVar(value=False)
        ttk.Checkbutton(quadro, text="Anotei o código em local seguro", variable=self.var_ok, style="Cartao.TCheckbutton",
                        command=self._atualizar).grid(row=3, column=0, sticky="w", pady=(14, 0))
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=4, column=0, sticky="e", pady=(14, 0))
        self.var_copiado = tk.StringVar()
        ttk.Label(botoes, textvariable=self.var_copiado, style="CartaoSutil.TLabel").pack(side="left", padx=(0, 10))
        ttk.Button(botoes, text="Copiar", command=self._copiar).pack(side="left", padx=(0, 8))
        self.botao = ttk.Button(botoes, text="Concluir", style="Primario.TButton", command=self.destroy, state="disabled")
        self.botao.pack(side="left")

    def _copiar(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.codigo)
        self.var_copiado.set("Copiado")

    def _atualizar(self) -> None:
        self.botao.configure(state="normal" if self.var_ok.get() else "disabled")


class DialogoRecuperarSenha(Modal):
    """Esqueci minha senha: usuário + código de recuperação + nova senha."""

    def __init__(self, pai, contexto, login_inicial: str = "") -> None:
        super().__init__(pai, "Esqueci minha senha", 480, 0)
        self.contexto = contexto
        self.concluido = False
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=22)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(0, weight=1)
        ttk.Label(quadro, text="Recuperar acesso", style="CartaoTitulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(quadro, style="CartaoSutil.TLabel", wraplength=410, justify="left",
                  text="Informe o usuário e o código de recuperação que você guardou. "
                       "Sem o código: o administrador redefine a senha dos funcionários em Configurações › Usuários; "
                       "para o administrador, veja “Esqueci o código” abaixo.").grid(row=1, column=0, sticky="w", pady=(4, 12))
        self.login, self.codigo = tk.StringVar(value=login_inicial), tk.StringVar()
        self.nova, self.conf = tk.StringVar(), tk.StringVar()
        entradas = []
        linha = 2
        for texto, var, oculto in (("Usuário", self.login, False), ("Código de recuperação", self.codigo, False),
                                   ("Nova senha (mín. 6 caracteres)", self.nova, True), ("Repita a nova senha", self.conf, True)):
            ttk.Label(quadro, text=texto, style="Cartao.TLabel").grid(row=linha, column=0, sticky="w")
            e = CampoSenha(quadro, var) if oculto else ttk.Entry(quadro, textvariable=var)
            e.grid(row=linha + 1, column=0, sticky="we", pady=(2, 8))
            entradas.append(e)
            linha += 2
        indicador_confirmacao(quadro, linha, self.nova, self.conf)
        linha += 1
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=linha, column=0, sticky="e", pady=(6, 0))
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botoes, text="Redefinir senha", style="Primario.TButton", command=self._salvar).pack(side="left")
        ttk.Button(quadro, text="Esqueci o código", style="Rodape.TButton" if False else "TButton",
                   command=self._sem_codigo).grid(row=linha + 1, column=0, sticky="w", pady=(10, 0))
        self.bind("<Return>", lambda _e: self._salvar())
        self.foco_inicial = entradas[1] if login_inicial else entradas[0]

    def _salvar(self) -> None:
        if self.nova.get() != self.conf.get():
            messagebox.showwarning("Atenção", "A confirmação não confere com a nova senha.", parent=self)
            return
        ok, novo_codigo = executar(self, self.contexto.autenticacao.recuperar_senha,
                                   self.login.get(), self.codigo.get(), self.nova.get())
        if ok:
            self.concluido = True
            messagebox.showinfo("Senha redefinida", "Senha redefinida. Agora guarde o NOVO código de recuperação "
                                "(o anterior foi cancelado).", parent=self)
            DialogoCodigoRecuperacao(self, novo_codigo).abrir()
            self.destroy()

    def _sem_codigo(self) -> None:
        messagebox.showinfo(
            "Esqueci o código",
            "Funcionário: peça ao administrador (Configurações › Usuários › Redefinir senha).\n\n"
            "Administrador, último recurso (exige acesso a este computador): crie na pasta de dados um arquivo "
            "chamado REDEFINIR_SENHA_ADMIN.txt com a nova senha provisória na primeira linha e abra o sistema. "
            "O arquivo é apagado sozinho e a senha deve ser trocada no primeiro acesso.\n\n"
            "Pasta de dados:\n" + str(Path(self.contexto.banco.caminho).parent), parent=self)


class DialogoTexto(Modal):
    """Pede um texto (opcionalmente oculto, para senhas)."""

    def __init__(self, pai, titulo: str, pergunta: str, oculto: bool = False) -> None:
        super().__init__(pai, titulo, 380, 190)
        self.resultado: str | None = None
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=18)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(0, weight=1)
        ttk.Label(quadro, text=pergunta, style="Cartao.TLabel", wraplength=320).grid(row=0, column=0, sticky="w")
        self.var = tk.StringVar()
        entrada = CampoSenha(quadro, self.var) if oculto else ttk.Entry(quadro, textvariable=self.var)
        entrada.grid(row=1, column=0, sticky="we", pady=10)
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=2, column=0, sticky="e")
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botoes, text="OK", style="Primario.TButton", command=self._ok).pack(side="left")
        self.bind("<Return>", lambda _e: self._ok())
        self.foco_inicial = entrada

    def _ok(self) -> None:
        self.resultado = self.var.get()
        self.destroy()


def pedir_texto(pai, titulo: str, pergunta: str, oculto: bool = False) -> str | None:
    dialogo = DialogoTexto(pai, titulo, pergunta, oculto)
    dialogo.abrir()
    return dialogo.resultado


class DialogoLeitor(Modal):
    """Leitor de código de barras / QR Code. Leitores USB "digitam" o código e apertam Enter."""

    def __init__(self, pai) -> None:
        super().__init__(pai, "Leitor de código", 560, 0)
        self.resultado: str | None = None
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=24)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(0, weight=1)
        ttk.Label(quadro, text="Leitura de QR Code / código de barras", style="CartaoTitulo.TLabel").grid(
            row=0, column=0, sticky="w")
        ttk.Label(quadro, style="CartaoSutil.TLabel", wraplength=480, justify="left",
                  text="Aponte o leitor para o QR Code ou o código de barras do ticket. O campo abaixo já está "
                       "selecionado: o leitor digita o código e confirma sozinho.").grid(row=1, column=0, sticky="w", pady=(6, 14))
        ttk.Label(quadro, text="Código do ticket ou placa", style="Cartao.TLabel").grid(row=2, column=0, sticky="w")
        self.var = tk.StringVar()
        entrada = ttk.Entry(quadro, textvariable=self.var, style="Grande.TEntry")
        entrada.grid(row=3, column=0, sticky="we", pady=(2, 6))
        ttk.Label(quadro, text="Sem leitor? Digite a placa ou o código (ex.: EST0000123) e aperte Enter.",
                  style="CartaoSutil.TLabel", wraplength=480).grid(row=4, column=0, sticky="w")
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=5, column=0, sticky="e", pady=(20, 0))
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botoes, text="Localizar", style="Primario.TButton", command=self._ok).pack(side="left")
        self.bind("<Return>", lambda _e: self._ok())
        self.foco_inicial = entrada

    def _ok(self) -> None:
        if self.var.get().strip():
            self.resultado = self.var.get().strip()
            self.destroy()


def ler_codigo(pai) -> str | None:
    dialogo = DialogoLeitor(pai)
    dialogo.abrir()
    return dialogo.resultado
