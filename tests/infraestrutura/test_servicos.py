"""Testes de integração: serviços do núcleo + repositórios SQLite em memória."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from estacionamento.nucleo.entidades import (
    DetalhesPagamento,
    ConfigDescontos, Configuracao, FormaPagamento, Perfil, RegraDesconto, TabelaPrecos, TipoCliente,
)
from estacionamento.nucleo.excecoes import (
    AcessoNegado, AutenticacaoInvalida, ErroDeRegra, ErroDeValidacao, NaoEncontrado,
)
from estacionamento.nucleo.servicos.caixa import SituacaoCaixa
from estacionamento.nucleo.servicos.clientes import FormularioVeiculo
from conftest import formulario

D = Decimal
H, Dz, M = TipoCliente.HORISTA, TipoCliente.DIARISTA, TipoCliente.MENSALISTA


def abrir(ctx, usuario, troco="100"):
    return ctx.caixa.abrir(usuario, D(troco))


# -------------------------------------------------------------------- login
def test_primeira_execucao_cria_admin_com_senha_provisoria(ctx):
    admin = ctx.autenticacao.entrar("admin", "admin123")
    assert admin.perfil is Perfil.ADMINISTRADOR and admin.deve_trocar_senha
    assert "admin123" not in admin.senha_hash


def test_login_invalido(ctx):
    with pytest.raises(AutenticacaoInvalida):
        ctx.autenticacao.entrar("admin", "errada")
    with pytest.raises(AutenticacaoInvalida):
        ctx.autenticacao.entrar("fantasma", "qualquer")


def test_trocar_senha(ctx, admin):
    ctx.autenticacao.alterar_propria_senha(admin, "admin123", "nova-senha")
    assert not ctx.autenticacao.entrar("admin", "nova-senha").deve_trocar_senha


def test_usuario_comum_nao_acessa_area_do_administrador(ctx, operador):
    assert operador.perfil.rotulo == "Usuário comum"
    with pytest.raises(AcessoNegado):
        ctx.autenticacao.criar(operador, "x1234", "X", "senha123", Perfil.OPERADOR)
    with pytest.raises(AcessoNegado):
        ctx.configuracao.atualizar_configuracao(operador, Configuracao(total_vagas=5))
    with pytest.raises(AcessoNegado):
        ctx.configuracao.atualizar_tabela_precos(operador, ctx.configuracao.tabela_precos())
    with pytest.raises(AcessoNegado):
        ctx.configuracao.atualizar_config_descontos(operador, ConfigDescontos())
    with pytest.raises(AcessoNegado):
        ctx.backup.gerar(operador)
    with pytest.raises(AcessoNegado):
        ctx.relatorios.faturamento(operador, date(2026, 12, 1), date(2026, 12, 18))
    # mas pode ler as configurações que precisa para trabalhar
    assert ctx.configuracao.tabela_precos().primeira_hora == D("8.00")


def test_nao_desativa_ultimo_administrador(ctx, admin):
    with pytest.raises(ErroDeRegra):
        ctx.autenticacao.definir_ativo(admin, "admin", False)


# ------------------------------------------------------------------- caixa
def test_caixa_obrigatorio_no_login_e_aberto_de_outro_dia(ctx, operador, relogio):
    situacao, caixa = ctx.caixa.situacao_para_login(operador)
    assert situacao is SituacaoCaixa.FECHADO and caixa is None
    abrir(ctx, operador)
    assert ctx.caixa.situacao_para_login(operador)[0] is SituacaoCaixa.ABERTO_HOJE
    relogio.momento += timedelta(days=1)
    assert ctx.caixa.situacao_para_login(operador)[0] is SituacaoCaixa.ABERTO_DE_OUTRO_DIA


def test_cada_usuario_tem_o_seu_caixa(ctx, admin, operador):
    abrir(ctx, operador, "50")
    abrir(ctx, admin, "200")                       # não conflita com o da Maria
    with pytest.raises(ErroDeRegra, match="já tem um caixa aberto"):
        abrir(ctx, operador)
    assert ctx.caixa.caixa_do_usuario(operador).valor_abertura == D("50.00")
    assert ctx.caixa.caixa_do_usuario(admin).valor_abertura == D("200.00")


def test_pagamento_vai_para_o_caixa_de_quem_recebeu(ctx, admin, operador, relogio):
    abrir(ctx, operador)
    abrir(ctx, admin)
    ctx.estacionamento.registrar_entrada(operador, "AAA1111", H)
    relogio.momento += timedelta(hours=1, minutes=30)
    ctx.estacionamento.registrar_saida(admin, "AAA1111", FormaPagamento.PIX)    # admin recebeu
    assert ctx.caixa.resumo_do_usuario(admin).total_recebido == D("13.00")
    assert ctx.caixa.resumo_do_usuario(operador).total_recebido == D("0.00")


def test_fechar_caixa_registra_quem_fechou_e_confere_dinheiro(ctx, operador, admin):
    abrir(ctx, operador, "100")
    ctx.clientes.cadastrar(operador, formulario(placas=("AAA1111",)))
    ctx.estacionamento.registrar_entrada(operador, "AAA1111", Dz)
    ctx.estacionamento.registrar_saida(operador, "AAA1111", FormaPagamento.DINHEIRO)
    resumo = ctx.caixa.fechar(operador, D("140.00"))                 # esperado 100 + 45
    assert resumo.dinheiro_esperado == D("145.00") and resumo.diferenca == D("-5.00")
    assert resumo.caixa.fechado_por_id == operador.id
    with pytest.raises(ErroDeRegra, match="não tem caixa aberto"):
        ctx.caixa.fechar(operador, D("0"))


def test_somente_admin_fecha_caixa_de_outro_e_ve_todos(ctx, admin, operador):
    abrir(ctx, operador)
    caixa_id = ctx.caixa.caixa_do_usuario(operador).id
    abrir(ctx, admin)
    ctx.autenticacao.criar(admin, "joao", "João", "senha123", Perfil.OPERADOR)
    outro = ctx.autenticacao.entrar("joao", "senha123")
    with pytest.raises(AcessoNegado):
        ctx.caixa.fechar(outro, D("0"), caixa_id=caixa_id)
    assert len(ctx.caixa.listar_do_dia(admin)) == 2
    assert len(ctx.caixa.listar_do_dia(operador)) == 1               # só o dela
    resumo = ctx.caixa.fechar(admin, D("100"), caixa_id=caixa_id)
    assert resumo.caixa.usuario_id == operador.id and resumo.caixa.fechado_por_id == admin.id


# ------------------------------------------------------------ entrada/saída
def test_horista_so_com_placa_hora_automatica_e_pagamento(ctx, operador, relogio):
    abrir(ctx, operador)
    r = ctx.estacionamento.registrar_entrada(operador, "abc-1234")
    assert r.ticket.entrada == relogio.momento and r.ticket.tipo_cliente is H
    assert ctx.estacionamento.situacao_vagas().ocupadas == 1
    relogio.momento += timedelta(hours=2, minutes=11)                # 3 horas -> 8 + 2*5
    previsao = ctx.estacionamento.registrar_saida(operador, "ABC1234", FormaPagamento.PIX)
    assert previsao.cobranca.valor == D("18.00")
    assert ctx.estacionamento.situacao_vagas().ocupadas == 0
    assert ctx.caixa.resumo_do_usuario(operador).por_forma[FormaPagamento.PIX] == D("18.00")


def test_placa_invalida_e_duplicada(ctx, operador):
    with pytest.raises(ErroDeValidacao, match="inválida"):
        ctx.estacionamento.registrar_entrada(operador, "123")
    ctx.estacionamento.registrar_entrada(operador, "ABC1D23")
    with pytest.raises(ErroDeRegra, match="já está no pátio"):
        ctx.estacionamento.registrar_entrada(operador, "ABC1D23")


def test_horario_no_futuro_e_saida_antes_da_entrada(ctx, operador, relogio):
    with pytest.raises(ErroDeValidacao, match="futuro"):
        ctx.estacionamento.registrar_entrada(operador, "ABC1234", entrada=relogio.momento + timedelta(hours=1))
    ctx.estacionamento.registrar_entrada(operador, "ABC1234")
    with pytest.raises(ErroDeValidacao, match="anterior"):
        ctx.estacionamento.prever_saida("ABC1234", relogio.momento - timedelta(minutes=5))


def test_saida_exige_caixa_do_proprio_usuario_e_forma(ctx, operador, admin, relogio):
    ctx.estacionamento.registrar_entrada(operador, "ABC1234", H)
    relogio.momento += timedelta(hours=1)
    with pytest.raises(ErroDeRegra, match="Abra o seu caixa"):
        ctx.estacionamento.registrar_saida(operador, "ABC1234", FormaPagamento.DINHEIRO)
    abrir(ctx, admin)                                                # caixa de OUTRO usuário não vale
    with pytest.raises(ErroDeRegra, match="Abra o seu caixa"):
        ctx.estacionamento.registrar_saida(operador, "ABC1234", FormaPagamento.DINHEIRO)
    abrir(ctx, operador)
    with pytest.raises(ErroDeValidacao, match="forma de pagamento"):
        ctx.estacionamento.registrar_saida(operador, "ABC1234", None)
    assert ctx.estacionamento.situacao_vagas().ocupadas == 1         # nada gravado nas tentativas que falharam
    ctx.estacionamento.registrar_saida(operador, "ABC1234", FormaPagamento.DINHEIRO)


def test_horista_ja_deve_a_primeira_hora_desde_a_entrada(ctx, operador, relogio):
    ctx.estacionamento.registrar_entrada(operador, "ABC1234")
    assert ctx.estacionamento.prever_saida("ABC1234").cobranca.valor == D("8.00")      # recém-entrou: já deve
    relogio.momento += timedelta(minutes=8)
    with pytest.raises(ErroDeRegra, match="caixa"):
        ctx.estacionamento.registrar_saida(operador, "ABC1234", FormaPagamento.DINHEIRO)


def test_localizar_por_codigo_do_qr_ou_por_placa(ctx, operador):
    t = ctx.estacionamento.registrar_entrada(operador, "ABC1234").ticket
    from estacionamento.nucleo.regras.recibo import codigo_do_ticket
    codigo = codigo_do_ticket(t.id)
    assert ctx.estacionamento.localizar(codigo).id == t.id
    assert ctx.estacionamento.localizar(codigo.lower()).id == t.id
    assert ctx.estacionamento.localizar("abc-1234").id == t.id
    with pytest.raises(NaoEncontrado):
        ctx.estacionamento.localizar("EST9999999")
    with pytest.raises(NaoEncontrado):
        ctx.estacionamento.localizar("ZZZ9999")
    abrir(ctx, operador)
    ctx.estacionamento.registrar_saida(operador, codigo, FormaPagamento.DINHEIRO)
    with pytest.raises(ErroDeRegra, match="já teve a saída"):
        ctx.estacionamento.localizar(codigo)


def test_estacionamento_lotado_e_reducao_de_vagas(ctx, admin, operador):
    ctx.configuracao.atualizar_configuracao(admin, Configuracao(total_vagas=3))
    for placa in ("AAA1111", "BBB2222", "CCC3333"):
        ctx.estacionamento.registrar_entrada(operador, placa)
    with pytest.raises(ErroDeRegra, match="lotado"):
        ctx.estacionamento.registrar_entrada(operador, "DDD4444")
    with pytest.raises(ErroDeRegra, match="3 veículo"):
        ctx.configuracao.atualizar_configuracao(admin, Configuracao(total_vagas=2))

def test_tabela_de_precos_configuravel(ctx, admin, operador, relogio):
    ctx.configuracao.atualizar_tabela_precos(admin, TabelaPrecos(
        primeira_hora=D("20.00"), hora_adicional=D("10.00"), tolerancia_minutos=0,
        diaria=D("80.00"), mensalidade=D("500.00")))
    ctx.estacionamento.registrar_entrada(operador, "AAA1111")
    relogio.momento += timedelta(minutes=30)
    assert ctx.estacionamento.prever_saida("AAA1111").cobranca.valor == D("20.00")


# ----------------------------------------------- clientes e serviços da entrada
def test_cliente_com_varias_placas_e_botao_incluir_placa(ctx, operador):
    c = ctx.clientes.cadastrar(operador, formulario(placas=("MEN1234", "BRA2E19"), telefone="(31) 99999-1234",
                                                    email="joao@exemplo.com", data_nascimento="05/03/1985"))
    assert c.placas == ["MEN1234", "BRA2E19"] and c.telefone == "31999991234"
    c = ctx.clientes.incluir_placa(operador, c.id, FormularioVeiculo("XYZ9876", "Uno", "Azul"))
    c = ctx.clientes.incluir_placa(operador, c.id, FormularioVeiculo("QWE1R23"))
    assert len(c.veiculos) == 4 and ctx.clientes.buscar_por_placa("xyz-9876").nome == "JOÃO CLIENTE"


def test_placa_nao_pode_pertencer_a_dois_clientes(ctx, operador):
    ctx.clientes.cadastrar(operador, formulario(placas=("MEN1234",)))
    with pytest.raises(ErroDeRegra, match="já está cadastrada para JOÃO CLIENTE"):
        ctx.clientes.cadastrar(operador, formulario(nome="Outro", placas=("MEN1234",)))
    with pytest.raises(ErroDeValidacao, match="duas vezes"):
        ctx.clientes.cadastrar(operador, formulario(nome="Outro", placas=("AAA1111", "AAA1111")))


def test_validacoes_do_cadastro_de_cliente(ctx, operador):
    with pytest.raises(ErroDeValidacao, match="nome"):
        ctx.clientes.cadastrar(operador, formulario(nome=" "))
    with pytest.raises(ErroDeValidacao, match="E-mail"):
        ctx.clientes.cadastrar(operador, formulario(email="sem-arroba"))
    with pytest.raises(ErroDeValidacao, match="nascimento"):
        ctx.clientes.cadastrar(operador, formulario(data_nascimento="01/01/2099"))
    with pytest.raises(ErroDeValidacao, match="dia do vencimento"):
        from estacionamento.nucleo.servicos.clientes import FormularioPlano
        f = formulario(); f.plano = FormularioPlano(dia_vencimento="")
        ctx.clientes.cadastrar(operador, f)


def test_identificar_placa_para_oferecer_cadastro(ctx, operador):
    assert ctx.estacionamento.identificar_placa("MEN1234").cliente is None       # -> perguntar "cadastrar?"
    ctx.clientes.cadastrar(operador, formulario())
    ident = ctx.estacionamento.identificar_placa("men-1234")
    assert ident.cliente.nome == "JOÃO CLIENTE" and ident.veiculo.modelo == "CIVIC"


def test_diarista_e_mensalista_exigem_cadastro(ctx, operador):
    with pytest.raises(ErroDeRegra, match="exige cliente cadastrado"):
        ctx.estacionamento.registrar_entrada(operador, "MEN1234", Dz)
    with pytest.raises(ErroDeRegra, match="exige cliente cadastrado"):
        ctx.estacionamento.registrar_entrada(operador, "MEN1234", M)
    ctx.clientes.cadastrar(operador, formulario())                                # cliente sem plano
    assert ctx.estacionamento.registrar_entrada(operador, "MEN1234", Dz).ticket.cliente_id is not None


def test_mensalista_exige_plano_e_herda_dados_do_veiculo(ctx, operador, relogio):
    ctx.clientes.cadastrar(operador, formulario())
    with pytest.raises(ErroDeRegra, match="não possui plano mensal"):
        ctx.estacionamento.registrar_entrada(operador, "MEN1234", M)
    ctx.clientes.cadastrar(operador, formulario(nome="MARIA PLANO", placas=("PLA1234",), plano_dia=25))
    r = ctx.estacionamento.registrar_entrada(operador, "PLA1234", M)
    assert r.ticket.modelo == "CIVIC" and r.avisos == [] and r.cliente.nome == "MARIA PLANO"
    relogio.momento += timedelta(hours=5)
    assert ctx.estacionamento.registrar_saida(operador, "PLA1234", None).cobranca.valor == D("0.00")


def test_mensalista_atrasado_com_aviso_e_com_bloqueio(ctx, admin, operador):
    ctx.clientes.cadastrar(operador, formulario(plano_dia=5, adesao=date(2026, 12, 1)))   # venceu 05/12; hoje 18/12
    (_, situacao), = ctx.clientes.listar_atrasados()
    assert situacao.dias_atraso == 13
    r = ctx.estacionamento.registrar_entrada(operador, "MEN1234", M)
    assert "atrasada há 13 dia(s)" in r.avisos[0]
    ctx.estacionamento.registrar_saida(operador, "MEN1234", None)
    ctx.configuracao.atualizar_configuracao(admin, Configuracao(total_vagas=50, bloquear_mensalista_atrasado=True))
    with pytest.raises(ErroDeRegra, match="Entrada bloqueada"):
        ctx.estacionamento.registrar_entrada(operador, "MEN1234", M)
    ctx.estacionamento.registrar_entrada(operador, "MEN1234", H)                          # como horista pode


def test_receber_mensalidade_regulariza_e_avanca_vencimento(ctx, operador):
    c = ctx.clientes.cadastrar(operador, formulario(plano_dia=5, adesao=date(2026, 12, 1)))
    with pytest.raises(ErroDeRegra, match="Abra o seu caixa"):
        ctx.clientes.receber_mensalidade(operador, c.id, FormaPagamento.PIX)
    abrir(ctx, operador)
    r = ctx.clientes.receber_mensalidade(operador, c.id, FormaPagamento.PIX)
    assert r.pagamento.valor == D("320.00") and r.pagamento.tipo_cliente is M
    cliente = ctx.clientes.obter(c.id)
    assert cliente.plano_mensal.proximo_vencimento == date(2027, 1, 5)
    assert ctx.clientes.situacao(cliente).em_dia


def test_cancelar_plano_e_inativar_cliente(ctx, operador):
    c = ctx.clientes.cadastrar(operador, formulario(plano_dia=5))
    f = formulario(); f.plano = None
    assert ctx.clientes.atualizar(operador, c.id, f).plano_mensal is None
    ctx.clientes.definir_ativo(operador, c.id, False)
    assert ctx.clientes.listar() == [] and len(ctx.clientes.listar(apenas_ativos=False)) == 1
    with pytest.raises(ErroDeRegra, match="inativo"):
        ctx.estacionamento.registrar_entrada(operador, "MEN1234", Dz)


def test_busca_de_clientes_por_nome_placa_e_telefone(ctx, operador):
    ctx.clientes.cadastrar(operador, formulario(nome="ANA SOUZA", placas=("AAA1111",), telefone="31988887777"))
    ctx.clientes.cadastrar(operador, formulario(nome="BRUNO LIMA", placas=("BBB2222",)))
    assert [c.nome for c in ctx.clientes.listar(busca="ana")] == ["ANA SOUZA"]
    assert [c.nome for c in ctx.clientes.listar(busca="bbb-22")] == ["BRUNO LIMA"]
    assert [c.nome for c in ctx.clientes.listar(busca="8888")] == ["ANA SOUZA"]


# ---------------------------------------------------------------- descontos
def configurar_descontos(ctx, admin, diarista=None, mensalista=None):
    ctx.configuracao.atualizar_config_descontos(admin, ConfigDescontos(
        diarista=diarista or RegraDesconto(), mensalista=mensalista or RegraDesconto()))


def test_desconto_diarista_a_partir_do_numero_de_usos_no_mes(ctx, admin, operador, relogio):
    configurar_descontos(ctx, admin, diarista=RegraDesconto(ativo=True, minimo_usos=3, percentual=D("10")))
    ctx.clientes.cadastrar(operador, formulario(placas=("DIA1234",)))
    abrir(ctx, operador)
    valores = []
    for _ in range(3):
        relogio.momento += timedelta(days=1)
        ctx.estacionamento.registrar_entrada(operador, "DIA1234", Dz)
        relogio.momento += timedelta(hours=2)
        valores.append(ctx.estacionamento.registrar_saida(operador, "DIA1234", FormaPagamento.PIX).cobranca)
    assert [v.valor for v in valores] == [D("45.00"), D("45.00"), D("40.50")]    # 3º uso: 10% off
    assert valores[2].desconto == D("4.50") and valores[2].valor_bruto == D("45.00")
    assert ctx.caixa.resumo_do_usuario(operador).total_recebido == D("130.50")


def test_desconto_desligado_ou_horista_nao_aplica(ctx, admin, operador, relogio):
    configurar_descontos(ctx, admin, diarista=RegraDesconto(ativo=False, minimo_usos=1, percentual=D("50")))
    ctx.clientes.cadastrar(operador, formulario(placas=("DIA1234",)))
    ctx.estacionamento.registrar_entrada(operador, "DIA1234", Dz)
    assert ctx.estacionamento.prever_saida("DIA1234").cobranca.valor == D("45.00")


def test_desconto_na_mensalidade_por_usos_no_mes(ctx, admin, operador, relogio):
    configurar_descontos(ctx, admin, mensalista=RegraDesconto(ativo=True, minimo_usos=2, percentual=D("5")))
    c = ctx.clientes.cadastrar(operador, formulario(plano_dia=25))
    abrir(ctx, operador)
    assert ctx.clientes.previa_mensalidade(c).desconto_percentual == D("0.00")      # 0 usos
    for _ in range(2):
        ctx.estacionamento.registrar_entrada(operador, "MEN1234", M)
        ctx.estacionamento.registrar_saida(operador, "MEN1234", None)
        relogio.momento += timedelta(hours=1)
    previa = ctx.clientes.previa_mensalidade(c)
    assert (previa.usos_no_mes, previa.valor_bruto, previa.desconto, previa.valor) == (2, D("320.00"), D("16.00"), D("304.00"))
    assert ctx.clientes.receber_mensalidade(operador, c.id, FormaPagamento.PIX).pagamento.valor == D("304.00")


def test_regra_de_desconto_valida_percentual():
    with pytest.raises(ErroDeValidacao):
        RegraDesconto(ativo=True, minimo_usos=3, percentual=D("120"))
    with pytest.raises(ErroDeValidacao):
        RegraDesconto(ativo=True, minimo_usos=0, percentual=D("10"))


# ----------------------------------------------------------- configurações
def test_configuracoes_da_empresa_impressao_e_leitor(ctx, admin, operador):
    from estacionamento.nucleo.entidades import ConfigImpressao, ConfigLeitor, DadosEstacionamento, ModoImpressao
    assert ctx.configuracao.dados_estacionamento().nome == "Meu Estacionamento"
    ctx.configuracao.atualizar_dados_estacionamento(admin, DadosEstacionamento(
        nome="Estacionamento Central", cnpj="11.222.333/0001-81", endereco="Rua A, 100", telefone="(31) 3333-4444",
        horario_funcionamento="24 horas", regras="Regra 1\nRegra 2"))
    ctx.configuracao.atualizar_config_impressao(admin, ConfigImpressao(ModoImpressao.ESCPOS, "Elgin i9", 32, True))
    ctx.configuracao.atualizar_config_leitor(admin, ConfigLeitor(habilitado=False, abrir_saida_ao_ler=False))
    d = ctx.configuracao.dados_estacionamento()
    assert (d.nome, d.horario_funcionamento, d.regras) == ("Estacionamento Central", "24 horas", "Regra 1\nRegra 2")
    i = ctx.configuracao.config_impressao()
    assert (i.modo, i.impressora, i.colunas, i.imprimir_automaticamente) == (ModoImpressao.ESCPOS, "Elgin i9", 32, True)
    assert ctx.configuracao.config_leitor().habilitado is False
    with pytest.raises(AcessoNegado):
        ctx.configuracao.atualizar_dados_estacionamento(operador, d)


# ----------------------------------------------------------------- relatórios
def test_relatorios_de_faturamento_tipo_e_ocupacao(ctx, admin, operador, relogio):
    abrir(ctx, operador)
    ctx.clientes.cadastrar(operador, formulario(plano_dia=25))
    ctx.estacionamento.registrar_entrada(operador, "AAA1111", H)                  # 10:00
    ctx.estacionamento.registrar_entrada(operador, "BBB2222", H)
    ctx.clientes.cadastrar(operador, formulario(nome="Diarista", placas=("DIA1234",)))
    ctx.estacionamento.registrar_entrada(operador, "DIA1234", Dz)
    relogio.momento += timedelta(hours=2)                                         # 12:00
    ctx.estacionamento.registrar_saida(operador, "AAA1111", FormaPagamento.DINHEIRO)   # 13,00
    ctx.estacionamento.registrar_saida(operador, "DIA1234", FormaPagamento.CARTAO_CREDITO, detalhes=DetalhesPagamento(autorizacao="123456"))  # 45,00
    ctx.clientes.receber_mensalidade(operador, 1, FormaPagamento.PIX)             # 320,00

    dia = date(2026, 12, 18)
    fat = ctx.relatorios.faturamento(admin, dia, dia)
    assert fat.total == D("378.00")
    assert fat.por_tipo[H] == D("13.00") and fat.por_tipo[Dz] == D("45.00") and fat.por_tipo[M] == D("320.00")

    do_dia = ctx.relatorios.relatorio_do_dia(admin, dia)
    assert (do_dia.entradas, do_dia.saidas, do_dia.total_recebido) == (3, 2, D("378.00"))
    assert len(do_dia.tabela().linhas) == 3

    ocupacao = ctx.relatorios.ocupacao_por_horario(admin, dia, dia)
    assert ocupacao.media_por_hora[10] == 3 and ocupacao.media_por_hora[11] == 3
    assert ocupacao.media_por_hora[9] == 0


def test_relatorio_do_dia_do_usuario_comum_mostra_so_o_que_ele_fez(ctx, admin, operador, relogio):
    abrir(ctx, operador)
    abrir(ctx, admin)
    ctx.estacionamento.registrar_entrada(operador, "AAA1111")
    ctx.estacionamento.registrar_entrada(admin, "BBB2222")
    relogio.momento += timedelta(hours=1, minutes=30)
    ctx.estacionamento.registrar_saida(operador, "AAA1111", FormaPagamento.PIX)    # 13,00
    ctx.estacionamento.registrar_saida(admin, "BBB2222", FormaPagamento.DINHEIRO)  # 13,00
    dele = ctx.relatorios.relatorio_do_dia(operador)
    assert dele.somente_do_usuario and (dele.entradas, dele.saidas, dele.total_recebido) == (1, 1, D("13.00"))
    tudo = ctx.relatorios.relatorio_do_dia(admin)
    assert (tudo.entradas, tudo.saidas, tudo.total_recebido) == (2, 2, D("26.00"))


def test_periodo_invalido(ctx, admin):
    with pytest.raises(ErroDeValidacao, match="data final"):
        ctx.relatorios.faturamento(admin, date(2026, 12, 18), date(2026, 12, 1))


# ----------------------------------------------------------- backup/exportação
def test_backup_gera_arquivo_sqlite_valido(ctx, admin, tmp_path):
    import sqlite3
    ctx.estacionamento.registrar_entrada(admin, "AAA1111")
    destino = ctx.backup.gerar(admin, tmp_path / "bk")
    assert destino.exists() and destino.name.startswith("backup_estacionamento_20261218_100000")
    copia = sqlite3.connect(destino)
    assert copia.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 1
    copia.close()


def test_exportar_csv_e_xlsx(ctx, admin, tmp_path):
    fat = ctx.relatorios.faturamento(admin, date(2026, 12, 18), date(2026, 12, 18))
    tabela = fat.tabela_por_tipo()
    ctx.exportador.exportar(tmp_path / "r.csv", tabela)
    ctx.exportador.exportar(tmp_path / "r.xlsx", tabela)
    assert "Tipo de cliente;Faturamento" in (tmp_path / "r.csv").read_text(encoding="utf-8-sig")
    assert (tmp_path / "r.xlsx").stat().st_size > 0
    with pytest.raises(ErroDeRegra):
        ctx.exportador.exportar(tmp_path / "r.pdf", tabela)

