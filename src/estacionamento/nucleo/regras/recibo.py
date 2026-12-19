"""Recibos (entrada, saída e mensalidade) e código do ticket.

O núcleo só descreve o recibo (linhas + estilos). Quem desenha é a infraestrutura
(texto, ESC/POS) ou a interface (prévia na tela).
"""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from ..entidades import (
    Cliente, ConfigFiscal, DadosEstacionamento, FormaPagamento, NotaFiscal, Pagamento, TabelaPrecos, Ticket,
)
from .cobranca import Cobranca
from .formato import (
    data as fmt_data, data_hora_segundos, moeda, percentual, permanencia_hms,
)
from .validacao import formatar_documento, formatar_placa

# estilos: normal, centro, negrito, titulo, placa, separador, par (rótulo à esquerda, valor à direita)


@dataclass(frozen=True)
class LinhaRecibo:
    texto: str = ""
    estilo: str = "normal"
    valor: str = ""          # usado só no estilo "par"


@dataclass(frozen=True)
class Recibo:
    linhas: tuple[LinhaRecibo, ...]
    qr: str | None = None
    codigo_barras: str | None = None
    logo: str | None = None          # arquivo da logo (a infraestrutura/interface resolve o caminho)


# --------------------------------------------------------- código do ticket
_PADRAO_CODIGO = re.compile(r"^EST(\d{1,9})$")


def codigo_do_ticket(ticket_id: int) -> str:
    """Texto do QR Code / código de barras: EST0000123."""
    return f"EST{ticket_id:07d}"


def interpretar_codigo(texto: str) -> int | None:
    """Devolve o id do ticket se o texto for um código EST..., senão None (ex.: é uma placa)."""
    achado = _PADRAO_CODIGO.match((texto or "").strip().upper())
    return int(achado.group(1)) if achado else None


# ----------------------------------------------------------------- builders
def _cabecalho(dados: DadosEstacionamento) -> list[LinhaRecibo]:
    linhas = [LinhaRecibo(dados.nome.upper(), "titulo")]
    if dados.cnpj:
        linhas.append(LinhaRecibo(f"CNPJ {dados.cnpj}", "centro"))
    if dados.endereco:
        linhas.append(LinhaRecibo(dados.endereco, "centro"))
    if dados.telefone:
        linhas.append(LinhaRecibo(f"Tel. {dados.telefone}", "centro"))
    linhas.append(LinhaRecibo(estilo="separador"))
    return linhas


def _com_logo(recibo: "Recibo", dados: DadosEstacionamento) -> "Recibo":
    from dataclasses import replace
    return replace(recibo, logo=dados.logo or None)


def _placa(ticket_placa: str) -> LinhaRecibo:
    return LinhaRecibo(formatar_placa(ticket_placa), "placa")


def recibo_entrada(dados: DadosEstacionamento, tabela: TabelaPrecos, ticket: Ticket,
                   cliente: Cliente | None = None, operador: str = "") -> Recibo:
    codigo = codigo_do_ticket(ticket.id or 0)
    linhas = _cabecalho(dados)
    linhas += [
        LinhaRecibo("COMPROVANTE DE ENTRADA", "negrito"),
        _placa(ticket.placa),
        LinhaRecibo("Entrada", "par", data_hora_segundos(ticket.entrada)),
        LinhaRecibo("Serviço", "par", ticket.tipo_cliente.rotulo),
    ]
    if ticket.modelo or ticket.cor:
        linhas.append(LinhaRecibo("Veículo", "par", f"{ticket.modelo} {ticket.cor}".strip()))
    if cliente:
        linhas.append(LinhaRecibo("Cliente", "par", cliente.nome))
    if operador:
        linhas.append(LinhaRecibo("Operador", "par", operador))
    linhas += [LinhaRecibo("Ticket", "par", codigo), LinhaRecibo(estilo="separador")]
    if dados.horario_funcionamento:
        linhas.append(LinhaRecibo(f"Funcionamento: {dados.horario_funcionamento}"))
    linhas += [
        LinhaRecibo(f"1ª hora {moeda(tabela.primeira_hora)} | adicional {moeda(tabela.hora_adicional)}"),
        LinhaRecibo(f"Diária {moeda(tabela.diaria)} | tolerância {tabela.tolerancia_minutos} min"),
    ]
    regras = [r.strip() for r in dados.regras.splitlines() if r.strip()]
    if regras:
        linhas.append(LinhaRecibo(estilo="separador"))
        linhas += [LinhaRecibo(f"- {r}") for r in regras]
    contato = " | ".join(x for x in (dados.telefone, dados.email) if x)
    if contato:
        linhas += [LinhaRecibo(estilo="separador"), LinhaRecibo(f"Contato: {contato}", "centro")]
    linhas += [LinhaRecibo("Guarde este comprovante", "centro"), LinhaRecibo(codigo, "centro")]
    return _com_logo(Recibo(tuple(linhas), qr=codigo, codigo_barras=codigo), dados)


