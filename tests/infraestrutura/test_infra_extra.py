"""Migração do banco, impressão (ESC/POS e arquivo), QR Code e relógio sincronizado."""

import sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from estacionamento.infraestrutura.banco.esquema import VERSAO_ESQUEMA

from estacionamento.composicao import criar_contexto
from estacionamento.infraestrutura.banco.esquema import ESQUEMA_V1
from estacionamento.infraestrutura.impressao import (
    GeradorQr, ImpressoraSistema, codigo_barras_escpos, gerar_escpos, qr_escpos,
)
from estacionamento.infraestrutura.relogio import RelogioFixo, RelogioSincronizado
from estacionamento.nucleo.entidades import (
    ConfigImpressao, DadosEstacionamento, FormaPagamento, ModoImpressao, TabelaPrecos, Ticket, TipoCliente,
)
from estacionamento.nucleo.excecoes import ErroDeRegra
from estacionamento.nucleo.regras.recibo import recibo_entrada

D = Decimal


# --------------------------------------------------------------- migração
def _banco_v1(caminho):
    con = sqlite3.connect(caminho)
    con.executescript(ESQUEMA_V1)
    con.execute("PRAGMA user_version = 1")
    con.execute("INSERT INTO usuarios (login, nome, perfil, senha_hash, deve_trocar_senha) VALUES ('admin','Admin','ADMINISTRADOR','x',0)")
    con.execute("INSERT INTO mensalistas (nome, telefone, placa, modelo, cor, plano, valor_centavos, dia_vencimento, proximo_vencimento, ativo) "
                "VALUES ('Carlos','31999990000','QWE1R23','Civic','Preto','Mensal',32000,10,'2026-12-10',1)")
    con.execute("INSERT INTO mensalistas (nome, telefone, placa, modelo, cor, plano, valor_centavos, dia_vencimento, proximo_vencimento, ativo) "
                "VALUES ('Antigo','','OLD1234','Gol','Azul','Mensal',30000,5,'2026-01-05',0)")
    con.execute("INSERT INTO tickets (placa, modelo, cor, tipo_cliente, entrada, saida, valor_centavos, forma_pagamento, mensalista_id, usuario_id) "
                "VALUES ('QWE1R23','Civic','Preto','MENSALISTA','2026-12-01 08:00:00','2026-12-01 17:00:00',0,NULL,1,1)")
    con.execute("INSERT INTO tickets (placa, modelo, cor, tipo_cliente, entrada, usuario_id) "
                "VALUES ('AAA1111','Gol','Azul','HORISTA','2026-12-18 09:00:00',1)")
    con.execute("INSERT INTO caixas (usuario_id, aberto_em, valor_abertura_centavos) VALUES (1,'2026-12-18 08:00:00',10000)")
    con.execute("INSERT INTO pagamentos (caixa_id, valor_centavos, forma, origem, tipo_cliente, data_hora, descricao) "
                "VALUES (1, 1300, 'PIX', 'ESTACIONAMENTO', 'HORISTA', '2026-12-18 09:30:00', 'x')")
    con.commit()
    con.close()


