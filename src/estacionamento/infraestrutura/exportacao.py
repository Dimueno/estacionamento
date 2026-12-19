"""Exportação de relatórios para CSV (abre direto no Excel) e XLSX."""

from __future__ import annotations

import csv
from pathlib import Path

from ..nucleo.entidades import Tabela
from ..nucleo.excecoes import ErroDeRegra


class ExportadorArquivos:
    def exportar(self, caminho: Path, tabela: Tabela) -> None:
        caminho = Path(caminho)
        sufixo = caminho.suffix.lower()
        if sufixo == ".csv":
            self._csv(caminho, tabela)
        elif sufixo == ".xlsx":
            self._xlsx(caminho, tabela)
        else:
            raise ErroDeRegra("Formato não suportado. Use .csv ou .xlsx.")

    @staticmethod
    def _csv(caminho: Path, tabela: Tabela) -> None:
        # utf-8-sig + ';' => acentos e colunas corretos no Excel em português
        with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
            escritor = csv.writer(arquivo, delimiter=";")
            escritor.writerow([tabela.titulo])
            escritor.writerow(tabela.cabecalhos)
            escritor.writerows(tabela.linhas)

    @staticmethod
    def _xlsx(caminho: Path, tabela: Tabela) -> None:
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font
        except ImportError:
            raise ErroDeRegra("Para exportar em XLSX instale o openpyxl (pip install openpyxl).") from None
        planilha = Workbook()
        aba = planilha.active
        aba.title = "Relatório"
        aba.append([tabela.titulo])
        aba["A1"].font = Font(bold=True, size=13)
        aba.append(list(tabela.cabecalhos))
        for celula in aba[2]:
            celula.font = Font(bold=True)
        for linha in tabela.linhas:
            aba.append(list(linha))
        for coluna in aba.columns:
            largura = max(len(str(c.value or "")) for c in coluna[1:] or coluna)
            aba.column_dimensions[coluna[0].column_letter].width = min(60, largura + 3)
        planilha.save(caminho)
