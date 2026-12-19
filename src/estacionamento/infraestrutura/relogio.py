"""Relógios: do sistema, sincronizado com a internet e fixo (testes)."""

from __future__ import annotations

import threading
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

# Sites usados só para ler o cabeçalho "Date" (hora oficial UTC). Nenhum dado do sistema é enviado.
FONTES_DE_HORA = (
    "https://www.google.com",
    "https://www.cloudflare.com",
    "https://www.microsoft.com",
)
LIMITE_DE_AJUSTE = timedelta(hours=12)   # ajustes maiores que isso são ignorados (provável erro)


class RelogioSistema:
    def agora(self) -> datetime:
        return datetime.now().replace(microsecond=0)


class RelogioSincronizado:
    """Hora do computador corrigida pela hora da internet (quando disponível).

    Se a internet falhar, usa o relógio do sistema sem avisar erro: o estacionamento não pode parar.
    """

    def __init__(self, usar_internet: bool = True, buscar_hora_utc=None) -> None:
        self.usar_internet = usar_internet
        self.deslocamento = timedelta(0)
        self.fonte = "sistema"
        self._buscar = buscar_hora_utc or self._buscar_na_web

    def agora(self) -> datetime:
        base = datetime.now()
        if self.usar_internet:
            base += self.deslocamento
        return base.replace(microsecond=0)

    @staticmethod
    def _buscar_na_web(url: str, timeout: float) -> datetime:
        requisicao = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "relogio-estacionamento"})
        with urllib.request.urlopen(requisicao, timeout=timeout) as resposta:
            return parsedate_to_datetime(resposta.headers["Date"]).astimezone(timezone.utc)

    def sincronizar(self, timeout: float = 4.0) -> bool:
        """Consulta a hora na internet. Devolve True se conseguiu ajustar."""
        for url in FONTES_DE_HORA:
            try:
                inicio = datetime.now(timezone.utc)
                hora_servidor = self._buscar(url, timeout)
                fim = datetime.now(timezone.utc)
                deslocamento = hora_servidor - (inicio + (fim - inicio) / 2)
            except Exception:  # noqa: BLE001 - qualquer falha de rede cai para o relógio do sistema
                continue
            if abs(deslocamento) <= LIMITE_DE_AJUSTE:
                self.deslocamento = deslocamento
                self.fonte = "internet"
                return True
        self.fonte = "sistema"
        return False

    def sincronizar_em_segundo_plano(self, ao_terminar=None) -> None:
        def tarefa() -> None:
            ok = self.sincronizar()
            if ao_terminar:
                ao_terminar(ok)
        threading.Thread(target=tarefa, daemon=True).start()


class RelogioFixo:
    """Relógio controlável, usado nos testes e no script de dados de exemplo."""

    def __init__(self, momento: datetime) -> None:
        self.momento = momento

    def agora(self) -> datetime:
        return self.momento
