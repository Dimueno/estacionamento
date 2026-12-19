"""Popula o banco com dados de exemplo (usuários, clientes com várias placas, mensalistas e 14 dias de movimento).

Uso:
    py scripts/popular_dados_exemplo.py                 # usa o banco padrão do sistema
    py scripts/popular_dados_exemplo.py --recriar       # apaga o banco e popula de novo
    py scripts/popular_dados_exemplo.py --complementar  # NÃO apaga nada: só acrescenta o usuário "atendente"
                                                        # e estadias de hoje (horista, diarista e mensalista)
    py scripts/popular_dados_exemplo.py --banco C:\\caminho\\teste.db

Acessos criados:
    admin / admin123            (administrador)
    operador / operador123      (operadora Maria)
    atendente / atendente123    (operador comum — Carlos Atendente, com estadias finalizadas e em aberto)
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from estacionamento.composicao import criar_contexto, pasta_de_dados  # noqa: E402
from estacionamento.infraestrutura.banco.repositorios import RepositorioUsuariosSqlite  # noqa: E402
from estacionamento.infraestrutura.relogio import RelogioFixo  # noqa: E402
from estacionamento.nucleo.entidades import (  # noqa: E402
    ConfigDescontos, DadosEstacionamento, DetalhesPagamento, FormaPagamento, Perfil, RegraDesconto, Sexo, TipoCliente,
)
from estacionamento.nucleo.excecoes import ErroDeDominio  # noqa: E402
from estacionamento.nucleo.servicos.clientes import (  # noqa: E402
    FormularioCliente, FormularioPlano, FormularioVeiculo,
)

DIAS_DE_HISTORICO = 14
MODELOS = ["Gol", "Onix", "HB20", "Civic", "Corolla", "Uno", "Palio", "Argo", "Kwid", "Creta", "Fiat Mobi", "Polo"]
CORES = ["Branco", "Preto", "Prata", "Cinza", "Vermelho", "Azul", "Verde"]
FORMAS = [FormaPagamento.DINHEIRO, FormaPagamento.PIX, FormaPagamento.PIX,
          FormaPagamento.CARTAO_DEBITO, FormaPagamento.CARTAO_CREDITO]


def placa_aleatoria(rng: random.Random, usadas: set[str]) -> str:
    while True:
        letras = "".join(rng.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=3))
        if rng.random() < 0.5:
            placa = letras + "".join(rng.choices("0123456789", k=4))
        else:
            placa = letras + rng.choice("0123456789") + rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") + "".join(rng.choices("0123456789", k=2))
        if placa not in usadas:
            usadas.add(placa)
            return placa


def detalhes_de(forma: FormaPagamento, rng: random.Random):
    """Cartão exige o código de autorização da maquininha; o resto dispensa detalhes."""
    if forma in (FormaPagamento.CARTAO_DEBITO, FormaPagamento.CARTAO_CREDITO):
        return DetalhesPagamento(autorizacao="".join(rng.choices("0123456789", k=6)))
    return None


def sair(ctx, ator, placa, forma, rng):
    return ctx.estacionamento.registrar_saida(ator, placa, forma, detalhes=detalhes_de(forma, rng))


def sem_troca_de_senha(ctx, login: str) -> None:
    """Para a demonstração: dispensa a troca obrigatória de senha dos usuários de exemplo."""
    repo = RepositorioUsuariosSqlite(ctx.banco)
    usuario = repo.buscar_por_login(login)
    usuario.deve_trocar_senha = False
    repo.salvar(usuario)


def simular_dia(ctx, relogio, rng, dia: date, ator, clientes_do_dia, pagar_mensalidades, usadas) -> None:
    """clientes_do_dia: lista de (placa, TipoCliente) de clientes cadastrados que passam por aqui hoje."""
    relogio.momento = datetime.combine(dia, time(7, 55))
    ctx.caixa.abrir(ator, Decimal("100.00"))

    eventos = []
    quantidade = rng.randint(14, 28) if dia.weekday() < 5 else rng.randint(6, 14)
    for _ in range(quantidade):
        hora = rng.choices(range(7, 19), weights=[6, 9, 8, 5, 4, 7, 6, 4, 3, 5, 7, 4])[0]
        entrada = datetime.combine(dia, time(hora, rng.randint(0, 59), rng.randint(0, 59)))
        duracao = timedelta(minutes=rng.choice([8, 25, 50, 75, 100, 130, 180, 240, 320, 420, 560]))
        saida = min(entrada + duracao, datetime.combine(dia, time(19, 0)) - timedelta(minutes=rng.randint(0, 20)))
        if saida <= entrada:
            saida = entrada + timedelta(minutes=5)
        eventos.append((entrada, "entrada", (placa_aleatoria(rng, usadas), TipoCliente.HORISTA, rng.choice(MODELOS), rng.choice(CORES))))
        eventos.append((saida, "saida", None))
    for placa, tipo in clientes_do_dia:
        entrada = datetime.combine(dia, time(rng.randint(7, 10), rng.randint(0, 59), rng.randint(0, 59)))
        eventos.append((entrada, "entrada", (placa, tipo, "", "")))
        eventos.append((entrada + timedelta(hours=rng.randint(4, 9)), "saida_c", placa))

    abertos: list[str] = []
    for momento, tipo, dados in sorted(eventos, key=lambda e: (e[0], e[1] != "entrada")):
        relogio.momento = momento
        try:
            if tipo == "entrada":
                placa, tipo_cliente, modelo, cor = dados
                ctx.estacionamento.registrar_entrada(ator, placa, tipo_cliente, modelo, cor)
                if tipo_cliente is TipoCliente.HORISTA:
                    abertos.append(placa)
            elif tipo == "saida" and abertos:
                sair(ctx, ator, abertos.pop(0), rng.choice(FORMAS), rng)
            elif tipo == "saida_c":
                sair(ctx, ator, dados, rng.choice(FORMAS), rng)
        except ErroDeDominio:
            pass  # exemplo: pátio lotado/ordem de eventos; ignorado na simulação

    relogio.momento = datetime.combine(dia, time(19, 15))
    for placa in list(abertos):
        sair(ctx, ator, placa, rng.choice(FORMAS), rng)
    for cliente in pagar_mensalidades:
        ctx.clientes.receber_mensalidade(ator, cliente.id, FormaPagamento.PIX)
    resumo = ctx.caixa.resumo_do_usuario(ator)
    ctx.caixa.fechar(ator, resumo.dinheiro_esperado + rng.choice([Decimal("0"), Decimal("0"), Decimal("-2.50"), Decimal("1.00")]))


def popular(caminho: Path | None) -> None:
    rng = random.Random(2026)
    relogio = RelogioFixo(datetime.now().replace(microsecond=0))
    agora = relogio.momento
    ctx = criar_contexto(caminho, relogio=relogio)

    if ctx.estacionamento.listar_no_patio() or ctx.clientes.listar(apenas_ativos=False):
        print("O banco já tem dados. Use --recriar para apagar e popular de novo.")
        return

    admin = ctx.autenticacao.entrar("admin", "admin123")
    ctx.autenticacao.criar(admin, "operador", "Maria Operadora", "operador123", Perfil.OPERADOR)
    sem_troca_de_senha(ctx, "admin")
    sem_troca_de_senha(ctx, "operador")
    ctx.autenticacao.criar(admin, "atendente", "Carlos Atendente", "atendente123", Perfil.OPERADOR)
    sem_troca_de_senha(ctx, "atendente")
    operador = ctx.autenticacao.entrar("operador", "operador123")
    atendente = ctx.autenticacao.entrar("atendente", "atendente123")

    ctx.configuracao.atualizar_dados_estacionamento(admin, DadosEstacionamento(
        nome="Estacionamento Central", cnpj="11.222.333/0001-81", endereco="Av. Afonso Pena, 1500 - Centro",
        telefone="(31) 3333-4444", email="contato@estacionamentocentral.com.br",
        horario_funcionamento="Seg a Sáb 07:00 às 19:00",
        regras="Apresente este comprovante para retirar o veículo.\nPerda do ticket: levar documento do veículo.\n"
               "Não nos responsabilizamos por objetos no interior do veículo."))
    ctx.configuracao.atualizar_config_descontos(admin, ConfigDescontos(
        diarista=RegraDesconto(ativo=True, minimo_usos=3, percentual=Decimal("10")),
        mensalista=RegraDesconto(ativo=False, minimo_usos=10, percentual=Decimal("5"))))

    inicio = agora.date() - timedelta(days=DIAS_DE_HISTORICO)
    relogio.momento = datetime.combine(inicio, time(7, 30))
    dia_a, dia_b, dia_c = ((inicio + timedelta(days=n)).day for n in (3, 8, 12))

    def novo(nome, placas, plano_dia=None, tel="", sexo=Sexo.NAO_INFORMADO, nasc="", email=""):
        return ctx.clientes.cadastrar(admin, FormularioCliente(
            nome=nome, telefone=tel, sexo=sexo, data_nascimento=nasc, email=email,
            veiculos=[FormularioVeiculo(*p) for p in placas],
            plano=FormularioPlano(dia_vencimento=min(plano_dia, 28)) if plano_dia else None))

    carlos = novo("Carlos Andrade", [("QWE1R23", "Civic", "Preto"), ("QWE9T45", "HB20", "Branco")], dia_a,
                  "(31) 99811-2233", Sexo.MASCULINO, "14/03/1985", "carlos@exemplo.com")
    fernanda = novo("Fernanda Lima", [("KLM4567", "Corolla", "Prata")], dia_b, "(31) 98877-6655", Sexo.FEMININO, "02/09/1990")
    roberto = novo("Roberto Souza", [("TRS9H88", "HB20", "Branco")], dia_c, "(31) 97766-1122", Sexo.MASCULINO)   # ficará atrasado
    paula = novo("Paula Mendes", [("PAU2B34", "Creta", "Cinza")], None, "(31) 99655-4433", Sexo.FEMININO)
    jorge = novo("Jorge Tavares", [("JOR7K89", "Argo", "Vermelho"), ("JOR1M23", "Polo", "Azul")], None, "(31) 98123-9988", Sexo.MASCULINO)
    usadas = {"QWE1R23", "QWE9T45", "KLM4567", "TRS9H88", "PAU2B34", "JOR7K89", "JOR1M23"}

    for n in range(DIAS_DE_HISTORICO):
        dia = inicio + timedelta(days=n)
        a_pagar = [carlos] if n == 3 else [fernanda] if n == 8 else []
        do_dia = []
        if n % 3 == 0:
            do_dia += [("QWE1R23", TipoCliente.MENSALISTA), ("KLM4567", TipoCliente.MENSALISTA)]
        if n % 2 == 0:
            do_dia.append(("PAU2B34", TipoCliente.DIARISTA))
        if n % 4 == 1:
            do_dia.append(("JOR7K89", TipoCliente.DIARISTA))
        simular_dia(ctx, relogio, rng, dia, operador if n % 2 else admin, do_dia, a_pagar, usadas)

    # hoje: caixas abertos e alguns veículos no pátio, entrados há pouco
    relogio.momento = max(agora - timedelta(hours=4), datetime.combine(agora.date(), time.min))   # sempre "hoje"
    ctx.caixa.abrir(operador, Decimal("100.00"))
    ctx.caixa.abrir(admin, Decimal("50.00"))
    for deslocamento, (modelo, cor, tipo) in zip(
            (230, 170, 95, 60, 35, 12),
            [("Onix", "Branco", TipoCliente.HORISTA), ("Gol", "Prata", TipoCliente.HORISTA),
             ("Creta", "Cinza", TipoCliente.HORISTA), ("Argo", "Vermelho", TipoCliente.HORISTA),
             ("Polo", "Azul", TipoCliente.HORISTA), ("Kwid", "Verde", TipoCliente.HORISTA)]):
        relogio.momento = agora - timedelta(minutes=deslocamento)
        ctx.estacionamento.registrar_entrada(operador, placa_aleatoria(rng, usadas), tipo, modelo, cor)
    for placa, forma in (("HOJ1A11", FormaPagamento.PIX), ("HOJ2B22", FormaPagamento.DINHEIRO),
                         ("HOJ3C33", FormaPagamento.CARTAO_DEBITO)):       # estadias já concluídas hoje
        relogio.momento = agora - timedelta(minutes=rng.randint(55, 70))
        ctx.estacionamento.registrar_entrada(operador, placa, TipoCliente.HORISTA, rng.choice(MODELOS), rng.choice(CORES))
        relogio.momento += timedelta(minutes=rng.randint(15, 40))
        sair(ctx, operador, placa, forma, rng)
    relogio.momento = agora - timedelta(minutes=50)
    ctx.estacionamento.registrar_entrada(operador, "PAU2B34", TipoCliente.DIARISTA)
    relogio.momento = agora - timedelta(minutes=20)
    ctx.estacionamento.registrar_entrada(operador, "QWE1R23", TipoCliente.MENSALISTA)

    # ---- operador "atendente": estadias de hoje em todas as categorias (finalizadas e em aberto)
    ctx.caixa.abrir(atendente, Decimal("80.00"))
    ja_finalizadas = [
        ("ATD1A11", TipoCliente.HORISTA, 25, 40, FormaPagamento.DINHEIRO),
        ("ATD2B22", TipoCliente.HORISTA, 140, 95, FormaPagamento.CARTAO_CREDITO),
        ("JOR7K89", TipoCliente.DIARISTA, 200, 150, FormaPagamento.PIX),
        ("QWE9T45", TipoCliente.MENSALISTA, 210, 180, FormaPagamento.PIX),
    ]
    for placa, tipo, entrou_ha, ficou, forma in ja_finalizadas:
        relogio.momento = agora - timedelta(minutes=entrou_ha + ficou // 4)
        ctx.estacionamento.registrar_entrada(atendente, placa, tipo, rng.choice(MODELOS), rng.choice(CORES)) \
            if tipo is TipoCliente.HORISTA else ctx.estacionamento.registrar_entrada(atendente, placa, tipo)
        relogio.momento += timedelta(minutes=ficou)
        sair(ctx, atendente, placa, forma, rng)
    em_aberto = [
        ("ATD3C33", TipoCliente.HORISTA, 75), ("ATD4D44", TipoCliente.HORISTA, 18),
        ("JOR1M23", TipoCliente.DIARISTA, 120), ("KLM4567", TipoCliente.MENSALISTA, 45),
    ]
    for placa, tipo, entrou_ha in em_aberto:
        relogio.momento = agora - timedelta(minutes=entrou_ha)
        if tipo is TipoCliente.HORISTA:
            ctx.estacionamento.registrar_entrada(atendente, placa, tipo, rng.choice(MODELOS), rng.choice(CORES))
        else:
            ctx.estacionamento.registrar_entrada(atendente, placa, tipo)

    relogio.momento = agora
    vagas = ctx.estacionamento.situacao_vagas()
    print("Dados de exemplo criados com sucesso!")
    print(f"  Banco: {ctx.banco.caminho}")
    print("  Acessos:  admin / admin123   operador / operador123   atendente / atendente123")
    print(f"  Clientes: 5 (3 mensalistas, 1 com mensalidade atrasada; vários com mais de uma placa)")
    print(f"  Pátio agora: {vagas.ocupadas} ocupadas, {vagas.livres} livres de {vagas.total}")
    ctx.banco.fechar()


def complementar(caminho: Path | None) -> None:
    """Acrescenta ao banco atual (sem apagar nada): usuário 'atendente' + estadias de hoje em todas as categorias."""
    rng = random.Random(77)
    agora = datetime.now().replace(microsecond=0)
    relogio = RelogioFixo(agora)
    ctx = criar_contexto(caminho, relogio=relogio)
    # manutenção local: usa o administrador gravado no banco (não precisa saber a senha atual dele)
    admin = RepositorioUsuariosSqlite(ctx.banco).buscar_por_login("admin")
    logins = {u.login for u in ctx.autenticacao.listar(admin)}
    if "atendente" not in logins:
        ctx.autenticacao.criar(admin, "atendente", "Carlos Atendente", "atendente123", Perfil.OPERADOR)
        sem_troca_de_senha(ctx, "atendente")
    atendente = ctx.autenticacao.entrar("atendente", "atendente123")

    existentes = {v.placa for c in ctx.clientes.listar(apenas_ativos=False) for v in c.veiculos}
    for nome, placa, modelo, cor, dia in (("Marcos Diarista", "DIA1A11", "Onix", "Branco", None),
                                          ("Luciana Diarista", "DIA2B22", "Polo", "Azul", None),
                                          ("Renato Mensalista", "MEN1A11", "Corolla", "Prata", 10),
                                          ("Sandra Mensalista", "MEN2B22", "Creta", "Cinza", 20)):
        if placa not in existentes:
            ctx.clientes.cadastrar(admin, FormularioCliente(
                nome=nome, veiculos=[FormularioVeiculo(placa, modelo, cor)],
                plano=FormularioPlano(dia_vencimento=dia) if dia else None))
    # ---- histórico dos 6 dias anteriores (caixas fechados, todas as categorias, algumas com nota fiscal)
    from estacionamento.nucleo.entidades import Tomador
    tomador = Tomador(nome="EMPRESA EXEMPLO LTDA", documento="11222333000181", email="fiscal@exemplo.com",
                      cep="30130000", logradouro="AV AFONSO PENA", numero="1500", bairro="CENTRO",
                      cidade="BELO HORIZONTE", uf="MG")
    ja_tem_historico = ctx.banco.conexao.execute("select count(*) from tickets where placa = 'HIS1A11'").fetchone()[0] > 0
    ja_tem_hoje = ctx.banco.conexao.execute("select count(*) from tickets where placa = 'CMP1A11'").fetchone()[0] > 0
    caixa_aberto = ctx.caixa.caixa_do_usuario(atendente)
    if caixa_aberto and not ja_tem_historico:       # rodada anterior deixou o caixa de hoje aberto: fecha para encaixar o histórico
        relogio.momento = agora
        ctx.caixa.fechar(atendente, ctx.caixa.resumo_do_usuario(atendente).dinheiro_esperado)
    if not ja_tem_historico:
        for n in range(6, 0, -1):
            dia = agora.date() - timedelta(days=n)
            relogio.momento = datetime.combine(dia, time(8, 0))
            ctx.caixa.abrir(atendente, Decimal("80.00"))
            plano = [("DIA1A11", TipoCliente.DIARISTA, rng.randint(2, 9)), ("MEN1A11", TipoCliente.MENSALISTA, rng.randint(3, 8)),
                     (f"HIS{n}A1{n}", TipoCliente.HORISTA, rng.choice([1, 2, 3])),
                     (f"HIS{n}B2{n}", TipoCliente.HORISTA, rng.choice([4, 6]))]
            for i, (placa, tipo, horas) in enumerate(plano):
                relogio.momento = datetime.combine(dia, time(8 + i * 2, rng.randint(0, 59)))
                _entrar(ctx, atendente, placa, tipo, rng)
                relogio.momento += timedelta(hours=horas, minutes=rng.randint(0, 40))
                forma = rng.choice(FORMAS)
                prev = sair(ctx, atendente, placa, forma, rng)
                if tipo is TipoCliente.HORISTA and i == 3 and prev.cobranca.valor > 0:
                    ctx.notas.emitir(atendente, prev.ticket.id, tomador)
            relogio.momento = datetime.combine(dia, time(19, 0))
            ctx.caixa.fechar(atendente, ctx.caixa.resumo_do_usuario(atendente).dinheiro_esperado)
    relogio.momento = agora
    if ctx.caixa.caixa_do_usuario(atendente) is None:
        ctx.caixa.abrir(atendente, Decimal("80.00"))
    if ja_tem_hoje:
        print("Estadias de hoje já existiam; só o histórico foi acrescentado.")
        ctx.banco.fechar()
        return
    finalizadas = [("CMP1A11", TipoCliente.HORISTA, 25, 40, FormaPagamento.DINHEIRO),
                   ("CMP2B22", TipoCliente.HORISTA, 140, 95, FormaPagamento.CARTAO_CREDITO),
                   ("DIA1A11", TipoCliente.DIARISTA, 200, 150, FormaPagamento.PIX),
                   ("MEN1A11", TipoCliente.MENSALISTA, 210, 180, FormaPagamento.PIX)]
    abertas = [("CMP3C33", TipoCliente.HORISTA, 75), ("CMP4D44", TipoCliente.HORISTA, 18),
               ("DIA2B22", TipoCliente.DIARISTA, 120), ("MEN2B22", TipoCliente.MENSALISTA, 45)]
    for placa, tipo, entrou_ha, ficou, forma in finalizadas:
        relogio.momento = agora - timedelta(minutes=entrou_ha + ficou // 4)
        _entrar(ctx, atendente, placa, tipo, rng)
        relogio.momento += timedelta(minutes=ficou)
        sair(ctx, atendente, placa, forma, rng)
    for placa, tipo, entrou_ha in abertas:
        relogio.momento = agora - timedelta(minutes=entrou_ha)
        _entrar(ctx, atendente, placa, tipo, rng)
    relogio.momento = agora
    print("Complemento criado: usuário atendente / atendente123; 6 dias de histórico (caixas fechados, algumas notas fiscais) e hoje: 4 estadias finalizadas e 4 em aberto.")
    ctx.banco.fechar()


def _entrar(ctx, ator, placa, tipo, rng) -> None:
    if tipo is TipoCliente.HORISTA:
        ctx.estacionamento.registrar_entrada(ator, placa, tipo, rng.choice(MODELOS), rng.choice(CORES))
    else:
        ctx.estacionamento.registrar_entrada(ator, placa, tipo)


if __name__ == "__main__":
    analisador = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analisador.add_argument("--banco", type=Path, help="caminho do arquivo .db (padrão: pasta de dados do sistema)")
    analisador.add_argument("--recriar", action="store_true", help="apaga o banco existente antes de popular")
    analisador.add_argument("--complementar", action="store_true",
                            help="só acrescenta o usuário 'atendente' e estadias de hoje (não apaga nada)")
    args = analisador.parse_args()
    destino = args.banco or pasta_de_dados() / "estacionamento.db"
    if args.complementar:
        complementar(destino)
        sys.exit(0)
    if args.recriar and destino.exists():
        destino.unlink()
        print(f"Banco removido: {destino}")
    popular(destino)
