"""Prévia do recibo na tela (com QR Code) e botão de imprimir."""

from __future__ import annotations

import base64
import textwrap
import tkinter as tk
from tkinter import ttk

from ...nucleo.regras.recibo import Recibo
from .dialogos import Modal
from .util import executar

MONO = "Consolas"


class DialogoRecibo(Modal):
    def __init__(self, pai, contexto, recibo: Recibo, titulo: str = "Recibo") -> None:
        self.contexto, self.recibo = contexto, recibo
        self.colunas = min(contexto.impressao.colunas(), 48)
        largura = self.colunas * 9 + 130
        super().__init__(pai, titulo, max(largura, 470), 0)
        self._imagem = None

        cabecalho = ttk.Frame(self)
        cabecalho.pack(fill="x", padx=16, pady=(14, 6))
        ttk.Label(cabecalho, text=titulo, style="Secao.TLabel").pack(side="left")
        ttk.Label(cabecalho, text="Prévia do que será impresso", style="Sutil.TLabel").pack(side="right")

        papel = ttk.Frame(self, style="Cartao.TFrame", padding=(14, 12))
        self._papel = papel
        papel.rowconfigure(0, weight=1)
        papel.columnconfigure(0, weight=1)
        self.texto = tk.Text(papel, width=self.colunas, wrap="none", relief="flat", background="white",
                             font=(MONO, 10), borderwidth=0, highlightthickness=0, cursor="arrow", padx=4)
        barra = ttk.Scrollbar(papel, orient="vertical", command=self.texto.yview)
        self.texto.configure(yscrollcommand=barra.set)
        self.texto.grid(row=0, column=0, sticky="nsew")
        barra.grid(row=0, column=1, sticky="ns")
        self._desenhar()

        self.var_status = tk.StringVar()
        # botões e status são empacotados ANTES do papel, no rodapé: se a tela for pequena, o papel rola e eles continuam visíveis
        botoes = ttk.Frame(self)
        botoes.pack(side="bottom", fill="x", padx=16, pady=12)
        ttk.Label(self, textvariable=self.var_status, style="Sutil.TLabel", wraplength=largura - 40).pack(
            side="bottom", anchor="w", padx=16, pady=(8, 0))
        papel.pack(fill="both", expand=True, padx=16)
        ttk.Button(botoes, text="Fechar", command=self.destroy).pack(side="right")
        self.botao = ttk.Button(botoes, text="🖨  Imprimir", style="Primario.TButton", command=self.imprimir)
        self.botao.pack(side="right", padx=(0, 8))
        self.bind("<Return>", lambda _e: self.imprimir())
        if contexto.configuracao.config_impressao().imprimir_automaticamente:
            self.after(300, self.imprimir)

    # ------------------------------------------------------------ desenho
    def _desenhar(self) -> None:
        t = self.texto
        t.tag_configure("centro", justify="center")
        t.tag_configure("negrito", font=(MONO, 10, "bold"), justify="center")
        t.tag_configure("titulo", font=(MONO, 12, "bold"), justify="center")
        t.tag_configure("placa", font=(MONO, 30, "bold"), justify="center", spacing1=6, spacing3=6)
        t.tag_configure("par_negrito", font=(MONO, 10, "bold"))
        t.tag_configure("sep", foreground="#94a3b8")
        c = self.colunas
        self._logo = None
        if self.recibo.logo:
            try:
                self._logo = tk.PhotoImage(file=self.recibo.logo)
                t.image_create("end", image=self._logo)
                t.insert("end", "\n")
                t.tag_add("centro", "1.0", "2.0")
            except tk.TclError:
                self._logo = None
        for l in self.recibo.linhas:
            if l.estilo == "separador":
                t.insert("end", "-" * c + "\n", "sep")
            elif l.estilo in ("par", "par_negrito"):
                if len(l.texto) + len(l.valor) + 1 <= c:
                    linhas = [l.texto + " " * (c - len(l.texto) - len(l.valor)) + l.valor]
                else:
                    linhas = textwrap.wrap(f"{l.texto}: {l.valor}", c)
                for linha in linhas:
                    t.insert("end", linha + "\n", "par_negrito" if l.estilo == "par_negrito" else ())
            elif l.estilo in ("centro", "negrito", "titulo", "placa"):
                largura = c if l.estilo != "placa" else max(10, c // 3)
                for linha in textwrap.wrap(l.texto, largura) or [""]:
                    t.insert("end", linha + "\n", l.estilo)
            else:
                for linha in textwrap.wrap(l.texto, c) or [""]:
                    t.insert("end", linha + "\n")
        if self.recibo.qr:
            try:
                png = self.contexto.qr.png(self.recibo.qr, escala=8)
                self._imagem = tk.PhotoImage(data=base64.b64encode(png))
                t.insert("end", "\n", "centro")
                t.image_create("end", image=self._imagem)
                t.tag_add("centro", "end-2c", "end-1c")
                t.insert("end", f"\n{self.recibo.qr}\n", "negrito")
            except Exception:  # noqa: BLE001 - a prévia continua sem a imagem do QR
                t.insert("end", f"\n[QR] {self.recibo.qr}\n", "centro")
        t.configure(state="disabled", height=min(int(float(t.index("end"))) + 2, 30))

    # ----------------------------------------------------------- impressão
    def imprimir(self) -> None:
        ok, mensagem = executar(self, self.contexto.impressao.imprimir, self.recibo)
        self.var_status.set(("✔ " + mensagem) if ok else "Não foi possível imprimir. Verifique as configurações de impressão.")
        if ok:
            self.botao.configure(text="🖨  Imprimir novamente")


def mostrar_recibo(pai, contexto, recibo: Recibo, titulo: str = "Recibo") -> None:
    DialogoRecibo(pai, contexto, recibo, titulo).abrir()
