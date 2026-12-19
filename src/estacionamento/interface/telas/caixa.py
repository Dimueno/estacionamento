"""Caixa: o meu caixa, relatório do dia e histórico permanente de todos os caixas."""

from __future__ import annotations

import tkinter as tk
from datetime import timedelta
from tkinter import messagebox, ttk

from ...nucleo.entidades import Perfil, Tabela
from ...nucleo.regras.validacao import converter_data, formatar_placa
from .. import formatacao as fmt
from ..componentes.dialogo_caixa import DialogoAbrirCaixa, DialogoFecharCaixa
from ..componentes.dialogo_nota import pedir_tomador
from ..componentes.dialogo_recibo import mostrar_recibo
from ..componentes.util import cartao, criar_tabela, executar, exportar_tabela, preencher


class TelaCaixa(ttk.Frame):
    def __init__(self, mestre, app) -> None:
        super().__init__(mestre, padding=(28, 22))
        self.app, self.ctx = app, app.ctx
        self.admin = app.usuario.perfil is Perfil.ADMINISTRADOR
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        ttk.Label(self, text="Caixa", style="Titulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Abertura, fechamento e histórico completo dos recebimentos", style="Subtitulo.TLabel").grid(
            row=1, column=0, sticky="w", pady=(0, 14))

        topo = ttk.Frame(self)
        topo.grid(row=2, column=0, sticky="we")
        topo.columnconfigure((0, 1), weight=1, uniform="cx")

        meu = cartao(topo, "Meu caixa", padding=18)
        meu.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.var_estado, self.var_detalhe = tk.StringVar(), tk.StringVar()
        ttk.Label(meu, textvariable=self.var_estado, style="CartaoGrande.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(meu, textvariable=self.var_detalhe, style="CartaoSutil.TLabel", justify="left").grid(row=2, column=0, sticky="w", pady=(4, 10))
        self.botao_abrir = ttk.Button(meu, text="Abrir caixa", style="Primario.TButton", command=self._abrir)
        self.botao_fechar = ttk.Button(meu, text="Fechar caixa", style="Primario.TButton", command=self.fechar_meu_caixa)
        self.botao_abrir.grid(row=3, column=0, sticky="w")
        self.botao_fechar.grid(row=3, column=0, sticky="w")

        dia = cartao(topo, "Relatório do dia", padding=18)
        dia.grid(row=0, column=1, sticky="nsew")
        dia.columnconfigure(1, weight=1)
        self.var_dia = {k: tk.StringVar(value="—") for k in ("total", "entradas", "saidas", "formas")}
        ttk.Label(dia, textvariable=self.var_dia["total"], style="CartaoTotal.TLabel").grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(dia, text="Entradas", style="CartaoSutil.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Label(dia, textvariable=self.var_dia["entradas"], style="Cartao.TLabel").grid(row=2, column=1, sticky="w", padx=8)
        ttk.Label(dia, text="Saídas", style="CartaoSutil.TLabel").grid(row=3, column=0, sticky="w")
        ttk.Label(dia, textvariable=self.var_dia["saidas"], style="Cartao.TLabel").grid(row=3, column=1, sticky="w", padx=8)
        ttk.Label(dia, textvariable=self.var_dia["formas"], style="CartaoSutil.TLabel", justify="left").grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.var_escopo = tk.StringVar()
        ttk.Label(dia, textvariable=self.var_escopo, style="CartaoSutil.TLabel").grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))

        abas = ttk.Notebook(self)
        abas.grid(row=3, column=0, sticky="nsew", pady=(16, 0))
        self._aba_do_dia(abas)
        self._aba_historico(abas)
        self._aba_segunda_via(abas)
        self._resumos: dict = {}
        self._tabela_dia = None
        self._tabela_hist = None

    # ----------------------------------------------------------- do dia
    def _aba_do_dia(self, abas) -> None:
        q = ttk.Frame(abas, style="Cartao.TFrame", padding=12)
        abas.add(q, text="Recebimentos do dia")
        q.columnconfigure(0, weight=1)
        q.rowconfigure(1, weight=1)
        barra = ttk.Frame(q, style="Plano.TFrame")
        barra.grid(row=0, column=0, sticky="we", pady=(0, 8))
        ttk.Button(barra, text="Exportar…", command=self._exportar_dia).pack(side="right")
        quadro, self.tv = criar_tabela(q, [
            ("hora", "Hora", 90, "center"), ("desc", "Descrição", 330, "w"), ("tipo", "Serviço", 110, "center"),
            ("forma", "Pagamento", 140, "center"), ("valor", "Valor", 110, "e")], altura=5)
        quadro.grid(row=1, column=0, sticky="nsew")

    # -------------------------------------------------------- histórico
    def _aba_historico(self, abas) -> None:
        q = ttk.Frame(abas, style="Cartao.TFrame", padding=12)
        abas.add(q, text="Histórico de caixas")
        q.columnconfigure(0, weight=1)
        q.rowconfigure(2, weight=1)
        q.rowconfigure(4, weight=2)
        hoje = self.ctx.relogio.agora().date()
        self.h_ini = tk.StringVar(value=(hoje - timedelta(days=30)).strftime("%d/%m/%Y"))
        self.h_fim = tk.StringVar(value=hoje.strftime("%d/%m/%Y"))
        filtro = ttk.Frame(q, style="Plano.TFrame")
        filtro.grid(row=0, column=0, sticky="we", pady=(0, 8))
        ttk.Label(filtro, text="De", style="Cartao.TLabel").pack(side="left")
        ttk.Entry(filtro, textvariable=self.h_ini, width=12).pack(side="left", padx=(6, 14))
        ttk.Label(filtro, text="Até", style="Cartao.TLabel").pack(side="left")
        ttk.Entry(filtro, textvariable=self.h_fim, width=12).pack(side="left", padx=(6, 14))
        ttk.Button(filtro, text="Consultar", style="Primario.TButton", command=self._consultar).pack(side="left")
        ttk.Button(filtro, text="Exportar…", command=self._exportar_hist).pack(side="right")
        if self.admin:
            ttk.Button(filtro, text="Fechar caixa selecionado", command=self._fechar_de_outro).pack(side="right", padx=8)
        quadro, self.tv_caixas = criar_tabela(q, [
            ("usuario", "Usuário", 140, "w"), ("abertura", "Abertura", 130, "center"), ("fechamento", "Fechamento", 130, "center"),
            ("troco", "Troco", 90, "e"), ("recebido", "Recebido", 100, "e"), ("dif", "Diferença", 90, "e"),
            ("fechou", "Fechado por", 130, "w")], altura=4)
        quadro.grid(row=2, column=0, sticky="nsew")
        ttk.Label(q, text="Lançamentos do caixa selecionado (entrada, cliente/placa e pagamento)",
                  style="CartaoTitulo.TLabel").grid(row=3, column=0, sticky="w", pady=(12, 6))
        q2, self.tv_lanc = criar_tabela(q, [
            ("hora", "Hora", 70, "center"), ("placa", "Placa", 90, "center"), ("cliente", "Cliente", 150, "w"),
            ("servico", "Serviço", 90, "center"), ("entrada", "Entrada", 130, "center"), ("saida", "Saída", 130, "center"),
            ("forma", "Pagamento", 120, "center"), ("valor", "Valor", 90, "e")], altura=5)
        q2.grid(row=4, column=0, sticky="nsew")
        self.tv_caixas.bind("<<TreeviewSelect>>", lambda _e: self._mostrar_lancamentos())

    # ------------------------------------------------------- segunda via
    def _aba_segunda_via(self, abas) -> None:
        q = ttk.Frame(abas, style="Cartao.TFrame", padding=12)
        abas.add(q, text="2ª via (recibo / nota)")
        q.columnconfigure(0, weight=1)
        q.rowconfigure(2, weight=1)
        hoje = self.ctx.relogio.agora().date()
        self.s_texto = tk.StringVar()
        self.s_ini = tk.StringVar(value=(hoje - timedelta(days=30)).strftime("%d/%m/%Y"))
        self.s_fim = tk.StringVar(value=hoje.strftime("%d/%m/%Y"))
        filtro = ttk.Frame(q, style="Plano.TFrame")
        filtro.grid(row=0, column=0, sticky="we", pady=(0, 8))
        ttk.Label(filtro, text="Nome ou placa", style="Cartao.TLabel").pack(side="left")
        busca = ttk.Entry(filtro, textvariable=self.s_texto, width=26)
        busca.pack(side="left", padx=(6, 14))
        ttk.Label(filtro, text="De", style="Cartao.TLabel").pack(side="left")
        ttk.Entry(filtro, textvariable=self.s_ini, width=12).pack(side="left", padx=(6, 10))
        ttk.Label(filtro, text="Até", style="Cartao.TLabel").pack(side="left")
        ttk.Entry(filtro, textvariable=self.s_fim, width=12).pack(side="left", padx=(6, 14))
        ttk.Button(filtro, text="Buscar", style="Primario.TButton", command=self._buscar_vendas).pack(side="left")
        busca.bind("<Return>", lambda _e: self._buscar_vendas())
        self._adiar_busca = None
        self.s_texto.trace_add("write", lambda *_: self._buscar_depois())
        acoes = ttk.Frame(q, style="Plano.TFrame")
        acoes.grid(row=1, column=0, sticky="we", pady=(0, 8))
        ttk.Button(acoes, text="🖨  2ª via do recibo", command=self._via_recibo).pack(side="left")
        ttk.Button(acoes, text="🧾  2ª via da nota fiscal", command=self._via_nota).pack(side="left", padx=8)
        self.var_vendas = tk.StringVar(value="Selecione uma compra e escolha a 2ª via desejada.")
        ttk.Label(acoes, textvariable=self.var_vendas, style="CartaoSutil.TLabel").pack(side="left", padx=12)
        quadro, self.tv_vendas = criar_tabela(q, [
            ("data", "Data / hora", 130, "center"), ("placa", "Placa", 90, "center"), ("cliente", "Cliente", 190, "w"),
            ("servico", "Serviço", 90, "center"), ("forma", "Pagamento", 120, "center"), ("valor", "Valor", 90, "e"),
            ("nota", "Nota fiscal", 100, "center")], altura=6)
        quadro.grid(row=2, column=0, sticky="nsew")
        self.tv_vendas.bind("<Double-1>", lambda _e: self._via_recibo())
        self._vendas: dict = {}
        abas.bind("<<NotebookTabChanged>>", lambda e: self._ao_trocar_aba(abas))

    def _ao_trocar_aba(self, abas) -> None:
        if abas.index("current") == 2 and not self._vendas:
            self._buscar_vendas()

    def _buscar_depois(self) -> None:
        if self._adiar_busca:
            self.after_cancel(self._adiar_busca)
        self._adiar_busca = self.after(350, self._buscar_vendas)

    def _buscar_vendas(self) -> None:
        self._adiar_busca = None

        def operacao():
            return self.ctx.segunda_via.buscar(self.app.usuario, self.s_texto.get(),
                                               converter_data(self.s_ini.get(), "Data inicial"),
                                               converter_data(self.s_fim.get(), "Data final"))
        ok, vendas = executar(self, operacao)
        if not ok:
            return
        self._vendas = {str(i): v for i, v in enumerate(vendas)}
        preencher(self.tv_vendas, [
            (fmt.data_hora(v.data_hora), formatar_placa(v.placa) if v.placa and "," not in v.placa else v.placa or "—",
             v.cliente or "—", v.servico, v.forma.rotulo, fmt.moeda(v.valor), v.nota_numero or "—") for v in vendas],
            iids=list(self._vendas))
        self.var_vendas.set(f"{len(vendas)} compra(s) encontrada(s)." if vendas else "Nenhuma compra encontrada.")

    def _venda_selecionada(self):
        sel = self.tv_vendas.selection()
        if not sel:
            messagebox.showinfo("2ª via", "Selecione uma compra na lista.", parent=self)
            return None
        return self._vendas.get(sel[0])

    def _via_recibo(self) -> None:
        venda = self._venda_selecionada()
        if venda is None:
            return
        ok, recibo = executar(self, self.ctx.segunda_via.recibo, self.app.usuario, venda)
        if ok:
            mostrar_recibo(self, self.ctx, recibo, "2ª via do recibo")

    def _via_nota(self) -> None:
        venda = self._venda_selecionada()
        if venda is None:
            return
        if not venda.e_saida:
            messagebox.showinfo("2ª via", "Mensalidade não tem nota fiscal nesta versão.", parent=self)
            return
        if venda.nota_numero == "PENDENTE":
            if messagebox.askyesno("Nota pendente", "A nota desta compra está PENDENTE (não foi autorizada).\n\n"
                                   "Tentar enviar de novo agora?", parent=self):
                ok, _ = executar(self, self.ctx.notas.reenviar, self.app.usuario, venda.ticket_id)
                if ok:
                    self._buscar_vendas()
            return
        if not venda.nota_numero:
            if not self.ctx.notas.habilitada():
                messagebox.showinfo("Nota fiscal", "Esta compra não teve nota e a emissão está desligada em "
                                    "Configurações › Pagamentos e fiscal.", parent=self)
                return
            if not messagebox.askyesno("Sem nota fiscal", "Esta compra não teve nota fiscal.\n\nEmitir a nota agora?",
                                       parent=self):
                return
            cliente = self.ctx.clientes.buscar_por_id(venda.cliente_id) if venda.cliente_id else None
            tomador = pedir_tomador(self, self.app, cliente, placa=venda.placa)
            if tomador is None:
                return
            ok, nota = executar(self, self.ctx.notas.emitir, self.app.usuario, venda.ticket_id, tomador)
            if not ok:
                return
            self._buscar_vendas()
            if nota.status != "EMITIDA":
                messagebox.showwarning("Nota fiscal", "A nota ficou PENDENTE; tente novamente depois.", parent=self)
                return
        ok, resultado = executar(self, self.ctx.segunda_via.nota, self.app.usuario, venda)
        if ok:
            mostrar_recibo(self, self.ctx, resultado[1], "2ª via da nota fiscal")

    def _nomes(self) -> dict:
        if self.admin:
            return {u.id: u.nome for u in self.ctx.autenticacao.listar(self.app.usuario)}
        return {self.app.usuario.id: self.app.usuario.nome}

    def _consultar(self) -> None:
        def operacao():
            return self.ctx.caixa.historico(self.app.usuario, converter_data(self.h_ini.get(), "Data inicial"),
                                            converter_data(self.h_fim.get(), "Data final"))
        ok, resumos = executar(self, operacao)
        if not ok:
            return
        nomes = self._nomes()
        resumos = list(reversed(resumos))          # mais recentes primeiro
        self._resumos = {str(r.caixa.id): r for r in resumos}
        linhas = []
        for r in resumos:
            c = r.caixa
            linhas.append((nomes.get(c.usuario_id, "—"), fmt.data_hora(c.aberto_em),
                           fmt.data_hora(c.fechado_em) if c.fechado_em else "Aberto", fmt.moeda(c.valor_abertura),
                           fmt.moeda(r.total_recebido), fmt.moeda(r.diferenca) if r.diferenca is not None else "—",
                           nomes.get(c.fechado_por_id, "—") if c.fechado_por_id else "—"))
        preencher(self.tv_caixas, linhas, iids=[r.caixa.id for r in resumos])
        preencher(self.tv_lanc, [])
        self._tabela_hist = None

    def _mostrar_lancamentos(self) -> None:
        sel = self.tv_caixas.selection()
        if not sel:
            return
        ok, linhas = executar(self, self.ctx.caixa.lancamentos, self.app.usuario, int(sel[0]))
        if not ok:
            return
        dados = [(l.data_hora.strftime("%H:%M"), formatar_placa(l.placa) if l.placa and "," not in l.placa else l.placa or "—",
                  l.cliente or "—", l.servico, fmt.data_hora_s(l.entrada) if l.entrada else "—",
                  fmt.data_hora_s(l.saida) if l.saida else "—", l.forma, fmt.moeda(l.valor)) for l in linhas]
        preencher(self.tv_lanc, dados)
        r = self._resumos[sel[0]]
        self._tabela_hist = Tabela(
            f"Caixa de {fmt.data_hora(r.caixa.aberto_em)}",
            ("Hora", "Placa", "Cliente", "Serviço", "Entrada", "Saída", "Pagamento", "Valor"), tuple(dados))

    # ------------------------------------------------------------ dados
    def atualizar(self) -> None:
        resumo = self.ctx.caixa.resumo_do_usuario(self.app.usuario)
        if resumo:
            self.var_estado.set("Aberto")
            self.var_detalhe.set(f"Desde {fmt.data_hora(resumo.caixa.aberto_em)}\nTroco inicial {fmt.moeda(resumo.caixa.valor_abertura)}"
                                 f" · recebido {fmt.moeda(resumo.total_recebido)}")
            self.botao_abrir.grid_remove()
            self.botao_fechar.grid()
        else:
            self.var_estado.set("Fechado")
            self.var_detalhe.set("Abra o caixa para receber pagamentos.")
            self.botao_fechar.grid_remove()
            self.botao_abrir.grid()

        rel = self.ctx.relatorios.relatorio_do_dia(self.app.usuario)
        self._tabela_dia = rel.tabela()
        self.var_dia["total"].set(fmt.moeda(rel.total_recebido))
        self.var_dia["entradas"].set(str(rel.entradas))
        self.var_dia["saidas"].set(str(rel.saidas))
        self.var_dia["formas"].set("\n".join(f"{f.rotulo}: {fmt.moeda(v)}" for f, v in rel.por_forma.items()))
        self.var_escopo.set("Somente os seus lançamentos." if rel.somente_do_usuario else "Todos os usuários.")
        preencher(self.tv, [(p.data_hora.strftime("%H:%M:%S"), p.descricao, p.tipo_cliente.rotulo, p.forma.rotulo,
                             fmt.moeda(p.valor)) for p in rel.pagamentos])
        if not self.tv_caixas.get_children() and not self._resumos:
            self._consultar()

    # ------------------------------------------------------------ ações
    def _abrir(self) -> None:
        d = DialogoAbrirCaixa(self, self.app)
        d.abrir()
        if d.aberto:
            self.app.mensagem("Caixa aberto.")
        self.atualizar()

    def fechar_meu_caixa(self) -> bool:
        """Fecha o caixa do usuário (conferência do dinheiro). Devolve True se foi fechado."""
        resumo = self.ctx.caixa.resumo_do_usuario(self.app.usuario)
        if not resumo:
            return True
        return self._dialogo_fechar(resumo, "")

    def _fechar_de_outro(self) -> None:
        sel = self.tv_caixas.selection()
        if not sel:
            messagebox.showinfo("Caixa", "Selecione um caixa na lista.", parent=self)
            return
        r = self._resumos[sel[0]]
        if not r.caixa.aberto:
            messagebox.showinfo("Caixa", "Este caixa já está fechado.", parent=self)
            return
        self._dialogo_fechar(r, self._nomes().get(r.caixa.usuario_id, ""))

    def _dialogo_fechar(self, resumo, nome: str) -> bool:
        d = DialogoFecharCaixa(self, self.app, resumo, nome)
        d.abrir()
        if d.fechado:
            r = d.resultado
            situacao = "sem diferença" if r.diferenca == 0 else (
                f"sobra de {fmt.moeda(r.diferenca)}" if r.diferenca > 0 else f"falta de {fmt.moeda(-r.diferenca)}")
            messagebox.showinfo("Caixa fechado", f"Caixa fechado com sucesso: {situacao}.", parent=self)
            self.app.mensagem("Caixa fechado.")
            self.atualizar()
            self._consultar()
        return d.fechado

    def _exportar_dia(self) -> None:
        if self._tabela_dia:
            exportar_tabela(self, self.ctx, self._tabela_dia, "relatorio_do_dia")

    def _exportar_hist(self) -> None:
        if self._tabela_hist is None:
            messagebox.showinfo("Exportar", "Selecione um caixa na lista para exportar os lançamentos.", parent=self)
            return
        exportar_tabela(self, self.ctx, self._tabela_hist, "lancamentos_do_caixa")
