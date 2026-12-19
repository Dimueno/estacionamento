"""Ponto de entrada do instalador (empacotado como Instalar_Estacionamento.exe)."""

import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from estacionamento.instalador import principal  # noqa: E402

if __name__ == "__main__":
    principal()
