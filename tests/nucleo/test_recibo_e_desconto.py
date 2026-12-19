from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from estacionamento.nucleo.entidades import (
    Cliente, DadosEstacionamento, FormaPagamento, Pagamento, OrigemPagamento, RegraDesconto, Ticket,
    TipoCliente,
)
from estacionamento.nucleo.regras.cobranca import (
    aplicar_desconto, calcular_cobranca, percentual_de_desconto,
)
from estacionamento.nucleo.regras.formato import moeda, permanencia_hms
from estacionamento.nucleo.regras.recibo import (
    codigo_do_ticket, interpretar_codigo, recibo_entrada, recibo_mensalidade, recibo_saida,
    renderizar_texto,
)

D = Decimal
ENTRADA = datetime(2026, 12, 18, 8, 5, 9)
DADOS = DadosEstacionamento(
    nome="Estacionamento Central", cnpj="12.345.678/0001-90", endereco="Rua A, 100 - Centro",
    telefone="(31) 3333-4444", horario_funcionamento="Seg a Sab 07:00 às 21:00",
    regras="Apresente este comprovante.\nNão nos responsabilizamos por objetos.")


# -------------------------------------------------------------- desconto
def test_percentual_de_desconto_depende_de_regra_ativa_e_minimo_de_usos():
    regra = RegraDesconto(ativo=True, minimo_usos=5, percentual=D("10"))
    assert percentual_de_desconto(regra, 4) == D("0.00")
    assert percentual_de_desconto(regra, 5) == D("10")
    assert percentual_de_desconto(RegraDesconto(ativo=False, minimo_usos=1, percentual=D("10")), 99) == D("0.00")


def test_aplicar_desconto_na_cobranca(tabela):
    base = calcular_cobranca(TipoCliente.DIARISTA, ENTRADA, ENTRADA + timedelta(hours=3), tabela)
    com = aplicar_desconto(base, D("15"))
    assert (com.valor_bruto, com.desconto, com.valor, com.desconto_percentual) == (D("45.00"), D("6.75"), D("38.25"), D("15"))
    assert aplicar_desconto(base, D("0")) is base            # sem desconto, nada muda
    mensalista = calcular_cobranca(TipoCliente.MENSALISTA, ENTRADA, ENTRADA + timedelta(minutes=5), tabela)
    assert aplicar_desconto(mensalista, D("50")) is mensalista       # valor zero: nada a descontar


# ---------------------------------------------------------------- código
def test_codigo_do_ticket_ida_e_volta():
    assert codigo_do_ticket(123) == "EST0000123"
    assert interpretar_codigo("EST0000123") == 123
    assert interpretar_codigo(" est0000045 ") == 45
    assert interpretar_codigo("ABC1234") is None and interpretar_codigo("") is None


def test_formatos():
    assert moeda(D("1234.5")) == "R$ 1.234,50"
    assert permanencia_hms(timedelta(hours=2, minutes=3, seconds=4)) == "02:03:04"
    assert permanencia_hms(timedelta(days=1, seconds=61)) == "1d 00:01:01"


# ---------------------------------------------------------------- recibos
def _ticket(**extra):
    return Ticket(id=42, placa="ABC1D23", modelo="Onix", cor="Branco", tipo_cliente=TipoCliente.HORISTA,
                  entrada=ENTRADA, **extra)


def test_recibo_de_entrada_tem_placa_em_evidencia_segundos_regras_e_qr(tabela):
    recibo = recibo_entrada(DADOS, tabela, _ticket(), Cliente(nome="Ana"))
    estilos = {l.texto: l.estilo for l in recibo.linhas}
    assert estilos["ABC1D23"] == "placa"
    assert estilos["ESTACIONAMENTO CENTRAL"] == "titulo"
    assert recibo.qr == "EST0000042" and recibo.codigo_barras == "EST0000042"
    texto = renderizar_texto(recibo, 48)
    for esperado in ("12.345.678/0001-90", "COMPROVANTE DE ENTRADA", "18/12/2026 08:05:09", "Ana",
                     "Seg a Sab 07:00 às 21:00", "Apresente este comprovante", "tolerância 10 min", "EST0000042"):
        assert esperado in texto
    assert max(len(l) for l in texto.splitlines()) <= 48          # cabe na bobina de 80 mm


def test_recibo_cabe_no_papel_de_58mm(tabela):
    texto = renderizar_texto(recibo_entrada(DADOS, tabela, _ticket()), 32)
    assert max(len(l) for l in texto.splitlines()) <= 32


def test_recibo_de_saida_com_tempo_total_desconto_e_pagamento(tabela):
    t = _ticket(saida=ENTRADA + timedelta(hours=3, minutes=2, seconds=7))
    cobranca = aplicar_desconto(calcular_cobranca(TipoCliente.DIARISTA, t.entrada, t.saida, tabela), D("10"))
    texto = renderizar_texto(recibo_saida(DADOS, t, cobranca, FormaPagamento.PIX), 48)
    for esperado in ("COMPROVANTE DE SAÍDA", "18/12/2026 08:05:09", "18/12/2026 11:07:16", "03:02:07",
                     "Desconto 10%", "- R$ 4,50", "TOTAL", "R$ 40,50", "Pix"):
        assert esperado in texto


def test_recibo_de_mensalidade(tabela):
    from estacionamento.nucleo.entidades import PlanoMensal, Veiculo
    cliente = Cliente(nome="Carlos", veiculos=[Veiculo("QWE1R23"), Veiculo("KLM4567")],
                      plano_mensal=PlanoMensal("Mensal", D("320"), 10, date(2027, 1, 10)))
    pag = Pagamento(caixa_id=1, valor=D("304.00"), forma=FormaPagamento.PIX, origem=OrigemPagamento.MENSALIDADE,
                    tipo_cliente=TipoCliente.MENSALISTA, data_hora=ENTRADA)
    texto = renderizar_texto(recibo_mensalidade(DADOS, cliente, pag, date(2026, 12, 10), D("320"), D("5"), D("16")), 48)
    for esperado in ("COMPROVANTE DE MENSALIDADE", "Carlos", "QWE1R23, KLM-4567", "10/12/2026", "Desconto 5%", "R$ 304,00"):
        assert esperado in texto
