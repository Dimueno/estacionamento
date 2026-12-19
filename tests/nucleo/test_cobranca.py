from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from estacionamento.nucleo.entidades import TipoCliente
from estacionamento.nucleo.excecoes import ErroDeValidacao
from estacionamento.nucleo.regras.cobranca import calcular_cobranca, formatar_permanencia

ENTRADA = datetime(2026, 12, 18, 8, 0, 0)


def cobrar(tipo, tabela, **duracao):
    return calcular_cobranca(tipo, ENTRADA, ENTRADA + timedelta(**duracao), tabela)


# ------------------------------------------------------------------ horista
@pytest.mark.parametrize(
    "minutos, valor, horas",
    [
        (0, "8.00", 1),      # não há período gratuito: a 1ª hora já é devida na entrada
        (10, "8.00", 1),
        (11, "8.00", 1),
        (60, "8.00", 1),
        (65, "13.00", 2),    # 1h05: hora cheia, sem tolerância — já são 2 horas
        (70, "13.00", 2),
        (71, "13.00", 2),
        (120, "13.00", 2),
        (120, "13.00", 2),
        (121, "18.00", 3),
        (300, "28.00", 5),   # 5h = 8 + 4*5
    ],
)
def test_horista_por_hora_ou_fracao(tabela, minutos, valor, horas):
    cobranca = cobrar(TipoCliente.HORISTA, tabela, minutes=minutos)
    assert cobranca.valor == Decimal(valor)
    assert cobranca.unidades == horas


def test_horista_sem_tolerancia(tabela):
    from dataclasses import replace
    sem_tolerancia = replace(tabela, tolerancia_minutos=0)
    assert cobrar(TipoCliente.HORISTA, sem_tolerancia, minutes=1).valor == Decimal("8.00")
    assert cobrar(TipoCliente.HORISTA, sem_tolerancia, minutes=61).valor == Decimal("13.00")


def test_horista_conta_segundos(tabela):
    # 10 min e 1 s ultrapassa a tolerância
    assert cobrar(TipoCliente.HORISTA, tabela, minutes=10, seconds=1).valor == Decimal("8.00")


# ----------------------------------------------------------------- diarista
@pytest.mark.parametrize(
    "horas, valor, dias",
    [(0, "45.00", 1), (1, "45.00", 1), (24, "45.00", 1), (25, "90.00", 2), (48, "90.00", 2), (49, "135.00", 3)],
)
def test_diarista_valor_por_dia(tabela, horas, valor, dias):
    cobranca = cobrar(TipoCliente.DIARISTA, tabela, hours=horas)
    assert cobranca.valor == Decimal(valor)
    assert cobranca.unidades == dias


def test_diarista_tolerancia_na_virada_do_dia(tabela):
    assert cobrar(TipoCliente.DIARISTA, tabela, hours=24, minutes=10).valor == Decimal("45.00")
    assert cobrar(TipoCliente.DIARISTA, tabela, hours=24, minutes=11).valor == Decimal("90.00")


# --------------------------------------------------------------- mensalista
def test_mensalista_nao_paga_na_saida(tabela):
    assert cobrar(TipoCliente.MENSALISTA, tabela, hours=30).valor == Decimal("0.00")


# ------------------------------------------------------------------- erros
def test_saida_antes_da_entrada_e_invalida(tabela):
    with pytest.raises(ErroDeValidacao, match="saída não pode ser anterior"):
        calcular_cobranca(TipoCliente.HORISTA, ENTRADA, ENTRADA - timedelta(minutes=1), tabela)


def test_formatar_permanencia():
    assert formatar_permanencia(timedelta(hours=2, minutes=5)) == "02h05min"
    assert formatar_permanencia(timedelta(days=1, hours=3)) == "1d 03h00min"
