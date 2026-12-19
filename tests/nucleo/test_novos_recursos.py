"""Recursos da rodada 3: CPF/telefone, troco, cartão, Pix, primeira hora, nota fiscal, recibos e logo."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from estacionamento.infraestrutura.pagamentos import crc16_ccitt, montar_br_code
from estacionamento.nucleo.entidades import (
    DetalhesPagamento, FormaPagamento, TabelaPrecos, Tomador, TipoCliente,
)
from estacionamento.nucleo.excecoes import ErroDeDominio, ErroDeValidacao
from estacionamento.nucleo.regras.cobranca import calcular_horista
from estacionamento.nucleo.regras.pagamento import conferir_recebimento
from estacionamento.nucleo.regras.validacao import (
    avisos_data_nascimento, caixa_alta, formatar_cpf, formatar_telefone, validar_cnpj, validar_cpf,
)
from estacionamento.nucleo.servicos.clientes import FormularioCliente, FormularioVeiculo

CPF_OK = "529.982.247-25"


# ------------------------------------------------------------------ validações
def test_cpf_valido_e_invalido():
    assert validar_cpf(CPF_OK) == "52998224725"
    assert formatar_cpf("52998224725") == CPF_OK
    for ruim in ("111.111.111-11", "529.982.247-24", "123"):
        with pytest.raises(ErroDeValidacao):
            validar_cpf(ruim, obrigatorio=True)


def test_cnpj_valido():
    assert validar_cnpj("11.222.333/0001-81") == "11222333000181"
    with pytest.raises(ErroDeValidacao):
        validar_cnpj("11.222.333/0001-80", obrigatorio=True)


def test_telefone_celular_e_fixo():
    assert formatar_telefone("31999791000") == "(31) 9 9979-1000"
    assert formatar_telefone("3133334444") == "(31) 3333-4444"


def test_caixa_alta_e_avisos_de_nascimento():
    assert caixa_alta("joão da silva") == "JOÃO DA SILVA"
    hoje = date(2026, 12, 19)
    assert avisos_data_nascimento(date(1990, 5, 1), hoje) == []
    assert avisos_data_nascimento(date(1900, 1, 1), hoje)          # muito antiga
    assert avisos_data_nascimento(date(2026, 1, 1), hoje)          # muito recente


# --------------------------------------------------------------------- cliente
def test_cliente_em_caixa_alta_com_cpf_e_email_minusculo(ctx, admin):
    c = ctx.clientes.cadastrar(admin, FormularioCliente(
        nome="maria souza", cpf=CPF_OK, email="Maria@Exemplo.COM", telefone="(31) 99979-1000",
        veiculos=[FormularioVeiculo("abc1d23", "civic", "preto")]))
    assert c.nome == "MARIA SOUZA" and c.cpf == "52998224725"
    assert c.email == "maria@exemplo.com"
    assert c.veiculos[0].modelo == "CIVIC" and c.veiculos[0].cor == "PRETO"


def test_cpf_duplicado_e_invalido(ctx, admin):
    ctx.clientes.cadastrar(admin, FormularioCliente(nome="A", cpf=CPF_OK, veiculos=[FormularioVeiculo("AAA1A11")]))
    with pytest.raises(ErroDeDominio):
        ctx.clientes.cadastrar(admin, FormularioCliente(nome="B", cpf=CPF_OK, veiculos=[FormularioVeiculo("BBB2B22")]))
    with pytest.raises(ErroDeValidacao):
        ctx.clientes.cadastrar(admin, FormularioCliente(nome="C", cpf="111.111.111-11", veiculos=[FormularioVeiculo("CCC3C33")]))


def test_email_invalido(ctx, admin):
    with pytest.raises(ErroDeValidacao):
        ctx.clientes.cadastrar(admin, FormularioCliente(nome="D", email="sem-arroba", veiculos=[FormularioVeiculo("DDD4D44")]))


# ------------------------------------------------------------ primeira hora
def test_tolerancia_zero_cobra_primeira_hora_desde_a_entrada(tabela):
    t = TabelaPrecos(tabela.primeira_hora, tabela.hora_adicional, 0, tabela.diaria, tabela.mensalidade)
    assert calcular_horista(timedelta(seconds=5), t).valor == Decimal("8.00")
    assert calcular_horista(timedelta(minutes=61), t).valor == Decimal("13.00")


def test_tolerancia_positiva_nao_da_periodo_gratis(tabela):
    assert calcular_horista(timedelta(minutes=5), tabela).valor == Decimal("8.00")


# --------------------------------------------------------------- pagamentos
def test_dinheiro_calcula_troco_e_recusa_valor_menor():
    recebido, troco, _, _ = conferir_recebimento(
        FormaPagamento.DINHEIRO, Decimal("13.00"), DetalhesPagamento(valor_recebido=Decimal("20")))
    assert (recebido, troco) == (Decimal("20.00"), Decimal("7.00"))
    with pytest.raises(ErroDeValidacao):
        conferir_recebimento(FormaPagamento.DINHEIRO, Decimal("13.00"), DetalhesPagamento(valor_recebido=Decimal("10")))


def test_cartao_exige_autorizacao_e_valor_igual():
    with pytest.raises(ErroDeValidacao):
        conferir_recebimento(FormaPagamento.CARTAO_CREDITO, Decimal("10"), DetalhesPagamento())
    with pytest.raises(ErroDeValidacao):
        conferir_recebimento(FormaPagamento.CARTAO_DEBITO, Decimal("10"),
                             DetalhesPagamento(autorizacao="123456", valor_recebido=Decimal("9")))
    _, troco, auth, _ = conferir_recebimento(FormaPagamento.CARTAO_DEBITO, Decimal("10"),
                                             DetalhesPagamento(autorizacao="ab-1234"))
    assert troco is None and auth == "AB1234"


def test_br_code_pix_tem_crc_correto(ctx):
    cob = ctx.pagamentos.criar_cobranca_pix(Decimal("12.50"), "teste")
    codigo = cob.copia_e_cola
    assert codigo.startswith("000201") and "br.gov.bcb.pix" in codigo and "540512.50" in codigo
    assert codigo[-4:] == crc16_ccitt(codigo[:-4])
    assert crc16_ccitt("123456789") == "29B1"            # vetor padrão do CRC16-CCITT-FALSE
    assert montar_br_code("a@b.com", Decimal("1"), "Loja", "BH", "TX1").startswith("000201")


def test_saida_em_dinheiro_grava_recebido_e_troco(ctx, admin, relogio):
    ctx.caixa.abrir(admin, Decimal("0"))
    ctx.estacionamento.registrar_entrada(admin, "ABC1D23", TipoCliente.HORISTA)
    relogio.momento += timedelta(minutes=30)
    prev = ctx.estacionamento.registrar_saida(admin, "ABC1D23", FormaPagamento.DINHEIRO,
                                              detalhes=DetalhesPagamento(valor_recebido=Decimal("50")))
    assert prev.cobranca.valor == Decimal("8.00")
    recibo = ctx.impressao.recibo_de_saida(prev.ticket, prev.cobranca, FormaPagamento.DINHEIRO, None, "ANA OPERADORA",
                                           Decimal("50"), Decimal("42"), "", None)
    texto = "\n".join(str(l) for l in recibo.linhas)
    assert "ANA OPERADORA" in texto and "42,00" in texto


# ------------------------------------------------------------------ nota fiscal
def _tomador(**extra):
    base = dict(nome="empresa teste ltda", documento="11.222.333/0001-81", email="Fiscal@Empresa.com",
                cep="30130-000", logradouro="av afonso pena", numero="1500", bairro="centro",
                cidade="belo horizonte", uf="mg")
    base.update(extra)
    return Tomador(**base)


def test_tomador_normalizado_em_caixa_alta(ctx):
    t = ctx.notas.validar_tomador(_tomador())
    assert t.nome == "EMPRESA TESTE LTDA" and t.documento == "11222333000181" and t.uf == "MG"
    assert t.email == "fiscal@empresa.com" and t.tipo == "PJ"


@pytest.mark.parametrize("campo,valor", [("documento", "123"), ("uf", "XX"), ("email", "x"), ("cep", "123"),
                                          ("numero", "")])
def test_tomador_invalido(ctx, campo, valor):
    with pytest.raises(ErroDeValidacao):
        ctx.notas.validar_tomador(_tomador(**{campo: valor}))


def test_emitir_nota_uma_vez_por_ticket(ctx, admin, relogio):
    ctx.caixa.abrir(admin, Decimal("0"))
    ctx.estacionamento.registrar_entrada(admin, "NFE1A11", TipoCliente.HORISTA)
    relogio.momento += timedelta(hours=2)
    prev = ctx.estacionamento.registrar_saida(admin, "NFE1A11", FormaPagamento.PIX)
    nota = ctx.notas.emitir(admin, prev.ticket.id, _tomador())
    assert nota.status == "EMITIDA" and nota.numero >= 1 and nota.valor == prev.cobranca.valor
    with pytest.raises(ErroDeDominio):
        ctx.notas.emitir(admin, prev.ticket.id, _tomador())
    assert ctx.notas.nota_do_ticket(prev.ticket.id).numero == nota.numero
    recibo_nota = ctx.impressao.recibo_da_nota(nota, "NFE1A11")
    assert "SIMULA" in "\n".join(str(l) for l in recibo_nota.linhas).upper()


# ------------------------------------------------------------- logo e migração
def test_salvar_logo_gera_png(tmp_path):
    from PIL import Image
    from estacionamento.infraestrutura.impressao import logo_escpos, salvar_logo
    origem = tmp_path / "x.jpg"
    Image.new("RGB", (800, 400), (200, 30, 30)).save(origem)
    nome = salvar_logo(origem, tmp_path)
    assert (tmp_path / nome).exists()
    with Image.open(tmp_path / nome) as img:
        assert img.width <= 360 and img.height <= 160
    assert b"\x1d\x76\x30" in logo_escpos(str(tmp_path / nome), 48)


def test_migracao_3_para_4_preserva_dados(tmp_path):
    import sqlite3
    from estacionamento.composicao import criar_contexto
    from estacionamento.infraestrutura.banco.esquema import VERSAO_ESQUEMA
    caminho = tmp_path / "m.db"
    ctx = criar_contexto(caminho)
    ctx.banco.fechar()
    con = sqlite3.connect(caminho)
    assert con.execute("PRAGMA user_version").fetchone()[0] == VERSAO_ESQUEMA
    tabelas = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
    assert "notas_fiscais" in tabelas
    con.close()


# ------------------------------------------------------------- backup ao fechar
def test_backup_automatico_ao_fechar_com_progresso_e_retencao(ctx):
    marcas = []
    destino = ctx.backup.gerar_ao_fechar(lambda f, m: marcas.append((f, m)))
    assert destino.exists() and destino.name.startswith("backup_fechamento_")
    fracoes = [f for f, _ in marcas]
    assert fracoes[0] == 0.0 and fracoes[-1] == 1.0 and fracoes == sorted(fracoes)
    assert ctx.banco.verificar(destino)
    for n in range(4):                                   # retenção: mantém só os mais recentes
        antigo = destino.parent / f"backup_fechamento_2020010{n}_000000.db"
        antigo.write_bytes(b"x")
    ctx.backup.gerar_ao_fechar(manter=2)
    assert len(list(destino.parent.glob("backup_fechamento_*.db"))) == 2


# ------------------------------------------------ tomador salvo e segunda via
def _saida_com_nota(ctx, admin, relogio, placa="SVA1A11", **tom):
    ctx.estacionamento.registrar_entrada(admin, placa, TipoCliente.HORISTA)
    relogio.momento += timedelta(hours=2)
    prev = ctx.estacionamento.registrar_saida(admin, placa, FormaPagamento.DINHEIRO,
                                              detalhes=DetalhesPagamento(valor_recebido=Decimal("50")))
    return prev, ctx.notas.emitir(admin, prev.ticket.id, _tomador(**tom))


def test_tomador_fica_salvo_e_volta_pela_placa(ctx, admin, relogio):
    ctx.caixa.abrir(admin, Decimal("0"))
    assert ctx.notas.tomador_da_placa("SVA-1A11") is None
    _saida_com_nota(ctx, admin, relogio)
    t = ctx.notas.tomador_da_placa("SVA1A11")
    assert t is not None and t.documento == "11222333000181" and t.logradouro == "AV AFONSO PENA"
    assert ctx.notas.tomador_da_placa("sva-1a11").nome == "EMPRESA TESTE LTDA"       # com hífen/minúsculas
    assert [x.nome for x in ctx.notas.buscar_tomadores("teste")] == ["EMPRESA TESTE LTDA"]
    assert ctx.notas.buscar_tomadores("11.222.333")[0].documento == "11222333000181"
    assert ctx.notas.buscar_tomadores("SVA1A11")                                      # busca pela placa vinculada
    assert ctx.notas.buscar_tomadores("zzz") == []


def test_mesmo_cpf_cnpj_atualiza_sem_duplicar(ctx, admin, relogio):
    ctx.caixa.abrir(admin, Decimal("0"))
    _saida_com_nota(ctx, admin, relogio, "SVB1B22")
    _saida_com_nota(ctx, admin, relogio, "SVC1C33", numero="999")
    lista = ctx.notas.buscar_tomadores("")
    assert len(lista) == 1 and lista[0].numero == "999"
    assert ctx.notas.tomador_da_placa("SVB1B22").numero == "999"                    # mesmo cadastro vinculado às duas placas


def test_segunda_via_busca_por_nome_ou_placa_e_remonta_recibos(ctx, admin, relogio):
    ctx.caixa.abrir(admin, Decimal("0"))
    c = ctx.clientes.cadastrar(admin, FormularioCliente(nome="Joana Souza", veiculos=[FormularioVeiculo("JOA1A11")]))
    ctx.estacionamento.registrar_entrada(admin, "JOA1A11", TipoCliente.HORISTA)
    relogio.momento += timedelta(hours=1, minutes=30)
    ctx.estacionamento.registrar_saida(admin, "JOA1A11", FormaPagamento.DINHEIRO,
                                       detalhes=DetalhesPagamento(valor_recebido=Decimal("100")))
    prev, nota = _saida_com_nota(ctx, admin, relogio, "OUT1A11")
    assert [v.placa for v in ctx.segunda_via.buscar(admin, "joana")] == ["JOA1A11"]          # nome sem acento/caixa
    assert [v.placa for v in ctx.segunda_via.buscar(admin, "joa-1a11")] == ["JOA1A11"]
    assert len(ctx.segunda_via.buscar(admin, "")) == 2
    venda = ctx.segunda_via.buscar(admin, "JOA1A11")[0]
    texto = "\n".join(str(l) for l in ctx.segunda_via.recibo(admin, venda).linhas)
    assert "2ª VIA" in texto and "Reimpresso em" in texto and "JOANA SOUZA" in texto.upper()
    outra = ctx.segunda_via.buscar(admin, "OUT1A11")[0]
    assert outra.nota_numero == f"nº {nota.numero}"
    n, recibo_nota = ctx.segunda_via.nota(admin, outra)
    assert n.numero == nota.numero
    with pytest.raises(ErroDeDominio):
        ctx.segunda_via.nota(admin, venda)                                                  # sem nota emitida
    assert c.id and prev.ticket.id


def test_migracao_4_para_5_aproveita_notas_antigas(tmp_path):
    import sqlite3
    from estacionamento.composicao import criar_contexto
    caminho = tmp_path / "m.db"
    ctx = criar_contexto(caminho)
    admin = ctx.autenticacao.entrar("admin", "admin123")
    ctx.caixa.abrir(admin, Decimal("0"))
    ctx.estacionamento.registrar_entrada(admin, "MIG1A11", TipoCliente.HORISTA)
    prev = ctx.estacionamento.registrar_saida(admin, "MIG1A11", FormaPagamento.PIX)
    ctx.notas.emitir(admin, prev.ticket.id, _tomador())
    ctx.banco.fechar()
    con = sqlite3.connect(caminho)                       # volta o banco ao estado da v4 (sem as tabelas novas)
    con.executescript("DROP TABLE tomador_placas; DROP TABLE tomadores; PRAGMA user_version = 4;")
    con.close()
    ctx2 = criar_contexto(caminho)
    assert ctx2.notas.tomador_da_placa("MIG1A11").documento == "11222333000181"
    assert len(ctx2.notas.buscar_tomadores("")) == 1
    ctx2.banco.fechar()
