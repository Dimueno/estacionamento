"""Clientes: cadastro opcional, veículos (várias placas) e plano mensal."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ...nucleo.regras.validacao import formatar_placa
from .. import formatacao as fmt
from ..componentes.dialogo_cliente import abrir_cadastro
from ..componentes.dialogos_operacao import DialogoMensalidade
from ..componentes.util import criar_tabela, executar, preencher


class TelaClientes(ttk.Frame):
    def __init__(self, mestre, app) -> None:
        super().__init__(mestre, padding=(28, 22))
        self.app, self.ctx = app, app.ctx
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        ttk.Label(self, text="Clientes", style="Titulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Cadastro opcional · obrigatório para diarista e mensalista · várias placas por cliente",
                  style="Subtitulo.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 14))

        barra = ttk.Frame(self)
        barra.grid(row=2, column=0, sticky="we", pady=(0, 10))
        self.busca = tk.StringVar()
        ttk.Label(barra, text="Buscar").pack(side="left")
        e = ttk.Entry(barra, textvariable=self.busca, width=28)
        e.pack(side="left", padx=8)
        self.busca.trace_add("write", lambda *_: self.atualizar())
        self.inativos = tk.BooleanVar()
        ttk.Checkbutton(barra, text="Mostrar inativos", variable=self.inativos, command=self.atualizar).pack(side="left", padx=8)
        ttk.Button(barra, text="＋ Novo cliente", style="Primario.TButton", command=self._novo).pack(side="right")
        ttk.Button(barra, text="Ativar / inativar", command=self._alternar_ativo).pack(side="right", padx=8)
        ttk.Button(barra, text="Mensalidade…", command=self._mensalidade).pack(side="right")
        ttk.Button(barra, text="Editar", command=self._editar).pack(side="right", padx=8)

        quadro, self.tv = criar_tabela(self, [
            ("nome", "Nome", 210, "w"), ("placas", "Placas", 190, "w"), ("telefone", "Telefone", 120, "center"),
            ("plano", "Plano mensal", 110, "e"), ("vence", "Vencimento", 100, "center"), ("situacao", "Situação", 120, "center"),
        ], altura=14)
        quadro.grid(row=3, column=0, sticky="nsew")
        self.tv.bind("<Double-1>", lambda _e: self._editar())
        self.var_aviso = tk.StringVar()
        ttk.Label(self, textvariable=self.var_aviso, style="Alerta.TLabel").grid(row=4, column=0, sticky="w", pady=(8, 0))

    def atualizar(self) -> None:
        clientes = self.ctx.clientes.listar(apenas_ativos=not self.inativos.get(), busca=self.busca.get())
        linhas, tags, iids = [], [], []
        atrasados = 0
        for c in clientes:
            s = self.ctx.clientes.situacao(c)
            plano = c.plano_mensal
            if not c.ativo:
                situacao, tag = "Inativo", "inativo"
            elif plano is None:
                situacao, tag = "Sem plano", None
            elif s.em_dia:
                situacao, tag = "Em dia", "ok"
            else:
                situacao, tag = f"Atrasado {s.dias_atraso}d", "alerta"
                atrasados += 1
            linhas.append((c.nome, ", ".join(formatar_placa(p) for p in c.placas) or "—", fmt.telefone(c.telefone) or "—",
                           fmt.moeda(plano.valor) if plano else "—", fmt.data(plano.proximo_vencimento) if plano else "—", situacao))
            tags.append([tag] if tag else [])
            iids.append(c.id)
        preencher(self.tv, linhas, tags, iids)
        self.var_aviso.set(f"⚠ {atrasados} mensalista(s) com mensalidade atrasada." if atrasados else "")

    def _selecionado(self):
        sel = self.tv.selection()
        if not sel:
            messagebox.showinfo("Clientes", "Selecione um cliente na lista.", parent=self)
            return None
        return self.ctx.clientes.obter(int(sel[0]))

    def _novo(self) -> None:
        if abrir_cadastro(self, self.app):
            self.atualizar()

    def _editar(self) -> None:
        c = self._selecionado()
        if c and abrir_cadastro(self, self.app, c):
            self.atualizar()

    def _alternar_ativo(self) -> None:
        c = self._selecionado()
        if c:
            ok, _ = executar(self, self.ctx.clientes.definir_ativo, self.app.usuario, c.id, not c.ativo)
            if ok:
                self.atualizar()

    def _mensalidade(self) -> None:
        c = self._selecionado()
        if not c:
            return
        if c.plano_mensal is None:
            messagebox.showinfo("Mensalidade", f"{c.nome} não possui plano mensal. Edite o cadastro para incluir.", parent=self)
            return
        DialogoMensalidade(self, self.app, c).abrir()
        self.atualizar()
