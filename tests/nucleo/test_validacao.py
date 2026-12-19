from datetime import date, datetime
from decimal import Decimal

import pytest

from estacionamento.nucleo.excecoes import ErroDeValidacao
from estacionamento.nucleo.regras.validacao import (
    converter_data, converter_dinheiro, converter_horario, formatar_placa, tipo_placa,
    validar_inteiro, validar_login, validar_placa, validar_senha, validar_telefone,
    validar_valor,
)


@pytest.mark.parametrize("entrada, esperada", [
    ("ABC-1234", "ABC1234"), ("abc1234", "ABC1234"), (" abc 1d23 ", "ABC1D23"), ("BRA2E19", "BRA2E19"),
])
def test_placas_validas(entrada, esperada):
    assert validar_placa(entrada) == esperada


@pytest.mark.parametrize("invalida", ["", "ABC123", "AB-12345", "1234ABC", "ABCD123", "ABC12D3", "ABC-12345", "   "])
def test_placas_invalidas(invalida):
    with pytest.raises(ErroDeValidacao):
        validar_placa(invalida)


def test_tipo_e_formatacao_de_placa():
    assert tipo_placa("ABC1234") == "ANTIGA"
    assert tipo_placa("ABC1D23") == "MERCOSUL"
    assert formatar_placa("abc1234") == "ABC-1234"
    assert formatar_placa("abc1d23") == "ABC1D23"


@pytest.mark.parametrize("texto, esperado", [
    ("12,50", "12.50"), ("1.234,5", "1234.50"), ("R$ 8", "8.00"), ("8.5", "8.50"), ("0", "0.00"),
])
def test_converter_dinheiro(texto, esperado):
    assert converter_dinheiro(texto) == Decimal(esperado)


@pytest.mark.parametrize("texto", ["", "abc", "12,5,0x", "NaN", "Infinity"])
def test_converter_dinheiro_invalido(texto):
    with pytest.raises(ErroDeValidacao):
        converter_dinheiro(texto, "Preço")


def test_valor_negativo_e_rejeitado():
    with pytest.raises(ErroDeValidacao, match="não pode ser menor"):
        validar_valor(Decimal("-1"), "Preço")


def test_converter_horario():
    assert converter_horario("18/12/2026 14:30") == datetime(2026, 12, 18, 14, 30)
    assert converter_horario("14:30", referencia=date(2026, 12, 18)) == datetime(2026, 12, 18, 14, 30)
    with pytest.raises(ErroDeValidacao, match="dd/mm/aaaa hh:mm"):
        converter_horario("31/02/2026 10:00")
    with pytest.raises(ErroDeValidacao):
        converter_horario("25:00", referencia=date(2026, 12, 18))


def test_converter_data():
    assert converter_data("01/02/2026") == date(2026, 2, 1)
    with pytest.raises(ErroDeValidacao):
        converter_data("2026-02-01")


def test_inteiro_login_senha_telefone():
    assert validar_inteiro("15", "Dia", 1, 28) == 15
    with pytest.raises(ErroDeValidacao):
        validar_inteiro("29", "Dia", 1, 28)
    with pytest.raises(ErroDeValidacao):
        validar_inteiro("x", "Dia", 1, 28)
    assert validar_login(" Maria.Silva ") == "maria.silva"
    with pytest.raises(ErroDeValidacao):
        validar_login("a b")
    with pytest.raises(ErroDeValidacao, match="6 caracteres"):
        validar_senha("123")
    assert validar_telefone("(31) 99999-1234") == "31999991234"
    assert validar_telefone("") == ""
    with pytest.raises(ErroDeValidacao):
        validar_telefone("12345")
