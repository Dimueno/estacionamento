"""Portas: contratos que a infraestrutura (banco, arquivos, relógio, impressora) deve cumprir.

O núcleo só conhece estas interfaces. Na versão web, basta implementá-las
com outro banco (ex.: PostgreSQL) e reaproveitar todos os serviços.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from datetime import datetime
from pathlib import Path
from typing import Protocol

from ..entidades import (
    Caixa,
    Cliente,
    ConfigImpressao,
    Configuracao,
    Pagamento,
    Tabela,
    TabelaPrecos,
    Ticket,
    TipoCliente,
    Usuario,
)
from ..regras.recibo import Recibo


class Relogio(Protocol):
    def agora(self) -> datetime: ...


class HasheadorSenha(Protocol):
    def gerar(self, senha: str) -> str: ...
    def verificar(self, senha: str, senha_hash: str) -> bool: ...


class Transacao(Protocol):
    """Agrupa várias gravações: tudo é salvo ou nada é salvo."""

    def __call__(self) -> AbstractContextManager: ...


class RepositorioUsuarios(Protocol):
    def salvar(self, usuario: Usuario) -> Usuario: ...
    def buscar_por_login(self, login: str) -> Usuario | None: ...
    def listar(self) -> list[Usuario]: ...


class RepositorioClientes(Protocol):
    def salvar(self, cliente: Cliente) -> Cliente:
        """Grava o cliente com seus veículos e plano mensal."""
        ...
    def buscar_por_id(self, cliente_id: int) -> Cliente | None: ...
    def buscar_por_placa(self, placa: str) -> Cliente | None: ...
    def listar(self, apenas_ativos: bool = True, busca: str = "") -> list[Cliente]: ...


class RepositorioTickets(Protocol):
    def salvar(self, ticket: Ticket) -> Ticket: ...
    def buscar_por_id(self, ticket_id: int) -> Ticket | None: ...
    def buscar_aberto_por_placa(self, placa: str) -> Ticket | None: ...
    def contar_abertos(self) -> int: ...
    def listar_abertos(self) -> list[Ticket]: ...
    def listar_no_periodo(self, inicio: datetime, fim: datetime) -> list[Ticket]:
        """Tickets que estiveram no pátio em algum momento de [inicio, fim)."""
        ...
    def contar_usos(self, cliente_id: int, tipo: TipoCliente, inicio: datetime, fim: datetime) -> int:
        """Quantos tickets do cliente (nesse tipo) tiveram entrada em [inicio, fim)."""
        ...
    def contar_usos_por_placa(self, placa: str, tipo: TipoCliente, inicio: datetime, fim: datetime) -> int: ...


class RepositorioCaixa(Protocol):
    def salvar_caixa(self, caixa: Caixa) -> Caixa: ...
    def buscar_caixa_aberto_do_usuario(self, usuario_id: int) -> Caixa | None: ...
    def buscar_caixa(self, caixa_id: int) -> Caixa | None: ...
    def listar_caixas_abertos(self) -> list[Caixa]: ...
    def registrar_pagamento(self, pagamento: Pagamento) -> Pagamento: ...
    def listar_pagamentos_do_caixa(self, caixa_id: int) -> list[Pagamento]: ...
    def listar_pagamentos_no_periodo(
        self, inicio: datetime, fim: datetime, usuario_id: int | None = None
    ) -> list[Pagamento]: ...
    def listar_caixas_no_periodo(self, inicio: datetime, fim: datetime) -> list[Caixa]: ...


class RepositorioConfiguracao(Protocol):
    def obter_tabela_precos(self) -> TabelaPrecos: ...
    def salvar_tabela_precos(self, tabela: TabelaPrecos) -> None: ...
    def obter_configuracao(self) -> Configuracao: ...
    def salvar_configuracao(self, configuracao: Configuracao) -> None: ...
    def obter_secao(self, nome: str) -> dict | None:
        """Seções livres (dados da empresa, impressão, leitor, descontos) guardadas como dicionário."""
        ...
    def salvar_secao(self, nome: str, dados: dict) -> None: ...


class GeradorBackup(Protocol):
    def copiar_para(self, destino: Path, progresso=None) -> None: ...
    def verificar(self, arquivo: Path) -> bool: ...
    def restaurar_de(self, origem: Path) -> None: ...


class Exportador(Protocol):
    def exportar(self, caminho: Path, tabela: Tabela) -> None: ...


class Impressora(Protocol):
    def imprimir(self, recibo: Recibo, config: ConfigImpressao) -> str:
        """Imprime (ou salva) o recibo e devolve uma mensagem para o usuário."""
        ...
    def listar_impressoras(self) -> list[str]: ...
    def impressora_padrao(self) -> str: ...


__all__ = [
    "Exportador", "GeradorBackup", "HasheadorSenha", "Impressora", "RepositorioCaixa",
    "RepositorioClientes", "RepositorioConfiguracao", "RepositorioTickets",
    "RepositorioUsuarios", "Relogio", "Transacao",
]


# ---------------------------------------------------------------- pagamentos e fiscal
from dataclasses import dataclass as _dataclass  # noqa: E402
from decimal import Decimal as _Decimal  # noqa: E402


@_dataclass(frozen=True)
class CobrancaPix:
    txid: str
    copia_e_cola: str          # código "Pix copia e cola" (BR Code) que também vira QR Code
    simulado: bool = True


@_dataclass(frozen=True)
class AutorizacaoCartao:
    codigo: str
    nsu: str = ""
    bandeira: str = ""
    simulado: bool = True


@_dataclass(frozen=True)
class ResultadoEmissao:
    numero: int
    serie: str
    codigo_verificacao: str
    simulado: bool = True


class ProvedorPix(Protocol):
    """Gera a cobrança Pix. Hoje: simulador (BR Code estático). Futuro: PSP/banco com webhook de confirmação."""

    def criar_cobranca(self, valor: _Decimal, txid: str, descricao: str, chave: str, nome: str, cidade: str) -> CobrancaPix: ...


class ProvedorCartao(Protocol):
    """Autoriza pagamento no cartão. Hoje: simulador. Futuro: TEF/maquininha integrada."""

    def autorizar(self, valor: _Decimal, tipo: str) -> AutorizacaoCartao: ...


class EmissorNotaFiscal(Protocol):
    """Emite a nota fiscal (NFS-e). Hoje: simulador. Futuro: API de emissão (município/agregador)."""

    def emitir(self, nota, config_fiscal, prestador, numero_sugerido: int) -> ResultadoEmissao: ...
