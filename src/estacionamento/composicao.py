"""Monta as camadas: banco -> repositórios -> serviços do núcleo."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .infraestrutura.banco.conexao import Banco
from .infraestrutura.banco.repositorios import (
    RepositorioCaixaSqlite, RepositorioClientesSqlite, RepositorioConfiguracaoSqlite, RepositorioNotasSqlite, RepositorioTomadoresSqlite,
    RepositorioTicketsSqlite, RepositorioUsuariosSqlite,
)
from .infraestrutura.exportacao import ExportadorArquivos
from .infraestrutura.cep import ConsultaCep
from .infraestrutura.impressao import GeradorQr, ImpressoraSistema
from .infraestrutura.pagamentos import SimuladorCartao, SimuladorEmissorNota, SimuladorPix
from .infraestrutura.relogio import RelogioSincronizado
from .infraestrutura.seguranca.hash_senha import HasheadorScrypt
from .nucleo.servicos.autenticacao import ServicoAutenticacao
from .nucleo.servicos.backup import ServicoBackup
from .nucleo.servicos.segunda_via import ServicoSegundaVia
from .nucleo.servicos.caixa import ServicoCaixa
from .nucleo.servicos.clientes import ServicoClientes
from .nucleo.servicos.configuracao import ServicoConfiguracao
from .nucleo.servicos.estacionamento import ServicoEstacionamento
from .nucleo.servicos.impressao import ServicoImpressao
from .nucleo.servicos.notas import ServicoNotaFiscal
from .nucleo.servicos.pagamentos import ServicoPagamentos
from .nucleo.servicos.relatorios import ServicoRelatorios


ARQUIVO_REDEFINICAO = "REDEFINIR_SENHA_ADMIN.txt"


def aplicar_redefinicao_por_arquivo(autenticacao, pasta: Path) -> bool:
    """Recuperação de último recurso: se a pasta de dados tiver REDEFINIR_SENHA_ADMIN.txt, a 1ª linha vira a
    senha provisória do 'admin' (troca obrigatória no próximo login) e o arquivo é apagado. Exige acesso à máquina."""
    arquivo = Path(pasta) / ARQUIVO_REDEFINICAO
    if not arquivo.is_file():
        return False
    try:
        linhas = arquivo.read_text(encoding="utf-8-sig").splitlines()
        senha = (linhas[0] if linhas else "").strip()
        autenticacao.redefinir_localmente("admin", senha)
    except Exception:  # noqa: BLE001 - arquivo inválido: mantém tudo como está e deixa o arquivo para correção
        return False
    arquivo.unlink(missing_ok=True)
    return True


def pasta_de_dados() -> Path:
    """Onde ficam o banco, os backups e os recibos: %LOCALAPPDATA%\\Estacionamento (ou ESTACIONAMENTO_DADOS)."""
    personalizada = os.environ.get("ESTACIONAMENTO_DADOS")
    if personalizada:
        return Path(personalizada)
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "Estacionamento"
    return Path.home() / ".estacionamento"


@dataclass
class Contexto:
    banco: Banco
    relogio: object
    exportador: ExportadorArquivos
    qr: GeradorQr
    autenticacao: ServicoAutenticacao
    estacionamento: ServicoEstacionamento
    clientes: ServicoClientes
    caixa: ServicoCaixa
    relatorios: ServicoRelatorios
    configuracao: ServicoConfiguracao
    impressao: ServicoImpressao
    backup: ServicoBackup
    pagamentos: ServicoPagamentos
    notas: ServicoNotaFiscal
    pasta_dados: Path
    cep: ConsultaCep | None = None
    segunda_via: ServicoSegundaVia | None = None


def criar_contexto(caminho_banco: str | Path | None = None, relogio=None, pasta_backup: Path | None = None,
                   pasta_recibos: Path | None = None) -> Contexto:
    """Cria o banco (se não existir) e liga todos os serviços."""
    pasta = pasta_de_dados()
    caminho = caminho_banco if caminho_banco is not None else pasta / "estacionamento.db"
    banco = Banco(caminho)
    relogio = relogio or RelogioSincronizado()

    usuarios = RepositorioUsuariosSqlite(banco)
    tickets = RepositorioTicketsSqlite(banco)
    clientes = RepositorioClientesSqlite(banco)
    caixas = RepositorioCaixaSqlite(banco)
    config_repo = RepositorioConfiguracaoSqlite(banco)

    autenticacao = ServicoAutenticacao(usuarios, HasheadorScrypt())
    autenticacao.garantir_administrador_inicial()
    if str(caminho) != ":memory:":
        aplicar_redefinicao_por_arquivo(autenticacao, Path(caminho).parent)
    configuracao = ServicoConfiguracao(config_repo, tickets)
    pasta_logo = pasta if str(caminho) == ":memory:" else Path(caminho).parent

    impressao = ServicoImpressao(ImpressoraSistema(pasta_recibos or pasta / "recibos", relogio), configuracao,
                                 usuarios, pasta_logo)
    repo_notas = RepositorioNotasSqlite(banco)
    notas = ServicoNotaFiscal(repo_notas, tickets, configuracao, SimuladorEmissorNota(), relogio, banco.transacao,
                              RepositorioTomadoresSqlite(banco))

    return Contexto(
        banco=banco,
        relogio=relogio,
        exportador=ExportadorArquivos(),
        qr=GeradorQr(),
        autenticacao=autenticacao,
        estacionamento=ServicoEstacionamento(
            tickets, clientes, caixas, config_repo, relogio, banco.transacao, configuracao.config_descontos),
        clientes=ServicoClientes(
            clientes, tickets, caixas, config_repo, relogio, banco.transacao,
            lambda: configuracao.config_descontos().mensalista),
        caixa=ServicoCaixa(caixas, relogio, tickets, clientes),
        relatorios=ServicoRelatorios(tickets, caixas, relogio),
        configuracao=configuracao,
        impressao=impressao,
        backup=ServicoBackup(banco, relogio, pasta_backup or pasta / "backups"),
        pagamentos=ServicoPagamentos(SimuladorPix(), SimuladorCartao(), configuracao),
        notas=notas,
        pasta_dados=pasta_logo,
        cep=ConsultaCep(),
        segunda_via=ServicoSegundaVia(caixas, tickets, clientes, notas, impressao, relogio),
    )
