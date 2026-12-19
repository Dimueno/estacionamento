from datetime import datetime
from decimal import Decimal

import pytest

from estacionamento.nucleo.entidades import (
    Caixa, FormaPagamento, OrigemPagamento, Pagamento, TipoCliente,
)
from estacionamento.nucleo.excecoes import ErroDeRegra
from estacionamento.nucleo.regras.caixa import resumir_caixa
from estacionamento.nucleo.regras.vagas import calcular_vagas, exigir_vaga_livre


def test_vagas_livres_e_ocupadas():
    v = calcular_vagas(total=10, ocupadas=4)
    assert (v.total, v.ocupadas, v.livres) == (10, 4, 6)
    assert not v.lotado
    assert v.percentual_ocupacao == 40.0


def test_lotado_bloqueia_entrada():
    v = calcular_vagas(total=2, ocupadas=2)
    assert v.lotado and v.livres == 0
    with pytest.raises(ErroDeRegra, match="lotado"):
        exigir_vaga_livre(v)


def _pagamento(valor, forma, tipo=TipoCliente.HORISTA):
    return Pagamento(
        caixa_id=1, valor=Decimal(valor), forma=forma, origem=OrigemPagamento.ESTACIONAMENTO,
        tipo_cliente=tipo, data_hora=datetime(2026, 12, 18, 12, 0),
    )


def test_resumo_do_caixa_por_forma_de_pagamento():
    caixa = Caixa(usuario_id=1, aberto_em=datetime(2026, 12, 18, 8), valor_abertura=Decimal("100.00"),
                  valor_contado=Decimal("150.00"))
    resumo = resumir_caixa(caixa, [
        _pagamento("30.00", FormaPagamento.DINHEIRO),
        _pagamento("20.00", FormaPagamento.DINHEIRO),
        _pagamento("45.00", FormaPagamento.PIX, TipoCliente.DIARISTA),
        _pagamento("8.00", FormaPagamento.CARTAO_DEBITO),
    ])
    assert resumo.total_recebido == Decimal("103.00")
    assert resumo.por_forma[FormaPagamento.DINHEIRO] == Decimal("50.00")
    assert resumo.por_forma[FormaPagamento.PIX] == Decimal("45.00")
    assert resumo.dinheiro_esperado == Decimal("150.00")   # troco 100 + dinheiro 50
    assert resumo.diferenca == Decimal("0.00")


def test_diferenca_de_caixa_com_falta_e_sobra():
    caixa = Caixa(usuario_id=1, aberto_em=datetime(2026, 12, 18, 8), valor_abertura=Decimal("50.00"))
    pagamentos = [_pagamento("10.00", FormaPagamento.DINHEIRO)]
    assert resumir_caixa(caixa, pagamentos).diferenca is None  # ainda aberto
    caixa.valor_contado = Decimal("55.00")
    assert resumir_caixa(caixa, pagamentos).diferenca == Decimal("-5.00")  # faltou
    caixa.valor_contado = Decimal("62.00")
    assert resumir_caixa(caixa, pagamentos).diferenca == Decimal("2.00")   # sobrou
