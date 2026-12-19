"""Permissões por perfil: administrador (acesso total) e usuário comum."""

from __future__ import annotations

from enum import Enum

from ..entidades.enums import Perfil
from ..entidades.modelos import Usuario
from ..excecoes import AcessoNegado


class Permissao(Enum):
    OPERAR_ESTACIONAMENTO = "operar entradas e saídas"
    OPERAR_CAIXA = "operar o caixa"
    GERENCIAR_CLIENTES = "gerenciar clientes"
    VER_RELATORIO_DO_DIA = "ver o relatório do dia"
    VER_RELATORIOS_GERENCIAIS = "ver relatórios gerenciais"
    CONFIGURAR_SISTEMA = "alterar as configurações"
    GERENCIAR_USUARIOS = "gerenciar usuários"
    FAZER_BACKUP = "fazer backup"
    VER_CAIXAS_DE_TODOS = "ver o caixa de outros usuários"


_USUARIO_COMUM = {
    Permissao.OPERAR_ESTACIONAMENTO,
    Permissao.OPERAR_CAIXA,
    Permissao.GERENCIAR_CLIENTES,
    Permissao.VER_RELATORIO_DO_DIA,   # somente os próprios lançamentos
}

_PERMISSOES = {
    Perfil.OPERADOR: _USUARIO_COMUM,
    Perfil.ADMINISTRADOR: set(Permissao),
}


def tem_permissao(perfil: Perfil, permissao: Permissao) -> bool:
    return permissao in _PERMISSOES[perfil]


def exigir(usuario: Usuario, permissao: Permissao) -> None:
    if not usuario.ativo or not tem_permissao(usuario.perfil, permissao):
        raise AcessoNegado(f"Seu perfil não tem permissão para {permissao.value}.")
