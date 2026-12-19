"""Segunda via de recibo e de nota fiscal: localiza a venda por nome ou placa e refaz o comprovante."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from ..entidades import FormaPagamento, NotaFiscal, OrigemPagamento, Pagamento, Usuario
from ..excecoes import ErroDeRegra, NaoEncontrado
from ..regras.cobranca import Cobranca
from ..regras.permissoes import Permissao, exigir
from ..regras.recibo import Recibo


@dataclass(frozen=True)
class Venda:
    """Um recebimento já feito (saída de veículo ou mensalidade) que pode ter 2ª via."""

    pagamento: Pagamento
    placa: str
    cliente: str
    servico: str
    ticket_id: int | None
    cliente_id: int | None
    nota_numero: str          # "" = sem nota; "nº 12" ou "PENDENTE"

    @property
    def data_hora(self) -> datetime:
        return self.pagamento.data_hora

    @property
    def valor(self) -> Decimal:
        return self.pagamento.valor

    @property
    def forma(self) -> FormaPagamento:
        return self.pagamento.forma

    @property
    def e_saida(self) -> bool:
        return self.ticket_id is not None


def _normalizar(texto: str) -> str:
    import unicodedata
    base = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in base if not unicodedata.combining(c)).casefold().replace("-", "").strip()


class ServicoSegundaVia:
    def __init__(self, caixas, tickets, clientes, notas, impressao, relogio) -> None:
        self._caixas, self._tickets, self._clientes = caixas, tickets, clientes
        self._notas, self._impressao, self._relogio = notas, impressao, relogio

    def buscar(self, ator: Usuario, texto: str = "", inicio: date | None = None, fim: date | None = None) -> list[Venda]:
        """Vendas do período (padrão: últimos 30 dias) cujo nome do cliente ou placa contenham `texto`."""
        exigir(ator, Permissao.OPERAR_CAIXA)
        fim = fim or self._relogio.agora().date()
        inicio = inicio or fim - timedelta(days=30)
        if inicio > fim:
            raise ErroDeRegra("A data inicial é maior que a final.")
        pagamentos = self._caixas.listar_pagamentos_no_periodo(
            datetime.combine(inicio, time.min), datetime.combine(fim + timedelta(days=1), time.min))
        alvo = _normalizar(texto)
        vendas: list[Venda] = []
        for p in reversed(pagamentos):
            placa, nome, ticket_id, cliente_id, nota = "", "", None, None, ""
            if p.origem is OrigemPagamento.ESTACIONAMENTO and p.referencia_id:
                t = self._tickets.buscar_por_id(p.referencia_id)
                if t is None:
                    continue
                placa, ticket_id, cliente_id = t.placa, t.id, t.cliente_id
                n = self._notas.nota_do_ticket(t.id)
                if n is not None:
                    nota = f"nº {n.numero}" if n.status == "EMITIDA" else n.status
            elif p.origem is OrigemPagamento.MENSALIDADE and p.referencia_id:
                cliente_id = p.referencia_id
            else:
                continue
            if cliente_id:
                c = self._clientes.buscar_por_id(cliente_id)
                if c:
                    nome = c.nome
                    if p.origem is OrigemPagamento.MENSALIDADE:
                        placa = ", ".join(c.placas)
            if alvo and alvo not in _normalizar(f"{placa} {nome}"):
                continue
            vendas.append(Venda(p, placa, nome, p.tipo_cliente.rotulo, ticket_id, cliente_id, nota))
        return vendas

    # ---------------------------------------------------------------- recibo
    def recibo(self, ator: Usuario, venda: Venda) -> Recibo:
        """Refaz o recibo (marcado como 2ª VIA) com os dados gravados na época da venda."""
        exigir(ator, Permissao.OPERAR_CAIXA)
        agora = self._relogio.agora()
        p = venda.pagamento
        cliente = self._clientes.buscar_por_id(venda.cliente_id) if venda.cliente_id else None
        if not venda.e_saida:
            if cliente is None:
                raise NaoEncontrado("Cliente da mensalidade não encontrado.")
            return self._impressao.recibo_de_mensalidade_gravada(cliente, p, segunda_via_em=agora)
        ticket = self._tickets.buscar_por_id(venda.ticket_id)
        if ticket is None or ticket.saida is None:
            raise NaoEncontrado("Saída não encontrada.")
        valor, desconto = ticket.valor or p.valor, ticket.desconto or Decimal("0.00")
        bruto = valor + desconto
        percentual = (desconto / bruto * 100).quantize(Decimal("0.01")) if desconto > 0 and bruto > 0 else Decimal("0.00")
        cobranca = Cobranca(valor, ticket.saida - ticket.entrada, 0, "Serviço de estacionamento",
                            percentual, desconto)
        nota = self._notas.nota_do_ticket(ticket.id)
        return self._impressao.recibo_de_saida(
            ticket, cobranca, p.forma, cliente, "", p.valor_recebido, p.troco, p.autorizacao, nota, segunda_via_em=agora)

    def nota(self, ator: Usuario, venda: Venda) -> tuple[NotaFiscal, Recibo]:
        """2ª via da nota fiscal já emitida desta venda."""
        exigir(ator, Permissao.OPERAR_CAIXA)
        if not venda.e_saida:
            raise ErroDeRegra("Nota fiscal só existe para saídas de veículo.")
        nota = self._notas.nota_do_ticket(venda.ticket_id)
        if nota is None:
            raise NaoEncontrado("Esta venda não tem nota fiscal emitida.")
        return nota, self._impressao.recibo_da_nota(nota, venda.placa)
