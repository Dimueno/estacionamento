"""Monta e envia recibos (entrada, saída, mensalidade, nota fiscal) para a impressora configurada."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ..entidades import Cliente, FormaPagamento, NotaFiscal, Ticket, Usuario
from ..portas import Impressora
from ..regras.cobranca import Cobranca
from ..regras.permissoes import Permissao, exigir
from ..regras.recibo import (
    Recibo, recibo_entrada, recibo_mensalidade, recibo_nota_fiscal, recibo_saida, recibo_teste,
)
from .clientes import ResultadoMensalidade
from .configuracao import ServicoConfiguracao


class ServicoImpressao:
    def __init__(self, impressora: Impressora, config: ServicoConfiguracao, usuarios=None,
                 pasta_dados: Path | None = None) -> None:
        self._impressora = impressora
        self._config = config
        self._usuarios = usuarios
        self._pasta = Path(pasta_dados) if pasta_dados else None

    def _nome(self, usuario_id: int | None, padrao: str = "") -> str:
        if padrao:
            return padrao
        if usuario_id and self._usuarios:
            return next((u.nome for u in self._usuarios.listar() if u.id == usuario_id), "")
        return ""

    def caminho_logo(self) -> Path | None:
        nome = self._config.dados_estacionamento().logo
        if nome and self._pasta and (self._pasta / nome).is_file():
            return self._pasta / nome
        return None

    def _final(self, recibo: Recibo) -> Recibo:
        logo = self.caminho_logo()
        return replace(recibo, logo=str(logo) if logo else None)

    # ---- montagem (a prévia na tela usa o mesmo recibo que vai para o papel)
    def recibo_de_entrada(self, ticket: Ticket, cliente: Cliente | None = None, operador: str = "") -> Recibo:
        return self._final(recibo_entrada(self._config.dados_estacionamento(), self._config.tabela_precos(), ticket,
                                          cliente, self._nome(ticket.usuario_id, operador)))

    def recibo_de_saida(self, ticket: Ticket, cobranca: Cobranca, forma: FormaPagamento | None,
                        cliente: Cliente | None = None, operador: str = "", recebido=None, troco=None,
                        autorizacao: str = "", nota: NotaFiscal | None = None, segunda_via_em=None) -> Recibo:
        return self._final(recibo_saida(
            self._config.dados_estacionamento(), ticket, cobranca, forma, cliente,
            self._nome(ticket.saida_usuario_id, operador), recebido, troco, autorizacao, nota, segunda_via_em))

    def recibo_de_mensalidade_gravada(self, cliente: Cliente, pagamento, operador: str = "", segunda_via_em=None) -> Recibo:
        """Reconstrói o recibo de uma mensalidade já paga (o desconto aplicado não é guardado à parte)."""
        return self._final(recibo_mensalidade(
            self._config.dados_estacionamento(), cliente, pagamento, None, pagamento.valor, 0, 0, operador,
            segunda_via_em))

    def recibo_de_mensalidade(self, r: ResultadoMensalidade, operador: str = "") -> Recibo:
        return self._final(recibo_mensalidade(
            self._config.dados_estacionamento(), r.cliente, r.pagamento, r.vencimento_pago,
            r.previa.valor_bruto, r.previa.desconto_percentual, r.previa.desconto, operador))

    def recibo_da_nota(self, nota: NotaFiscal, placa: str = "") -> Recibo:
        return self._final(recibo_nota_fiscal(self._config.dados_estacionamento(), self._config.config_fiscal(),
                                              nota, placa))

    # ---- envio
    def colunas(self) -> int:
        return self._config.config_impressao().colunas

    def imprimir(self, recibo: Recibo) -> str:
        return self._impressora.imprimir(recibo, self._config.config_impressao())

    def imprimir_teste(self, ator: Usuario) -> str:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        return self.imprimir(self._final(recibo_teste(self._config.dados_estacionamento())))

    def listar_impressoras(self) -> list[str]:
        return self._impressora.listar_impressoras()

    def impressora_padrao(self) -> str:
        return self._impressora.impressora_padrao()
