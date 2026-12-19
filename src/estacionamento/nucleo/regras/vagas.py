"""Controle de vagas."""

from __future__ import annotations

from dataclasses import dataclass

from ..excecoes import ErroDeRegra


@dataclass(frozen=True)
class SituacaoVagas:
    total: int
    ocupadas: int

    @property
    def livres(self) -> int:
        return max(0, self.total - self.ocupadas)

    @property
    def lotado(self) -> bool:
        return self.livres == 0

    @property
    def percentual_ocupacao(self) -> float:
        return min(100.0, 100.0 * self.ocupadas / self.total) if self.total else 0.0


def calcular_vagas(total: int, ocupadas: int) -> SituacaoVagas:
    return SituacaoVagas(total=total, ocupadas=ocupadas)


def exigir_vaga_livre(situacao: SituacaoVagas) -> None:
    if situacao.lotado:
        raise ErroDeRegra(f"Estacionamento lotado ({situacao.ocupadas}/{situacao.total} vagas ocupadas).")
