"""Rodapé: direitos de criação, versão e contatos do desenvolvedor (botões clicáveis)."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from tkinter import ttk

from ...versao import VERSAO
from .. import estilo

CONTATOS = (
    ("💬", "WhatsApp", "(31) 99979-1000", "https://wa.me/5531999791000"),
    ("✉", "E-mail", "fernandocruzreis@gmail.com", "mailto:fernandocruzreis@gmail.com"),
    ("in", "LinkedIn", "nanndocruz", "https://linkedin.com/in/nanndocruz"),
    ("⌘", "GitHub", "Dimueno", "https://github.com/Dimueno"),
)
DIREITOS = "© 2026 Fernando Cruz · Todos os direitos reservados"
AVISO_WEB = "A versão web terá recursos extras."


class _Chip(tk.Label):
    """Botão de contato: ícone + nome, muda de cor ao passar o mouse e abre o link ao clicar."""

    def __init__(self, pai, icone: str, nome: str, detalhe: str, url: str) -> None:
        super().__init__(pai, text=f"{icone}  {nome}", font=(estilo.FONTE, 9, "bold"), fg=estilo.PRIMARIA,
                         bg="white", padx=10, pady=3, cursor="hand2", bd=1, relief="solid",
                         highlightthickness=0)
        self.configure(highlightbackground=estilo.BORDA)
        self.url = url
        self.bind("<Button-1>", lambda _e: webbrowser.open(url))
        self.bind("<Enter>", lambda _e: self.configure(bg="#dbeafe"))
        self.bind("<Leave>", lambda _e: self.configure(bg="white"))
        self.dica = detalhe


def criar_rodape(pai) -> ttk.Frame:
    barra = ttk.Frame(pai, style="Rodape.TFrame", padding=(16, 7))
    esquerda = ttk.Frame(barra, style="Rodape.TFrame")
    esquerda.pack(side="left")
    ttk.Label(esquerda, text=DIREITOS, style="Rodape.TLabel").pack(anchor="w")
    ttk.Label(esquerda, text=f"Sistema de Estacionamento · versão {VERSAO} · {AVISO_WEB}", style="Rodape.TLabel").pack(anchor="w")
    direita = ttk.Frame(barra, style="Rodape.TFrame")
    direita.pack(side="right")
    ttk.Label(direita, text="Fale com o desenvolvedor", style="Rodape.TLabel").pack(side="left", padx=(0, 10))
    for icone, nome, detalhe, url in CONTATOS:
        chip = _Chip(direita, icone, nome, detalhe, url)
        chip.pack(side="left", padx=3)
    return barra
