"""Painel de pagamento reutilizável: dinheiro (troco), Pix (QR Code) e cartão (autorização)."""

from __future__ import annotations

import base64
import tkinter as tk
from decimal import Decimal
from tkinter import messagebox, ttk

from ...nucleo.entidades import DetalhesPagamento, FormaPagamento
from ...nucleo.excecoes import ErroDeValidacao
from ...nucleo.regras.formato import moeda
from ...nucleo.regras.validacao import converter_dinheiro
from .. import formatacao as fmt
from .util import executar


class PainelPagamento(ttk.Frame):
    """Escolha da forma de pagamento + campos específicos. `detalhes()` devolve o que o núcleo precisa."""

    def __init__(self, pai, app, total: Decimal, descricao: str = "", forma: FormaPagamento = FormaPagamento.DINHEIRO,
                 ao_mudar=None) -> None:
        super().__init__(pai, style="Plano.TFrame")
        self.app, self.ctx, self.total, self.descricao = app, app.ctx, total, descricao
        self._ao_mudar = ao_mudar
        self.forma = tk.StringVar(value=forma.value)
        self._pix = None
        self._pix_recebido = False
        self._imagem = None
        self._nsu = ""
        self.recebido = tk.StringVar(value=fmt.decimal_br(total))
        self.autorizacao = tk.StringVar()
        self.valor_cartao = tk.StringVar(value=fmt.decimal_br(total))
        self.columnconfigure(0, weight=1)

        ttk.Label(self, text="Forma de pagamento", style="CartaoSutil.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 4))
        formas = ttk.Frame(self, style="Plano.TFrame")
        formas.grid(row=1, column=0, sticky="we")
        for i, f in enumerate(FormaPagamento):
            ttk.Radiobutton(formas, text=f.rotulo, value=f.value, variable=self.forma, style="Cartao.TRadiobutton",
                            command=self._montar_area).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 24), pady=3)
        self.area = ttk.Frame(self, style="Plano.TFrame")
        self.area.grid(row=2, column=0, sticky="we", pady=(10, 0))
        self.area.columnconfigure(0, weight=1)
        self._montar_area()

    # --------------------------------------------------------------- área
    def forma_atual(self) -> FormaPagamento:
        return FormaPagamento(self.forma.get())

    def _montar_area(self) -> None:
        for w in self.area.winfo_children():
            w.destroy()
        forma = self.forma_atual()
        if forma is FormaPagamento.DINHEIRO:
            self._area_dinheiro()
        elif forma is FormaPagamento.PIX:
            self._area_pix()
        else:
            self._area_cartao()
        if self._ao_mudar:
            self._ao_mudar()

    def _area_dinheiro(self) -> None:
        a = self.area
        ttk.Label(a, text="Valor recebido do cliente (R$)", style="Cartao.TLabel").grid(row=0, column=0, sticky="w")
        entrada = ttk.Entry(a, textvariable=self.recebido, style="Grande.TEntry", width=12)
        entrada.grid(row=1, column=0, sticky="we", pady=(2, 6))
        rapidos = ttk.Frame(a, style="Plano.TFrame")
        rapidos.grid(row=2, column=0, sticky="w")
        ttk.Button(rapidos, text="Valor exato", command=lambda: self.recebido.set(fmt.decimal_br(self.total))).pack(side="left", padx=(0, 6))
        for nota in (20, 50, 100, 200):
            if Decimal(nota) >= self.total:
                ttk.Button(rapidos, text=f"R$ {nota}", command=lambda n=nota: self.recebido.set(fmt.decimal_br(Decimal(n)))).pack(side="left", padx=(0, 6))
        self.var_troco = tk.StringVar()
        ttk.Label(a, text="TROCO A DEVOLVER", style="CartaoSutil.TLabel").grid(row=3, column=0, sticky="w", pady=(12, 0))
        self.lbl_troco = ttk.Label(a, textvariable=self.var_troco, style="CartaoTotal.TLabel")
        self.lbl_troco.grid(row=4, column=0, sticky="w")
        self.recebido.trace_add("write", lambda *_: self._atualizar_troco())
        self._atualizar_troco()
        entrada.focus_set()
        entrada.select_range(0, "end")

    def _atualizar_troco(self) -> None:
        if not hasattr(self, "var_troco") or not self.winfo_exists():
            return
        try:
            recebido = converter_dinheiro(self.recebido.get())
        except ErroDeValidacao:
            self.var_troco.set("—")
            return
        if recebido < self.total:
            self.var_troco.set(f"faltam {moeda(self.total - recebido)}")
        else:
            self.var_troco.set(moeda(recebido - self.total))

    def _area_pix(self) -> None:
        a = self.area
        if self._pix is None:
            ok, self._pix = executar(self, self.ctx.pagamentos.criar_cobranca_pix, self.total, self.descricao)
            if not ok:
                self._pix = None
                return
        try:
            png = self.ctx.qr.png(self._pix.copia_e_cola, escala=4)
            self._imagem = tk.PhotoImage(data=base64.b64encode(png))
            ttk.Label(a, image=self._imagem, style="Cartao.TLabel").grid(row=0, column=0, rowspan=4, sticky="nw", padx=(0, 14))
        except Exception:  # noqa: BLE001
            pass
        ttk.Label(a, text=f"Pix de {moeda(self.total)}", style="CartaoTitulo.TLabel").grid(row=0, column=1, sticky="w")
        ttk.Label(a, text="O cliente lê o QR Code no app do banco.\nCobrança de teste (simulada).", style="CartaoSutil.TLabel",
                  justify="left").grid(row=1, column=1, sticky="w")
        copia = ttk.Entry(a, width=26)
        copia.insert(0, self._pix.copia_e_cola)
        copia.configure(state="readonly")
        copia.grid(row=2, column=1, sticky="we", pady=(6, 0))
        ttk.Button(a, text="Copiar Pix copia e cola", command=self._copiar_pix).grid(row=3, column=1, sticky="w", pady=(6, 0))
        self.var_pix = tk.StringVar(value="⏳ Aguardando pagamento…" if not self._pix_recebido else "✔ Pix recebido (simulado)")
        ttk.Label(a, textvariable=self.var_pix, style="Cartao.TLabel").grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.botao_pix = ttk.Button(a, text="Simular pagamento recebido (teste)", command=self._simular_pix)
        self.botao_pix.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Label(a, text="Em produção, o banco confirma sozinho (API de cobrança Pix).", style="CartaoSutil.TLabel").grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def _copiar_pix(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self._pix.copia_e_cola)
        self.app.mensagem("Código Pix copiado.")

    def _simular_pix(self) -> None:
        self._pix_recebido = True
        self.var_pix.set("✔ Pix recebido (simulado)")
        self.botao_pix.state(["disabled"])

    def _area_cartao(self) -> None:
        a = self.area
        a.columnconfigure((0, 1), weight=1)
        tipo = "débito" if self.forma_atual() is FormaPagamento.CARTAO_DEBITO else "crédito"
        ttk.Label(a, text=f"Cartão de {tipo}", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(a, text="Valor passado na máquina (R$)", style="Cartao.TLabel").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(a, textvariable=self.valor_cartao, width=12).grid(row=2, column=0, sticky="we", padx=(0, 10), pady=(2, 6))
        ttk.Label(a, text="Código de autorização *", style="Cartao.TLabel").grid(row=1, column=1, sticky="w", pady=(6, 0))
        entrada = ttk.Entry(a, textvariable=self.autorizacao, width=14)
        entrada.grid(row=2, column=1, sticky="we", pady=(2, 6))
        ttk.Button(a, text="Simular maquininha (teste)", command=self._simular_cartao).grid(row=3, column=0, columnspan=2, sticky="w")
        self.var_cartao = tk.StringVar(value="Máquina avulsa: digite o código do comprovante da máquina.")
        ttk.Label(a, textvariable=self.var_cartao, style="CartaoSutil.TLabel", wraplength=330, justify="left").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        entrada.focus_set()

    def _simular_cartao(self) -> None:
        ok, auth = executar(self, self.ctx.pagamentos.autorizar_cartao, self.total, self.forma_atual())
        if ok:
            self.autorizacao.set(auth.codigo)
            self.valor_cartao.set(fmt.decimal_br(self.total))
            self._nsu = auth.nsu
            self.var_cartao.set(f"Aprovado (simulado) · {auth.bandeira} · NSU {auth.nsu}")

    # ------------------------------------------------------------ resultado
    def detalhes(self) -> DetalhesPagamento:
        """Lê os campos da forma escolhida. Levanta ErroDeValidacao se algo estiver faltando."""
        forma = self.forma_atual()
        if forma is FormaPagamento.DINHEIRO:
            return DetalhesPagamento(valor_recebido=converter_dinheiro(self.recebido.get(), "Valor recebido"))
        if forma is FormaPagamento.PIX:
            if not self._pix_recebido:
                raise ErroDeValidacao("Confirme o recebimento do Pix antes de concluir.")
            return DetalhesPagamento(referencia=self._pix.txid if self._pix else "")
        return DetalhesPagamento(valor_recebido=converter_dinheiro(self.valor_cartao.get(), "Valor do cartão"),
                                 autorizacao=self.autorizacao.get(), referencia=self._nsu)
