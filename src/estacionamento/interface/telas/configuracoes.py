"""Configurações (somente administrador): empresa, preços e descontos, impressão/leitor e usuários."""

from __future__ import annotations

import os
import tkinter as tk
from decimal import Decimal
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ...nucleo.entidades import (
    ConfigDescontos, ConfigFiscal, ConfigImpressao, ConfigLeitor, ConfigPagamentos, Configuracao, DadosEstacionamento, ModoImpressao,
    Perfil, RegraDesconto, TabelaPrecos,
)
from ...nucleo.regras.validacao import converter_dinheiro, validar_inteiro
from ...versao import VERSAO
from .. import formatacao as fmt
from ...infraestrutura.impressao import salvar_logo
from ..componentes.dialogos import pedir_texto
from ..componentes.util import CampoSenha, campo, criar_tabela, executar, preencher

PERFIS = {p.rotulo: p for p in Perfil}
MODOS = {m.rotulo: m for m in ModoImpressao}
FRACOES = {"Hora cheia (cada hora iniciada)": 60, "A cada 30 minutos": 30, "A cada 20 minutos": 20,
           "A cada 15 minutos": 15, "A cada 10 minutos": 10}
PAPEIS = {"80 mm (48 colunas)": 48, "58 mm (32 colunas)": 32}


def _aba(notebook, titulo: str) -> ttk.Frame:
    quadro = ttk.Frame(notebook, style="Cartao.TFrame", padding=22)
    notebook.add(quadro, text=titulo)
    return quadro