def test_migracao_v1_para_v2_preserva_dados(tmp_path, relogio):
    caminho = tmp_path / "antigo.db"
    _banco_v1(caminho)
    ctx = criar_contexto(caminho, relogio=relogio)
    assert ctx.banco.conexao.execute("PRAGMA user_version").fetchone()[0] == VERSAO_ESQUEMA

    carlos = ctx.clientes.buscar_por_placa("QWE1R23")
    assert carlos.nome == "Carlos" and carlos.plano_mensal.valor == D("320.00")
    assert carlos.plano_mensal.proximo_vencimento.isoformat() == "2026-12-10" and carlos.placas == ["QWE1R23"]
    antigo = ctx.clientes.listar(apenas_ativos=False, busca="Antigo")[0]
    assert not antigo.ativo and antigo.plano_mensal is None                 # inativo perde o plano

    abertos = ctx.estacionamento.listar_no_patio()
    assert [t.placa for t in abertos] == ["AAA1111"]
    historico = ctx.banco.conexao.execute("SELECT cliente_id, saida_usuario_id FROM tickets WHERE placa='QWE1R23'").fetchone()
    assert tuple(historico) == (1, 1)                                       # ligação com o cliente preservada

    assert ctx.banco.conexao.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 1
    caixa = ctx.banco.conexao.execute("SELECT usuario_id, fechado_por_id FROM caixas").fetchone()
    assert tuple(caixa) == (1, None)
    # o novo índice vale: um caixa aberto por usuário
    with pytest.raises(sqlite3.IntegrityError):
        ctx.banco.conexao.execute("INSERT INTO caixas (usuario_id, aberto_em, valor_abertura_centavos) VALUES (1,'2026-12-18 09:00:00',0)")
    ctx.banco.fechar()


def test_banco_novo_ja_nasce_na_versao_atual(tmp_path):
    ctx = criar_contexto(tmp_path / "novo.db")
    assert ctx.banco.conexao.execute("PRAGMA user_version").fetchone()[0] == VERSAO_ESQUEMA
    ctx.banco.fechar()


# ---------------------------------------------------------------- impressão
@pytest.fixture
def recibo(tabela):
    t = Ticket(id=7, placa="ABC1D23", modelo="Onix", cor="Branco", tipo_cliente=TipoCliente.HORISTA,
               entrada=datetime(2026, 12, 18, 8, 5, 9))
    return recibo_entrada(DadosEstacionamento(nome="Central Ç", telefone="(31) 3333-4444"), tabela, t)


def test_escpos_tem_comandos_de_qr_codigo_de_barras_corte_e_acentos(recibo):
    dados = gerar_escpos(recibo, 48)
    assert dados.startswith(b"\x1b@\x1bt\x03")                 # inicializa + página de códigos 860
    assert b"\x1d(k" in dados and b"EST0000007" in dados        # QR nativo com o código
    assert b"\x1dkI" in dados                                   # CODE128
    assert dados.endswith(b"\x1dVB\x00")                        # corte parcial
    assert "Ç".encode("cp860") in dados                         # acentuação em português
    assert b"\x1d!\x22" in dados                                # placa em tamanho grande


def test_qr_e_codigo_de_barras_escpos_tem_tamanho_correto():
    qr = qr_escpos("EST0000007")
    assert b"\x0d\x001P0EST0000007" in qr                       # 10 bytes + 3 = 13
    assert codigo_barras_escpos("EST0000007").endswith(b"{BEST0000007")


def test_modo_arquivo_grava_recibo_em_texto(tmp_path, recibo, relogio):
    impressora = ImpressoraSistema(tmp_path / "recibos", relogio)
    msg = impressora.imprimir(recibo, ConfigImpressao(modo=ModoImpressao.ARQUIVO, colunas=32))
    arquivos = list((tmp_path / "recibos").glob("*.txt"))
    assert len(arquivos) == 1 and "salvo em" in msg
    texto = arquivos[0].read_text(encoding="utf-8")
    assert "ABC1D23" in texto and "EST0000007" in texto
    impressora.imprimir(recibo, ConfigImpressao(modo=ModoImpressao.ARQUIVO))        # mesmo segundo: não sobrescreve
    assert len(list((tmp_path / "recibos").glob("*.txt"))) == 2


def test_escpos_sem_impressora_escolhida_da_erro_claro(tmp_path, recibo, relogio):
    with pytest.raises(ErroDeRegra, match="Nenhuma impressora escolhida"):
        ImpressoraSistema(tmp_path, relogio).imprimir(recibo, ConfigImpressao(modo=ModoImpressao.ESCPOS))


