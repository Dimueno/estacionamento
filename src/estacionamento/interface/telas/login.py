from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ...nucleo.servicos.autenticacao import SENHA_INICIAL
from ..componentes.dialogos import DialogoRecuperarSenha
from ..componentes.util import CampoSenha, executar


class TelaLogin(ttk.Frame):
    def __init__(self, mestre, app) -> None:
        super().__init__(mestre)
        self.app = app
        centro = ttk.Frame(self, style="Cartao.TFrame", padding=36)
        centro.place(relx=0.5, rely=0.45, anchor="center")
        centro.columnconfigure(0, weight=1)
        ttk.Label(centro, text="🅿", style="CartaoPlaca.TLabel", foreground="#2563eb").grid(row=0, column=0)
        ttk.Label(centro, text="Sistema de Estacionamento", style="CartaoTitulo.TLabel").grid(row=1, column=0, pady=(0, 2))
        ttk.Label(centro, text="Entre com seu usuário e senha", style="CartaoSutil.TLabel").grid(row=2, column=0, pady=(0, 18))
        self.login, self.senha = tk.StringVar(), tk.StringVar()
        ttk.Label(centro, text="Usuário", style="Cartao.TLabel").grid(row=3, column=0, sticky="w")
        self.campo_login = ttk.Entry(centro, textvariable=self.login, width=30)
        self.campo_login.grid(row=4, column=0, sticky="we", pady=(2, 10))
        ttk.Label(centro, text="Senha", style="Cartao.TLabel").grid(row=5, column=0, sticky="w")
        self.campo_senha = CampoSenha(centro, self.senha)
        self.campo_senha.grid(row=6, column=0, sticky="we", pady=(2, 16))
        ttk.Button(centro, text="Entrar", style="Primario.TButton", command=self._entrar).grid(row=7, column=0, sticky="we")
        ttk.Button(centro, text="Esqueci minha senha", command=self._esqueci).grid(row=8, column=0, sticky="we", pady=(8, 0))
        if app.ctx.autenticacao.administrador_com_senha_provisoria():
            ttk.Label(
                centro, style="CartaoSutil.TLabel", justify="center",
                text=f"Primeiro acesso: usuário  admin  /  senha  {SENHA_INICIAL}\n(será pedido para trocar a senha)",
            ).grid(row=9, column=0, pady=(16, 0))
        self.bind_all("<Return>", self._enter)
        self.campo_login.focus_set()

    def _esqueci(self) -> None:
        self.unbind_all("<Return>")
        DialogoRecuperarSenha(self.app, self.app.ctx, self.login.get().strip()).abrir()
        self.bind_all("<Return>", self._enter)
        self.campo_login.focus_set()

    def _enter(self, _evento) -> None:
        if self.winfo_exists() and self.winfo_ismapped():
            self._entrar()

    def _entrar(self) -> None:
        ok, usuario = executar(self, self.app.ctx.autenticacao.entrar, self.login.get(), self.senha.get())
        if ok:
            self.unbind_all("<Return>")
            self.app.entrar(usuario)