class TelaConfiguracoes(ttk.Frame):
    def __init__(self, mestre, app) -> None:
        super().__init__(mestre, padding=(28, 22))
        self.app, self.ctx = app, app.ctx
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        ttk.Label(self, text="Configurações", style="Titulo.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Acesso exclusivo do administrador", style="Subtitulo.TLabel").grid(
            row=1, column=0, sticky="w", pady=(0, 14))
        self.abas = ttk.Notebook(self)
        self.abas.grid(row=2, column=0, sticky="nsew")
        self._aba_empresa()
        self._aba_precos()
        self._aba_impressao()
        self._aba_pagamentos_fiscal()
        self._aba_usuarios()
        self._aba_backup()
        self._carregar_formularios()

    # ------------------------------------------------------------ empresa
    def _aba_empresa(self) -> None:
        q = _aba(self.abas, "Estacionamento")
        for c in range(2):
            q.columnconfigure(c, weight=1, uniform="e")
        ttk.Label(q, text="Dados que aparecem no cabeçalho do recibo", style="CartaoTitulo.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self.e = {k: tk.StringVar() for k in ("nome", "cnpj", "endereco", "telefone", "email", "horario")}
        campo(q, "Nome do estacionamento *", self.e["nome"], 1)
        campo(q, "CNPJ", self.e["cnpj"], 1, 1, mascara="documento")
        campo(q, "Endereço", self.e["endereco"], 3).grid_configure(columnspan=2)
        campo(q, "Telefone / WhatsApp", self.e["telefone"], 5, mascara="telefone")
        campo(q, "E-mail", self.e["email"], 5, 1)
        campo(q, "Horário de funcionamento", self.e["horario"], 7).grid_configure(columnspan=2)
        ttk.Label(q, text="Regras do recibo (uma por linha — seja breve, o papel é curto)", style="Cartao.TLabel").grid(
            row=9, column=0, columnspan=2, sticky="w")
        self.txt_regras = tk.Text(q, height=5, wrap="word", relief="solid", borderwidth=1, font=("Segoe UI", 10))
        self.txt_regras.grid(row=10, column=0, columnspan=2, sticky="we", pady=(2, 12))
        logo = ttk.Frame(q, style="Plano.TFrame")
        logo.grid(row=11, column=0, columnspan=2, sticky="we", pady=(0, 12))
        ttk.Label(logo, text="Logo da empresa (opcional, sai no topo dos recibos)", style="Cartao.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w")
        self.lbl_logo = ttk.Label(logo, text="Sem logo", style="CartaoSutil.TLabel", width=26, anchor="center")
        self.lbl_logo.grid(row=1, column=0, rowspan=2, sticky="w", pady=4)
        ttk.Button(logo, text="Escolher imagem…", command=self._escolher_logo).grid(row=1, column=1, padx=12, sticky="w")
        ttk.Button(logo, text="Remover logo", command=self._remover_logo).grid(row=2, column=1, padx=12, sticky="w", pady=(4, 0))
        ttk.Button(q, text="Salvar dados do estacionamento", style="Primario.TButton", command=self._salvar_empresa).grid(
            row=12, column=0, sticky="w")

    def _salvar_empresa(self) -> None:
        dados = DadosEstacionamento(
            nome=self.e["nome"].get(), cnpj=self.e["cnpj"].get(), endereco=self.e["endereco"].get(),
            telefone=self.e["telefone"].get(), email=self.e["email"].get(),
            horario_funcionamento=self.e["horario"].get(), regras=self.txt_regras.get("1.0", "end").strip(),
            logo=self.ctx.configuracao.dados_estacionamento().logo)
        ok, _ = executar(self, self.ctx.configuracao.atualizar_dados_estacionamento, self.app.usuario, dados)
        if ok:
            self.app.mensagem("Dados do estacionamento salvos.")
            messagebox.showinfo("Configurações", "Dados do estacionamento salvos.", parent=self)
            self._carregar_formularios()

    def _mostrar_logo(self) -> None:
        caminho = self.ctx.impressao.caminho_logo()
        self._img_logo = None
        if caminho:
            try:
                img = tk.PhotoImage(file=str(caminho))
                fator = max(1, img.width() // 180, img.height() // 70)
                self._img_logo = img.subsample(fator, fator)
            except tk.TclError:
                self._img_logo = None
        self.lbl_logo.configure(image=self._img_logo or "", text="" if self._img_logo else "Sem logo")

    def _escolher_logo(self) -> None:
        arquivo = filedialog.askopenfilename(parent=self, title="Escolha a logo",
                                             filetypes=[("Imagens", "*.png *.jpg *.jpeg *.bmp *.gif"), ("Todos", "*.*")])
        if not arquivo:
            return
        def operacao():
            nome = salvar_logo(Path(arquivo), self.ctx.pasta_dados)
            self.ctx.configuracao.definir_logo(self.app.usuario, nome)
        ok, _ = executar(self, operacao)
        if ok:
            self.app.mensagem("Logo atualizada.")
            self._mostrar_logo()

    def _remover_logo(self) -> None:
        ok, _ = executar(self, self.ctx.configuracao.definir_logo, self.app.usuario, "")
        if ok:
            self._mostrar_logo()

    # ------------------------------------------------------------- preços
    def _aba_precos(self) -> None:
        q = _aba(self.abas, "Preços e descontos")
        q.columnconfigure((0, 1, 2), weight=1, uniform="p")
        ttk.Label(q, text="Valores dos serviços", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        self.p = {k: tk.StringVar() for k in ("primeira", "adicional", "tolerancia", "diaria", "mensal", "vagas")}
        campo(q, "Primeira hora (R$)", self.p["primeira"], 1)
        campo(q, "Hora adicional (R$)", self.p["adicional"], 1, 1)
        campo(q, "Tolerância da diária (min) — horista não tem", self.p["tolerancia"], 1, 2)
        campo(q, "Diária (R$)", self.p["diaria"], 3)
        campo(q, "Mensalidade padrão (R$)", self.p["mensal"], 3, 1)
        campo(q, "Total de vagas", self.p["vagas"], 3, 2)
        self.p_fracao = tk.StringVar()
        ttk.Label(q, text="Cobrança após a 1ª hora (horista)", style="Cartao.TLabel").grid(row=5, column=0, sticky="w")
        ttk.Combobox(q, textvariable=self.p_fracao, values=list(FRACOES), state="readonly").grid(
            row=6, column=0, columnspan=2, sticky="we", padx=(0, 12), pady=(2, 4))
        ttk.Label(q, style="CartaoSutil.TLabel", wraplength=300, justify="left",
                  text="Com fração, cada pedaço iniciado custa: hora adicional × minutos ÷ 60.").grid(
            row=6, column=2, sticky="w")
        self.p_bloqueio, self.p_internet = tk.BooleanVar(), tk.BooleanVar()
        ttk.Checkbutton(q, text="Bloquear entrada de mensalista com mensalidade atrasada", variable=self.p_bloqueio,
                        style="Cartao.TCheckbutton").grid(row=7, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Checkbutton(q, text="Usar a hora da internet (horário mundial) para registrar entradas e saídas",
                        variable=self.p_internet, style="Cartao.TCheckbutton").grid(row=8, column=0, columnspan=3, sticky="w")

        ttk.Separator(q).grid(row=9, column=0, columnspan=3, sticky="we", pady=12)
        ttk.Label(q, text="Desconto de fidelidade (por categoria)", style="CartaoTitulo.TLabel").grid(row=10, column=0, columnspan=3, sticky="w")
        ttk.Label(q, style="CartaoSutil.TLabel", wraplength=900,
                  text="Quem usar o serviço o número mínimo de vezes dentro do mês ganha o desconto na saída (mensalista: na mensalidade). "
                       "O horista é contado pela placa, com ou sem cadastro. A contagem é do mês do calendário: "
                       "na virada do mês ela volta a zero. Cada categoria liga e desliga separadamente.").grid(
            row=11, column=0, columnspan=3, sticky="w", pady=(2, 8))
        self.d = {}
        for i, (chave, titulo) in enumerate((("horista", "Horista"), ("diarista", "Diarista"), ("mensalista", "Mensalista"))):
            caixa = ttk.Frame(q, style="Cartao.TFrame", padding=12)
            caixa.grid(row=12, column=i, sticky="nsew", padx=(0, 12) if i < 2 else 0)
            caixa.columnconfigure((0, 1), weight=1, uniform=f"c{i}")
            ativo, usos, pct = tk.BooleanVar(), tk.StringVar(), tk.StringVar()
            ttk.Checkbutton(caixa, text=f"Desconto para {titulo.lower()}", variable=ativo, style="Cartao.TCheckbutton").grid(
                row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
            ttk.Label(caixa, text="Mínimo de usos no mês", style="Cartao.TLabel").grid(row=1, column=0, sticky="w")
            ttk.Spinbox(caixa, from_=1, to=500, textvariable=usos, width=6, wrap=False).grid(
                row=2, column=0, sticky="we", padx=(0, 12), pady=(2, 10))
            campo(caixa, "Desconto (%)", pct, 1, 1, largura=6)
            self.d[chave] = (ativo, usos, pct)
        ttk.Button(q, text="Salvar preços e descontos", style="Primario.TButton", command=self._salvar_precos).grid(
            row=13, column=0, sticky="w", pady=(14, 0))

    def _salvar_precos(self) -> None:
        def operacao():
            servico, ator = self.ctx.configuracao, self.app.usuario
            tabela = TabelaPrecos(
                primeira_hora=converter_dinheiro(self.p["primeira"].get(), "Primeira hora"),
                hora_adicional=converter_dinheiro(self.p["adicional"].get(), "Hora adicional"),
                tolerancia_minutos=validar_inteiro(self.p["tolerancia"].get(), "Tolerância (minutos)", 0, 120),
                diaria=converter_dinheiro(self.p["diaria"].get(), "Diária"),
                mensalidade=converter_dinheiro(self.p["mensal"].get(), "Mensalidade"),
                fracao_minutos=FRACOES[self.p_fracao.get()],
            )
            config = Configuracao(validar_inteiro(self.p["vagas"].get(), "Total de vagas", 1, 10000),
                                  self.p_bloqueio.get(), self.p_internet.get())
            regras = {}
            for chave, (ativo, usos, pct) in self.d.items():
                regras[chave] = RegraDesconto(
                    ativo=ativo.get(), minimo_usos=validar_inteiro(usos.get(), f"Usos mínimos ({chave})", 1, 500),
                    percentual=converter_dinheiro(pct.get(), f"Desconto ({chave})"))
            servico.atualizar_configuracao(ator, config)
            servico.atualizar_tabela_precos(ator, tabela)
            servico.atualizar_config_descontos(ator, ConfigDescontos(**regras))
            if hasattr(self.ctx.relogio, "usar_internet"):
                self.ctx.relogio.usar_internet = config.usar_hora_internet

        ok, _ = executar(self, operacao)
        if ok:
            self.app.mensagem("Preços e descontos atualizados.")
            messagebox.showinfo("Configurações", "Preços e descontos salvos. Valem para as próximas saídas.", parent=self)

    # ---------------------------------------------------- impressão e leitor
    def _aba_impressao(self) -> None:
        q = _aba(self.abas, "Impressão e leitor")
        q.columnconfigure(0, weight=3, uniform="il")
        q.columnconfigure(1, weight=2, uniform="il")
        esq = ttk.Frame(q, style="Plano.TFrame")
        esq.grid(row=0, column=0, sticky="nsew", padx=(0, 24))
        esq.columnconfigure(0, weight=1)
        ttk.Label(esq, text="Impressora de recibos", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self.i_modo, self.i_impressora, self.i_papel = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.i_auto = tk.BooleanVar()
        ttk.Label(esq, text="Modo de impressão", style="Cartao.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Combobox(esq, textvariable=self.i_modo, values=list(MODOS), state="readonly").grid(
            row=2, column=0, columnspan=2, sticky="we", pady=(2, 10))
        ttk.Label(esq, text="Impressora instalada no Windows", style="Cartao.TLabel").grid(row=3, column=0, sticky="w")
        self.combo_impressora = ttk.Combobox(esq, textvariable=self.i_impressora)
        self.combo_impressora.grid(row=4, column=0, sticky="we", pady=(2, 10), padx=(0, 10))
        esq.columnconfigure(1, minsize=90)
        ttk.Button(esq, text="Buscar", command=self._buscar_impressoras).grid(row=4, column=1, sticky="we", pady=(2, 10))
        ttk.Label(esq, text="Largura do papel", style="Cartao.TLabel").grid(row=5, column=0, sticky="w")
        ttk.Combobox(esq, textvariable=self.i_papel, values=list(PAPEIS), state="readonly").grid(
            row=6, column=0, columnspan=2, sticky="we", pady=(2, 10))
        ttk.Checkbutton(esq, text="Imprimir automaticamente ao abrir o recibo", variable=self.i_auto,
                        style="Cartao.TCheckbutton").grid(row=7, column=0, columnspan=2, sticky="w")
        ttk.Label(esq, style="CartaoSutil.TLabel", wraplength=520, justify="left",
                  text="• Térmica (ESC/POS): impressoras de cupom (Epson, Elgin, Bematech, Daruma, Tanca…); "
                       "imprime QR Code, código de barras e corta o papel.\n"
                       "• Impressora comum do Windows: recibo em texto.\n"
                       "• Arquivo de texto: para testar sem impressora (salva .txt na pasta de dados).").grid(
            row=8, column=0, columnspan=2, sticky="w", pady=(10, 0))

        dir_ = ttk.Frame(q, style="Plano.TFrame")
        dir_.grid(row=0, column=1, sticky="nsew")
        ttk.Label(dir_, text="Leitor de código de barras / QR Code", style="CartaoTitulo.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.l_hab, self.l_abrir = tk.BooleanVar(), tk.BooleanVar()
        ttk.Checkbutton(dir_, text="Habilitar o botão do leitor na saída", variable=self.l_hab,
                        style="Cartao.TCheckbutton").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Checkbutton(dir_, text="Abrir a saída ao ler o código", variable=self.l_abrir,
                        style="Cartao.TCheckbutton").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Label(dir_, style="CartaoSutil.TLabel", wraplength=340, justify="left",
                  text="Leitores USB funcionam como um teclado: ao ler, “digitam” o código e apertam Enter. "
                       "Não precisa instalar driver.").grid(row=3, column=0, sticky="w", pady=(8, 0))

        botoes = ttk.Frame(q, style="Plano.TFrame")
        botoes.grid(row=1, column=0, columnspan=2, sticky="w", pady=(20, 0))
        ttk.Button(botoes, text="Salvar", style="Primario.TButton", command=self._salvar_impressao).pack(side="left")
        ttk.Button(botoes, text="Imprimir recibo de teste", command=self._testar).pack(side="left", padx=10)

    def _buscar_impressoras(self) -> None:
        self.app.config(cursor="watch")
        self.update_idletasks()
        try:
            nomes = self.ctx.impressao.listar_impressoras()
            self.combo_impressora["values"] = nomes
            if not self.i_impressora.get():
                self.i_impressora.set(self.ctx.impressao.impressora_padrao() or (nomes[0] if nomes else ""))
        finally:
            self.app.config(cursor="")
        if not nomes:
            messagebox.showinfo("Impressoras", "Nenhuma impressora encontrada. Instale o driver e tente de novo.", parent=self)

    def _salvar_impressao(self) -> bool:
        def operacao():
            s, a = self.ctx.configuracao, self.app.usuario
            s.atualizar_config_impressao(a, ConfigImpressao(MODOS[self.i_modo.get()], self.i_impressora.get().strip(),
                                                            PAPEIS[self.i_papel.get()], self.i_auto.get()))
            s.atualizar_config_leitor(a, ConfigLeitor(self.l_hab.get(), self.l_abrir.get()))
        ok, _ = executar(self, operacao)
        if ok:
            self.app.mensagem("Configurações de impressão salvas.")
        return ok

    def _testar(self) -> None:
        if not self._salvar_impressao():
            return
        ok, msg = executar(self, self.ctx.impressao.imprimir_teste, self.app.usuario)
        if ok:
            messagebox.showinfo("Recibo de teste", msg, parent=self)

    # ------------------------------------------------ pagamentos e fiscal
    def _aba_pagamentos_fiscal(self) -> None:
        q = _aba(self.abas, "Pagamentos e fiscal")
        for c in range(3):
            q.columnconfigure(c, weight=1, uniform="pf")
        ttk.Label(q, text="Pix (QR Code na saída)", style="CartaoTitulo.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        self.pg = {k: tk.StringVar() for k in ("chave", "nome", "cidade")}
        campo(q, "Chave Pix do estacionamento", self.pg["chave"], 1)
        campo(q, "Nome do recebedor (até 25)", self.pg["nome"], 1, 1, mascara="maiusculas")
        campo(q, "Cidade (até 15)", self.pg["cidade"], 1, 2, mascara="maiusculas")
        ttk.Label(q, style="CartaoSutil.TLabel", wraplength=1000, justify="left",
                  text="Hoje o QR Code é gerado no padrão Pix (BR Code) e o recebimento é confirmado à mão (teste). "
                       "Para confirmação automática basta ligar uma API de cobrança Pix (ex.: Efí, Mercado Pago, Asaas ou a API do seu banco) — "
                       "o sistema já tem o encaixe pronto. Cartão: máquina avulsa (digita a autorização) ou, no futuro, TEF integrado.").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Separator(q).grid(row=4, column=0, columnspan=3, sticky="we", pady=8)
        ttk.Label(q, text="Nota fiscal de serviço (NFS-e)", style="CartaoTitulo.TLabel").grid(row=5, column=0, columnspan=3, sticky="w")
        self.f_hab = tk.BooleanVar()
        ttk.Checkbutton(q, text="Permitir emitir nota fiscal na saída", variable=self.f_hab, style="Cartao.TCheckbutton").grid(
            row=6, column=0, columnspan=3, sticky="w")
        self.f = {k: tk.StringVar() for k in ("ambiente", "provedor", "im", "regime", "codigo", "descricao", "aliquota",
                                              "municipio", "uf", "token")}
        ttk.Label(q, text="Ambiente", style="Cartao.TLabel").grid(row=7, column=0, sticky="w")
        ttk.Combobox(q, textvariable=self.f["ambiente"], values=["HOMOLOGACAO", "PRODUCAO"], state="readonly").grid(
            row=8, column=0, sticky="we", padx=(0, 12), pady=(2, 10))
        ttk.Label(q, text="Provedor de emissão", style="Cartao.TLabel").grid(row=7, column=1, sticky="w")
        ttk.Combobox(q, textvariable=self.f["provedor"], values=["SIMULADO"], state="readonly").grid(
            row=8, column=1, sticky="we", padx=(0, 12), pady=(2, 10))
        campo(q, "Inscrição municipal", self.f["im"], 7, 2, mascara="maiusculas")
        ttk.Label(q, text="Regime tributário", style="Cartao.TLabel").grid(row=9, column=0, sticky="w")
        ttk.Combobox(q, textvariable=self.f["regime"], values=["SIMPLES NACIONAL", "LUCRO PRESUMIDO", "LUCRO REAL", "MEI"],
                     state="readonly").grid(row=10, column=0, sticky="we", padx=(0, 12), pady=(2, 10))
        campo(q, "Código do serviço (LC 116)", self.f["codigo"], 9, 1)
        campo(q, "Alíquota do ISS (%)", self.f["aliquota"], 9, 2)
        campo(q, "Descrição do serviço na nota", self.f["descricao"], 11, mascara="maiusculas").grid_configure(columnspan=2)
        campo(q, "Município", self.f["municipio"], 13, 0, mascara="maiusculas")
        campo(q, "UF", self.f["uf"], 13, 1, largura=4, mascara="maiusculas")
        campo(q, "Token da API do emissor", self.f["token"], 13, 2, show="•")
        ttk.Label(q, style="CartaoSutil.TLabel", wraplength=1000, justify="left",
                  text="Hoje a nota é simulada (sem valor fiscal). Para emitir de verdade, é preciso certificado/credenciais do município e um provedor de "
                       "NFS-e (ex.: Nuvem Fiscal, Focus NFe, eNotas, PlugNotas) ou o padrão nacional da NFS-e; basta implementar o emissor e trocar o provedor.").grid(
            row=15, column=0, columnspan=3, sticky="w", pady=(0, 8))
        ttk.Button(q, text="Salvar pagamentos e fiscal", style="Primario.TButton", command=self._salvar_pag_fiscal).grid(
            row=16, column=0, sticky="w")

    def _salvar_pag_fiscal(self) -> None:
        def operacao():
            svc, ator = self.ctx.configuracao, self.app.usuario
            svc.atualizar_config_pagamentos(ator, ConfigPagamentos(
                chave_pix=self.pg["chave"].get().strip(), nome_recebedor=self.pg["nome"].get().strip(),
                cidade_recebedor=self.pg["cidade"].get().strip()))
            svc.atualizar_config_fiscal(ator, ConfigFiscal(
                emissao_habilitada=self.f_hab.get(), ambiente=self.f["ambiente"].get(), provedor=self.f["provedor"].get(),
                inscricao_municipal=self.f["im"].get(), regime_tributario=self.f["regime"].get(),
                codigo_servico=self.f["codigo"].get(), descricao_servico=self.f["descricao"].get(),
                aliquota_iss=converter_dinheiro(self.f["aliquota"].get(), "Alíquota do ISS"),
                municipio=self.f["municipio"].get(), uf=self.f["uf"].get(), token_api=self.f["token"].get()))
        ok, _ = executar(self, operacao)
        if ok:
            self.app.mensagem("Pagamentos e fiscal salvos.")
            messagebox.showinfo("Configurações", "Pagamentos e fiscal salvos.", parent=self)

    # ------------------------------------------------- backup e atualização
    def _aba_backup(self) -> None:
        q = _aba(self.abas, "Backup e atualização")
        q.columnconfigure(0, weight=1)
        ttk.Label(q, text="Cópia de segurança", style="CartaoTitulo.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))
        ttk.Label(q, style="CartaoSutil.TLabel", wraplength=900, justify="left",
                  text=f"Os dados ficam em: {self.ctx.banco.caminho}\nBackups ficam em: {self.ctx.backup.pasta_padrao}").grid(
            row=1, column=0, sticky="w")
        botoes = ttk.Frame(q, style="Plano.TFrame")
        botoes.grid(row=2, column=0, sticky="w", pady=12)
        ttk.Button(botoes, text="Fazer backup agora", style="Primario.TButton", command=self._fazer_backup).pack(side="left")
        ttk.Button(botoes, text="Restaurar backup…", command=self._restaurar).pack(side="left", padx=8)
        ttk.Button(botoes, text="Abrir pasta de backups", command=self._abrir_pasta).pack(side="left")
        ttk.Label(q, style="CartaoSutil.TLabel", wraplength=900, justify="left",
                  text="Restaurar substitui os dados atuais pelos do backup escolhido. Antes disso o sistema guarda uma cópia "
                       "dos dados de agora, e o programa pede novo login.").grid(row=3, column=0, sticky="w")
        ttk.Separator(q).grid(row=4, column=0, sticky="we", pady=16)
        ttk.Label(q, text="Atualizações do sistema", style="CartaoTitulo.TLabel").grid(row=5, column=0, sticky="w", pady=(0, 6))
        ttk.Label(q, style="CartaoSutil.TLabel", wraplength=900, justify="left",
                  text=f"Versão instalada: {VERSAO}\n"
                       "Seus dados ficam separados do programa. Para atualizar, basta substituir o Estacionamento.exe pela versão nova: "
                       "clientes, caixas, históricos e configurações continuam como estão.\n"
                       "Se a nova versão mudar a estrutura do banco, ela é atualizada automaticamente na primeira abertura, "
                       "depois de guardar uma cópia de segurança na pasta de backups. Nenhum registro é apagado.").grid(
            row=6, column=0, sticky="w")

    def _fazer_backup(self) -> None:
        ok, destino = executar(self, self.ctx.backup.gerar, self.app.usuario)
        if ok:
            self.app.mensagem(f"Backup salvo em {destino}")
            messagebox.showinfo("Backup concluído", f"Backup salvo em:\n{destino}", parent=self)

    def _abrir_pasta(self) -> None:
        pasta = self.ctx.backup.pasta_padrao
        pasta.mkdir(parents=True, exist_ok=True)
        os.startfile(pasta)  # noqa: S606 - Windows

    def _restaurar(self) -> None:
        caminho = filedialog.askopenfilename(
            parent=self, title="Escolha o arquivo de backup", initialdir=str(self.ctx.backup.pasta_padrao),
            filetypes=[("Backup do sistema (*.db)", "*.db"), ("Todos os arquivos", "*.*")])
        if not caminho:
            return
        if not messagebox.askyesno(
                "Restaurar backup",
                "Os dados atuais serão substituídos pelos do backup:\n\n" + caminho +
                "\n\nUma cópia dos dados de agora será guardada antes. Continuar?", icon="warning", parent=self):
            return
        ok, seguranca = executar(self, self.ctx.backup.restaurar, self.app.usuario, Path(caminho))
        if ok:
            messagebox.showinfo("Backup restaurado",
                                f"Dados restaurados com sucesso.\nCópia dos dados anteriores: {seguranca}\n\n"
                                "Entre novamente no sistema.", parent=self)
            self.app.mostrar_login()

    # ----------------------------------------------------------- usuários
    def _aba_usuarios(self) -> None:
        q = _aba(self.abas, "Usuários")
        q.columnconfigure(0, weight=3)
        q.columnconfigure(1, weight=2)
        lista = ttk.Frame(q, style="Plano.TFrame")
        lista.grid(row=0, column=0, sticky="nsew", padx=(0, 20))
        ttk.Label(lista, text="Usuários cadastrados", style="CartaoTitulo.TLabel").pack(anchor="w", pady=(0, 8))
        tabela, self.tv = criar_tabela(lista, [
            ("login", "Usuário", 110, "w"), ("nome", "Nome", 170, "w"),
            ("perfil", "Perfil", 120, "center"), ("situacao", "Situação", 80, "center")], altura=8)
        tabela.pack(fill="x")
        acoes = ttk.Frame(lista, style="Plano.TFrame")
        acoes.pack(fill="x", pady=8)
        ttk.Button(acoes, text="Redefinir senha", command=self._redefinir).pack(side="left")
        ttk.Button(acoes, text="Ativar / desativar", command=self._alternar).pack(side="left", padx=8)

        novo = ttk.Frame(q, style="Plano.TFrame")
        novo.grid(row=0, column=1, sticky="nsew")
        novo.columnconfigure(0, weight=1)
        ttk.Label(novo, text="Cadastrar funcionário", style="CartaoTitulo.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.u_login, self.u_nome, self.u_senha = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.u_perfil = tk.StringVar(value=Perfil.OPERADOR.rotulo)
        campo(novo, "Usuário (login)", self.u_login, 1)
        campo(novo, "Nome", self.u_nome, 3)
        ttk.Label(novo, text="Senha inicial", style="Cartao.TLabel").grid(row=5, column=0, sticky="w", padx=(0, 12))
        CampoSenha(novo, self.u_senha, 18).grid(row=6, column=0, sticky="we", padx=(0, 12), pady=(2, 10))
        ttk.Label(novo, text="Perfil", style="Cartao.TLabel").grid(row=7, column=0, sticky="w")
        ttk.Combobox(novo, textvariable=self.u_perfil, values=list(PERFIS), state="readonly").grid(
            row=8, column=0, sticky="we", pady=(2, 10), padx=(0, 12))
        ttk.Button(novo, text="Criar usuário", style="Primario.TButton", command=self._criar).grid(row=9, column=0, sticky="w")
        ttk.Label(novo, style="CartaoSutil.TLabel", wraplength=300, justify="left",
                  text="Usuário comum: entrada/saída, clientes e o próprio caixa.\nAdministrador: acesso total.\n"
                       "O novo usuário troca a senha no primeiro acesso.").grid(row=10, column=0, sticky="w", pady=(10, 0))

    def _login_selecionado(self) -> str | None:
        selecao = self.tv.selection()
        return self.tv.item(selecao[0], "values")[0] if selecao else None

    def _criar(self) -> None:
        ok, _ = executar(self, self.ctx.autenticacao.criar, self.app.usuario, self.u_login.get(),
                         self.u_nome.get(), self.u_senha.get(), PERFIS[self.u_perfil.get()])
        if ok:
            for var in (self.u_login, self.u_nome, self.u_senha):
                var.set("")
            self.app.mensagem("Usuário criado.")
            self.atualizar()

    def _redefinir(self) -> None:
        login = self._login_selecionado()
        if not login:
            messagebox.showinfo("Redefinir senha", "Selecione um usuário na lista.", parent=self)
            return
        nova = pedir_texto(self, "Redefinir senha", f"Nova senha provisória para “{login}”:", oculto=True)
        if nova is None:
            return
        ok, _ = executar(self, self.ctx.autenticacao.redefinir_senha, self.app.usuario, login, nova)
        if ok:
            messagebox.showinfo("Redefinir senha", f"Senha de “{login}” redefinida. Ela será trocada no próximo acesso.", parent=self)

    def _alternar(self) -> None:
        login = self._login_selecionado()
        if not login:
            return
        ativo = self.tv.item(self.tv.selection()[0], "values")[3] == "Ativo"
        ok, _ = executar(self, self.ctx.autenticacao.definir_ativo, self.app.usuario, login, not ativo)
        if ok:
            self.atualizar()

    # ---------------------------------------------------------- carregar
    def _carregar_formularios(self) -> None:
        svc = self.ctx.configuracao
        d = svc.dados_estacionamento()
        for chave, valor in (("nome", d.nome), ("cnpj", d.cnpj), ("endereco", d.endereco), ("telefone", d.telefone),
                             ("email", d.email), ("horario", d.horario_funcionamento)):
            self.e[chave].set(valor)
        self.txt_regras.delete("1.0", "end")
        self.txt_regras.insert("1.0", d.regras)
        self._mostrar_logo()

        t, c, desc = svc.tabela_precos(), svc.configuracao(), svc.config_descontos()
        for chave, valor in (("primeira", fmt.decimal_br(t.primeira_hora)), ("adicional", fmt.decimal_br(t.hora_adicional)),
                             ("tolerancia", str(t.tolerancia_minutos)), ("diaria", fmt.decimal_br(t.diaria)),
                             ("mensal", fmt.decimal_br(t.mensalidade)), ("vagas", str(c.total_vagas))):
            self.p[chave].set(valor)
        self.p_bloqueio.set(c.bloquear_mensalista_atrasado)
        self.p_internet.set(c.usar_hora_internet)
        self.p_fracao.set(next(k for k, v in FRACOES.items() if v == t.fracao_minutos))
        for chave in ("horista", "diarista", "mensalista"):
            r = getattr(desc, chave)
            ativo, usos, pct = self.d[chave]
            ativo.set(r.ativo), usos.set(str(r.minimo_usos)), pct.set(fmt.decimal_br(Decimal(r.percentual)))

        pg, fi = svc.config_pagamentos(), svc.config_fiscal()
        self.pg["chave"].set(pg.chave_pix), self.pg["nome"].set(pg.nome_recebedor), self.pg["cidade"].set(pg.cidade_recebedor)
        self.f_hab.set(fi.emissao_habilitada)
        for chave, valor in (("ambiente", fi.ambiente), ("provedor", fi.provedor), ("im", fi.inscricao_municipal),
                             ("regime", fi.regime_tributario), ("codigo", fi.codigo_servico),
                             ("descricao", fi.descricao_servico), ("aliquota", fmt.decimal_br(fi.aliquota_iss)),
                             ("municipio", fi.municipio), ("uf", fi.uf), ("token", fi.token_api)):
            self.f[chave].set(valor)

        i, leitor = svc.config_impressao(), svc.config_leitor()
        self.i_modo.set(i.modo.rotulo)
        self.i_impressora.set(i.impressora)
        self.i_papel.set(next((k for k, v in PAPEIS.items() if v == i.colunas), list(PAPEIS)[0]))
        self.i_auto.set(i.imprimir_automaticamente)
        self.l_hab.set(leitor.habilitado)
        self.l_abrir.set(leitor.abrir_saida_ao_ler)
        if i.impressora:
            self.combo_impressora["values"] = [i.impressora]

    def atualizar(self) -> None:
        # Os formulários são carregados uma vez (para não apagar o que está sendo digitado).
        preencher(self.tv, [(u.login, u.nome, u.perfil.rotulo, "Ativo" if u.ativo else "Inativo")
                            for u in self.ctx.autenticacao.listar(self.app.usuario)])
