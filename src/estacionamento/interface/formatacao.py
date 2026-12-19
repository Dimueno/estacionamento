"""Formatação de valores para exibição (padrão brasileiro)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal


def moeda(valor: Decimal | None) -> str:
    if valor is None:
        return "—"
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def decimal_br(valor: Decimal) -> str:
    """Para preencher campos de edição: 12,50."""
    return f"{valor:.2f}".replace(".", ",")


def data_hora(momento: datetime | None) -> str:
    return "—" if momento is None else momento.strftime("%d/%m/%Y %H:%M")


def data_hora_s(momento: datetime | None) -> str:
    return "—" if momento is None else momento.strftime("%d/%m/%Y %H:%M:%S")


def telefone(digitos: str) -> str:
    """Celular: (31) 9 9979-1000; fixo: (31) 3333-4444."""
    from ..nucleo.regras.validacao import formatar_telefone
    return formatar_telefone(digitos)


def data(dia: date | None) -> str:
    return "—" if dia is None else dia.strftime("%d/%m/%Y")
