"""Simuladores de Pix, cartão (TEF) e emissão de nota fiscal.

São os "encaixes" para as integrações reais: basta criar outra classe com os mesmos métodos
(ver nucleo/portas) e trocá-la em composicao.py.
"""

from __future__ import annotations

import secrets
import unicodedata
from decimal import Decimal

from ..nucleo.portas import AutorizacaoCartao, CobrancaPix, ResultadoEmissao


# ------------------------------------------------------------------- Pix
def _sem_acentos(texto: str, limite: int) -> str:
    base = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return base.strip().upper()[:limite]


def _campo(id_: str, valor: str) -> str:
    return f"{id_}{len(valor):02d}{valor}"


def crc16_ccitt(texto: str) -> str:
    crc = 0xFFFF
    for byte in texto.encode("ascii"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def montar_br_code(chave: str, valor: Decimal, nome: str, cidade: str, txid: str) -> str:
    """Pix "copia e cola" no padrão EMV do Banco Central (QR estático com valor)."""
    conta = _campo("00", "br.gov.bcb.pix") + _campo("01", chave)
    corpo = (
        _campo("00", "01")
        + _campo("26", conta)
        + _campo("52", "0000")
        + _campo("53", "986")
        + _campo("54", f"{valor:.2f}")
        + _campo("58", "BR")
        + _campo("59", _sem_acentos(nome, 25) or "ESTACIONAMENTO")
        + _campo("60", _sem_acentos(cidade, 15) or "BRASIL")
        + _campo("62", _campo("05", "".join(c for c in txid if c.isalnum())[:25] or "***"))
        + "6304"
    )
    return corpo + crc16_ccitt(corpo)


class SimuladorPix:
    """Gera o BR Code real com a chave configurada; a confirmação do pagamento é manual (teste)."""

    def criar_cobranca(self, valor, txid, descricao, chave, nome, cidade) -> CobrancaPix:
        chave = chave or "teste@exemplo.com"
        return CobrancaPix(txid, montar_br_code(chave, valor, nome, cidade, txid), simulado=True)


# ------------------------------------------------------------------ cartão
class SimuladorCartao:
    def autorizar(self, valor, tipo) -> AutorizacaoCartao:
        return AutorizacaoCartao(
            codigo="".join(secrets.choice("0123456789") for _ in range(6)),
            nsu="".join(secrets.choice("0123456789") for _ in range(9)),
            bandeira=secrets.choice(["VISA", "MASTERCARD", "ELO"]), simulado=True)


# -------------------------------------------------------------- nota fiscal
class SimuladorEmissorNota:
    def emitir(self, nota, config_fiscal, prestador, numero_sugerido: int) -> ResultadoEmissao:
        codigo = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
        return ResultadoEmissao(numero_sugerido, nota.serie, codigo, simulado=True)
