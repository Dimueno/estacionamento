"""Abrir e fechar caixa."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ...nucleo.regras.caixa import ResumoCaixa
from ...nucleo.regras.validacao import converter_dinheiro
from .. import formatacao as fmt
from .dialogos import Modal
from .util import executar


class DialogoAbrirCaixa(Modal):
    """Abertura do caixa. Com obrigatorio=True não há como fechar sem abrir (ESC e X desativados)."""

    def __init__(self, pai, app, obrigatorio: bool = False) -> None:
        super().__init__(pai, "Abertura de caixa", 460, 380 if obrigatorio else 330)
        self.app = app
        self.aberto = False
        self.continuar_sem_caixa = False
        if obrigatorio:
            self.protocol("WM_DELETE_WINDOW", lambda: None)
            self.unbind("<Escape>")
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=22)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(0, weight=1)
        ttk.Label(quadro, text="🔓  Abrir o caixa do dia", style="CartaoTitulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(quadro, style="CartaoSutil.TLabel", wraplength=400,
                  text=f"Operador: {app.usuario.nome}\n"
                       + ("Para registrar entradas e saídas é preciso abrir o seu caixa. "
                          "Informe o dinheiro (troco) que está na gaveta agora." if obrigatorio
                          else "Informe o dinheiro (troco) que está na gaveta agora.")).grid(row=1, column=0, sticky="w", pady=(6, 14))
        ttk.Label(quadro, text="Troco inicial (R$)", style="Cartao.TLabel").grid(row=2, column=0, sticky="w")
        self.valor = tk.StringVar(value="0,00")
        self.entrada = ttk.Entry(quadro, textvariable=self.valor, style="Grande.TEntry", width=12)
        self.entrada.grid(row=3, column=0, sticky="w", pady=(2, 14))
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=4, column=0, sticky="we")
        ttk.Button(botoes, text="Abrir caixa", style="Primario.TButton", command=self._abrir).pack(side="right")
        if obrigatorio:
            ttk.Button(botoes, text="Sair do sistema", command=self._sair).pack(side="right", padx=8)
            if app.usuario.perfil.name == "ADMINISTRADOR":
                ttk.Button(quadro, text="Continuar sem caixa (só administração)",
                           command=self._sem_caixa).grid(row=5, column=0, sticky="w", pady=(12, 0))
        else:
            ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda _e: self._abrir())
        self.foco_inicial = self.entrada

    def _abrir(self) -> None:
        def operacao():
            return self.app.ctx.caixa.abrir(self.app.usuario, converter_dinheiro(self.valor.get(), "Troco inicial"))
        ok, _ = executar(self, operacao)
        if ok:
            self.aberto = True
            self.destroy()

    def _sem_caixa(self) -> None:
        self.continuar_sem_caixa = True
        self.destroy()

    def _sair(self) -> None:
        self.destroy()


class DialogoFecharCaixa(Modal):
    """Fechamento com conferência do dinheiro contado."""

    def __init__(self, pai, app, resumo: ResumoCaixa, nome_dono: str = "") -> None:
        super().__init__(pai, "Fechamento de caixa", 520, 560)
        self.app, self.resumo = app, resumo
        self.fechado = False
        self.resultado: ResumoCaixa | None = None
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=22)
        quadro.pack(fill="both", expand=True, padx=14, pady=14)
        quadro.columnconfigure(1, weight=1)
        ttk.Label(quadro, text="🔒  Fechar o caixa", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(quadro, style="CartaoSutil.TLabel",
                  text=f"{('Caixa de ' + nome_dono + ' · ') if nome_dono else ''}aberto em {fmt.data_hora(resumo.caixa.aberto_em)}"
                  ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 12))
        linha = 2
        for forma, valor in resumo.por_forma.items():
            ttk.Label(quadro, text=forma.rotulo, style="Cartao.TLabel").grid(row=linha, column=0, sticky="w", pady=2)
            ttk.Label(quadro, text=fmt.moeda(valor), style="Cartao.TLabel").grid(row=linha, column=1, sticky="e")
            linha += 1
        ttk.Separator(quadro).grid(row=linha, column=0, columnspan=2, sticky="we", pady=8)
        linha += 1
        for texto, valor, negrito in (("Total recebido", resumo.total_recebido, True),
                                      ("Troco inicial", resumo.caixa.valor_abertura, False),
                                      ("Dinheiro esperado na gaveta", resumo.dinheiro_esperado, True)):
            ttk.Label(quadro, text=texto, style="CartaoTitulo.TLabel" if negrito else "Cartao.TLabel").grid(row=linha, column=0, sticky="w", pady=2)
            ttk.Label(quadro, text=fmt.moeda(valor), style="CartaoTitulo.TLabel" if negrito else "Cartao.TLabel").grid(row=linha, column=1, sticky="e")
            linha += 1
        ttk.Label(quadro, text="Dinheiro contado na gaveta (R$)", style="Cartao.TLabel").grid(row=linha, column=0, columnspan=2, sticky="w", pady=(14, 0))
        self.valor = tk.StringVar(value=fmt.decimal_br(resumo.dinheiro_esperado))
        self.entrada = ttk.Entry(quadro, textvariable=self.valor, style="Grande.TEntry", width=12)
        self.entrada.grid(row=linha + 1, column=0, columnspan=2, sticky="w", pady=(2, 14))
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=linha + 2, column=0, columnspan=2, sticky="we")
        ttk.Button(botoes, text="Fechar caixa", style="Primario.TButton", command=self._fechar).pack(side="right")
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda _e: self._fechar())
        self.foco_inicial = self.entrada

    def _fechar(self) -> None:
        def operacao():
            contado = converter_dinheiro(self.valor.get(), "Dinheiro contado")
            return self.app.ctx.caixa.fechar(self.app.usuario, contado, self.resumo.caixa.id)
        ok, resultado = executar(self, operacao)
        if ok:
            self.fechado, self.resultado = True, resultado
            self.destroy()
