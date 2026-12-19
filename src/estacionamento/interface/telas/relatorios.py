"""Relatórios gerenciais (administrador): faturamento, por tipo de cliente e ocupação."""

from __future__ import annotations

import tkinter as tk
from datetime import timedelta
from tkinter import ttk

from ...nucleo.regras.validacao import converter_data
from .. import formatacao as fmt
from ..componentes.util import criar_tabela, exportar_tabela, executar, preencher

RELATORIOS = ("Faturamento por dia", "Faturamento por tipo de cliente", "Ocupação por horário")


class TelaRelatorios(ttk.Frame):
    def __init__(self, mestre, app) -> None:
        super().__init__(mestre, padding=(28, 22))
        self.app = app
        self._tabela_atual = None
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        ttk.Label(self, text="Relatórios", style="Titulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Visão gerencial · exportação em CSV e Excel", style="Subtitulo.TLabel").grid(
            row=1, column=0, sticky="w", pady=(0, 14))

        filtros = ttk.Frame(self, style="Cartao.TFrame", padding=14)
        filtros.grid(row=2, column=0, sticky="we")
        hoje = app.ctx.relogio.agora().date()
        self.inicio = tk.StringVar(value=(hoje - timedelta(days=29)).strftime("%d/%m/%Y"))
        self.fim = tk.StringVar(value=hoje.strftime("%d/%m/%Y"))
        self.tipo = tk.StringVar(value=RELATORIOS[0])
        for texto, var, larg in (("De", self.inicio, 12), ("Até", self.fim, 12)):
            ttk.Label(filtros, text=texto, style="Cartao.TLabel").pack(side="left")
            ttk.Entry(filtros, textvariable=var, width=larg).pack(side="left", padx=(6, 16))
        ttk.Label(filtros, text="Relatório", style="Cartao.TLabel").pack(side="left")
        ttk.Combobox(filtros, textvariable=self.tipo, values=RELATORIOS, state="readonly", width=32).pack(side="left", padx=(6, 16))
        ttk.Button(filtros, text="Gerar", style="Primario.TButton", command=self._gerar).pack(side="left")
        ttk.Button(filtros, text="Exportar…", command=self._exportar).pack(side="right")

        self.quadro = ttk.Frame(self)
        self.quadro.grid(row=3, column=0, sticky="nsew", pady=(14, 0))
        self.quadro.columnconfigure(0, weight=1)
        self.quadro.rowconfigure(1, weight=1)
        self.var_resumo = tk.StringVar(value="Escolha o período e clique em “Gerar”.")
        ttk.Label(self.quadro, textvariable=self.var_resumo, style="Secao.TLabel", wraplength=900, justify="left").grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        self.tabela_widget = None
        self.tv = None

    def _montar_tabela(self, colunas) -> None:
        if self.tabela_widget:
            self.tabela_widget.destroy()
        self.tabela_widget, self.tv = criar_tabela(self.quadro, colunas, altura=14)
        self.tabela_widget.grid(row=1, column=0, sticky="nsew")

    def _gerar(self) -> None:
        def operacao():
            inicio = converter_data(self.inicio.get(), "Data inicial")
            fim = converter_data(self.fim.get(), "Data final")
            servico, ator = self.app.ctx.relatorios, self.app.usuario
            escolha = self.tipo.get()
            if escolha == RELATORIOS[2]:
                return escolha, servico.ocupacao_por_horario(ator, inicio, fim)
            return escolha, servico.faturamento(ator, inicio, fim)

        ok, resultado = executar(self, operacao)
        if not ok:
            return
        escolha, rel = resultado
        if escolha == RELATORIOS[0]:
            self._montar_tabela([("data", "Data", 140, "center"), ("valor", "Faturamento", 160, "e")])
            self._tabela_atual = rel.tabela_por_dia()
            preencher(self.tv, self._tabela_atual.linhas)
            self.var_resumo.set(f"Faturamento total: {fmt.moeda(rel.total)} em {rel.quantidade_pagamentos} pagamento(s).")
        elif escolha == RELATORIOS[1]:
            self._montar_tabela([("tipo", "Tipo de cliente", 200, "w"), ("valor", "Faturamento", 160, "e")])
            self._tabela_atual = rel.tabela_por_tipo()
            preencher(self.tv, self._tabela_atual.linhas)
            self.var_resumo.set(f"Faturamento total: {fmt.moeda(rel.total)}   ·   "
                                + "   ".join(f"{f.rotulo}: {fmt.moeda(v)}" for f, v in rel.por_forma.items()))
        else:
            self._montar_tabela([("hora", "Horário", 140, "center"), ("media", "Média de veículos", 140, "center"),
                                 ("barra", "Ocupação", 420, "w")])
            self._tabela_atual = rel.tabela()
            maior = max(rel.media_por_hora.values()) or 1
            preencher(self.tv, [
                (f"{h:02d}:00 - {h:02d}:59", f"{m:.1f}".replace(".", ","), "█" * round(30 * m / maior))
                for h, m in sorted(rel.media_por_hora.items())])
            pico = max(rel.media_por_hora, key=rel.media_por_hora.get)
            media_pico = f"{rel.media_por_hora[pico]:.1f}".replace(".", ",")
            self.var_resumo.set(f"Horário de pico: {pico:02d}:00 (média de {media_pico} veículos).")

    def _exportar(self) -> None:
        if self._tabela_atual is None:
            self._gerar()
        if self._tabela_atual is not None:
            exportar_tabela(self, self.app.ctx, self._tabela_atual,
                            self._tabela_atual.titulo.split(" (")[0].lower().replace(" ", "_"))

    def atualizar(self) -> None:
        pass
