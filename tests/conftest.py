from datetime import datetime
from decimal import Decimal

import pytest

from estacionamento.composicao import criar_contexto
from estacionamento.infraestrutura.relogio import RelogioFixo
from estacionamento.nucleo.entidades import Perfil, TabelaPrecos
from estacionamento.nucleo.servicos.clientes import (
    FormularioCliente, FormularioPlano, FormularioVeiculo,
)


@pytest.fixture
def tabela() -> TabelaPrecos:
    """Primeira hora R$ 8, adicional R$ 5, tolerância 10 min, diária R$ 45, mensal R$ 320."""
    return TabelaPrecos(
        primeira_hora=Decimal("8.00"), hora_adicional=Decimal("5.00"),
        tolerancia_minutos=10, diaria=Decimal("45.00"), mensalidade=Decimal("320.00"),
    )


@pytest.fixture
def relogio() -> RelogioFixo:
    return RelogioFixo(datetime(2026, 12, 18, 10, 0, 0))


@pytest.fixture
def ctx(relogio, tmp_path):
    contexto = criar_contexto(":memory:", relogio=relogio, pasta_backup=tmp_path / "backups",
                              pasta_recibos=tmp_path / "recibos")
    yield contexto
    contexto.banco.fechar()


@pytest.fixture
def admin(ctx):
    return ctx.autenticacao.entrar("admin", "admin123")


@pytest.fixture
def operador(ctx, admin):
    ctx.autenticacao.criar(admin, "maria", "Maria", "senha123", Perfil.OPERADOR)
    return ctx.autenticacao.entrar("maria", "senha123")


def formulario(nome="JOÃO CLIENTE", placas=("MEN1234",), plano_dia=None, **extra) -> FormularioCliente:
    """Formulário de cliente pronto; com plano_dia informado, já tem plano mensal."""
    return FormularioCliente(
        nome=nome,
        veiculos=[FormularioVeiculo(p, "CIVIC", "Preto") for p in placas],
        plano=FormularioPlano(dia_vencimento=plano_dia, adesao=extra.pop("adesao", None)) if plano_dia else None,
        **extra,
    )
