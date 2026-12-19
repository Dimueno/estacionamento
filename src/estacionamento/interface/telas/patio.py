"""Pátio: página principal. Entrada só com a placa, saída por placa/QR Code, lista dos veículos no pátio."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ...nucleo.entidades import TipoCliente
from ...nucleo.regras.formato import permanencia_hms
from ...nucleo.regras.validacao import formatar_placa
from .. import formatacao as fmt
from ..recursos import caminho
from ..componentes.dialogo_cliente import abrir_cadastro
from ..componentes.dialogo_recibo import mostrar_recibo
from ..componentes.dialogos import ler_codigo
from ..componentes.dialogos_operacao import DialogoSaida
from ..componentes.util import cartao, criar_tabela, executar, maiusculas, preencher


TODOS = "Todos os serviços"
# permanência em minutos: (mínimo, máximo exclusivo)
FILTROS_TEMPO = {"Qualquer tempo": (0, None), "Até 1 hora": (0, 60), "De 1 a 3 horas": (60, 180),
                 "Mais de 3 horas": (180, None), "Mais de 12 horas": (720, None), "Mais de 24 horas": (1440, None)}


class TelaPatio(ttk.Frame):
    def __init__(self, mestre, app) -> None:
        super().__init__(mestre, padding=(28, 22))
        self.app, self.ctx = app, app.ctx
        self.columnconfigure(0, weight=1)
        self.rowconfigure(5, weight=1)

        ttk.Label(self, text="Pátio", style="Titulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Entrada e saída de veículos · data e hora registradas automaticamente",
                  style="Subtitulo.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 14))

        faixa = ttk.Frame(self)
        faixa.grid(row=2, column=0, sticky="we")
        faixa.columnconfigure(1, weight=1, uniform="op")
        faixa.columnconfigure(2, weight=1, uniform="op")

        vagas = cartao(faixa, padding=18)
        vagas.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        ttk.Label(vagas, text="Vagas livres", style="CartaoSutil.TLabel").pack(anchor="w")
        self.var_livres = tk.StringVar(value="—")
        self.lbl_livres = ttk.Label(vagas, textvariable=self.var_livres, style="Numero.TLabel")
        self.lbl_livres.pack(anchor="w")
        self.var_ocupacao = tk.StringVar()
        ttk.Label(vagas, textvariable=self.var_ocupacao, style="CartaoSutil.TLabel").pack(anchor="w")
        self.barra = ttk.Progressbar(vagas, length=150, maximum=100)
        self.barra.pack(anchor="w", pady=(8, 0))

        self._icone_entrada = tk.PhotoImage(file=str(caminho("entrada.png")))
        self._icone_saida = tk.PhotoImage(file=str(caminho("saida.png")))
        entrada = cartao(faixa, padding=18)
        entrada.grid(row=0, column=1, sticky="nsew", padx=(0, 14))
        entrada.columnconfigure(0, weight=1)
        ttk.Label(entrada, text="  Entrada", image=self._icone_entrada, compound="left", style="CartaoTitulo.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(entrada, text="Placa do veículo", style="CartaoSutil.TLabel").grid(row=1, column=0, columnspan=2, sticky="w")
        self.placa_entrada = tk.StringVar()
        maiusculas(self.placa_entrada)
        self.campo_entrada = ttk.Entry(entrada, textvariable=self.placa_entrada, style="Grande.TEntry", width=9)
        self.campo_entrada.grid(row=2, column=0, sticky="we", pady=(2, 0))
        ttk.Button(entrada, text="Registrar entrada", style="Primario.TButton", command=self._entrada).grid(
            row=2, column=1, padx=(10, 0), sticky="ns")
        self.campo_entrada.bind("<Return>", lambda _e: self._entrada())
        self.dica_entrada = ttk.Label(entrada, text="O horário é registrado sozinho. Depois você escolhe o tipo de serviço.",
                                      style="CartaoSutil.TLabel")
        self.dica_entrada.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        # escolha do serviço: só aparece DENTRO do quadro, depois de clicar em "Registrar entrada"
        self.escolha = ttk.Frame(entrada, style="Plano.TFrame")
        self.escolha.grid(row=4, column=0, columnspan=2, sticky="we", pady=(6, 0))
        self.escolha.grid_remove()
        self._identificacao = None

        saida = cartao(faixa, padding=18)
        saida.grid(row=0, column=2, sticky="nsew")
        saida.columnconfigure(0, weight=1)
        ttk.Label(saida, text="  Saída", image=self._icone_saida, compound="left", style="CartaoTitulo.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        ttk.Label(saida, text="Placa (escolha na lista) ou leitor de código", style="CartaoSutil.TLabel").grid(
            row=1, column=0, columnspan=3, sticky="w")
        self.placa_saida = tk.StringVar()
        maiusculas(self.placa_saida)
        self.combo_saida = ttk.Combobox(saida, textvariable=self.placa_saida, style="Grande.TCombobox", width=9,
                                        postcommand=self._atualizar_lista_saida)
        self.combo_saida.grid(row=2, column=0, sticky="we", pady=(2, 0))
        self._icone_leitor = tk.PhotoImage(file=str(caminho("leitor.png")))
        self.botao_leitor = ttk.Button(saida, image=self._icone_leitor, command=self._leitor, padding=(10, 9))
        self.botao_leitor.grid(row=2, column=1, padx=(8, 0), sticky="ns")
        ttk.Button(saida, text="Localizar", style="Primario.TButton", command=self._saida).grid(
            row=2, column=2, padx=(8, 0), sticky="ns")
        self.combo_saida.bind("<Return>", lambda _e: self._saida())
        ttk.Label(saida, text="Também aceita QR Code / código de barras.", style="CartaoSutil.TLabel").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))

        cab = ttk.Frame(self)
        cab.grid(row=3, column=0, sticky="we", pady=(18, 6))
        ttk.Label(cab, text="Veículos no pátio", style="Secao.TLabel").pack(side="left")
        self.var_resumo = tk.StringVar()
        ttk.Label(cab, textvariable=self.var_resumo, style="Sutil.TLabel").pack(side="left", padx=12)
        ttk.Button(cab, text="Reimprimir ticket", command=self._reimprimir).pack(side="right")
        ttk.Button(cab, text="Registrar saída", command=self._saida_selecionado).pack(side="right", padx=8)
        # ---- filtros da lista
        self.f_texto, self.f_servico = tk.StringVar(), tk.StringVar(value=TODOS)
        self.f_tempo, self.f_cadastro = tk.StringVar(value="Qualquer tempo"), tk.StringVar(value="Todos")
        barra = ttk.Frame(self)
        barra.grid(row=4, column=0, sticky="we", pady=(0, 8))
        ttk.Label(barra, text="Filtros:", style="Sutil.TLabel").pack(side="left", padx=(0, 8))
        busca = ttk.Entry(barra, textvariable=self.f_texto, width=22)
        busca.pack(side="left")
        ttk.Label(barra, text="placa, veículo ou cliente", style="Sutil.TLabel").pack(side="left", padx=(6, 14))
        for variavel, valores, largura in ((self.f_servico, [TODOS] + [x.rotulo for x in TipoCliente], 18),
                                           (self.f_tempo, list(FILTROS_TEMPO), 16),
                                           (self.f_cadastro, ["Todos", "Com cadastro", "Sem cadastro"], 14)):
            ttk.Combobox(barra, textvariable=variavel, values=valores, state="readonly", width=largura).pack(
                side="left", padx=(0, 8))
            variavel.trace_add("write", lambda *_: self.atualizar())
        self.f_texto.trace_add("write", lambda *_: self.atualizar())
        ttk.Button(barra, text="Limpar filtros", command=self._limpar_filtros).pack(side="left", padx=(4, 0))
        quadro, self.tv = criar_tabela(self, [
            ("placa", "Placa", 100, "center"), ("veiculo", "Veículo", 170, "w"), ("servico", "Serviço", 100, "center"),
            ("cliente", "Cliente", 190, "w"), ("entrada", "Entrada", 165, "center"), ("tempo", "Tempo", 90, "center"),
            ("estimado", "Valor atual", 110, "e")], altura=9)
        quadro.grid(row=5, column=0, sticky="nsew")
        self.tv.bind("<Double-1>", lambda _e: self._saida_selecionado())
        self._tickets: dict = {}

    # -------------------------------------------------------------- dados
    def atualizar(self) -> None:
        leitor = self.ctx.configuracao.config_leitor()
        self.botao_leitor.state(["!disabled"] if leitor.habilitado else ["disabled"])
        v = self.ctx.estacionamento.situacao_vagas()
        self.var_livres.set(str(v.livres))
        self.var_ocupacao.set(f"{v.ocupadas} de {v.total} ocupadas")
        self.barra["value"] = v.percentual_ocupacao
        self.lbl_livres.configure(style="NumeroAlerta.TLabel" if v.livres <= max(1, v.total // 10) else "NumeroOk.TLabel")

        todos = self.ctx.estacionamento.listar_no_patio()
        nomes = self.ctx.estacionamento.nomes_dos_clientes(todos)
        agora = self.ctx.relogio.agora()
        tickets = [t for t in todos if self._passa_nos_filtros(t, nomes, agora)]
        linhas, iids = [], []
        self._tickets = {}
        for t in tickets:
            tempo = permanencia_hms(agora - t.entrada) if agora >= t.entrada else "00:00:00"
            if t.tipo_cliente is TipoCliente.MENSALISTA:
                estimado = "Plano"
            else:
                try:
                    cobranca = self.ctx.estacionamento.prever_saida(str(t.placa)).cobranca
                    estimado = fmt.moeda(cobranca.valor)
                except Exception:  # noqa: BLE001 - a estimativa nunca deve quebrar a lista
                    estimado = "—"
            linhas.append((formatar_placa(t.placa), " · ".join(x for x in (t.modelo, t.cor) if x) or "—",
                           t.tipo_cliente.rotulo, nomes.get(t.cliente_id, "—"), fmt.data_hora_s(t.entrada), tempo, estimado))
            iids.append(t.id)
            self._tickets[str(t.id)] = t
        preencher(self.tv, linhas, iids=iids)
        filtrando = len(tickets) != len(todos)
        self.var_resumo.set(f"{len(tickets)} de {len(todos)} veículo(s)" if filtrando else f"{len(todos)} veículo(s)")

    def _passa_nos_filtros(self, t, nomes, agora) -> bool:
        busca = self.f_texto.get().strip().lower().replace("-", "")
        if busca:
            alvo = " ".join((str(t.placa), t.modelo or "", t.cor or "", nomes.get(t.cliente_id, ""))).lower()
            if busca not in alvo:
                return False
        if self.f_servico.get() != TODOS and t.tipo_cliente.rotulo != self.f_servico.get():
            return False
        cadastro = self.f_cadastro.get()
        if cadastro == "Com cadastro" and t.cliente_id is None:
            return False
        if cadastro == "Sem cadastro" and t.cliente_id is not None:
            return False
        minimo, maximo = FILTROS_TEMPO.get(self.f_tempo.get(), (0, None))
        minutos = max(0, (agora - t.entrada).total_seconds() / 60)
        return minutos >= minimo and (maximo is None or minutos < maximo)

    def _limpar_filtros(self) -> None:
        self.f_texto.set("")
        self.f_servico.set(TODOS)
        self.f_tempo.set("Qualquer tempo")
        self.f_cadastro.set("Todos")

    def _atualizar_lista_saida(self) -> None:
        self.combo_saida["values"] = [formatar_placa(t.placa) for t in self.ctx.estacionamento.listar_no_patio()]

    # ------------------------------------------------------------ entrada
    def _entrada(self) -> None:
        """1º passo: confere a placa e mostra, dentro do quadro, a escolha do tipo de serviço."""
        texto = self.placa_entrada.get().strip()
        if not texto:
            return
        ok, ident = executar(self, self.ctx.estacionamento.identificar_placa, texto)
        if not ok:
            return
        if ident.ticket_aberto:
            messagebox.showwarning("Atenção", f"O veículo {formatar_placa(ident.placa)} já está no pátio desde "
                                   f"{fmt.data_hora_s(ident.ticket_aberto.entrada)}.", parent=self)
            return

        self._identificacao = ident
        for w in self.escolha.winfo_children():
            w.destroy()
        ttk.Label(self.escolha, text=f"Tipo de serviço para {formatar_placa(ident.placa)}:", style="Cartao.TLabel").pack(anchor="w")
        linha = ttk.Frame(self.escolha, style="Plano.TFrame")
        linha.pack(anchor="w", pady=(4, 0))
        for tipo in TipoCliente:
            ttk.Button(linha, text=tipo.rotulo, style="Segmento.TButton",
                       command=lambda tp=tipo: self._servico_escolhido(tp)).pack(side="left", padx=(0, 6))
        ttk.Button(linha, text="Cancelar", command=self._cancelar_escolha).pack(side="left", padx=(6, 0))
        self.dica_entrada.grid_remove()
        self.escolha.grid()
        self.campo_entrada.configure(state="disabled")

    def _cancelar_escolha(self) -> None:
        self.escolha.grid_remove()
        self.dica_entrada.grid()
        self.campo_entrada.configure(state="normal")
        self.campo_entrada.focus_set()
        self._identificacao = None

    def _servico_escolhido(self, tipo: TipoCliente) -> None:
        ident = self._identificacao
        self._cancelar_escolha()
        if ident is not None:
            self._concluir_entrada(ident, tipo)

    def _concluir_entrada(self, ident, tipo: TipoCliente) -> None:
        cliente = ident.cliente
        if cliente is None:
            if tipo is TipoCliente.HORISTA:
                resposta = messagebox.askyesnocancel(
                    "Cadastrar cliente?",
                    f"A placa {formatar_placa(ident.placa)} não tem cadastro.\n\nDeseja cadastrar o cliente agora?\n\n"
                    "Sim: abre o cadastro.\nNão: registra a entrada como horista, sem cadastro.", parent=self)
                if resposta is None:
                    return
            else:
                resposta = messagebox.askyesno(
                    "Cadastro necessário",
                    f"O serviço {tipo.rotulo.lower()} exige cliente cadastrado e a placa "
                    f"{formatar_placa(ident.placa)} ainda não tem cadastro.\n\nAbrir o cadastro agora?", parent=self)
                if not resposta:
                    return
            if resposta:
                cliente = abrir_cadastro(self, self.app, placa=ident.placa, com_plano=tipo is TipoCliente.MENSALISTA)
                if cliente is None:
                    return
        if tipo is TipoCliente.MENSALISTA and cliente is not None and cliente.plano_mensal is None:
            if not messagebox.askyesno("Plano mensal", f"{cliente.nome} não tem plano mensal.\n\n"
                                       "Abrir o cadastro para incluir o plano agora?", parent=self):
                return
            cliente = abrir_cadastro(self, self.app, cliente=cliente, com_plano=True)
            if cliente is None:
                return

        ok, resultado = executar(self, self.ctx.estacionamento.registrar_entrada, self.app.usuario, ident.placa, tipo)
        if not ok:
            return
        self.placa_entrada.set("")
        self.app.mensagem(f"Entrada registrada: {formatar_placa(resultado.ticket.placa)} às {resultado.ticket.entrada:%H:%M:%S}.")
        if resultado.avisos:
            messagebox.showwarning("Atenção", "\n".join(resultado.avisos), parent=self)
        self.atualizar()
        recibo = self.ctx.impressao.recibo_de_entrada(resultado.ticket, resultado.cliente, self.app.usuario.nome)
        mostrar_recibo(self, self.ctx, recibo, "Recibo de entrada")
        self.campo_entrada.focus_set()

    # -------------------------------------------------------------- saída
    def _leitor(self) -> None:
        codigo = ler_codigo(self)
        if codigo:
            self.placa_saida.set(codigo)
            if self.ctx.configuracao.config_leitor().abrir_saida_ao_ler:
                self._saida()

    def _saida(self) -> None:
        codigo = self.placa_saida.get().strip()
        if codigo:
            self._abrir_saida(codigo)

    def _saida_selecionado(self) -> None:
        sel = self.tv.selection()
        if sel:
            self._abrir_saida(self._tickets[sel[0]].placa)
        else:
            messagebox.showinfo("Saída", "Selecione um veículo da lista (ou digite a placa).", parent=self)

    def _abrir_saida(self, codigo: str) -> None:
        dialogo = DialogoSaida(self, self.app, codigo)
        if dialogo.falhou:
            dialogo.destroy()
            return
        dialogo.abrir()
        if dialogo.concluida:
            self.placa_saida.set("")
            self.app.mensagem("Saída registrada.")
            self.atualizar()

    def _reimprimir(self) -> None:
        sel = self.tv.selection()
        if not sel:
            messagebox.showinfo("Reimprimir", "Selecione um veículo da lista.", parent=self)
            return
        t = self._tickets[sel[0]]
        cliente = self.ctx.clientes.obter(t.cliente_id) if t.cliente_id else None
        mostrar_recibo(self, self.ctx, self.ctx.impressao.recibo_de_entrada(t, cliente), "Recibo de entrada")

    def foco(self) -> None:
        self.campo_entrada.focus_set()
