"""Ponto de entrada do aplicativo desktop."""

from __future__ import annotations

import logging

from .composicao import criar_contexto, pasta_de_dados


def _tela_nitida() -> None:
    """No Windows, evita a interface borrada em telas com escala acima de 100%."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001 - recurso opcional (não existe fora do Windows)
        pass
    try:                                  # identidade própria na barra de tarefas (ícone "P", não o do Python)
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Estacionamento.Desktop.2")
    except Exception:  # noqa: BLE001
        pass


def main() -> None:
    _tela_nitida()
    pasta = pasta_de_dados()
    pasta.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=pasta / "erros.log", level=logging.ERROR,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    contexto = criar_contexto()          # cria o banco automaticamente na primeira execução
    from .interface.app import Aplicacao
    Aplicacao(contexto).mainloop()


if __name__ == "__main__":
    main()
