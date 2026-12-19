from datetime import date
from decimal import Decimal

import pytest

from estacionamento.nucleo.excecoes import ErroDeRegra, ErroDeValidacao
from estacionamento.nucleo.regras.mensalidade import (
    avaliar_situacao, avancar_vencimento, primeiro_vencimento, validar_dia_vencimento,
    verificar_acesso,
)

VALOR = Decimal("320.00")


def situacao(vencimento, hoje, dia=10):
    return avaliar_situacao(vencimento, dia, VALOR, hoje)


def test_em_dia_antes_do_vencimento():
    s = situacao(date(2026, 12, 10), date(2026, 12, 5))
    assert s.em_dia and s.dias_atraso == 0 and s.valor_em_aberto == Decimal("0.00")


def test_no_dia_do_vencimento_ainda_esta_em_dia():
    assert situacao(date(2026, 12, 10), date(2026, 12, 10)).em_dia


def test_um_dia_depois_esta_atrasado():
    s = situacao(date(2026, 12, 10), date(2026, 12, 11))
    assert not s.em_dia
    assert s.dias_atraso == 1
    assert s.meses_em_aberto == 1
    assert s.valor_em_aberto == Decimal("320.00")


def test_varios_meses_em_atraso_acumulam():
    # venceu 10/10; hoje 18/12 -> venceram 10/10, 10/11 e 10/12
    s = situacao(date(2026, 10, 10), date(2026, 12, 18))
    assert s.meses_em_aberto == 3
    assert s.valor_em_aberto == Decimal("960.00")
    assert s.dias_atraso == 69


def test_avancar_vencimento_vira_o_ano():
    assert avancar_vencimento(date(2026, 12, 10), 10) == date(2027, 1, 10)


def test_avancar_vencimento_respeita_o_dia_apos_fevereiro():
    # um vencimento "esticado" para o fim de fevereiro volta ao dia escolhido em março
    assert avancar_vencimento(date(2027, 2, 28), 28) == date(2027, 3, 28)
    assert avancar_vencimento(date(2027, 1, 28), 28) == date(2027, 2, 28)


@pytest.mark.parametrize(
    "adesao, dia, esperado",
    [
        (date(2026, 12, 18), 25, date(2026, 12, 25)),
        (date(2026, 12, 18), 10, date(2027, 1, 10)),
        (date(2026, 12, 10), 10, date(2026, 12, 10)),
        (date(2026, 12, 29), 5, date(2027, 1, 5)),
    ],
)
def test_primeiro_vencimento(adesao, dia, esperado):
    assert primeiro_vencimento(adesao, dia) == esperado


@pytest.mark.parametrize("dia", [0, 29, 31, -1])
def test_dia_de_vencimento_invalido(dia):
    with pytest.raises(ErroDeValidacao):
        validar_dia_vencimento(dia)


def test_bloqueio_opcional_de_atrasado():
    atrasado = situacao(date(2026, 12, 1), date(2026, 12, 18))
    with pytest.raises(ErroDeRegra, match="Entrada bloqueada"):
        verificar_acesso(atrasado, bloquear_atrasado=True)
    aviso = verificar_acesso(atrasado, bloquear_atrasado=False)
    assert "atrasada há 17 dia(s)" in aviso


def test_em_dia_nao_gera_aviso_nem_bloqueio():
    em_dia = situacao(date(2026, 12, 25), date(2026, 12, 18))
    assert verificar_acesso(em_dia, bloquear_atrasado=True) is None
