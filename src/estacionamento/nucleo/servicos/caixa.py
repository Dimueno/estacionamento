"""Caixa por usuário: abertura obrigatória no primeiro login do dia, fechamento e conferência."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum

from ..entidades import Caixa, OrigemPagamento, Perfil, Usuario
from ..excecoes import AcessoNegado, ErroDeRegra, NaoEncontrado
from ..portas import Relogio, RepositorioCaixa
from ..regras.caixa import ResumoCaixa, resumir_caixa
from ..regras.permissoes import Permissao, exigir
from ..regras.validacao import validar_valor


class SituacaoCaixa(Enum):
    FECHADO = "fechado"                     # precisa abrir para trabalhar
    ABERTO_HOJE = "aberto_hoje"             # tudo certo
    ABERTO_DE_OUTRO_DIA = "aberto_antigo"   # ficou aberto de um dia anterior: fechar e abrir de novo


@dataclass(frozen=True)
class Lancamento:
    """Uma linha do histórico do caixa: o pagamento e a entrada/cliente a que se refere."""

    data_hora: datetime
    placa: str
    cliente: str
    servico: str
    entrada: datetime | None
    saida: datetime | None
    forma: str
    valor: object
    descricao: str


class ServicoCaixa:
    def __init__(self, caixas: RepositorioCaixa, relogio: Relogio, tickets=None, clientes=None) -> None:
        self._caixas = caixas
        self._relogio = relogio
        self._tickets = tickets
        self._clientes = clientes

    # ---------------------------------------------------------- consulta
    def caixa_do_usuario(self, ator: Usuario) -> Caixa | None:
        return self._caixas.buscar_caixa_aberto_do_usuario(ator.id)

    def situacao_para_login(self, ator: Usuario) -> tuple[SituacaoCaixa, Caixa | None]:
        caixa = self.caixa_do_usuario(ator)
        if caixa is None:
            return SituacaoCaixa.FECHADO, None
        if caixa.aberto_em.date() < self._relogio.agora().date():
            return SituacaoCaixa.ABERTO_DE_OUTRO_DIA, caixa
        return SituacaoCaixa.ABERTO_HOJE, caixa

    def resumo(self, caixa: Caixa) -> ResumoCaixa:
        return resumir_caixa(caixa, self._caixas.listar_pagamentos_do_caixa(caixa.id))

    def resumo_do_usuario(self, ator: Usuario) -> ResumoCaixa | None:
        caixa = self.caixa_do_usuario(ator)
        return self.resumo(caixa) if caixa else None

    def listar_do_dia(self, ator: Usuario, dia: date | None = None) -> list[ResumoCaixa]:
        """Caixas abertos no dia (mais os que ainda estão abertos). Usuário comum vê só os seus."""
        exigir(ator, Permissao.OPERAR_CAIXA)
        dia = dia or self._relogio.agora().date()
        inicio = datetime.combine(dia, time.min)
        caixas = {c.id: c for c in self._caixas.listar_caixas_no_periodo(inicio, inicio + timedelta(days=1))}
        for c in self._caixas.listar_caixas_abertos():
            caixas.setdefault(c.id, c)
        todos = sorted(caixas.values(), key=lambda c: c.aberto_em)
        if ator.perfil is not Perfil.ADMINISTRADOR:
            todos = [c for c in todos if c.usuario_id == ator.id]
        return [self.resumo(c) for c in todos]

    # ------------------------------------------------- histórico permanente
    def historico(self, ator: Usuario, inicio: date, fim: date) -> list[ResumoCaixa]:
        """Todos os caixas abertos no período (nada é apagado). Usuário comum vê só os seus."""
        exigir(ator, Permissao.OPERAR_CAIXA)
        caixas = self._caixas.listar_caixas_no_periodo(
            datetime.combine(inicio, time.min), datetime.combine(fim + timedelta(days=1), time.min))
        if ator.perfil is not Perfil.ADMINISTRADOR:
            caixas = [c for c in caixas if c.usuario_id == ator.id]
        return [self.resumo(c) for c in caixas]

    def lancamentos(self, ator: Usuario, caixa_id: int) -> list[Lancamento]:
        """Cada recebimento do caixa com a placa/cliente da entrada correspondente."""
        exigir(ator, Permissao.OPERAR_CAIXA)
        caixa = self._caixas.buscar_caixa(caixa_id)
        if caixa is None:
            raise NaoEncontrado("Caixa não encontrado.")
        if caixa.usuario_id != ator.id and ator.perfil is not Perfil.ADMINISTRADOR:
            raise AcessoNegado("Você só pode consultar o seu próprio caixa.")
        linhas = []
        for p in self._caixas.listar_pagamentos_do_caixa(caixa_id):
            placa, nome, entrada, saida = "", "", None, None
            if p.origem is OrigemPagamento.ESTACIONAMENTO and self._tickets and p.referencia_id:
                t = self._tickets.buscar_por_id(p.referencia_id)
                if t:
                    placa, entrada, saida = t.placa, t.entrada, t.saida
                    if t.cliente_id and self._clientes:
                        c = self._clientes.buscar_por_id(t.cliente_id)
                        nome = c.nome if c else ""
            elif p.origem is OrigemPagamento.MENSALIDADE and self._clientes and p.referencia_id:
                c = self._clientes.buscar_por_id(p.referencia_id)
                if c:
                    nome, placa = c.nome, ", ".join(c.placas)
            linhas.append(Lancamento(p.data_hora, placa, nome, p.tipo_cliente.rotulo, entrada, saida,
                                     p.forma.rotulo, p.valor, p.descricao))
        return linhas

    # --------------------------------------------------------------- ações
    def abrir(self, ator: Usuario, valor_abertura: Decimal) -> Caixa:
        exigir(ator, Permissao.OPERAR_CAIXA)
        validar_valor(valor_abertura, "Valor de abertura (troco)")
        if self.caixa_do_usuario(ator):
            raise ErroDeRegra("Você já tem um caixa aberto. Feche-o antes de abrir outro.")
        return self._caixas.salvar_caixa(Caixa(
            usuario_id=ator.id, aberto_em=self._relogio.agora(), valor_abertura=valor_abertura,
        ))

    def fechar(self, ator: Usuario, valor_contado: Decimal, caixa_id: int | None = None) -> ResumoCaixa:
        """Fecha o seu caixa. Um administrador também pode fechar o de outro usuário (informe `caixa_id`)."""
        exigir(ator, Permissao.OPERAR_CAIXA)
        validar_valor(valor_contado, "Dinheiro contado")
        if caixa_id is None:
            caixa = self.caixa_do_usuario(ator)
            if caixa is None:
                raise ErroDeRegra("Você não tem caixa aberto para fechar.")
        else:
            caixa = self._caixas.buscar_caixa(caixa_id)
            if caixa is None:
                raise NaoEncontrado("Caixa não encontrado.")
            if not caixa.aberto:
                raise ErroDeRegra("Este caixa já foi fechado.")
            if caixa.usuario_id != ator.id:
                if ator.perfil is not Perfil.ADMINISTRADOR:
                    raise AcessoNegado("Somente um administrador pode fechar o caixa de outro usuário.")
                exigir(ator, Permissao.VER_CAIXAS_DE_TODOS)
        caixa.fechado_em = self._relogio.agora()
        caixa.valor_contado = valor_contado
        caixa.fechado_por_id = ator.id
        self._caixas.salvar_caixa(caixa)
        return self.resumo(caixa)
