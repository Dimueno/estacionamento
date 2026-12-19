"""Cadastro do tomador da nota fiscal (quem pede a nota): CPF/CNPJ, nome/razão social e endereço."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

from ...nucleo.entidades import Cliente, Tomador
from ...nucleo.regras.validacao import formatar_cep, formatar_documento, formatar_telefone, somente_digitos
from ...nucleo.servicos.notas import UFS
from .dialogos import Modal
from .util import campo, criar_tabela, executar, preencher


class DialogoTomador(Modal):
    """Resultado em `self.tomador` (None se cancelou). Só fecha com os dados válidos."""

    def __init__(self, pai, app, cliente: Cliente | None = None, anterior: Tomador | None = None,
                 placa: str = "") -> None:
        super().__init__(pai, "Dados para a nota fiscal", 820, 0)
        self.app, self.ctx = app, app.ctx
        self.tomador: Tomador | None = None
        self._salvos: list[Tomador] = []
        self._adiar = None
        self._montar_busca()
        quadro = ttk.Frame(self, style="Cartao.TFrame", padding=20)
        quadro.pack(fill="both", expand=True, padx=14, pady=(8, 14))
        for c in range(4):
            quadro.columnconfigure(c, weight=1, uniform="n")
        ttk.Label(quadro, text="Nota fiscal de serviço", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(quadro, style="CartaoSutil.TLabel", wraplength=740,
                  text="Informe quem receberá a nota. Tudo é gravado em CAIXA ALTA (menos o e-mail). "
                       "CPF/CNPJ e e-mail são conferidos.").grid(row=1, column=0, columnspan=4, sticky="w", pady=(2, 10))
        v = {k: tk.StringVar() for k in ("doc", "nome", "email", "tel", "cep", "logr", "num", "compl", "bairro",
                                         "cidade", "uf", "im")}
        self.v = v
        self.c_doc = campo(quadro, "CPF ou CNPJ *", v["doc"], 2, 0, mascara="documento")
        campo(quadro, "Nome / razão social *", v["nome"], 2, 1, mascara="maiusculas").grid_configure(columnspan=3)
        campo(quadro, "E-mail", v["email"], 4, 0).grid_configure(columnspan=2)
        campo(quadro, "Telefone", v["tel"], 4, 2, mascara="telefone")
        campo(quadro, "Inscrição municipal", v["im"], 4, 3, mascara="maiusculas")
        self.c_cep = campo(quadro, "CEP * (busca o endereço sozinho)", v["cep"], 6, 0, mascara="cep")
        v["cep"].trace_add("write", lambda *_: self._cep_digitado())
        self._ultimo_cep = ""
        campo(quadro, "Logradouro *", v["logr"], 6, 1, mascara="maiusculas").grid_configure(columnspan=2)
        self.c_num = campo(quadro, "Número *", v["num"], 6, 3, mascara="maiusculas")
        campo(quadro, "Complemento", v["compl"], 8, 0, mascara="maiusculas")
        campo(quadro, "Bairro *", v["bairro"], 8, 1, mascara="maiusculas")
        campo(quadro, "Cidade *", v["cidade"], 8, 2, mascara="maiusculas")
        ttk.Label(quadro, text="UF *", style="Cartao.TLabel").grid(row=8, column=3, sticky="w")
        ttk.Combobox(quadro, textvariable=v["uf"], values=UFS, state="readonly", width=6).grid(
            row=9, column=3, sticky="we", pady=(2, 10))
        self.var_cep = tk.StringVar()
        ttk.Label(quadro, textvariable=self.var_cep, style="CartaoSutil.TLabel").grid(
            row=10, column=0, columnspan=2, sticky="w")
        botoes = ttk.Frame(quadro, style="Plano.TFrame")
        botoes.grid(row=10, column=2, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(botoes, text="Continuar e emitir a nota", style="Primario.TButton", command=self._ok).pack(side="left")
        self._atualizar_lista()
        salvo = self.ctx.notas.tomador_da_placa(placa) if placa else None
        if anterior:
            self._preencher(anterior)
        elif salvo:
            self._preencher(salvo)
            self.var_busca_status.set(f"✔ Cadastro encontrado para a placa {placa}: preenchido automaticamente.")
        elif cliente:
            v["nome"].set(cliente.nome)
            v["doc"].set(formatar_documento(cliente.cpf))
            v["email"].set(cliente.email)
            v["tel"].set(formatar_telefone(cliente.telefone))
        self.foco_inicial = self.c_doc

    # --------------------------------------------- cadastros já salvos (buscar ou incluir novo)
    def _montar_busca(self) -> None:
        caixa = ttk.Frame(self, style="Cartao.TFrame", padding=(20, 14))
        caixa.pack(fill="x", padx=14, pady=(14, 0))
        caixa.columnconfigure(0, weight=1)
        ttk.Label(caixa, text="Cliente já cadastrado? Busque por nome, CPF/CNPJ ou placa", style="CartaoTitulo.TLabel").grid(
            row=0, column=0, sticky="w")
        self.busca = tk.StringVar()
        entrada = ttk.Entry(caixa, textvariable=self.busca)
        entrada.grid(row=1, column=0, sticky="we", pady=(6, 6), padx=(0, 10))
        ttk.Button(caixa, text="＋ Novo cadastro", command=self._novo).grid(row=1, column=1, sticky="e", pady=(6, 6))
        quadro, self.tv_salvos = criar_tabela(caixa, [("nome", "Nome / razão social", 330, "w"),
                                                       ("doc", "CPF / CNPJ", 150, "center"),
                                                       ("cidade", "Cidade", 160, "w")], altura=3)
        quadro.grid(row=2, column=0, columnspan=2, sticky="we")
        self.var_busca_status = tk.StringVar()
        ttk.Label(caixa, textvariable=self.var_busca_status, style="CartaoSutil.TLabel").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.busca.trace_add("write", lambda *_: self._agendar_busca())
        self.tv_salvos.bind("<<TreeviewSelect>>", lambda _e: self._escolher_salvo())
        self.tv_salvos.bind("<Double-1>", lambda _e: self._escolher_salvo())

    def _agendar_busca(self) -> None:
        if self._adiar:
            self.after_cancel(self._adiar)
        self._adiar = self.after(250, self._atualizar_lista)

    def _atualizar_lista(self) -> None:
        self._adiar = None
        self._salvos = self.ctx.notas.buscar_tomadores(self.busca.get())
        preencher(self.tv_salvos, [(t.nome, formatar_documento(t.documento), t.cidade or "—") for t in self._salvos],
                  iids=list(range(len(self._salvos))))
        if not self._salvos:
            self.var_busca_status.set("Nenhum cadastro encontrado: preencha abaixo; ele será salvo para a próxima vez."
                                      if self.busca.get().strip() else
                                      "Ainda não há cadastros salvos: o primeiro será salvo ao emitir a nota.")
        elif not self.var_busca_status.get().startswith("✔"):
            self.var_busca_status.set(f"{len(self._salvos)} cadastro(s): clique para usar, ou escolha “Novo cadastro”.")

    def _escolher_salvo(self) -> None:
        sel = self.tv_salvos.selection()
        if sel:
            tomador = self._salvos[int(sel[0])]
            self._preencher(tomador)
            self.var_busca_status.set(f"✔ Usando o cadastro de {tomador.nome}.")

    def _novo(self) -> None:
        for var in self.v.values():
            var.set("")
        self.tv_salvos.selection_remove(*self.tv_salvos.selection())
        self._ultimo_cep = ""
        self.var_cep.set("")
        self.var_busca_status.set("Novo cadastro: preencha os dados abaixo (ele será salvo ao emitir a nota).")
        self.c_doc.focus_set()

    # ------------------------------------------------------------ busca de CEP
    def _cep_digitado(self) -> None:
        cep = somente_digitos(self.v["cep"].get())
        if len(cep) != 8 or cep == self._ultimo_cep:
            return
        self._ultimo_cep = cep
        self.var_cep.set("Buscando endereço…")
        resultado: dict = {}

        def trabalho() -> None:
            try:
                resultado["dados"] = self.ctx.cep.buscar(cep)
            except OSError:
                resultado["erro"] = True

        fio = threading.Thread(target=trabalho, daemon=True)
        fio.start()
        self._aguardar_cep(fio, resultado, cep)

    def _aguardar_cep(self, fio, resultado, cep) -> None:
        if not self.winfo_exists():
            return
        if fio.is_alive():
            self.after(100, self._aguardar_cep, fio, resultado, cep)
            return
        if somente_digitos(self.v["cep"].get()) != cep:        # o operador já mudou o CEP
            return
        dados = resultado.get("dados")
        if resultado.get("erro"):
            self.var_cep.set("Sem internet: preencha o endereço à mão.")
            self._ultimo_cep = ""
        elif not dados:
            self.var_cep.set("CEP não encontrado: confira ou preencha à mão.")
        else:
            for chave, destino in (("logradouro", "logr"), ("bairro", "bairro"), ("cidade", "cidade"), ("uf", "uf")):
                if dados.get(chave):
                    self.v[destino].set(dados[chave].upper() if chave != "uf" else dados[chave].upper())
            self.var_cep.set("✔ Endereço preenchido. Informe o número.")
            self.c_num.focus_set()

    def _preencher(self, t: Tomador) -> None:
        v = self.v
        self._ultimo_cep = somente_digitos(t.cep)         # cadastro salvo: não refaz a consulta de CEP
        self.var_cep.set("")
        v["doc"].set(formatar_documento(t.documento)); v["nome"].set(t.nome); v["email"].set(t.email)
        v["tel"].set(formatar_telefone(t.telefone)); v["cep"].set(formatar_cep(t.cep)); v["logr"].set(t.logradouro)
        v["num"].set(t.numero); v["compl"].set(t.complemento); v["bairro"].set(t.bairro); v["cidade"].set(t.cidade)
        v["uf"].set(t.uf); v["im"].set(t.inscricao_municipal)

    def _ok(self) -> None:
        v = self.v
        bruto = Tomador(
            nome=v["nome"].get(), documento=v["doc"].get(), email=v["email"].get(), telefone=v["tel"].get(),
            cep=v["cep"].get(), logradouro=v["logr"].get(), numero=v["num"].get(), complemento=v["compl"].get(),
            bairro=v["bairro"].get(), cidade=v["cidade"].get(), uf=v["uf"].get(), inscricao_municipal=v["im"].get())
        ok, tomador = executar(self, self.ctx.notas.validar_tomador, bruto)
        if ok:
            self.tomador = tomador
            self.destroy()


def pedir_tomador(pai, app, cliente: Cliente | None = None, anterior: Tomador | None = None,
                  placa: str = "") -> Tomador | None:
    d = DialogoTomador(pai, app, cliente, anterior, placa)
    d.abrir()
    return d.tomador
