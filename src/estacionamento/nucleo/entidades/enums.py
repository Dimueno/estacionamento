"""Enumerações do domínio."""

from enum import Enum


class TipoCliente(str, Enum):
    HORISTA = "HORISTA"
    DIARISTA = "DIARISTA"
    MENSALISTA = "MENSALISTA"

    @property
    def rotulo(self) -> str:
        return {"HORISTA": "Horista", "DIARISTA": "Diarista", "MENSALISTA": "Mensalista"}[self.value]


class FormaPagamento(str, Enum):
    DINHEIRO = "DINHEIRO"
    PIX = "PIX"
    CARTAO_DEBITO = "CARTAO_DEBITO"
    CARTAO_CREDITO = "CARTAO_CREDITO"

    @property
    def rotulo(self) -> str:
        return {
            "DINHEIRO": "Dinheiro",
            "PIX": "Pix",
            "CARTAO_DEBITO": "Cartão de débito",
            "CARTAO_CREDITO": "Cartão de crédito",
        }[self.value]


class Perfil(str, Enum):
    OPERADOR = "OPERADOR"          # "usuário comum" (valor mantido por compatibilidade com o banco)
    ADMINISTRADOR = "ADMINISTRADOR"

    @property
    def rotulo(self) -> str:
        return "Usuário comum" if self is Perfil.OPERADOR else "Administrador"


class OrigemPagamento(str, Enum):
    ESTACIONAMENTO = "ESTACIONAMENTO"
    MENSALIDADE = "MENSALIDADE"


class Sexo(str, Enum):
    FEMININO = "FEMININO"
    MASCULINO = "MASCULINO"
    OUTRO = "OUTRO"
    NAO_INFORMADO = "NAO_INFORMADO"

    @property
    def rotulo(self) -> str:
        return {"FEMININO": "Feminino", "MASCULINO": "Masculino", "OUTRO": "Outro",
                "NAO_INFORMADO": "Não informado"}[self.value]


class ModoImpressao(str, Enum):
    ARQUIVO = "ARQUIVO"
    ESCPOS = "ESCPOS"
    WINDOWS = "WINDOWS"

    @property
    def rotulo(self) -> str:
        return {
            "ARQUIVO": "Salvar em arquivo de texto (teste)",
            "ESCPOS": "Impressora térmica (ESC/POS direto)",
            "WINDOWS": "Impressora comum do Windows (texto)",
        }[self.value]