def test_servico_de_impressao_usa_a_configuracao_salva(ctx, admin, operador, relogio):
    ctx.configuracao.atualizar_config_impressao(admin, ConfigImpressao(modo=ModoImpressao.ARQUIVO))
    ctx.estacionamento.registrar_entrada(operador, "ABC1234")
    ticket = ctx.estacionamento.listar_no_patio()[0]
    mensagem = ctx.impressao.imprimir(ctx.impressao.recibo_de_entrada(ticket))
    assert "Recibo salvo em" in mensagem
    assert "Recibo salvo em" in ctx.impressao.imprimir_teste(admin)


def test_qr_png_valido():
    png = GeradorQr().png("EST0000007")
    assert png.startswith(b"\x89PNG") and len(png) > 100


# ------------------------------------------------------------------ relógio
def test_relogio_sincronizado_aplica_deslocamento_da_internet():
    adiantado = timedelta(seconds=90)
    r = RelogioSincronizado(buscar_hora_utc=lambda url, t: datetime.now(timezone.utc) + adiantado)
    assert r.sincronizar() and r.fonte == "internet"
    diferenca = r.agora() - datetime.now().replace(microsecond=0)
    assert timedelta(seconds=88) <= diferenca <= timedelta(seconds=92)
    r.usar_internet = False
    assert abs(r.agora() - datetime.now()) < timedelta(seconds=2)       # opção desligada: relógio do sistema


def test_relogio_cai_para_o_sistema_se_a_internet_falhar_ou_for_absurda():
    def falha(url, t):
        raise OSError("sem rede")
    r = RelogioSincronizado(buscar_hora_utc=falha)
    assert not r.sincronizar() and r.fonte == "sistema" and r.deslocamento == timedelta(0)
    absurdo = RelogioSincronizado(buscar_hora_utc=lambda u, t: datetime.now(timezone.utc) + timedelta(days=30))
    assert not absurdo.sincronizar() and absurdo.deslocamento == timedelta(0)



# ------------------------------------------------- v2.0: fração, desconto horista, histórico, restauração
def test_fracao_primeira_hora_fechada_e_depois_proporcional(tabela):
    from dataclasses import replace
    from datetime import timedelta
    from estacionamento.nucleo.regras.cobranca import calcular_horista
    # 1ª hora R$ 8; hora adicional R$ 5. Sem tolerância no horista.
    t30 = replace(tabela, fracao_minutos=30)                       # R$ 2,50 por fração de 30 min
    assert calcular_horista(timedelta(seconds=1), t30).valor == D("8.00")      # entrou: já deve a 1ª hora inteira
    assert calcular_horista(timedelta(minutes=60), t30).valor == D("8.00")
    assert calcular_horista(timedelta(minutes=61), t30).valor == D("10.50")    # começou a 1ª fração após a hora
    assert calcular_horista(timedelta(minutes=90), t30).valor == D("10.50")
    assert calcular_horista(timedelta(minutes=91), t30).valor == D("13.00")
    t20 = replace(tabela, fracao_minutos=20)                       # 5 × 20/60 = R$ 1,6667 por fração
    assert calcular_horista(timedelta(minutes=61), t20).valor == D("9.67")
    assert calcular_horista(timedelta(minutes=81), t20).valor == D("11.33")
    t15 = replace(tabela, fracao_minutos=15)                       # R$ 1,25 por fração
    assert calcular_horista(timedelta(minutes=61), t15).valor == D("9.25")
    assert calcular_horista(timedelta(minutes=76), t15).valor == D("10.50")
    assert calcular_horista(timedelta(minutes=65), tabela).valor == D("13.00")  # hora cheia: 1h05 já são 2 horas


