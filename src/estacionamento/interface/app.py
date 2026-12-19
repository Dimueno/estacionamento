"""Janela principal: login, caixa obrigatório, menu lateral, relógio e lembrete ao fechar."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import messagebox, ttk

from ..nucleo.entidades import Perfil
from ..nucleo.regras.permissoes import Permissao, tem_permissao
from ..nucleo.servicos.caixa import SituacaoCaixa
from . import estilo
from .recursos import caminho
from .componentes.dialogo_caixa import DialogoAbrirCaixa, DialogoFecharCaixa
from .componentes.dialogo_encerramento import DialogoEncerramento
from .componentes.dialogos import DialogoCodigoRecuperacao, DialogoTrocarSenha, pedir_texto
from .componentes.rodape import criar_rodape
from .componentes.util import executar
from .telas.caixa import TelaCaixa
from .telas.clientes import TelaClientes
from .telas.configuracoes import TelaConfiguracoes
from .telas.login import TelaLogin
from .telas.patio import TelaPatio
from .telas.relatorios import TelaRelatorios

INTERVALO_ATUALIZACAO_MS = 10_000
RESSINCRONIZAR_MS = 3_600_000


class Aplicacao(tk.Tk):
    def __init__(self, contexto) -> None:
        super().__init__()
        self.ctx = contexto
        self.usuario = None
        self.principal = None
        self.title("Sistema de Estacionamento")
        self.geometry("1280x800")
        self.minsize(1100, 720)
        estilo.aplicar(self)
        try:
            self.iconbitmap(default=str(caminho("icone.ico")))      # ícone "P" em todas as janelas
        except tk.TclError:
            pass
        try:
            self._icone_app = tk.PhotoImage(file=str(caminho("icone.png")))
            self.iconphoto(True, self._icone_app)                   # barra de tarefas / Alt+Tab
        except tk.TclError:
            pass
        self.state("zoomed")                                         # sempre abre maximizado

        criar_rodape(self).pack(side="bottom", fill="x")
        barra = ttk.Frame(self, style="Rodape.TFrame", padding=(16, 3))
        barra.pack(side="bottom", fill="x")
        self.var_mensagem = tk.StringVar()
        ttk.Label(barra, textvariable=self.var_mensagem, style="Rodape.TLabel").pack(side="left")

        self.container = ttk.Frame(self)
        self.container.pack(fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self.fechar_aplicativo)
        self._sincronizar_relogio()
        self.mostrar_login()

    # ------------------------------------------------------------ relógio
    def _sincronizar_relogio(self) -> None:
        relogio = self.ctx.relogio
        if hasattr(relogio, "sincronizar_em_segundo_plano"):
            relogio.usar_internet = self.ctx.configuracao.configuracao().usar_hora_internet
            if relogio.usar_internet:
                relogio.sincronizar_em_segundo_plano()
        self.after(RESSINCRONIZAR_MS, self._sincronizar_relogio)

    def mensagem(self, texto: str) -> None:
        self.var_mensagem.set(texto)

    # ------------------------------------------------------------- fluxo
    def _limpar(self) -> None:
        for filho in self.container.winfo_children():
            filho.destroy()

    def mostrar_login(self) -> None:
        self.usuario = None
        self.principal = None
        self._limpar()
        self.mensagem("")
        TelaLogin(self.container, self).pack(fill="both", expand=True)

    def entrar(self, usuario) -> None:
        self.usuario = usuario
        if usuario.deve_trocar_senha:
            dialogo = DialogoTrocarSenha(self, self.ctx, usuario, obrigatorio=True)
            dialogo.abrir()
            if not dialogo.concluido:
                self.mostrar_login()
                return
        if not self._garantir_caixa():
            self.mostrar_login()
            return
        self._limpar()
        self.principal = Principal(self.container, self)
        self.principal.pack(fill="both", expand=True)
        self.mensagem(f"Bem-vindo(a), {usuario.nome}.")

    def _garantir_caixa(self) -> bool:
        """Primeiro login do dia: o caixa precisa ser aberto antes de continuar."""
        situacao, caixa = self.ctx.caixa.situacao_para_login(self.usuario)
        if situacao is SituacaoCaixa.ABERTO_HOJE:
            return True
        if situacao is SituacaoCaixa.ABERTO_DE_OUTRO_DIA:
            messagebox.showwarning(
                "Caixa de outro dia",
                f"Seu caixa aberto em {caixa.aberto_em:%d/%m/%Y %H:%M} não foi fechado.\n"
                "Feche-o agora (conte o dinheiro) para abrir o caixa de hoje.", parent=self)
            fechamento = DialogoFecharCaixa(self, self, self.ctx.caixa.resumo(caixa))
            fechamento.abrir()
            if not fechamento.fechado:
                return False
        abertura = DialogoAbrirCaixa(self, self, obrigatorio=True)
        abertura.abrir()
        return abertura.aberto or abertura.continuar_sem_caixa

    # ----------------------------------------------------------- encerrar
    def _lembrar_caixa(self) -> bool:
        """Lembra de fechar o caixa SEM bloquear (pode ser só uma reinicialização). False = ficar no sistema."""
        if self.usuario is None:
            return True
        caixa = self.ctx.caixa.caixa_do_usuario(self.usuario)
        if caixa is None:
            return True
        resposta = messagebox.askyesnocancel(
            "Caixa aberto",
            "Seu caixa ainda está aberto.\n\nDeseja fechá-lo agora?\n\n"
            "Sim: fechar o caixa e sair.\n"
            "Não: sair sem fechar (por exemplo, ao reiniciar o computador).\n"
            "Cancelar: continuar no sistema.", parent=self)
        if resposta is None:
            return False
        if resposta:
            # leva o usuário à tela do Caixa e faz o fechamento completo por lá
            if self.principal is not None:
                self.principal.mostrar("caixa")
                self.update_idletasks()
                return self.principal.telas["caixa"].fechar_meu_caixa()
            dialogo = DialogoFecharCaixa(self, self, self.ctx.caixa.resumo(caixa))
            dialogo.abrir()
            return dialogo.fechado
        return True

    def sair_do_usuario(self) -> None:
        if self._lembrar_caixa():
            self.mostrar_login()

    def fechar_aplicativo(self) -> None:
        if self._lembrar_caixa():
            DialogoEncerramento(self, self.ctx).abrir()      # backup automático + caminho + botão Encerrar
            self.ctx.banco.fechar()
            self.destroy()


MENU = (
    ("patio", "🚗  Pátio", TelaPatio, None),
    ("clientes", "👥  Clientes", TelaClientes, None),
    ("caixa", "💰  Caixa", TelaCaixa, None),
    ("relatorios", "📊  Relatórios", TelaRelatorios, Permissao.VER_RELATORIOS_GERENCIAIS),
    ("config", "⚙  Configurações", TelaConfiguracoes, Permissao.CONFIGURAR_SISTEMA),
)


class Principal(ttk.Frame):
    def __init__(self, mestre, app: Aplicacao) -> None:
        super().__init__(mestre)
        self.app = app
        self._jobs: list[str] = []
        usuario = app.usuario
        self.atual = None

        # ---- menu lateral
        lateral = ttk.Frame(self, style="Menu.TFrame", width=240)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)
        self._logo = tk.PhotoImage(file=str(caminho("icone_menu.png")))
        ttk.Label(lateral, text="  Estacionamento", image=self._logo, compound="left", style="MenuTitulo.TLabel",
                  padding=(16, 22, 8, 2)).pack(anchor="w")
        ttk.Label(lateral, text="Gestão de pátio", style="MenuSutil.TLabel", padding=(20, 0, 18, 18)).pack(anchor="w")
        self.botoes: dict[str, ttk.Button] = {}
        self.telas: dict[str, ttk.Frame] = {}

        area = ttk.Frame(self)
        area.pack(side="left", fill="both", expand=True)
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)

        for chave, rotulo, classe, permissao in MENU:
            if permissao and not tem_permissao(usuario.perfil, permissao):
                continue
            botao = ttk.Button(lateral, text=rotulo, style="Item.TButton", command=lambda k=chave: self.mostrar(k))
            botao.pack(fill="x", padx=10, pady=2)
            self.botoes[chave] = botao
            tela = classe(area, app)
            tela.grid(row=0, column=0, sticky="nsew")
            self.telas[chave] = tela

        # ---- parte de baixo do menu: relógio, usuário e ações
        ttk.Frame(lateral, style="Menu.TFrame").pack(fill="both", expand=True)
        self.var_hora, self.var_fonte = tk.StringVar(), tk.StringVar()
        ttk.Label(lateral, textvariable=self.var_hora, style="MenuTitulo.TLabel", padding=(18, 0, 18, 0)).pack(anchor="w")
        ttk.Label(lateral, textvariable=self.var_fonte, style="MenuSutil.TLabel", padding=(20, 0, 18, 10)).pack(anchor="w")
        ttk.Label(lateral, text=f"👤  {usuario.nome}", style="Menu.TLabel", padding=(18, 4, 18, 0)).pack(anchor="w")
        ttk.Label(lateral, text=usuario.perfil.rotulo, style="MenuSutil.TLabel", padding=(40, 0, 18, 8)).pack(anchor="w")
        ttk.Button(lateral, text="🔑  Trocar senha", style="Rodape.TButton", command=self._trocar_senha).pack(fill="x", padx=10)
        ttk.Button(lateral, text="🛟  Código de recuperação", style="Rodape.TButton", command=self._novo_codigo).pack(fill="x", padx=10)
        if tem_permissao(usuario.perfil, Permissao.FAZER_BACKUP):
            ttk.Button(lateral, text="💾  Backup", style="Rodape.TButton", command=self._backup).pack(fill="x", padx=10)
        ttk.Button(lateral, text="⏻  Sair", style="Rodape.TButton", command=app.sair_do_usuario).pack(fill="x", padx=10, pady=(0, 14))

        self.mostrar("patio")
        self._tique()
        self._ciclo()

    # ---------------------------------------------------------- navegação
    def mostrar(self, chave: str) -> None:
        for k, botao in self.botoes.items():
            botao.configure(style="ItemAtivo.TButton" if k == chave else "Item.TButton")
        self.atual = chave
        tela = self.telas[chave]
        tela.tkraise()
        self._atualizar_atual()
        if hasattr(tela, "foco"):
            tela.foco()

    def _atualizar_atual(self) -> None:
        if self.atual is None:
            return
        try:
            self.telas[self.atual].atualizar()
        except tk.TclError:
            pass
        except Exception:  # noqa: BLE001 - a atualização automática nunca deve derrubar o programa
            import logging
            logging.exception("Falha ao atualizar a tela %s", self.atual)

    def _tique(self) -> None:
        """Relógio do menu (atualiza a cada segundo)."""
        relogio = self.app.ctx.relogio
        self.var_hora.set(relogio.agora().strftime("%H:%M:%S"))
        fonte = getattr(relogio, "fonte", "sistema")
        usa_internet = getattr(relogio, "usar_internet", False)
        origem = "🌐 internet" if fonte == "internet" and usa_internet else "🕒 relógio do PC"
        self.var_fonte.set(f"{relogio.agora():%d/%m/%Y} · {origem}")
        self._jobs.append(self.after(1000, self._tique))

    def _ciclo(self) -> None:
        """Atualiza vagas e listas em tempo real (a cada 10 s)."""
        self._jobs.append(self.after(INTERVALO_ATUALIZACAO_MS, self._ciclo))
        self._atualizar_atual()

    def destroy(self) -> None:
        for job in self._jobs:
            try:
                self.after_cancel(job)
            except tk.TclError:
                pass
        super().destroy()

    # ------------------------------------------------------------- ações
    def _trocar_senha(self) -> None:
        DialogoTrocarSenha(self.app, self.app.ctx, self.app.usuario).abrir()

    def _novo_codigo(self) -> None:
        senha = pedir_texto(self.app, "Código de recuperação",
                            "Para gerar um novo código (o anterior deixa de valer), digite sua senha atual:", oculto=True)
        if senha is None:
            return
        ok, codigo = executar(self, self.app.ctx.autenticacao.gerar_codigo_recuperacao, self.app.usuario, senha)
        if ok:
            DialogoCodigoRecuperacao(self.app, codigo).abrir()

    def _backup(self) -> None:
        ok, destino = executar(self, self.app.ctx.backup.gerar, self.app.usuario)
        if ok:
            self.app.mensagem(f"Backup salvo em {destino}")
            if messagebox.askyesno("Backup concluído", f"Backup salvo em:\n{destino}\n\nAbrir a pasta agora?", parent=self):
                os.startfile(destino.parent)  # noqa: S606 - Windows
