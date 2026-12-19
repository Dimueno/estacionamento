"""Acesso aos arquivos de imagem/ícone (funciona rodando do código e dentro do .exe)."""

from __future__ import annotations

import sys
from pathlib import Path


def caminho(nome: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    if hasattr(sys, "_MEIPASS"):
        return base / "estacionamento" / "interface" / "recursos" / nome
    return Path(__file__).resolve().parent / "recursos" / nome