def test_desconto_do_horista_conta_pela_placa(ctx, admin, operador, relogio):
    from estacionamento.nucleo.entidades import ConfigDescontos, RegraDesconto
    ctx.configuracao.atualizar_config_descontos(admin, ConfigDescontos(horista=RegraDesconto(True, 3, D("50"))))
    ctx.caixa.abrir(operador, D("0"))
    valores = []
    for _ in range(3):
        ctx.estacionamento.registrar_entrada(operador, "HOR1234")
        relogio.momento += timedelta(hours=1)
        valores.append(ctx.estacionamento.registrar_saida(operador, "HOR1234", FormaPagamento.PIX).cobranca.valor)
        relogio.momento += timedelta(minutes=5)
    assert valores == [D("8.00"), D("8.00"), D("4.00")]                         # 3º uso no mês: 50%


def test_historico_permanente_com_placa_e_cliente(ctx, admin, operador, relogio):
    from datetime import date
    from conftest import formulario
    ctx.caixa.abrir(operador, D("10"))
    ctx.clientes.cadastrar(operador, formulario(placas=("MEN1234",)))
    ctx.estacionamento.registrar_entrada(operador, "MEN1234", TipoCliente.DIARISTA)
    ctx.estacionamento.registrar_entrada(operador, "AAA1111")
    relogio.momento += timedelta(hours=2)
    ctx.estacionamento.registrar_saida(operador, "MEN1234", FormaPagamento.PIX)
    ctx.estacionamento.registrar_saida(operador, "AAA1111", FormaPagamento.DINHEIRO)
    ctx.caixa.fechar(operador, D("20"))
    hoje = relogio.momento.date()
    (resumo,) = ctx.caixa.historico(admin, hoje, hoje)
    linhas = ctx.caixa.lancamentos(admin, resumo.caixa.id)
    assert {(l.placa, l.cliente, l.forma) for l in linhas} == {("MEN1234", "JOÃO CLIENTE", "Pix"), ("AAA1111", "", "Dinheiro")}
    assert all(l.entrada and l.saida for l in linhas)
    assert ctx.caixa.historico(operador, hoje, hoje)[0].caixa.id == resumo.caixa.id
    # caixa antigo continua acessível dias depois
    assert len(ctx.caixa.historico(admin, date(2026, 1, 1), hoje)) == 1


def test_restaurar_backup_e_rejeitar_arquivo_invalido(ctx, admin, tmp_path):
    from estacionamento.nucleo.excecoes import ErroDeRegra
    ctx.estacionamento.registrar_entrada(admin, "AAA1111")
    backup = ctx.backup.gerar(admin, tmp_path / "bk")
    ctx.estacionamento.registrar_entrada(admin, "BBB2222")                     # depois do backup
    seguranca = ctx.backup.restaurar(admin, backup)
    assert seguranca.exists()
    assert [t.placa for t in ctx.estacionamento.listar_no_patio()] == ["AAA1111"]
    lixo = tmp_path / "lixo.db"
    lixo.write_bytes(b"isto nao e um banco")
    with pytest.raises(ErroDeRegra):
        ctx.backup.restaurar(admin, lixo)
    assert len(ctx.estacionamento.listar_no_patio()) == 1                       # nada mudou


def test_atualizacao_de_estrutura_guarda_copia_antes(tmp_path, relogio):
    caminho = tmp_path / "antigo.db"
    _banco_v1(caminho)
    ctx = criar_contexto(caminho, relogio=relogio)
    copias = list((tmp_path / "backups").glob("antes_da_atualizacao_v1_*.db"))
    assert len(copias) == 1
    ctx.banco.fechar()


# ------------------------------------------------------------- recuperação de senha
def test_recuperar_senha_com_codigo_e_invalidar_o_codigo_usado(ctx, admin):
    from estacionamento.nucleo.excecoes import AutenticacaoInvalida
    codigo = ctx.autenticacao.gerar_codigo_recuperacao(admin, "admin123")
    assert len(codigo.replace("-", "")) == 16
    novo = ctx.autenticacao.recuperar_senha("ADMIN", codigo.lower().replace("-", " "), "nova-senha-1")
    assert novo != codigo
    assert ctx.autenticacao.entrar("admin", "nova-senha-1").deve_trocar_senha is False
    with pytest.raises(AutenticacaoInvalida):                       # o código antigo morreu
        ctx.autenticacao.recuperar_senha("admin", codigo, "outra-senha-2")
    ctx.autenticacao.recuperar_senha("admin", novo, "terceira-3")   # o novo funciona


