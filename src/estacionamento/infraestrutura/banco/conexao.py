"""Conexão SQLite, criação automática do banco, transações e backup."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .esquema import ESQUEMA, VERSAO_ESQUEMA
from .migracoes import migrar_1_para_2, migrar_2_para_3, migrar_3_para_4, migrar_4_para_5

MIGRACOES = {1: migrar_1_para_2, 2: migrar_2_para_3, 3: migrar_3_para_4, 4: migrar_4_para_5}      # versão de origem -> função que leva à próxima


class Banco:
    """Uma conexão compartilhada por todos os repositórios.

    A conexão fica em modo autocommit; `transacao()` agrupa várias gravações
    (tudo ou nada) e aceita aninhamento.
    """

    def __init__(self, caminho: str | Path) -> None:
        self.caminho = str(caminho)
        if self.caminho != ":memory:":
            Path(self.caminho).parent.mkdir(parents=True, exist_ok=True)
        self.conexao = sqlite3.connect(self.caminho, isolation_level=None)
        self.conexao.row_factory = sqlite3.Row
        self.conexao.execute("PRAGMA foreign_keys = ON")
        self._profundidade = 0
        self._criar_se_necessario()

    def _criar_se_necessario(self) -> None:
        """Primeira execução: cria todas as tabelas automaticamente."""
        versao = self.conexao.execute("PRAGMA user_version").fetchone()[0]
        if versao == 0:
            self.conexao.executescript(ESQUEMA)
            self.conexao.execute(f"PRAGMA user_version = {VERSAO_ESQUEMA}")
            return
        if versao > VERSAO_ESQUEMA:
            raise RuntimeError(
                "Este banco foi criado por uma versão mais nova do sistema. Atualize o aplicativo para abri-lo.")
        if versao < VERSAO_ESQUEMA:
            self._backup_antes_de_atualizar(versao)
        while versao < VERSAO_ESQUEMA:                      # atualizações de estrutura, uma por uma
            MIGRACOES[versao](self.conexao)
            versao += 1

    def _backup_antes_de_atualizar(self, versao: int) -> None:
        """Antes de mexer na estrutura, guarda uma cópia do banco (os dados nunca são perdidos)."""
        if self.caminho == ":memory:":
            return
        pasta = Path(self.caminho).parent / "backups"
        pasta.mkdir(parents=True, exist_ok=True)
        self.copiar_para(pasta / f"antes_da_atualizacao_v{versao}_{datetime.now():%Y%m%d_%H%M%S}.db")

    def restaurar_de(self, origem: Path) -> None:
        """Substitui o conteúdo do banco por um backup (validado antes). Atualiza a estrutura se for antigo."""
        origem = Path(origem)
        try:
            fonte = sqlite3.connect(f"file:{origem.as_posix()}?mode=ro", uri=True)
        except sqlite3.Error as erro:
            raise ValueError("Não foi possível abrir o arquivo de backup.") from erro
        try:
            try:
                ok = fonte.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                versao = fonte.execute("PRAGMA user_version").fetchone()[0]
                tabelas = {l[0] for l in fonte.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            except sqlite3.Error as erro:
                raise ValueError("O arquivo escolhido não é um backup válido do sistema.") from erro
            if not ok or not {"usuarios", "tickets", "caixas"} <= tabelas:
                raise ValueError("O arquivo escolhido não é um backup válido do sistema.")
            if versao > VERSAO_ESQUEMA:
                raise ValueError("Este backup é de uma versão mais nova do sistema. Atualize o aplicativo primeiro.")
            fonte.backup(self.conexao)
        finally:
            fonte.close()
        self.conexao.execute("PRAGMA foreign_keys = ON")
        self._criar_se_necessario()

    @contextmanager
    def transacao(self):
        externa = self._profundidade == 0
        if externa:
            self.conexao.execute("BEGIN")
        self._profundidade += 1
        try:
            yield
        except BaseException:
            self._profundidade -= 1
            if externa:
                self.conexao.execute("ROLLBACK")
            raise
        else:
            self._profundidade -= 1
            if externa:
                self.conexao.execute("COMMIT")

    def __call__(self):
        return self.transacao()

    def copiar_para(self, destino: Path, progresso=None) -> None:
        """Backup consistente usando a API de backup do SQLite.

        `progresso(fração)` (0..1) é chamado a cada bloco copiado, quando informado."""
        copia = sqlite3.connect(str(destino))
        try:
            if progresso is None:
                self.conexao.backup(copia)
            else:
                def _bloco(_status, restantes, total):
                    progresso(1.0 if total == 0 else (total - restantes) / total)
                self.conexao.backup(copia, pages=20, progress=_bloco)
        finally:
            copia.close()

    @staticmethod
    def verificar(arquivo: Path) -> bool:
        """Abre a cópia e confere a integridade (PRAGMA integrity_check)."""
        con = sqlite3.connect(str(arquivo))
        try:
            return con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        finally:
            con.close()

    def fechar(self) -> None:
        self.conexao.close()
