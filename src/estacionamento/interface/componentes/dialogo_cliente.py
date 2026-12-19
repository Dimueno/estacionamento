"""Cadastro de cliente (opcional): dados pessoais, quantas placas quiser e plano mensal."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ...nucleo.entidades import Cliente, Sexo
from ...nucleo.regras.validacao import formatar_cpf, formatar_placa, formatar_telefone
from ...nucleo.servicos.clientes import FormularioCliente, FormularioPlano, FormularioVeiculo
from .. import formatacao as fmt
from .dialogos import Modal
from .util import campo, criar_tabela, executar, mascarar, maiusculas, preencher

SEXOS = {s.rotulo: s for s in Sexo}


class DialogoCliente(Modal):
    """Resultado em `self.cliente` (None se o usuário cancelou)."""

    def __init__(self, pai, app, cliente: Cliente | None = None, placa: str = "",
                 modelo: str = "", cor: str = "", com_plano: bool = False) -> None:
        super().__init__(pai, "Editar cliente" if cliente else "Cadastrar cliente", 880, 0)
        self.app, self.ctx = app, app.ctx
        self.existente = cliente
        self.cliente: Cliente | None = None
        self.veiculos: list[FormularioVeiculo] = []
        if cliente:
            self.veiculos = [FormularioVeiculo(v.placa, v.modelo, v.cor) for v in cliente.veiculos]
        elif placa:
            self.veiculos = [FormularioVeiculo(placa, modelo, cor)]

        corpo = ttk.Frame(self)
        corpo.pack(fill="both", expand=True, padx=14, pady=(14, 6))
        corpo.columnconfigure(0, weight=1)

        # ---- dados pessoais
        dados = ttk.Frame(corpo, style="Cartao.TFrame", padding=16)
        dados.grid(row=0, column=0, sticky="we")
        ttk.Label(dados, text="Dados do cliente", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        for c in range(4):
            dados.columnconfigure(c, weight=1, uniform="d")
        self.nome, self.nasc, self.cpf = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.tel, self.email, self.sexo = tk.StringVar(), tk.StringVar(), tk.StringVar(value=Sexo.NAO_INFORMADO.rotulo)
        self.campo_nome = campo(dados, "Nome completo *", self.nome, 1, mascara="maiusculas")
        self.campo_nome.grid_configure(columnspan=2)
        campo(dados, "CPF (000.000.000-00)", self.cpf, 1, 2, mascara="cpf")
        campo(dados, "Nascimento (DD/MM/AAAA)", self.nasc, 1, 3, mascara="data")
        campo(dados, "Telefone / WhatsApp", self.tel, 3, 0, mascara="telefone")
        campo(dados, "E-mail (algo@provedor.com)", self.email, 3, 1).grid_configure(columnspan=2)
        ttk.Label(dados, text="Sexo", style="Cartao.TLabel").grid(row=3, column=3, sticky="w")
        ttk.Combobox(dados, textvariable=self.sexo, values=list(SEXOS), state="readonly").grid(
            row=4, column=3, sticky="we", pady=(2, 10))

        # ---- veículos
        veic = ttk.Frame(corpo, style="Cartao.TFrame", padding=16)
        veic.grid(row=1, column=0, sticky="we", pady=10)
        ttk.Label(veic, text="Veículos (quantas placas precisar)", style="CartaoTitulo.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        self.placa, self.modelo, self.cor = tk.StringVar(), tk.StringVar(), tk.StringVar()
        maiusculas(self.placa)
        mascarar(self.modelo, "maiusculas")
        mascarar(self.cor, "maiusculas")
        for c, p in enumerate((1, 2, 2)):
            veic.columnconfigure(c, weight=p)
        e = campo(veic, "Placa", self.placa, 1, 0, largura=10)
        campo(veic, "Modelo", self.modelo, 1, 1)
        campo(veic, "Cor", self.cor, 1, 2)
        ttk.Button(veic, text="＋ Incluir placa", command=self._incluir_placa).grid(row=2, column=3, sticky="we", pady=(2, 10))
        e.bind("<Return>", lambda _e: self._incluir_placa())
        quadro, self.tv = criar_tabela(veic, [("placa", "Placa", 110, "center"), ("modelo", "Modelo", 220, "w"),
                                               ("cor", "Cor", 140, "w")], altura=3)
        quadro.grid(row=3, column=0, columnspan=3, sticky="we")
        ttk.Button(veic, text="Remover selecionada", command=self._remover_placa).grid(row=3, column=3, sticky="ne", padx=(8, 0))
        ttk.Label(veic, text="Modelo e cor são informados manualmente (a consulta por placa exige um serviço pago).",
                  style="CartaoSutil.TLabel", wraplength=640).grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))

        # ---- plano mensal
        plano = ttk.Frame(corpo, style="Cartao.TFrame", padding=16)
        plano.grid(row=2, column=0, sticky="we")
        self.tem_plano = tk.BooleanVar()
        ttk.Checkbutton(plano, text="Cliente mensalista (plano mensal)", variable=self.tem_plano,
                        style="Cartao.TCheckbutton", command=self._alternar_plano).grid(row=0, column=0, columnspan=3, sticky="w")
        self.valor, self.dia = tk.StringVar(), tk.StringVar()
        padrao = fmt.decimal_br(self.ctx.configuracao.tabela_precos().mensalidade)
        self.campo_valor = campo(plano, f"Valor mensal (vazio = R$ {padrao})", self.valor, 1, 0, largura=16)
        self.campo_dia = campo(plano, "Dia do vencimento (1 a 28)", self.dia, 1, 1, largura=10)
        for c in range(3):
            plano.columnconfigure(c, weight=1)

        if cliente:
            self.nome.set(cliente.nome)
            self.nasc.set(fmt.data(cliente.data_nascimento) if cliente.data_nascimento else "")
            self.cpf.set(formatar_cpf(cliente.cpf))
            self.tel.set(formatar_telefone(cliente.telefone))
            self.email.set(cliente.email)
            self.sexo.set(cliente.sexo.rotulo)
            if cliente.plano_mensal:
                self.tem_plano.set(True)
                self.valor.set(fmt.decimal_br(cliente.plano_mensal.valor))
                self.dia.set(str(cliente.plano_mensal.dia_vencimento))
        if com_plano:
            self.tem_plano.set(True)
        self._alternar_plano()
        self._listar()

        botoes = ttk.Frame(self)
        botoes.pack(fill="x", padx=14, pady=(4, 14), side="bottom", before=corpo)
        ttk.Label(botoes, text="* obrigatório. O cadastro de cliente é opcional para o horista.", style="Sutil.TLabel").pack(side="left")
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(side="right")
        ttk.Button(botoes, text="Salvar cliente", style="Primario.TButton", command=self._salvar).pack(side="right", padx=8)
        self.foco_inicial = self.campo_nome

    # ------------------------------------------------------------ veículos
    def _listar(self) -> None:
        preencher(self.tv, [(formatar_placa(v.placa), v.modelo, v.cor) for v in self.veiculos])

    def _incluir_placa(self) -> None:
        if not self.placa.get().strip():
            return
        from ...nucleo.regras.validacao import validar_placa
        ok, placa = executar(self, validar_placa, self.placa.get())
        if not ok:
            return
        if any(validar_placa(v.placa) == placa for v in self.veiculos):
            messagebox.showwarning("Atenção", "Esta placa já está na lista.", parent=self)
            return
        self.veiculos.append(FormularioVeiculo(placa, self.modelo.get(), self.cor.get()))
        self.placa.set(""), self.modelo.set(""), self.cor.set("")
        self._listar()

    def _remover_placa(self) -> None:
        sel = self.tv.selection()
        if sel:
            del self.veiculos[self.tv.index(sel[0])]
            self._listar()

    def _alternar_plano(self) -> None:
        estado = "normal" if self.tem_plano.get() else "disabled"
        self.campo_valor.configure(state=estado)
        self.campo_dia.configure(state=estado)

    # --------------------------------------------------------------- salvar
    def _salvar(self) -> None:
        if self.placa.get().strip():                      # placa digitada e esquecida de incluir
            self._incluir_placa()
            if self.placa.get().strip():
                return
        plano = FormularioPlano(valor=self.valor.get(), dia_vencimento=self.dia.get()) if self.tem_plano.get() else None
        form = FormularioCliente(
            nome=self.nome.get(), data_nascimento=self.nasc.get(), telefone=self.tel.get(), email=self.email.get(),
            sexo=SEXOS[self.sexo.get()], veiculos=list(self.veiculos), plano=plano, cpf=self.cpf.get(),
        )
        usuario = self.app.usuario
        ok, avisos = executar(self, self.ctx.clientes.avisos_do_cadastro, form)
        if not ok:
            return
        for aviso in avisos:                             # data muito antiga/recente: o operador confirma
            if not messagebox.askyesno("Confirmar data de nascimento", aviso, icon="warning", parent=self):
                return
        if self.existente:
            ok, cliente = executar(self, self.ctx.clientes.atualizar, usuario, self.existente.id, form)
        else:
            ok, cliente = executar(self, self.ctx.clientes.cadastrar, usuario, form)
        if ok:
            self.cliente = cliente
            self.destroy()


def abrir_cadastro(pai, app, cliente: Cliente | None = None, placa: str = "", modelo: str = "", cor: str = "",
                   com_plano: bool = False) -> Cliente | None:
    dialogo = DialogoCliente(pai, app, cliente, placa, modelo, cor, com_plano)
    dialogo.abrir()
    return dialogo.cliente