def test_recuperacao_bloqueia_apos_tentativas_erradas(ctx, admin):
    from estacionamento.nucleo.excecoes import AutenticacaoInvalida, ErroDeRegra
    codigo = ctx.autenticacao.gerar_codigo_recuperacao(admin, "admin123")
    for _ in range(5):
        with pytest.raises(AutenticacaoInvalida):
            ctx.autenticacao.recuperar_senha("admin", "AAAA-AAAA-AAAA-AAAA", "xxxxxx")
    with pytest.raises(ErroDeRegra, match="Muitas tentativas"):
        ctx.autenticacao.recuperar_senha("admin", codigo, "xxxxxx")  # nem o código certo passa durante o bloqueio


def test_codigo_exige_senha_atual_e_nao_funciona_para_inativo_ou_sem_codigo(ctx, admin, operador):
    from estacionamento.nucleo.excecoes import AutenticacaoInvalida
    with pytest.raises(AutenticacaoInvalida):
        ctx.autenticacao.gerar_codigo_recuperacao(admin, "errada")
    with pytest.raises(AutenticacaoInvalida):                       # operador nunca gerou código
        ctx.autenticacao.recuperar_senha(operador.login, "AAAA-AAAA-AAAA-AAAA", "abcdef")
    assert ctx.autenticacao.emitir_codigo_se_faltar(admin) is not None
    assert ctx.autenticacao.emitir_codigo_se_faltar(admin) is None


def test_redefinicao_por_arquivo_na_pasta_de_dados(tmp_path, relogio):
    caminho = tmp_path / "dados" / "estacionamento.db"
    ctx = criar_contexto(caminho, relogio=relogio)
    admin = ctx.autenticacao.entrar("admin", "admin123")
    ctx.autenticacao.alterar_propria_senha(admin, "admin123", "senha-forte-1")
    ctx.banco.fechar()
    (tmp_path / "dados" / "REDEFINIR_SENHA_ADMIN.txt").write_text("provisoria9\n", encoding="utf-8")
    ctx = criar_contexto(caminho, relogio=relogio)
    assert not (tmp_path / "dados" / "REDEFINIR_SENHA_ADMIN.txt").exists()
    assert ctx.autenticacao.entrar("admin", "provisoria9").deve_trocar_senha is True
    ctx.banco.fechar()
    # arquivo inválido (senha curta): nada muda e o arquivo fica para correção
    (tmp_path / "dados" / "REDEFINIR_SENHA_ADMIN.txt").write_text("123", encoding="utf-8")
    ctx = criar_contexto(caminho, relogio=relogio)
    assert (tmp_path / "dados" / "REDEFINIR_SENHA_ADMIN.txt").exists()
    assert ctx.autenticacao.entrar("admin", "provisoria9")
    ctx.banco.fechar()


def test_migracao_v2_para_v3_preserva_usuarios(tmp_path, relogio):
    import sqlite3
    caminho = tmp_path / "v2.db"
    ctx = criar_contexto(caminho, relogio=relogio)
    ctx.banco.fechar()
    con = sqlite3.connect(caminho)
    con.execute("ALTER TABLE usuarios DROP COLUMN codigo_recuperacao_hash")
    con.execute("PRAGMA user_version = 2")
    con.commit()
    con.close()
    ctx = criar_contexto(caminho, relogio=relogio)
    assert ctx.autenticacao.entrar("admin", "admin123")
    assert ctx.banco.conexao.execute("PRAGMA user_version").fetchone()[0] == VERSAO_ESQUEMA
    ctx.banco.fechar()
