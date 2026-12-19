"""Backup do banco com um clique."""

from __future__ import annotations

from pathlib import Path

from ..entidades import Usuario
from ..excecoes import ErroDeRegra
from ..portas import GeradorBackup, Relogio
from ..regras.permissoes import Permissao, exigir


class ServicoBackup:
    def __init__(self, gerador: GeradorBackup, relogio: Relogio, pasta_padrao: Path) -> None:
        self._gerador = gerador
        self._relogio = relogio
        self._pasta_padrao = pasta_padrao

    @property
    def pasta_padrao(self) -> Path:
        return self._pasta_padrao

    def gerar(self, ator: Usuario, pasta: Path | None = None) -> Path:
        exigir(ator, Permissao.FAZER_BACKUP)
        pasta = Path(pasta or self._pasta_padrao)
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / f"backup_estacionamento_{self._relogio.agora():%Y%m%d_%H%M%S}.db"
        self._gerador.copiar_para(destino)
        return destino

    PREFIXO_AUTOMATICO = "backup_fechamento_"

    def gerar_ao_fechar(self, progresso=None, manter: int = 30) -> Path:
        """Backup automático feito pelo próprio sistema ao encerrar (não depende de perfil de usuário).

        `progresso(fração, mensagem)` alimenta a barra de progresso. Mantém só os `manter` mais recentes."""
        def avisar(fracao: float, mensagem: str) -> None:
            if progresso:
                progresso(max(0.0, min(1.0, fracao)), mensagem)

        avisar(0.0, "Preparando o backup…")
        pasta = self._pasta_padrao
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / f"{self.PREFIXO_AUTOMATICO}{self._relogio.agora():%Y%m%d_%H%M%S}.db"
        avisar(0.05, "Copiando os dados…")
        self._gerador.copiar_para(destino, lambda f: avisar(0.05 + f * 0.8, "Copiando os dados…"))
        avisar(0.9, "Conferindo a integridade da cópia…")
        if not self._gerador.verificar(destino):
            destino.unlink(missing_ok=True)
            raise ErroDeRegra("A cópia de segurança não passou na verificação de integridade.")
        antigos = sorted(pasta.glob(f"{self.PREFIXO_AUTOMATICO}*.db"))[:-manter]
        for velho in antigos:
            velho.unlink(missing_ok=True)
        avisar(1.0, "Backup concluído.")
        return destino

    def restaurar(self, ator: Usuario, arquivo: Path) -> Path:
        """Restaura um backup. Antes, guarda uma cópia dos dados atuais; devolve o caminho dessa cópia."""
        exigir(ator, Permissao.FAZER_BACKUP)
        pasta = self._pasta_padrao
        pasta.mkdir(parents=True, exist_ok=True)
        seguranca = pasta / f"antes_de_restaurar_{self._relogio.agora():%Y%m%d_%H%M%S}.db"
        self._gerador.copiar_para(seguranca)
        try:
            self._gerador.restaurar_de(Path(arquivo))
        except ValueError as erro:
            raise ErroDeRegra(str(erro)) from None
        return seguranca
