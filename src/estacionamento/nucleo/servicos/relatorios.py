"""Relatórios: do dia, faturamento por período e ocupação por horário."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from ..entidades import FormaPagamento, Pagamento, Perfil, Tabela, TipoCliente, Usuario
from ..portas import Relogio, RepositorioCaixa, RepositorioTickets
from ..regras.caixa import ZERO, somar_por_forma, somar_por_tipo
from ..regras.formato import moeda as _moeda
from ..regras.permissoes import Permissao, exigir
from ..regras.validacao import validar_periodo


def _limites(inicio: date, fim: date) -> tuple[datetime, datetime]:
    return datetime.combine(inicio, time.min), datetime.combine(fim + timedelta(days=1), time.min)


@dataclass(frozen=True)
class RelatorioFaturamento:
    inicio: date
    fim: date
    total: Decimal
    quantidade_pagamentos: int
    por_dia: dict[date, Decimal]
    por_tipo: dict[TipoCliente, Decimal]
    por_forma: dict[FormaPagamento, Decimal]

    def tabela_por_dia(self) -> Tabela:
        return Tabela(
            f"Faturamento por dia ({self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y})",
            ("Data", "Faturamento"),
            tuple((d.strftime("%d/%m/%Y"), _moeda(v)) for d, v in sorted(self.por_dia.items())),
        )

    def tabela_por_tipo(self) -> Tabela:
        return Tabela(
            f"Faturamento por tipo de cliente ({self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y})",
            ("Tipo de cliente", "Faturamento"),
            tuple((t.rotulo, _moeda(v)) for t, v in self.por_tipo.items()),
        )


@dataclass(frozen=True)
class RelatorioDoDia:
    data: date
    entradas: int
    saidas: int
    total_recebido: Decimal
    por_forma: dict[FormaPagamento, Decimal]
    por_tipo: dict[TipoCliente, Decimal]
    pagamentos: list[Pagamento]
    somente_do_usuario: bool = False

    def tabela(self) -> Tabela:
        return Tabela(
            f"Relatório do dia {self.data:%d/%m/%Y}",
            ("Hora", "Descrição", "Tipo de cliente", "Forma de pagamento", "Valor"),
            tuple(
                (p.data_hora.strftime("%H:%M:%S"), p.descricao, p.tipo_cliente.rotulo,
                 p.forma.rotulo, _moeda(p.valor))
                for p in self.pagamentos
            ),
        )


@dataclass(frozen=True)
class OcupacaoHoraria:
    inicio: date
    fim: date
    media_por_hora: dict[int, float]   # hora do dia (0-23) -> média de veículos presentes

    def tabela(self) -> Tabela:
        return Tabela(
            f"Ocupação por horário ({self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y})",
            ("Horário", "Média de veículos"),
            tuple((f"{h:02d}:00 - {h:02d}:59", f"{m:.1f}".replace(".", ","))
                  for h, m in sorted(self.media_por_hora.items())),
        )


class ServicoRelatorios:
    def __init__(self, tickets: RepositorioTickets, caixas: RepositorioCaixa, relogio: Relogio) -> None:
        self._tickets = tickets
        self._caixas = caixas
        self._relogio = relogio

    def relatorio_do_dia(self, ator: Usuario, dia: date | None = None) -> RelatorioDoDia:
        """Administrador vê o dia todo; usuário comum vê somente os próprios lançamentos."""
        exigir(ator, Permissao.VER_RELATORIO_DO_DIA)
        dia = dia or self._relogio.agora().date()
        inicio, fim = _limites(dia, dia)
        so_do_usuario = ator.perfil is not Perfil.ADMINISTRADOR
        pagamentos = self._caixas.listar_pagamentos_no_periodo(inicio, fim, ator.id if so_do_usuario else None)
        tickets = self._tickets.listar_no_periodo(inicio, fim)
        if so_do_usuario:
            entradas = sum(1 for t in tickets if t.usuario_id == ator.id and inicio <= t.entrada < fim)
            saidas = sum(1 for t in tickets if t.saida_usuario_id == ator.id and t.saida and inicio <= t.saida < fim)
        else:
            entradas = sum(1 for t in tickets if inicio <= t.entrada < fim)
            saidas = sum(1 for t in tickets if t.saida and inicio <= t.saida < fim)
        por_forma = somar_por_forma(pagamentos)
        return RelatorioDoDia(
            data=dia, entradas=entradas, saidas=saidas,
            total_recebido=sum(por_forma.values(), ZERO),
            por_forma=por_forma, por_tipo=somar_por_tipo(pagamentos),
            pagamentos=sorted(pagamentos, key=lambda p: p.data_hora), somente_do_usuario=so_do_usuario,
        )

    def faturamento(self, ator: Usuario, inicio: date, fim: date) -> RelatorioFaturamento:
        exigir(ator, Permissao.VER_RELATORIOS_GERENCIAIS)
        validar_periodo(inicio, fim)
        ini, lim = _limites(inicio, fim)
        pagamentos = self._caixas.listar_pagamentos_no_periodo(ini, lim)
        por_dia: dict[date, Decimal] = defaultdict(lambda: ZERO)
        for p in pagamentos:
            por_dia[p.data_hora.date()] += p.valor
        por_forma = somar_por_forma(pagamentos)
        return RelatorioFaturamento(
            inicio=inicio, fim=fim, total=sum(por_forma.values(), ZERO),
            quantidade_pagamentos=len(pagamentos), por_dia=dict(por_dia),
            por_tipo=somar_por_tipo(pagamentos), por_forma=por_forma,
        )

    def ocupacao_por_horario(self, ator: Usuario, inicio: date, fim: date) -> OcupacaoHoraria:
        """Média de veículos presentes em cada hora do dia, no período."""
        exigir(ator, Permissao.VER_RELATORIOS_GERENCIAIS)
        validar_periodo(inicio, fim)
        ini, lim = _limites(inicio, fim)
        agora = self._relogio.agora()
        tickets = self._tickets.listar_no_periodo(ini, lim)
        dias = (fim - inicio).days + 1
        soma = {hora: 0 for hora in range(24)}
        for t in tickets:
            saida = t.saida or agora
            comeco = max(t.entrada, ini)
            termino = min(saida, lim)
            if termino < comeco:
                continue
            atual = comeco.replace(minute=0, second=0, microsecond=0)
            while atual < termino or atual == comeco:
                soma[atual.hour] += 1
                atual += timedelta(hours=1)
                if atual >= lim:
                    break
        return OcupacaoHoraria(inicio, fim, {h: soma[h] / dias for h in range(24)})
