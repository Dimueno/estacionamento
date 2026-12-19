"""Tela de encerramento: backup automático com barra de progresso, caminho do arquivo e botão Encerrar."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .dialogos import Modal


class DialogoEncerramento(Modal):
    def __init__(self, pai, ctx) -> None:
        super().__init__(pai, "Encerrando o sistema", 560, 0)
        self.ctx = ctx
        self.protocol("WM_DELETE_WINDOW", lambda: None)       # só fecha pelo botão Encerrar
        self.bind("<Escape>", lambda _e: None)
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=24)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(0, weight=1)
        ttk.Label(quadro, text="Cópia de segurança automática", style="CartaoTitulo.TLabel").grid(row=0, column=0, sticky="w")
        self.var_msg = tk.StringVar(value="Preparando o backup…")
        ttk.Label(quadro, textvariable=self.var_msg, style="Cartao.TLabel").grid(row=1, column=0, sticky="w", pady=(10, 6))
        self.barra = ttk.Progressbar(quadro, mode="determinate", maximum=100, length=480)
        self.barra.grid(row=2, column=0, sticky="we")
        self.var_pct = tk.StringVar(value="0%")
        ttk.Label(quadro, textvariable=self.var_pct, style="CartaoSutil.TLabel").grid(row=3, column=0, sticky="e")
        self.var_caminho = tk.StringVar()
        self.lbl_caminho = ttk.Label(quadro, text="", style="CartaoSutil.TLabel")
        self.campo_caminho = ttk.Label(quadro, textvariable=self.var_caminho, style="Cartao.TLabel", wraplength=500,
                                       justify="left")
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=6, column=0, sticky="e", pady=(16, 0))
        self.abrir_pasta = ttk.Button(botoes, text="Abrir pasta", command=self._abrir_pasta)
        self.botao = ttk.Button(botoes, text="Encerrar", style="Primario.TButton", command=self.destroy, state="disabled")
        self.botao.pack(side="right")
        self._destino = None
        self.bind("<Return>", lambda _e: self.botao.instate(["!disabled"]) and self.destroy())
        self.after(150, self._executar)

    def _abrir_pasta(self) -> None:
        import os
        if self._destino is not None:
            os.startfile(self._destino.parent)                # noqa: S606 - abre o Explorer na pasta do backup

    def _progresso(self, fracao: float, mensagem: str) -> None:
        self.barra["value"] = fracao * 100
        self.var_pct.set(f"{int(fracao * 100)}%")
        self.var_msg.set(mensagem)
        self.update()                                        # repinta a barra durante a cópia

    def _executar(self) -> None:
        try:
            destino = self.ctx.backup.gerar_ao_fechar(self._progresso)
        except Exception as erro:  # noqa: BLE001 - nunca impedir o usuário de encerrar
            import logging
            logging.exception("Falha no backup ao fechar")
            self.var_msg.set("⚠ Não foi possível gerar o backup automático.")
            self.lbl_caminho.configure(text=str(erro))
            self.lbl_caminho.grid(row=4, column=0, sticky="w", pady=(10, 0))
        else:
            self.var_msg.set("✔ Backup concluído com sucesso.")
            self.lbl_caminho.configure(text="Arquivo salvo em:")
            self.lbl_caminho.grid(row=4, column=0, sticky="w", pady=(12, 2))
            self._destino = destino
            self.var_caminho.set(str(destino))
            self.campo_caminho.grid(row=5, column=0, sticky="w")
            self.abrir_pasta.pack(side="right", padx=(0, 8))
        self.ajustar()
        self.botao.configure(state="normal")
        self.botao.focus_set()
