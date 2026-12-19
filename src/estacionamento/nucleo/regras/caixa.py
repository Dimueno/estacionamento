"""Regras de caixa: totais por forma de pagamento e conferência do dinheiro."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ..entidades.enums import FormaPagamento, TipoCliente
from ..entidades.modelos import Caixa, Pagamento

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class ResumoCaixa:
    caixa: Caixa
    por_forma: dict[FormaPagamento, Decimal]
    total_recebido: Decimal
    quantidade_pagamentos: int
    dinheiro_esperado: Decimal          # troco inicial + recebido em dinheiro
    valor_contado: Decimal | None
    diferenca: Decimal | None           # contado - esperado (negativo = faltou)


def somar_por_forma(pagamentos: list[Pagamento]) -> dict[FormaPagamento, Decimal]:
    totais = {forma: ZERO for forma in FormaPagamento}
    for p in pagamentos:
        totais[p.forma] += p.valor
    return totais


def somar_por_tipo(pagamentos: list[Pagamento]) -> dict[TipoCliente, Decimal]:
    totais = {tipo: ZERO for tipo in TipoCliente}
    for p in pagamentos:
        totais[p.tipo_cliente] += p.valor
    return totais


def resumir_caixa(caixa: Caixa, pagamentos: list[Pagamento]) -> ResumoCaixa:
    por_forma = somar_por_forma(pagamentos)
    total = sum(por_forma.values(), ZERO)
    esperado = caixa.valor_abertura + por_forma[FormaPagamento.DINHEIRO]
    diferenca = None if caixa.valor_contado is None else caixa.valor_contado - esperado
    return ResumoCaixa(
        caixa=caixa,
        por_forma=por_forma,
        total_recebido=total,
        quantidade_pagamentos=len(pagamentos),
        dinheiro_esperado=esperado,
        valor_contado=caixa.valor_contado,
        diferenca=diferenca,
    )
