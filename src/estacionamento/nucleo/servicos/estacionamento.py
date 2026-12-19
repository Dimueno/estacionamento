"""Entrada e saída de veículos, cobrança, descontos e controle de vagas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from ..entidades import (
    Cliente, DetalhesPagamento, FormaPagamento, OrigemPagamento, Pagamento, Ticket, TipoCliente, Usuario,
    Veiculo,
)
from ..excecoes import ErroDeRegra, ErroDeValidacao, NaoEncontrado
from ..portas import (
    Relogio, RepositorioCaixa, RepositorioClientes, RepositorioConfiguracao,
    RepositorioTickets, Transacao,
)
from ..regras.cobranca import Cobranca, aplicar_desconto, calcular_cobranca, percentual_de_desconto
from ..regras.mensalidade import avaliar_situacao, verificar_acesso
from ..regras.pagamento import conferir_recebimento
from ..regras.permissoes import Permissao, exigir
from ..regras.recibo import interpretar_codigo
from ..regras.vagas import SituacaoVagas, calcular_vagas, exigir_vaga_livre
from ..regras.validacao import (
    caixa_alta, formatar_placa, validar_permanencia, validar_placa, validar_texto,
)

_FOLGA_RELOGIO = timedelta(minutes=1)


@dataclass(frozen=True)
class IdentificacaoPlaca:
    """Resultado da consulta feita assim que a placa é digitada."""

    placa: str
    cliente: Cliente | None
    veiculo: Veiculo | None
    ticket_aberto: Ticket | None


@dataclass(frozen=True)
class ResultadoEntrada:
    ticket: Ticket
    cliente: Cliente | None = None
    avisos: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PrevisaoSaida:
    ticket: Ticket
    saida: datetime
    cobranca: Cobranca
    cliente: Cliente | None = None


class ServicoEstacionamento:
    def __init__(
        self,
        tickets: RepositorioTickets,
        clientes: RepositorioClientes,
        caixas: RepositorioCaixa,
        config: RepositorioConfiguracao,
        relogio: Relogio,
        transacao: Transacao,
        regras_desconto,           # callable -> ConfigDescontos
    ) -> None:
        self._tickets = tickets
        self._clientes = clientes
        self._caixas = caixas
        self._config = config
        self._relogio = relogio
        self._transacao = transacao
        self._regras_desconto = regras_desconto

    # -------------------------------------------------------------- vagas
    def situacao_vagas(self) -> SituacaoVagas:
        return calcular_vagas(self._config.obter_configuracao().total_vagas, self._tickets.contar_abertos())

    def listar_no_patio(self) -> list[Ticket]:
        return self._tickets.listar_abertos()

    def nomes_dos_clientes(self, tickets: list[Ticket]) -> dict[int, str]:
        nomes: dict[int, str] = {}
        for t in tickets:
            if t.cliente_id and t.cliente_id not in nomes:
                c = self._clientes.buscar_por_id(t.cliente_id)
                if c:
                    nomes[t.cliente_id] = c.nome
        return nomes

    # ------------------------------------------------------ identificação
    def identificar_placa(self, placa: str) -> IdentificacaoPlaca:
        """Primeiro passo da entrada: a placa já tem cadastro? já está no pátio?"""
        placa = validar_placa(placa)
        cliente = self._clientes.buscar_por_placa(placa)
        veiculo = next((v for v in cliente.veiculos if v.placa == placa), None) if cliente else None
        return IdentificacaoPlaca(placa, cliente, veiculo, self._tickets.buscar_aberto_por_placa(placa))

    # ------------------------------------------------------------ entrada
    def registrar_entrada(
        self, ator: Usuario, placa: str, tipo_cliente: TipoCliente = TipoCliente.HORISTA,
        modelo: str = "", cor: str = "", entrada: datetime | None = None,
    ) -> ResultadoEntrada:
        """Registra a entrada com a data/hora do sistema (a menos que `entrada` seja informada).

        Diarista e mensalista exigem cliente cadastrado; mensalista exige plano mensal ativo.
        """
        exigir(ator, Permissao.OPERAR_ESTACIONAMENTO)
        ident = self.identificar_placa(placa)
        agora = self._relogio.agora()
        entrada = entrada or agora
        if entrada > agora + _FOLGA_RELOGIO:
            raise ErroDeValidacao("O horário de entrada não pode estar no futuro.")
        if ident.ticket_aberto:
            raise ErroDeRegra(
                f"O veículo {formatar_placa(ident.placa)} já está no pátio desde "
                f"{ident.ticket_aberto.entrada:%d/%m/%Y %H:%M:%S}."
            )

        cliente, avisos = ident.cliente, []
        if tipo_cliente is not TipoCliente.HORISTA:
            if cliente is None:
                raise ErroDeRegra(
                    f"O serviço {tipo_cliente.rotulo.lower()} exige cliente cadastrado. "
                    f"Cadastre o cliente com a placa {formatar_placa(ident.placa)}."
                )
            if not cliente.ativo:
                raise ErroDeRegra(f"O cadastro de {cliente.nome} está inativo.")
        if tipo_cliente is TipoCliente.MENSALISTA:
            plano = cliente.plano_mensal
            if plano is None:
                raise ErroDeRegra(f"{cliente.nome} não possui plano mensal ativo.")
            situacao = avaliar_situacao(plano.proximo_vencimento, plano.dia_vencimento, plano.valor, agora.date())
            aviso = verificar_acesso(situacao, self._config.obter_configuracao().bloquear_mensalista_atrasado)
            if aviso:
                avisos.append(aviso)

        veiculo = ident.veiculo
        modelo = caixa_alta(validar_texto(modelo or (veiculo.modelo if veiculo else ""), "o modelo", 40, obrigatorio=False))
        cor = caixa_alta(validar_texto(cor or (veiculo.cor if veiculo else ""), "a cor", 30, obrigatorio=False))
        exigir_vaga_livre(self.situacao_vagas())

        ticket = self._tickets.salvar(Ticket(
            placa=ident.placa, modelo=modelo, cor=cor, tipo_cliente=tipo_cliente, entrada=entrada,
            cliente_id=cliente.id if cliente else None, usuario_id=ator.id,
        ))
        return ResultadoEntrada(ticket, cliente, avisos)

    # -------------------------------------------------------------- saída
    def localizar(self, codigo_ou_placa: str) -> Ticket:
        """Acha o ticket aberto por QR Code / código de barras (EST0000123) ou pela placa."""
        texto = (codigo_ou_placa or "").strip()
        ticket_id = interpretar_codigo(texto)
        if ticket_id is not None:
            ticket = self._tickets.buscar_por_id(ticket_id)
            if ticket is None:
                raise NaoEncontrado(f"Ticket {texto.upper()} não encontrado.")
            if not ticket.aberto:
                raise ErroDeRegra(f"O ticket {texto.upper()} já teve a saída registrada em {ticket.saida:%d/%m/%Y %H:%M:%S}.")
            return ticket
        placa = validar_placa(texto)
        ticket = self._tickets.buscar_aberto_por_placa(placa)
        if ticket is None:
            raise NaoEncontrado(f"Não há entrada aberta para a placa {formatar_placa(placa)}.")
        return ticket

    def prever_saida(self, codigo_ou_placa: str, saida: datetime | None = None) -> PrevisaoSaida:
        """Calcula tempo, desconto e valor sem registrar nada (tela de saída)."""
        ticket = self.localizar(codigo_ou_placa)
        saida = self._validar_saida(ticket, saida)
        cobranca = calcular_cobranca(ticket.tipo_cliente, ticket.entrada, saida, self._config.obter_tabela_precos())
        cliente = self._clientes.buscar_por_id(ticket.cliente_id) if ticket.cliente_id else None
        regras = self._regras_desconto()
        regra = None
        if ticket.tipo_cliente is TipoCliente.DIARISTA and cliente is not None:
            regra = regras.diarista
        elif ticket.tipo_cliente is TipoCliente.HORISTA:
            regra = regras.horista          # vale para quem tem cadastro ou não (conta pela placa)
        if regra is not None and regra.ativo and cobranca.valor > 0:
            cobranca = aplicar_desconto(cobranca, percentual_de_desconto(regra, self._usos_no_mes(ticket, saida)))
        return PrevisaoSaida(ticket, saida, cobranca, cliente)

    def registrar_saida(
        self, ator: Usuario, codigo_ou_placa: str, forma: FormaPagamento | None,
        saida: datetime | None = None, detalhes: DetalhesPagamento | None = None,
    ) -> PrevisaoSaida:
        exigir(ator, Permissao.OPERAR_ESTACIONAMENTO)
        previsao = self.prever_saida(codigo_ou_placa, saida)
        ticket, cobranca = previsao.ticket, previsao.cobranca
        caixa = None
        if cobranca.valor > 0:
            if forma is None:
                raise ErroDeValidacao("Selecione a forma de pagamento.")
            caixa = self._caixas.buscar_caixa_aberto_do_usuario(ator.id)
            if caixa is None:
                raise ErroDeRegra("Abra o seu caixa antes de receber pagamentos.")
            recebido, troco, autorizacao, referencia = conferir_recebimento(forma, cobranca.valor, detalhes)
        with self._transacao():
            ticket.saida = previsao.saida
            ticket.valor = cobranca.valor
            ticket.desconto = cobranca.desconto
            ticket.forma_pagamento = forma if cobranca.valor > 0 else None
            ticket.saida_usuario_id = ator.id
            self._tickets.salvar(ticket)
            if caixa is not None:
                self._caixas.registrar_pagamento(Pagamento(
                    caixa_id=caixa.id, valor=cobranca.valor, forma=forma,
                    origem=OrigemPagamento.ESTACIONAMENTO, tipo_cliente=ticket.tipo_cliente,
                    data_hora=previsao.saida, referencia_id=ticket.id,
                    descricao=f"{formatar_placa(ticket.placa)} - {cobranca.descricao}",
                    valor_recebido=recebido, troco=troco, autorizacao=autorizacao, referencia_externa=referencia,
                ))
        return previsao

    # ------------------------------------------------------------ interno
    def _usos_no_mes(self, ticket: Ticket, saida: datetime) -> int:
        inicio = datetime.combine(saida.date().replace(day=1), time.min)
        fim = datetime.combine((saida.date().replace(day=28) + timedelta(days=4)).replace(day=1), time.min)
        if ticket.cliente_id:
            usos = self._tickets.contar_usos(ticket.cliente_id, ticket.tipo_cliente, inicio, fim)
        else:
            usos = self._tickets.contar_usos_por_placa(ticket.placa, ticket.tipo_cliente, inicio, fim)
        return usos + (1 if ticket.entrada < inicio else 0)    # entrou no mês anterior e sai neste

    def _validar_saida(self, ticket: Ticket, saida: datetime | None) -> datetime:
        agora = self._relogio.agora()
        saida = saida or agora
        if saida > agora + _FOLGA_RELOGIO:
            raise ErroDeValidacao("O horário de saída não pode estar no futuro.")
        validar_permanencia(ticket.entrada, saida)
        return saida