def _linhas_pagamento(forma, valor, recebido, troco, autorizacao) -> list[LinhaRecibo]:
    linhas = [LinhaRecibo("Pagamento", "par", forma.rotulo)]
    if forma is FormaPagamento.DINHEIRO and recebido is not None:
        linhas += [LinhaRecibo("Valor recebido", "par", moeda(recebido)), LinhaRecibo("Troco", "par", moeda(troco or 0))]
    if autorizacao:
        linhas.append(LinhaRecibo("Autorização", "par", autorizacao))
    return linhas


def recibo_saida(dados: DadosEstacionamento, ticket: Ticket, cobranca: Cobranca,
                 forma: FormaPagamento | None, cliente: Cliente | None = None, operador: str = "",
                 recebido=None, troco=None, autorizacao: str = "", nota: NotaFiscal | None = None,
                 segunda_via_em: datetime | None = None) -> Recibo:
    assert ticket.saida is not None
    linhas = _cabecalho(dados)
    linhas += [
        LinhaRecibo("COMPROVANTE DE SAÍDA", "negrito"),
        *_marca_segunda_via(segunda_via_em),
        _placa(ticket.placa),
        LinhaRecibo("Entrada", "par", data_hora_segundos(ticket.entrada)),
        LinhaRecibo("Saída", "par", data_hora_segundos(ticket.saida)),
        LinhaRecibo("Tempo total", "par", permanencia_hms(ticket.saida - ticket.entrada)),
        LinhaRecibo("Serviço", "par", ticket.tipo_cliente.rotulo),
    ]
    if cliente:
        linhas.append(LinhaRecibo("Cliente", "par", cliente.nome))
    linhas += [LinhaRecibo(estilo="separador"), LinhaRecibo(cobranca.descricao)]
    if cobranca.desconto > 0:
        linhas += [
            LinhaRecibo("Valor", "par", moeda(cobranca.valor_bruto)),
            LinhaRecibo(f"Desconto {percentual(cobranca.desconto_percentual)}", "par", f"- {moeda(cobranca.desconto)}"),
        ]
    linhas.append(LinhaRecibo("TOTAL", "par_negrito", moeda(cobranca.valor)))
    if forma is not None and cobranca.valor > 0:
        linhas += _linhas_pagamento(forma, cobranca.valor, recebido, troco, autorizacao)
    if operador:
        linhas.append(LinhaRecibo("Operador", "par", operador))
    linhas.append(LinhaRecibo("Ticket", "par", codigo_do_ticket(ticket.id or 0)))
    if nota is not None and nota.status == "EMITIDA":
        linhas.append(LinhaRecibo("Nota fiscal", "par", f"nº {nota.numero}"))
    elif nota is not None:
        linhas.append(LinhaRecibo("Nota fiscal", "par", "PENDENTE"))
    linhas += [LinhaRecibo(estilo="separador"), LinhaRecibo("Obrigado pela preferência!", "centro")]
    if segunda_via_em:
        linhas.append(LinhaRecibo(f"Reimpresso em {data_hora_segundos(segunda_via_em)}", "centro"))
    if dados.telefone:
        linhas.append(LinhaRecibo(f"Tel. {dados.telefone}", "centro"))
    return _com_logo(Recibo(tuple(linhas)), dados)


def _marca_segunda_via(momento: datetime | None) -> list[LinhaRecibo]:
    return [LinhaRecibo("*** 2ª VIA ***", "titulo")] if momento else []


def recibo_mensalidade(dados: DadosEstacionamento, cliente: Cliente, pagamento: Pagamento,
                       vencimento_pago: date | None, valor_bruto, desconto_percentual, desconto, operador: str = "",
                       segunda_via_em: datetime | None = None) -> Recibo:
    linhas = _cabecalho(dados)
    linhas += [
        LinhaRecibo("COMPROVANTE DE MENSALIDADE", "negrito"),
        *_marca_segunda_via(segunda_via_em),
        LinhaRecibo("Cliente", "par", cliente.nome),
        LinhaRecibo("Placas", "par", ", ".join(formatar_placa(p) for p in cliente.placas) or "—"),
        LinhaRecibo("Plano", "par", cliente.plano_mensal.plano if cliente.plano_mensal else "—"),
        *([LinhaRecibo("Vencimento pago", "par", fmt_data(vencimento_pago))] if vencimento_pago else []),
        LinhaRecibo("Data do pagamento", "par", data_hora_segundos(pagamento.data_hora)),
        LinhaRecibo(estilo="separador"),
    ]
    if desconto > 0:
        linhas += [
            LinhaRecibo("Mensalidade", "par", moeda(valor_bruto)),
            LinhaRecibo(f"Desconto {percentual(desconto_percentual)}", "par", f"- {moeda(desconto)}"),
        ]
    linhas += [
        LinhaRecibo("TOTAL PAGO", "par_negrito", moeda(pagamento.valor)),
        *_linhas_pagamento(pagamento.forma, pagamento.valor, pagamento.valor_recebido, pagamento.troco,
                           pagamento.autorizacao),
    ]
    if operador:
        linhas.append(LinhaRecibo("Operador", "par", operador))
    linhas += [LinhaRecibo(estilo="separador"), LinhaRecibo("Obrigado pela preferência!", "centro")]
    if segunda_via_em:
        linhas.append(LinhaRecibo(f"Reimpresso em {data_hora_segundos(segunda_via_em)}", "centro"))
    return _com_logo(Recibo(tuple(linhas)), dados)


