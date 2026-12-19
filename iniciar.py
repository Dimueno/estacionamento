"""Atalho para rodar o sistema a partir do código-fonte (e ponto de entrada do PyInstaller)."""

import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from estacionamento.main import main  # noqa: E402

if __name__ == "__main__":
    nome = Path(sys.executable if getattr(sys, "frozen", False) else sys.argv[0]).stem.lower()
    if nome.startswith("desinstal") or "--desinstalar" in sys.argv:      # Desinstalar.exe = cópia deste programa
        from estacionamento.instalador import principal
        principal()
    else:
        main()
