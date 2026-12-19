"""Cálculo de cobrança por tipo de cliente.

Regras (com tolerância T, em minutos):

* Horista
    - T > 0 e permanência <= T            -> R$ 0,00 (gratuito); com T = 0 a 1ª hora é devida desde a entrada
    - senão: horas = teto((permanência - T) / 1h)
    - valor = primeira_hora + (horas - 1) * hora_adicional
    - opcional: após a 1ª hora, cobrar por fração (10/15/20/30 min), proporcional à hora adicional
    Ou seja, a tolerância vale na entrada e a cada hora cheia: com T = 10,
    1h10 ainda é uma hora; 1h11 já são duas.
* Diarista
    - dias = teto((permanência - T) / 24h), no mínimo 1
    - valor = dias * diária
* Mensalista
    - sempre R$ 0,00 na saída (a receita vem da mensalidade).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from ..entidades.enums import TipoCliente
from ..entidades.modelos import TabelaPrecos
from .validacao import CENTAVO, validar_permanencia

_HORA = 3600
_DIA = 86400


@dataclass(frozen=True)
class Cobranca:
    valor: Decimal                     # valor final (já com desconto)
    permanencia: timedelta
    unidades: int                      # horas (horista) ou dias (diarista) cobrados
    descricao: str
    desconto_percentual: Decimal = Decimal("0.00")
    desconto: Decimal = Decimal("0.00")   # desconto em reais

    @property
    def valor_bruto(self) -> Decimal:
        return self.valor + self.desconto


def percentual_de_desconto(regra, usos_no_mes: int) -> Decimal:
    """Desconto de fidelidade: vale se a regra está ativa e o cliente atingiu o mínimo de usos no mês."""
    if regra.ativo and usos_no_mes >= regra.minimo_usos:
        return regra.percentual
    return Decimal("0.00")


def aplicar_desconto_ao_valor(valor: Decimal, percentual: Decimal) -> tuple[Decimal, Decimal]:
    """Devolve (valor_final, desconto_em_reais)."""
    desconto = (valor * percentual / 100).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    return (valor - desconto).quantize(CENTAVO, rounding=ROUND_HALF_UP), desconto


def aplicar_desconto(cobranca: Cobranca, percentual: Decimal) -> Cobranca:
    if percentual <= 0 or cobranca.valor <= 0:
        return cobranca
    final, desconto = aplicar_desconto_ao_valor(cobranca.valor, percentual)
    return Cobranca(final, cobranca.permanencia, cobranca.unidades, cobranca.descricao,
                    desconto_percentual=percentual, desconto=desconto)


def _teto(numerador: int, denominador: int) -> int:
    return -(-numerador // denominador)


def _arredondar(valor: Decimal) -> Decimal:
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def calcular_horista(permanencia: timedelta, tabela: TabelaPrecos) -> Cobranca:
    """Horista: não há tolerância nem período gratuito. A 1ª hora é devida desde a entrada e cada hora
    (ou fração) iniciada já é cobrada: com 1ª hora R$ 8, 1h05 = 2 horas = R$ 16 (hora cheia)."""
    excedente = max(int(permanencia.total_seconds()), 1)
    fracao = tabela.fracao_minutos * 60
    if fracao == _HORA:
        horas = _teto(excedente, _HORA)
        valor = tabela.primeira_hora + (horas - 1) * tabela.hora_adicional
        return Cobranca(_arredondar(valor), permanencia, horas, f"{horas} hora(s) cobrada(s)")
    # Por fração: a 1ª hora é FECHADA e já devida na entrada. Depois dela, cada fração iniciada
    # custa hora_adicional * fração / 60 (fração de 30 min = metade da hora adicional; 20 min = um terço...).
    extra = max(0, excedente - _HORA)
    fracoes = _teto(extra, fracao)
    valor = tabela.primeira_hora + fracoes * tabela.hora_adicional * tabela.fracao_minutos / 60
    descricao = "1ª hora" + (f" + {fracoes} fração(ões) de {tabela.fracao_minutos} min" if fracoes else "")
    return Cobranca(_arredondar(valor), permanencia, 1 + fracoes, descricao)


def calcular_diarista(permanencia: timedelta, tabela: TabelaPrecos) -> Cobranca:
    segundos = int(permanencia.total_seconds())
    excedente = segundos - tabela.tolerancia_minutos * 60
    dias = max(1, _teto(excedente, _DIA)) if excedente > 0 else 1
    return Cobranca(_arredondar(dias * tabela.diaria), permanencia, dias, f"{dias} diária(s)")


def calcular_cobranca(
    tipo: TipoCliente, entrada: datetime, saida: datetime, tabela: TabelaPrecos
) -> Cobranca:
    """Calcula o valor a cobrar na saída de um veículo."""
    validar_permanencia(entrada, saida)
    permanencia = saida - entrada
    if tipo is TipoCliente.HORISTA:
        return calcular_horista(permanencia, tabela)
    if tipo is TipoCliente.DIARISTA:
        return calcular_diarista(permanencia, tabela)
    return Cobranca(Decimal("0.00"), permanencia, 0, "Mensalista (sem cobrança na saída)")


def formatar_permanencia(permanencia: timedelta) -> str:
    total = int(permanencia.total_seconds())
    dias, resto = divmod(total, _DIA)
    horas, resto = divmod(resto, _HORA)
    minutos = resto // 60
    partes = []
    if dias:
        partes.append(f"{dias}d")
    partes.append(f"{horas:02d}h{minutos:02d}min")
    return " ".join(partes)
