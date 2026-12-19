"""Diálogos do fluxo do pátio: saída com pagamento (troco, Pix, cartão, nota fiscal) e mensalidade."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ...nucleo.entidades import Cliente, FormaPagamento
from ...nucleo.excecoes import ErroDeValidacao
from ...nucleo.regras.formato import data_hora_segundos, moeda, percentual, permanencia_hms
from ...nucleo.regras.validacao import formatar_placa
from .dialogo_nota import pedir_tomador
from .dialogo_pagamento import PainelPagamento
from .dialogo_recibo import mostrar_recibo
from .dialogos import Modal
from .util import executar


def _linha(quadro, linha: int, texto: str, valor: str, destaque: bool = False) -> None:
    estilo = "CartaoTitulo.TLabel" if destaque else "Cartao.TLabel"
    ttk.Label(quadro, text=texto, style="CartaoSutil.TLabel" if not destaque else estilo).grid(row=linha, column=0, sticky="w", pady=2)
    ttk.Label(quadro, text=valor, style=estilo).grid(row=linha, column=1, sticky="e", pady=2)


# ------------------------------------------------------------------ saída
class DialogoSaida(Modal):
    """Dados do veículo, tempo, valor e pagamento. Confirmar gera o recibo (ou a nota fiscal)."""

    def __init__(self, pai, app, codigo: str) -> None:
        super().__init__(pai, "Saída do veículo", 940, 0)
        self.app, self.ctx, self.codigo = app, app.ctx, codigo
        self.concluida = False
        self.falhou = False
        self.painel = None
        ok, self.previsao = executar(self, self.ctx.estacionamento.prever_saida, codigo)
        if not ok:
            self.falhou = True
            return
        p, t = self.previsao, self.previsao.ticket
        c = p.cobranca
        corpo = ttk.Frame(self)
        corpo.pack(fill="both", expand=True, padx=14, pady=14)
        corpo.columnconfigure((0, 1), weight=1, uniform="s")

        esq = ttk.Frame(corpo, style="Cartao.TFrame", padding=22)
        esq.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        esq.columnconfigure(0, weight=1)
        esq.columnconfigure(1, weight=1)
        ttk.Label(esq, text=formatar_placa(t.placa), style="CartaoPlaca.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        veiculo = " · ".join(x for x in (t.modelo, t.cor) if x) or "Veículo sem modelo informado"
        ttk.Label(esq, text=veiculo, style="CartaoSutil.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        linha = 2
        _linha(esq, linha, "Serviço", t.tipo_cliente.rotulo); linha += 1
        if p.cliente:
            _linha(esq, linha, "Cliente", p.cliente.nome); linha += 1
        _linha(esq, linha, "Entrada", data_hora_segundos(t.entrada)); linha += 1
        _linha(esq, linha, "Saída", data_hora_segundos(p.saida)); linha += 1
        _linha(esq, linha, "Tempo total", permanencia_hms(c.permanencia)); linha += 1
        ttk.Separator(esq).grid(row=linha, column=0, columnspan=2, sticky="we", pady=8); linha += 1
        _linha(esq, linha, "Cobrança", c.descricao); linha += 1
        if c.desconto > 0:
            _linha(esq, linha, "Valor sem desconto", moeda(c.valor_bruto)); linha += 1
            _linha(esq, linha, f"Desconto de fidelidade ({percentual(c.desconto_percentual)})", "- " + moeda(c.desconto)); linha += 1
        ttk.Label(esq, text="TOTAL A PAGAR", style="CartaoSutil.TLabel").grid(row=linha, column=0, sticky="w", pady=(12, 0))
        ttk.Label(esq, text=moeda(c.valor), style="CartaoTotal.TLabel").grid(row=linha, column=1, sticky="e", pady=(12, 0))

        dir_ = ttk.Frame(corpo, style="Cartao.TFrame", padding=22)
        dir_.grid(row=0, column=1, sticky="nsew")
        dir_.columnconfigure(0, weight=1)
        self.var_nota = tk.BooleanVar(value=False)
        if c.valor > 0:
            self.painel = PainelPagamento(dir_, app, c.valor, f"{formatar_placa(t.placa)}", ao_mudar=self.ajustar)
            self.painel.grid(row=0, column=0, sticky="we")
            if self.ctx.notas.habilitada():
                ttk.Separator(dir_).grid(row=1, column=0, sticky="we", pady=12)
                ttk.Checkbutton(dir_, text="Cliente quer nota fiscal (em vez de recibo)", variable=self.var_nota,
                                style="Cartao.TCheckbutton").grid(row=2, column=0, sticky="w")
        else:
            ttk.Label(dir_, text="Sem cobrança nesta saída.", style="CartaoSutil.TLabel").grid(row=0, column=0, sticky="w")

        botoes = ttk.Frame(corpo)
        botoes.grid(row=1, column=0, columnspan=2, sticky="we", pady=(14, 0))
        ttk.Button(botoes, text="Confirmar e gerar recibo", style="Primario.TButton", command=self._confirmar).pack(side="right")
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        if p.cliente and p.cliente.plano_mensal:
            ttk.Button(botoes, text="Pagar mensalidade…", command=self._mensalidade).pack(side="left")
        self.bind("<Return>", lambda _e: self._confirmar())

    def _confirmar(self) -> None:
        c = self.previsao.cobranca
        forma = self.painel.forma_atual() if self.painel else None
        detalhes = None
        if self.painel:
            try:
                detalhes = self.painel.detalhes()
            except ErroDeValidacao as erro:
                messagebox.showwarning("Atenção", str(erro), parent=self)
                return
        tomador = None
        if self.painel and self.var_nota.get():
            tomador = pedir_tomador(self, self.app, self.previsao.cliente, placa=self.previsao.ticket.placa)
            if tomador is None:
                return
        ok, previsao = executar(self, self.ctx.estacionamento.registrar_saida, self.app.usuario, self.codigo, forma,
                                None, detalhes)
        if not ok:
            return
        self.concluida = True
        nota = None
        if tomador is not None:
            ok_nota, nota = executar(self, self.ctx.notas.emitir, self.app.usuario, previsao.ticket.id, tomador)
            if ok_nota and nota.status != "EMITIDA":
                messagebox.showwarning("Nota fiscal", "A nota ficou PENDENTE (o emissor não respondeu). "
                                       f"A saída foi registrada.\n{nota.erro}", parent=self)
        recebido = detalhes.valor_recebido if detalhes else None
        troco = (recebido - c.valor) if (recebido is not None and forma is FormaPagamento.DINHEIRO) else None
        recibo = self.ctx.impressao.recibo_de_saida(
            previsao.ticket, previsao.cobranca, forma, previsao.cliente, self.app.usuario.nome, recebido, troco,
            detalhes.autorizacao if detalhes else "", nota)
        self.withdraw()
        if troco is not None and troco > 0:
            messagebox.showinfo("Troco", f"Devolva ao cliente: {moeda(troco)}", parent=self.pai_janela)
        mostrar_recibo(self.pai_janela, self.ctx, recibo, "Recibo de saída")
        if nota is not None and nota.status == "EMITIDA":
            mostrar_recibo(self.pai_janela, self.ctx, self.ctx.impressao.recibo_da_nota(nota, previsao.ticket.placa),
                           "Nota fiscal de serviço")
        self.destroy()

    def _mensalidade(self) -> None:
        DialogoMensalidade(self, self.app, self.previsao.cliente).abrir()


# -------------------------------------------------------------- mensalidade
class DialogoMensalidade(Modal):
    """Recebimento do pagamento mensal fixo do plano."""

    def __init__(self, pai, app, cliente: Cliente) -> None:
        super().__init__(pai, "Pagamento mensal", 940, 0)
        self.app, self.ctx, self.cliente = app, app.ctx, cliente
        self.pago = False
        previa = self.ctx.clientes.previa_mensalidade(cliente)
        situacao = self.ctx.clientes.situacao(cliente)
        plano = cliente.plano_mensal
        corpo = ttk.Frame(self)
        corpo.pack(fill="both", expand=True, padx=14, pady=14)
        corpo.columnconfigure((0, 1), weight=1, uniform="m")
        esq = ttk.Frame(corpo, style="Cartao.TFrame", padding=22)
        esq.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        esq.columnconfigure((0, 1), weight=1)
        ttk.Label(esq, text="Mensalidade", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(esq, text=cliente.nome, style="CartaoSutil.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        linha = 2
        _linha(esq, linha, "Plano", plano.plano); linha += 1
        _linha(esq, linha, "Vencimento", plano.proximo_vencimento.strftime("%d/%m/%Y")); linha += 1
        if situacao and not situacao.em_dia:
            ttk.Label(esq, text=f"⚠ Atrasada há {situacao.dias_atraso} dia(s)", style="CartaoPerigo.TLabel").grid(
                row=linha, column=0, columnspan=2, sticky="w", pady=2)
            linha += 1
        _linha(esq, linha, "Valor do plano", moeda(previa.valor_bruto)); linha += 1
        if previa.desconto > 0:
            _linha(esq, linha, f"Desconto ({percentual(previa.desconto_percentual)} · {previa.usos_no_mes} usos no mês)",
                   "- " + moeda(previa.desconto)); linha += 1
        ttk.Label(esq, text="TOTAL", style="CartaoSutil.TLabel").grid(row=linha, column=0, sticky="w", pady=(12, 0))
        ttk.Label(esq, text=moeda(previa.valor), style="CartaoTotal.TLabel").grid(row=linha, column=1, sticky="e", pady=(12, 0))
        dir_ = ttk.Frame(corpo, style="Cartao.TFrame", padding=22)
        dir_.grid(row=0, column=1, sticky="nsew")
        dir_.columnconfigure(0, weight=1)
        self.painel = PainelPagamento(dir_, app, previa.valor, f"Mensalidade {cliente.nome}", FormaPagamento.PIX, self.ajustar)
        self.painel.grid(row=0, column=0, sticky="we")
        botoes = ttk.Frame(corpo)
        botoes.grid(row=1, column=0, columnspan=2, sticky="we", pady=(14, 0))
        ttk.Button(botoes, text="Receber e gerar recibo", style="Primario.TButton", command=self._receber).pack(side="right")
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda _e: self._receber())

    def _receber(self) -> None:
        try:
            detalhes = self.painel.detalhes()
        except ErroDeValidacao as erro:
            messagebox.showwarning("Atenção", str(erro), parent=self)
            return
        ok, r = executar(self, self.ctx.clientes.receber_mensalidade, self.app.usuario, self.cliente.id,
                         self.painel.forma_atual(), detalhes)
        if not ok:
            return
        self.pago = True
        recibo = self.ctx.impressao.recibo_de_mensalidade(r, self.app.usuario.nome)
        self.withdraw()
        if r.pagamento.troco and r.pagamento.troco > 0:
            messagebox.showinfo("Troco", f"Devolva ao cliente: {moeda(r.pagamento.troco)}", parent=self.pai_janela)
        mostrar_recibo(self.pai_janela, self.ctx, recibo, "Recibo de mensalidade")
        self.destroy()
