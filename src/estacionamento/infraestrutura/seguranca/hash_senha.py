"""Hash de senha com scrypt (biblioteca padrão), sal aleatório por senha.

Formato salvo: scrypt$N$r$p$<sal em hex>$<hash em hex>
A senha nunca é guardada em texto puro.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

_N, _R, _P = 2**14, 8, 1
_TAMANHO = 32


class HasheadorScrypt:
    def gerar(self, senha: str) -> str:
        sal = secrets.token_bytes(16)
        derivado = hashlib.scrypt(senha.encode("utf-8"), salt=sal, n=_N, r=_R, p=_P, dklen=_TAMANHO)
        return f"scrypt${_N}${_R}${_P}${sal.hex()}${derivado.hex()}"

    def verificar(self, senha: str, senha_hash: str) -> bool:
        try:
            algoritmo, n, r, p, sal_hex, hash_hex = senha_hash.split("$")
            if algoritmo != "scrypt":
                return False
            esperado = bytes.fromhex(hash_hex)
            derivado = hashlib.scrypt(
                senha.encode("utf-8"), salt=bytes.fromhex(sal_hex),
                n=int(n), r=int(r), p=int(p), dklen=len(esperado),
            )
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(derivado, esperado)
