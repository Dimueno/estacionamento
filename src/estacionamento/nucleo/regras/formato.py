"""Formatação de textos para recibos e relatórios (padrão brasileiro)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal


def moeda(valor: Decimal | None) -> str:
    if valor is None:
        return "—"
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def data_hora_segundos(momento: datetime) -> str:
    return momento.strftime("%d/%m/%Y %H:%M:%S")


def data_hora(momento: datetime | None) -> str:
    return "—" if momento is None else momento.strftime("%d/%m/%Y %H:%M")


def data(dia: date | None) -> str:
    return "—" if dia is None else dia.strftime("%d/%m/%Y")


def permanencia_hms(duracao: timedelta) -> str:
    total = int(duracao.total_seconds())
    dias, resto = divmod(total, 86400)
    horas, resto = divmod(resto, 3600)
    minutos, segundos = divmod(resto, 60)
    prefixo = f"{dias}d " if dias else ""
    return f"{prefixo}{horas:02d}:{minutos:02d}:{segundos:02d}"


def percentual(valor: Decimal) -> str:
    texto = f"{valor:.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",") + "%"
