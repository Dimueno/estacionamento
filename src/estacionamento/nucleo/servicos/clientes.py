"""Cadastro de clientes (opcional), veículos, plano mensal e recebimento de mensalidade."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from ..entidades import (
    Cliente, DetalhesPagamento, FormaPagamento, OrigemPagamento, Pagamento, PlanoMensal, Sexo,
    TipoCliente, Usuario, Veiculo,
)
from ..excecoes import ErroDeRegra, ErroDeValidacao, NaoEncontrado
from ..portas import (
    Relogio, RepositorioCaixa, RepositorioClientes, RepositorioConfiguracao,
    RepositorioTickets, Transacao,
)
from ..regras.cobranca import aplicar_desconto_ao_valor, percentual_de_desconto
from ..regras.mensalidade import (
    SituacaoMensalidade, avaliar_situacao, avancar_vencimento, primeiro_vencimento,
    validar_dia_vencimento,
)
from ..regras.pagamento import conferir_recebimento
from ..regras.permissoes import Permissao, exigir
from ..regras.validacao import (
    avisos_data_nascimento, caixa_alta, converter_data_opcional, converter_dinheiro, formatar_placa,
    validar_cpf, validar_email, validar_inteiro, validar_placa, validar_telefone, validar_texto, validar_valor,
)


@dataclass
class FormularioVeiculo:
    placa: str
    modelo: str = ""
    cor: str = ""


@dataclass
class FormularioPlano:
    plano: str = "Mensal"
    valor: str | Decimal | None = None       # em branco = valor padrão da tabela de preços
    dia_vencimento: str | int = ""
    adesao: date | None = None               # padrão: hoje


@dataclass
class FormularioCliente:
    """Dados como digitados na tela (textos); o serviço valida e converte."""

    nome: str
    data_nascimento: str = ""
    telefone: str = ""
    email: str = ""
    sexo: Sexo = Sexo.NAO_INFORMADO
    veiculos: list[FormularioVeiculo] = field(default_factory=list)
    plano: FormularioPlano | None = None     # None = sem plano mensal
    cpf: str = ""


@dataclass(frozen=True)
class PreviaMensalidade:
    valor_bruto: Decimal
    desconto_percentual: Decimal
    desconto: Decimal
    valor: Decimal
    usos_no_mes: int


@dataclass(frozen=True)
class ResultadoMensalidade:
    cliente: Cliente
    pagamento: Pagamento
    vencimento_pago: date
    previa: PreviaMensalidade


def _limites_do_mes(dia: date) -> tuple[datetime, datetime]:
    inicio = datetime.combine(dia.replace(day=1), time.min)
    prox = (dia.replace(day=28) + timedelta(days=4)).replace(day=1)
    return inicio, datetime.combine(prox, time.min)


class ServicoClientes:
    def __init__(
        self,
        clientes: RepositorioClientes,
        tickets: RepositorioTickets,
        caixas: RepositorioCaixa,
        config: RepositorioConfiguracao,
        relogio: Relogio,
        transacao: Transacao,
        regra_desconto_mensalista,
    ) -> None:
        self._clientes = clientes
        self._tickets = tickets
        self._caixas = caixas
        self._config = config
        self._relogio = relogio
        self._transacao = transacao
        self._regra_desconto = regra_desconto_mensalista     # callable -> RegraDesconto

    # ---------------------------------------------------------- consulta
    def obter(self, cliente_id: int) -> Cliente:
        cliente = self._clientes.buscar_por_id(cliente_id)
        if cliente is None:
            raise NaoEncontrado("Cliente não encontrado.")
        return cliente

    def buscar_por_placa(self, placa: str) -> Cliente | None:
        return self._clientes.buscar_por_placa(validar_placa(placa))

    def listar(self, apenas_ativos: bool = True, busca: str = "") -> list[Cliente]:
        return self._clientes.listar(apenas_ativos, busca.strip())

    def situacao(self, cliente: Cliente) -> SituacaoMensalidade | None:
        p = cliente.plano_mensal
        if p is None:
            return None
        return avaliar_situacao(p.proximo_vencimento, p.dia_vencimento, p.valor, self._relogio.agora().date())

    def listar_atrasados(self) -> list[tuple[Cliente, SituacaoMensalidade]]:
        resultado = []
        for c in self.listar():
            s = self.situacao(c)
            if s is not None and not s.em_dia:
                resultado.append((c, s))
        return resultado

    # ----------------------------------------------------------- cadastro
    def avisos_do_cadastro(self, form: FormularioCliente) -> list[str]:
        """Alertas que o operador precisa confirmar (ex.: data de nascimento muito antiga ou muito recente)."""
        hoje = self._relogio.agora().date()
        nascimento = converter_data_opcional(form.data_nascimento, "Data de nascimento", hoje)
        return avisos_data_nascimento(nascimento, hoje)

    def cadastrar(self, ator: Usuario, form: FormularioCliente) -> Cliente:
        exigir(ator, Permissao.GERENCIAR_CLIENTES)
        cliente = self._montar(form, existente=None)
        return self._clientes.salvar(cliente)

    def atualizar(self, ator: Usuario, cliente_id: int, form: FormularioCliente) -> Cliente:
        exigir(ator, Permissao.GERENCIAR_CLIENTES)
        existente = self.obter(cliente_id)
        return self._clientes.salvar(self._montar(form, existente))

    def incluir_placa(self, ator: Usuario, cliente_id: int, veiculo: FormularioVeiculo) -> Cliente:
        """Botão 'incluir placa': um cliente pode ter quantas placas quiser."""
        exigir(ator, Permissao.GERENCIAR_CLIENTES)
        cliente = self.obter(cliente_id)
        cliente.veiculos.append(self._montar_veiculo(veiculo, cliente))
        return self._clientes.salvar(cliente)

    def definir_ativo(self, ator: Usuario, cliente_id: int, ativo: bool) -> None:
        exigir(ator, Permissao.GERENCIAR_CLIENTES)
        cliente = self.obter(cliente_id)
        cliente.ativo = ativo
        self._clientes.salvar(cliente)

    # --------------------------------------------------------- mensalidade
    def previa_mensalidade(self, cliente: Cliente) -> PreviaMensalidade:
        if cliente.plano_mensal is None:
            raise ErroDeRegra("Este cliente não possui plano mensal.")
        hoje = self._relogio.agora().date()
        inicio, fim = _limites_do_mes(hoje)
        usos = self._tickets.contar_usos(cliente.id, TipoCliente.MENSALISTA, inicio, fim)
        pct = percentual_de_desconto(self._regra_desconto(), usos)
        bruto = cliente.plano_mensal.valor
        final, desconto = aplicar_desconto_ao_valor(bruto, pct)
        return PreviaMensalidade(bruto, pct, desconto, final, usos)

    def receber_mensalidade(self, ator: Usuario, cliente_id: int, forma: FormaPagamento,
                            detalhes: DetalhesPagamento | None = None) -> ResultadoMensalidade:
        """Quita o vencimento mais antigo em aberto e avança um mês (pagamento mensal fixo)."""
        exigir(ator, Permissao.GERENCIAR_CLIENTES)
        cliente = self.obter(cliente_id)
        if cliente.plano_mensal is None:
            raise ErroDeRegra("Este cliente não possui plano mensal.")
        if not cliente.ativo:
            raise ErroDeRegra("Cliente inativo: reative o cadastro antes de receber.")
        caixa = self._caixas.buscar_caixa_aberto_do_usuario(ator.id)
        if caixa is None:
            raise ErroDeRegra("Abra o seu caixa antes de receber pagamentos.")
        previa = self.previa_mensalidade(cliente)
        recebido, troco, autorizacao, referencia = conferir_recebimento(forma, previa.valor, detalhes)
        plano = cliente.plano_mensal
        vencimento_pago = plano.proximo_vencimento
        with self._transacao():
            plano.proximo_vencimento = avancar_vencimento(vencimento_pago, plano.dia_vencimento)
            self._clientes.salvar(cliente)
            pagamento = self._caixas.registrar_pagamento(Pagamento(
                caixa_id=caixa.id, valor=previa.valor, forma=forma,
                origem=OrigemPagamento.MENSALIDADE, tipo_cliente=TipoCliente.MENSALISTA,
                data_hora=self._relogio.agora(), referencia_id=cliente.id,
                descricao=f"Mensalidade {vencimento_pago:%m/%Y} - {cliente.nome}",
                valor_recebido=recebido, troco=troco, autorizacao=autorizacao, referencia_externa=referencia,
            ))
        return ResultadoMensalidade(cliente, pagamento, vencimento_pago, previa)

    # ------------------------------------------------------------ interno
    def _montar_veiculo(self, f: FormularioVeiculo, dono: Cliente | None, id_: int | None = None) -> Veiculo:
        placa = validar_placa(f.placa)
        outro = self._clientes.buscar_por_placa(placa)
        if outro is not None and (dono is None or outro.id != dono.id):
            raise ErroDeRegra(f"A placa {formatar_placa(placa)} já está cadastrada para {outro.nome}.")
        return Veiculo(
            placa=placa, modelo=caixa_alta(validar_texto(f.modelo, "o modelo", 40, obrigatorio=False)),
            cor=caixa_alta(validar_texto(f.cor, "a cor", 30, obrigatorio=False)), id=id_,
            cliente_id=dono.id if dono else None,
        )

    def _montar(self, form: FormularioCliente, existente: Cliente | None) -> Cliente:
        agora = self._relogio.agora()
        nome = caixa_alta(validar_texto(form.nome, "o nome do cliente", 80))
        cpf = validar_cpf(form.cpf)
        if cpf:
            outro = next((c for c in self._clientes.listar(apenas_ativos=False, busca=cpf)
                          if c.cpf == cpf and (existente is None or c.id != existente.id)), None)
            if outro:
                raise ErroDeRegra(f"O CPF informado já está cadastrado para {outro.nome}.")
        nascimento = converter_data_opcional(form.data_nascimento, "Data de nascimento", agora.date())
        telefone = validar_telefone(form.telefone)
        email = validar_email(form.email)

        veiculos: list[Veiculo] = []
        vistas: set[str] = set()
        anteriores = {v.placa: v.id for v in (existente.veiculos if existente else [])}
        for fv in form.veiculos:
            veiculo = self._montar_veiculo(fv, existente, anteriores.get(validar_placa(fv.placa)))
            if veiculo.placa in vistas:
                raise ErroDeValidacao(f"A placa {formatar_placa(veiculo.placa)} foi informada duas vezes.")
            vistas.add(veiculo.placa)
            veiculos.append(veiculo)

        plano = self._montar_plano(form.plano, existente.plano_mensal if existente else None, agora.date())
        if existente is None:
            return Cliente(nome=nome, data_nascimento=nascimento, telefone=telefone, email=email.lower(),
                           sexo=form.sexo, veiculos=veiculos, plano_mensal=plano, cpf=cpf)
        existente.cpf = cpf
        existente.nome, existente.data_nascimento = nome, nascimento
        existente.telefone, existente.email, existente.sexo = telefone, email.lower(), form.sexo
        existente.veiculos, existente.plano_mensal = veiculos, plano
        return existente

    def _montar_plano(self, f: FormularioPlano | None, atual: PlanoMensal | None, hoje: date) -> PlanoMensal | None:
        if f is None:
            return None
        if str(f.dia_vencimento).strip() == "":
            raise ErroDeValidacao("Informe o dia do vencimento do plano mensal (1 a 28).")
        dia = validar_dia_vencimento(validar_inteiro(f.dia_vencimento, "Dia de vencimento", 1, 31))
        if f.valor is None or str(f.valor).strip() == "":
            valor = self._config.obter_tabela_precos().mensalidade
        else:
            valor = converter_dinheiro(f.valor, "Valor do plano")
        valor = validar_valor(valor, "Valor do plano")
        nome_plano = caixa_alta(validar_texto(f.plano or "Mensal", "o plano", 30))
        if atual is None:
            vencimento = primeiro_vencimento(f.adesao or hoje, dia)
        else:
            vencimento = atual.proximo_vencimento
        return PlanoMensal(plano=nome_plano, valor=valor, dia_vencimento=dia, proximo_vencimento=vencimento)
