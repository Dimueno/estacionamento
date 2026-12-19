"""Regras de recebimento: troco (dinheiro), autorização (cartão) e referência (Pix)."""

from __future__ import annotations

import re
from decimal import Decimal

from ..entidades import DetalhesPagamento, FormaPagamento
from ..excecoes import ErroDeValidacao
from .formato import moeda
from .validacao import CENTAVO

_AUTORIZACAO = re.compile(r"^[A-Z0-9]{4,12}$")


def normalizar_autorizacao(texto: str | None) -> str:
    return re.sub(r"[\s\-]", "", texto or "").upper()


def conferir_recebimento(forma: FormaPagamento, total: Decimal, detalhes: DetalhesPagamento | None):
    """Valida os detalhes do pagamento e devolve (valor_recebido, troco, autorizacao, referencia).

    * Dinheiro: o valor entregue não pode ser menor que o total; troco = entregue − total.
    * Cartão (débito/crédito): exige código de autorização e o valor passado na máquina igual ao total.
    * Pix: a referência (txid) é opcional (preenchida quando a cobrança é gerada pelo sistema).
    """
    d = detalhes or DetalhesPagamento()
    if forma is FormaPagamento.DINHEIRO:
        recebido = (d.valor_recebido if d.valor_recebido is not None else total).quantize(CENTAVO)
        if recebido < total:
            raise ErroDeValidacao(f"Valor recebido ({moeda(recebido)}) menor que o total ({moeda(total)}).")
        return recebido, (recebido - total).quantize(CENTAVO), "", ""
    if forma in (FormaPagamento.CARTAO_DEBITO, FormaPagamento.CARTAO_CREDITO):
        auth = normalizar_autorizacao(d.autorizacao)
        if not _AUTORIZACAO.match(auth):
            raise ErroDeValidacao("Informe o código de autorização do cartão (4 a 12 letras/números).")
        recebido = (d.valor_recebido if d.valor_recebido is not None else total).quantize(CENTAVO)
        if recebido != total:
            raise ErroDeValidacao(f"O valor passado no cartão ({moeda(recebido)}) deve ser igual ao total ({moeda(total)}).")
        return recebido, None, auth, (d.referencia or "").strip()
    return total, None, "", (d.referencia or "").strip()
