"""Nota fiscal de serviço: cadastro do tomador, emissão (simulada hoje) e consulta."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from ..entidades import NotaFiscal, Tomador, Usuario
from ..excecoes import ErroDeRegra, ErroDeValidacao, NaoEncontrado
from ..portas import EmissorNotaFiscal, Relogio, RepositorioTickets, Transacao
from ..regras.permissoes import Permissao, exigir
from ..regras.validacao import (
    caixa_alta, somente_digitos, validar_cep, validar_cnpj, validar_cpf, validar_email, validar_telefone,
    validar_texto,
)
from .configuracao import ServicoConfiguracao

UFS = ("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO").split()


def somente_placa(placa: str) -> str:
    return (placa or "").replace("-", "").strip().upper()


def validar_tomador(t: Tomador) -> Tomador:
    """Normaliza (CAIXA ALTA, menos e-mail) e valida os dados de quem recebe a nota."""
    doc = somente_digitos(t.documento)
    if len(doc) == 14:
        doc = validar_cnpj(doc, obrigatorio=True)
    elif len(doc) == 11:
        doc = validar_cpf(doc, obrigatorio=True)
    else:
        raise ErroDeValidacao("Informe o CPF (11 dígitos) ou o CNPJ (14 dígitos) do tomador.")
    uf = caixa_alta(t.uf)
    if uf and uf not in UFS:
        raise ErroDeValidacao(f"UF '{t.uf}' inválida.")
    return Tomador(
        nome=caixa_alta(validar_texto(t.nome, "o nome/razão social do tomador", 80)), documento=doc,
        email=validar_email(t.email).lower(), telefone=validar_telefone(t.telefone),
        cep=validar_cep(t.cep, obrigatorio=True),
        logradouro=caixa_alta(validar_texto(t.logradouro, "o logradouro", 80)),
        numero=caixa_alta(validar_texto(t.numero, "o número", 10)),
        complemento=caixa_alta(validar_texto(t.complemento, "o complemento", 40, obrigatorio=False)),
        bairro=caixa_alta(validar_texto(t.bairro, "o bairro", 50)),
        cidade=caixa_alta(validar_texto(t.cidade, "a cidade", 50)),
        uf=uf or _exigir_uf(), inscricao_municipal=caixa_alta(validar_texto(t.inscricao_municipal, "a inscrição municipal", 20, obrigatorio=False)),
    )


def _exigir_uf():
    raise ErroDeValidacao("Informe a UF do tomador.")


class ServicoNotaFiscal:
    def __init__(self, notas, tickets: RepositorioTickets, config: ServicoConfiguracao, emissor: EmissorNotaFiscal,
                 relogio: Relogio, transacao: Transacao, tomadores=None) -> None:
        self._tomadores = tomadores
        self._notas, self._tickets, self._config = notas, tickets, config
        self._emissor, self._relogio, self._transacao = emissor, relogio, transacao

    def habilitada(self) -> bool:
        return self._config.config_fiscal().emissao_habilitada

    def validar_tomador(self, tomador: Tomador) -> Tomador:
        return validar_tomador(tomador)

    # ---- cadastro salvo de tomadores (não digitar o mesmo cliente toda vez)
    def buscar_tomadores(self, texto: str = "") -> list[Tomador]:
        """Por nome, CPF/CNPJ ou placa já vinculada."""
        return self._tomadores.buscar(texto) if self._tomadores else []

    def tomador_da_placa(self, placa: str) -> Tomador | None:
        """Quem pediu nota da última vez que esta placa saiu (preenche o cadastro automaticamente)."""
        return self._tomadores.buscar_por_placa(somente_placa(placa)) if self._tomadores else None

    def nota_do_ticket(self, ticket_id: int) -> NotaFiscal | None:
        return self._notas.buscar_por_ticket(ticket_id)

    def listar(self, ator: Usuario, inicio, fim) -> list[NotaFiscal]:
        exigir(ator, Permissao.OPERAR_CAIXA)
        return self._notas.listar_no_periodo(datetime.combine(inicio, time.min),
                                             datetime.combine(fim + timedelta(days=1), time.min))

    def emitir(self, ator: Usuario, ticket_id: int, tomador: Tomador) -> NotaFiscal:
        """Emite a nota do ticket já finalizado e pago. Se o provedor falhar, a nota fica PENDENTE (pode reenviar)."""
        exigir(ator, Permissao.OPERAR_ESTACIONAMENTO)
        fiscal = self._config.config_fiscal()
        if not fiscal.emissao_habilitada:
            raise ErroDeRegra("A emissão de nota fiscal está desligada em Configurações › Fiscal.")
        ticket = self._tickets.buscar_por_id(ticket_id)
        if ticket is None:
            raise NaoEncontrado("Ticket não encontrado.")
        if ticket.aberto or not ticket.valor or ticket.valor <= 0:
            raise ErroDeRegra("A nota fiscal só pode ser emitida para uma saída com valor cobrado.")
        if self._notas.buscar_por_ticket(ticket_id):
            raise ErroDeRegra("Este ticket já possui nota fiscal.")
        tomador = validar_tomador(tomador)
        nota = NotaFiscal(
            ticket_id=ticket_id, tomador=tomador, valor=ticket.valor, descricao=fiscal.descricao_servico,
            emitida_em=self._relogio.agora(), ambiente=fiscal.ambiente, provedor=fiscal.provedor,
            usuario_id=ator.id)
        nota = self._processar(nota, fiscal)
        if self._tomadores:                       # lembra do cliente e da placa para as próximas vezes
            self._tomadores.salvar(tomador)
            self._tomadores.vincular_placa(somente_placa(ticket.placa), tomador.documento)
        return nota

    def reenviar(self, ator: Usuario, nota_id_ticket: int) -> NotaFiscal:
        exigir(ator, Permissao.OPERAR_ESTACIONAMENTO)
        nota = self._notas.buscar_por_ticket(nota_id_ticket)
        if nota is None or nota.status != "PENDENTE":
            raise ErroDeRegra("Não há nota pendente para este ticket.")
        return self._processar(nota, self._config.config_fiscal())

    def _processar(self, nota: NotaFiscal, fiscal) -> NotaFiscal:
        with self._transacao():
            try:
                res = self._emissor.emitir(nota, fiscal, self._config.dados_estacionamento(),
                                           self._notas.proximo_numero(nota.serie, nota.ambiente))
                nota.numero, nota.serie, nota.codigo_verificacao = res.numero, res.serie, res.codigo_verificacao
                nota.status, nota.erro = "EMITIDA", ""
            except Exception as erro:  # noqa: BLE001 - falha do provedor: guarda como pendente
                nota.status, nota.erro = "PENDENTE", str(erro)[:200]
            return self._notas.salvar(nota)
