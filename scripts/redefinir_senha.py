"""Último recurso: redefine a senha de um usuário (padrão: admin) para uma senha provisória.

Exige acesso a este computador. A senha precisa ser trocada no próximo login.

Uso:
    py scripts\\redefinir_senha.py                      # admin -> senha inicial
    py scripts\\redefinir_senha.py --usuario operador --senha NovaSenha1
    py scripts\\redefinir_senha.py --banco "C:\\caminho\\estacionamento.db"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from estacionamento.composicao import criar_contexto, pasta_de_dados  # noqa: E402
from estacionamento.nucleo.servicos.autenticacao import SENHA_INICIAL  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--usuario", default="admin")
    p.add_argument("--senha", default=SENHA_INICIAL, help="senha provisória (padrão: a senha inicial do sistema)")
    p.add_argument("--banco", default=None, help="caminho do .db (padrão: pasta de dados do sistema)")
    a = p.parse_args()
    banco = Path(a.banco) if a.banco else pasta_de_dados() / "estacionamento.db"
    if not banco.exists():
        sys.exit(f"Banco não encontrado: {banco}")
    ctx = criar_contexto(banco)
    ctx.autenticacao.redefinir_localmente(a.usuario, a.senha)
    ctx.banco.fechar()
    print(f"Senha de '{a.usuario}' redefinida em {banco}. Será pedido para trocá-la no próximo login.")


if __name__ == "__main__":
    main()