def recibo_nota_fiscal(dados: DadosEstacionamento, fiscal: ConfigFiscal, nota: NotaFiscal, placa: str = "") -> Recibo:
    """Comprovante da nota fiscal de serviço (espelho; em homologação aparece como sem valor fiscal)."""
    t = nota.tomador
    linhas = _cabecalho(dados) + [LinhaRecibo("NOTA FISCAL DE SERVIÇO ELETRÔNICA", "negrito")]
    if nota.ambiente != "PRODUCAO" or nota.provedor == "SIMULADO":
        linhas.append(LinhaRecibo("*** SIMULAÇÃO - SEM VALOR FISCAL ***", "centro"))
    linhas += [
        LinhaRecibo("Número", "par", f"{nota.numero or '-'} / série {nota.serie}"),
        LinhaRecibo("Emissão", "par", data_hora_segundos(nota.emitida_em)),
        LinhaRecibo("Cód. verificação", "par", nota.codigo_verificacao or "-"),
        LinhaRecibo(estilo="separador"),
        LinhaRecibo("TOMADOR", "negrito"),
        LinhaRecibo(t.nome),
        LinhaRecibo("CPF/CNPJ", "par", formatar_documento(t.documento)),
        LinhaRecibo(f"{t.logradouro}, {t.numero} {t.complemento}".strip()),
        LinhaRecibo(f"{t.bairro} - {t.cidade}/{t.uf}"),
        LinhaRecibo(estilo="separador"),
        LinhaRecibo(f"{fiscal.codigo_servico} - {nota.descricao}"),
    ]
    if placa:
        linhas.append(LinhaRecibo("Placa", "par", formatar_placa(placa)))
    iss = (nota.valor * fiscal.aliquota_iss / 100).quantize(Decimal("0.01"))
    linhas += [
        LinhaRecibo("Alíquota ISS", "par", percentual(fiscal.aliquota_iss)),
        LinhaRecibo("ISS", "par", moeda(iss)),
        LinhaRecibo("VALOR TOTAL", "par_negrito", moeda(nota.valor)),
        LinhaRecibo(estilo="separador"),
        LinhaRecibo(f"Ambiente: {nota.ambiente.title()} | Provedor: {nota.provedor.title()}", "centro"),
    ]
    return _com_logo(Recibo(tuple(linhas)), dados)


def recibo_teste(dados: DadosEstacionamento) -> Recibo:
    linhas = _cabecalho(dados) + [
        LinhaRecibo("TESTE DE IMPRESSÃO", "negrito"),
        LinhaRecibo("ABC-1D23", "placa"),
        LinhaRecibo("Entrada", "par", data_hora_segundos(datetime.now())),
        LinhaRecibo("Se você leu isto, a impressora está configurada.", "centro"),
    ]
    return _com_logo(Recibo(tuple(linhas), qr="EST0000000", codigo_barras="EST0000000"), dados)


# ---------------------------------------------------------------- texto puro
def renderizar_texto(recibo: Recibo, colunas: int = 32) -> str:
    """Versão em texto simples (modo arquivo/Windows e base da prévia)."""
    saida: list[str] = []
    for l in recibo.linhas:
        if l.estilo == "separador":
            saida.append("-" * colunas)
        elif l.estilo in ("par", "par_negrito"):
            rotulo, valor = l.texto, l.valor
            if len(rotulo) + len(valor) + 1 <= colunas:
                saida.append(rotulo + " " * (colunas - len(rotulo) - len(valor)) + valor)
            else:
                saida += textwrap.wrap(f"{rotulo}: {valor}", colunas)
        elif l.estilo in ("centro", "titulo", "negrito", "placa"):
            saida += [x.center(colunas).rstrip() for x in (textwrap.wrap(l.texto, colunas) or [""])]
        else:
            saida += textwrap.wrap(l.texto, colunas) or [""]
    if recibo.qr:
        saida += ["", f"[QR] {recibo.qr}".center(colunas).rstrip()]
    return "\n".join(saida) + "\n"
