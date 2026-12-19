"""Regras de mensalidade: vencimento, atraso e bloqueio opcional."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ..excecoes import ErroDeRegra, ErroDeValidacao

DIA_VENCIMENTO_MAXIMO = 28  # evita meses sem o dia 29, 30 ou 31


@dataclass(frozen=True)
class SituacaoMensalidade:
    proximo_vencimento: date
    em_dia: bool
    dias_atraso: int
    meses_em_aberto: int
    valor_em_aberto: Decimal


def validar_dia_vencimento(dia: int) -> int:
    if not 1 <= dia <= DIA_VENCIMENTO_MAXIMO:
        raise ErroDeValidacao(f"O dia de vencimento deve estar entre 1 e {DIA_VENCIMENTO_MAXIMO}.")
    return dia


def _data_no_mes(ano: int, mes: int, dia: int) -> date:
    return date(ano, mes, min(dia, calendar.monthrange(ano, mes)[1]))


def primeiro_vencimento(adesao: date, dia_vencimento: int) -> date:
    """Primeira data (>= adesão) que cai no dia de vencimento escolhido."""
    validar_dia_vencimento(dia_vencimento)
    candidata = _data_no_mes(adesao.year, adesao.month, dia_vencimento)
    if candidata >= adesao:
        return candidata
    return avancar_vencimento(candidata, dia_vencimento)


def avancar_vencimento(vencimento: date, dia_vencimento: int) -> date:
    """Próximo vencimento, um mês depois, mantendo o dia escolhido."""
    ano, mes = (vencimento.year + 1, 1) if vencimento.month == 12 else (vencimento.year, vencimento.month + 1)
    return _data_no_mes(ano, mes, dia_vencimento)


def avaliar_situacao(
    proximo_vencimento: date, dia_vencimento: int, valor: Decimal, hoje: date
) -> SituacaoMensalidade:
    """Atrasado = hoje é depois do vencimento ainda não pago (no dia do vencimento está em dia)."""
    if hoje <= proximo_vencimento:
        return SituacaoMensalidade(proximo_vencimento, True, 0, 0, Decimal("0.00"))
    meses = 0
    vencimento = proximo_vencimento
    while vencimento < hoje and meses < 600:
        meses += 1
        vencimento = avancar_vencimento(vencimento, dia_vencimento)
    return SituacaoMensalidade(
        proximo_vencimento=proximo_vencimento,
        em_dia=False,
        dias_atraso=(hoje - proximo_vencimento).days,
        meses_em_aberto=meses,
        valor_em_aberto=(valor * meses).quantize(Decimal("0.01")),
    )


def verificar_acesso(situacao: SituacaoMensalidade, bloquear_atrasado: bool) -> str | None:
    """Levanta ErroDeRegra se a entrada deve ser bloqueada.

    Se o atraso existir mas o bloqueio estiver desligado, devolve um aviso (texto).
    """
    if situacao.em_dia:
        return None
    aviso = (
        f"Mensalidade atrasada há {situacao.dias_atraso} dia(s) "
        f"(vencida em {situacao.proximo_vencimento:%d/%m/%Y})."
    )
    if bloquear_atrasado:
        raise ErroDeRegra(aviso + " Entrada bloqueada até a regularização.")
    return aviso
