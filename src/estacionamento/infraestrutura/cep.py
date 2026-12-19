"""Consulta de endereço por CEP (ViaCEP, com BrasilAPI de reserva). Só envia o CEP; nenhum dado pessoal."""

from __future__ import annotations

import json
import urllib.request

from ..nucleo.regras.validacao import somente_digitos

_FONTES = (
    ("https://viacep.com.br/ws/{}/json/", lambda d: None if d.get("erro") else {
        "logradouro": d.get("logradouro", ""), "bairro": d.get("bairro", ""),
        "cidade": d.get("localidade", ""), "uf": d.get("uf", "")}),
    ("https://brasilapi.com.br/api/cep/v1/{}", lambda d: {
        "logradouro": d.get("street", ""), "bairro": d.get("neighborhood", ""),
        "cidade": d.get("city", ""), "uf": d.get("state", "")}),
)


class ConsultaCep:
    def __init__(self, tempo_limite: float = 5.0) -> None:
        self._tempo = tempo_limite

    def buscar(self, cep: str) -> dict | None:
        """Devolve {logradouro, bairro, cidade, uf}, ou None se o CEP não existe. Levanta OSError sem internet."""
        digitos = somente_digitos(cep)
        if len(digitos) != 8:
            return None
        ultimo_erro: Exception | None = None
        inexistente = False
        for url, extrair in _FONTES:
            try:
                req = urllib.request.Request(url.format(digitos), headers={"User-Agent": "Estacionamento-Desktop"})
                with urllib.request.urlopen(req, timeout=self._tempo) as resposta:
                    achado = extrair(json.loads(resposta.read().decode("utf-8")))
                if achado:
                    return achado
                inexistente = True
            except urllib.error.HTTPError as erro:
                if erro.code in (400, 404):
                    inexistente = True
                else:
                    ultimo_erro = erro
            except (OSError, ValueError) as erro:
                ultimo_erro = erro
        if inexistente:
            return None
        raise OSError("Sem conexão para consultar o CEP.") from ultimo_erro
