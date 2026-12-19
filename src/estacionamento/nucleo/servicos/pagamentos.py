"""Pix (cobrança com QR Code) e cartão (autorização) — hoje simulados, prontos para integração real."""

from __future__ import annotations

import secrets
from decimal import Decimal

from ..entidades import FormaPagamento
from ..excecoes import ErroDeRegra
from ..portas import AutorizacaoCartao, CobrancaPix, ProvedorCartao, ProvedorPix
from .configuracao import ServicoConfiguracao


class ServicoPagamentos:
    def __init__(self, pix: ProvedorPix, cartao: ProvedorCartao, config: ServicoConfiguracao) -> None:
        self._pix = pix
        self._cartao = cartao
        self._config = config

    def criar_cobranca_pix(self, valor: Decimal, descricao: str = "") -> CobrancaPix:
        cfg = self._config.config_pagamentos()
        dados = self._config.dados_estacionamento()
        txid = "EST" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(12))
        return self._pix.criar_cobranca(valor, txid, descricao, cfg.chave_pix,
                                        cfg.nome_recebedor or dados.nome, cfg.cidade_recebedor)

    def autorizar_cartao(self, valor: Decimal, forma: FormaPagamento) -> AutorizacaoCartao:
        if forma not in (FormaPagamento.CARTAO_CREDITO, FormaPagamento.CARTAO_DEBITO):
            raise ErroDeRegra("A forma de pagamento escolhida não é cartão.")
        return self._cartao.autorizar(valor, "CREDITO" if forma is FormaPagamento.CARTAO_CREDITO else "DEBITO")
