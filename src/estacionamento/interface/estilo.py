"""Tema visual: cores, fontes e estilos ttk (visual moderno, plano, com cartões)."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .recursos import caminho

FONTE = "Segoe UI"

FUNDO = "#f1f5f9"        # fundo das páginas
CARTAO = "#ffffff"
BORDA = "#e2e8f0"
TEXTO = "#0f172a"
SUTIL = "#64748b"
MENU = "#0f172a"         # barra lateral
MENU_HOVER = "#1e293b"
MENU_ATIVO = "#2563eb"
PRIMARIA = "#2563eb"
PRIMARIA_ESCURA = "#1d4ed8"
SUCESSO = "#15803d"
ALERTA = "#b45309"
PERIGO = "#dc2626"
ZEBRA = "#f8fafc"
RODAPE = "#e8edf4"
BOTAO = "#e9eef5"
BOTAO_HOVER = "#d9e2ee"


_IGNORAR = {"BackSpace", "Delete", "Left", "Right", "Home", "End", "Return", "Tab", "Escape", "Up", "Down",
            "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock", "Next", "Prior"}


def _tecla_em_combobox(evento):
    """Digitar a(s) letra(s) já escolhe a opção: readonly seleciona pela inicial (repetir a letra passa para a próxima);
    editável completa o texto com a primeira opção que começa igual."""
    caixa = evento.widget
    if evento.keysym in _IGNORAR or not evento.char or not evento.char.isprintable() or evento.state & 0x4:
        return None
    valores = [str(v) for v in caixa.cget("values")]
    if not valores:
        return None
    if str(caixa.cget("state")) == "readonly":
        letra = evento.char.lower()
        atual = caixa.get()
        candidatos = [v for v in valores if v.lower().startswith(letra)]
        if not candidatos:
            return "break"
        proximo = candidatos[0]
        if atual in candidatos and caixa._ultima_letra == letra:
            proximo = candidatos[(candidatos.index(atual) + 1) % len(candidatos)]
        caixa._ultima_letra = letra
        caixa.set(proximo)
        caixa.event_generate("<<ComboboxSelected>>")
        return "break"
    return None


def _completar_combobox(evento):
    caixa = evento.widget
    if str(caixa.cget("state")) == "readonly" or evento.keysym in _IGNORAR or not evento.char or not evento.char.isprintable():
        return
    digitado = caixa.get()
    if not digitado or caixa.selection_present():
        return
    for v in map(str, caixa.cget("values")):
        if v.lower().startswith(digitado.lower()) and len(v) > len(digitado):
            caixa.delete(0, "end")
            caixa.insert(0, digitado + v[len(digitado):])
            caixa.selection_range(len(digitado), "end")
            caixa.icursor("end")
            return


def instalar_digitacao_nas_caixas(raiz) -> None:
    """Vale para TODAS as caixas de seleção do sistema (sexo, UF, formas, placas, filtros...)."""
    ttk.Combobox._ultima_letra = ""
    raiz.bind_class("TCombobox", "<KeyPress>", _tecla_em_combobox, add="+")
    raiz.bind_class("TCombobox", "<KeyRelease>", _completar_combobox, add="+")


def aplicar(raiz) -> None:
    instalar_digitacao_nas_caixas(raiz)
    estilo = ttk.Style(raiz)
    estilo.theme_use("clam")
    raiz.configure(background=FUNDO)
    # Fontes padrão via fontes nomeadas (um option_add "*Font" anularia as fontes dos estilos ttk).
    for nome in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont", "TkTooltipFont"):
        try:
            tkfont.nametofont(nome).configure(family=FONTE, size=10)
        except tk.TclError:
            pass
    raiz.option_add("*TCombobox*Listbox.font", (FONTE, 11))
    raiz.option_add("*TCombobox*Listbox.selectBackground", PRIMARIA)

    _marcadores(raiz, estilo)
    estilo.configure(".", font=(FONTE, 10), background=FUNDO, foreground=TEXTO)
    estilo.configure("TFrame", background=FUNDO)
    estilo.configure("TLabel", background=FUNDO, foreground=TEXTO)
    estilo.configure("TCheckbutton", background=FUNDO)
    estilo.configure("TRadiobutton", background=FUNDO)

    # ---- cartões (fundo branco com borda fina)
    estilo.configure("Cartao.TFrame", background=CARTAO, bordercolor=BORDA, lightcolor=BORDA,
                     darkcolor=BORDA, borderwidth=1, relief="solid")
    estilo.configure("Plano.TFrame", background=CARTAO)
    estilo.configure("Cartao.TLabel", background=CARTAO)
    estilo.configure("Cartao.TCheckbutton", background=CARTAO)
    estilo.configure("Cartao.TRadiobutton", background=CARTAO, font=(FONTE, 11))
    estilo.configure("CartaoSutil.TLabel", background=CARTAO, foreground=SUTIL, font=(FONTE, 9))
    estilo.configure("CartaoTitulo.TLabel", background=CARTAO, foreground=TEXTO, font=(FONTE, 12, "bold"))
    estilo.configure("CartaoGrande.TLabel", background=CARTAO, foreground=TEXTO, font=(FONTE, 20, "bold"))
    estilo.configure("CartaoTotal.TLabel", background=CARTAO, foreground=PRIMARIA, font=(FONTE, 26, "bold"))
    estilo.configure("CartaoAlerta.TLabel", background=CARTAO, foreground=ALERTA, font=(FONTE, 10, "bold"))
    estilo.configure("CartaoPerigo.TLabel", background=CARTAO, foreground=PERIGO, font=(FONTE, 10, "bold"))
    estilo.configure("CartaoPlaca.TLabel", background=CARTAO, foreground=TEXTO, font=("Consolas", 30, "bold"))

    # ---- textos de página
    estilo.configure("Titulo.TLabel", font=(FONTE, 20, "bold"), foreground=TEXTO)
    estilo.configure("Subtitulo.TLabel", foreground=SUTIL)
    estilo.configure("Sutil.TLabel", foreground=SUTIL, font=(FONTE, 9))
    estilo.configure("Alerta.TLabel", foreground=PERIGO, font=(FONTE, 10, "bold"))
    estilo.configure("Secao.TLabel", font=(FONTE, 12, "bold"), foreground=TEXTO)
    for nome, cor in (("Numero", TEXTO), ("NumeroAlerta", ALERTA), ("NumeroOk", SUCESSO)):
        estilo.configure(f"{nome}.TLabel", font=(FONTE, 26, "bold"), foreground=cor, background=CARTAO)

    # ---- botões
    estilo.configure("TButton", padding=(14, 8), background=BOTAO, foreground=TEXTO, bordercolor="#b8c4d4",
                     lightcolor=BOTAO, darkcolor=BOTAO, focuscolor=BOTAO, relief="flat", borderwidth=1)
    estilo.map("TButton", background=[("active", BOTAO_HOVER), ("pressed", "#cbd5e1"), ("disabled", "#f1f5f9")],
               lightcolor=[("active", BOTAO_HOVER)], darkcolor=[("active", BOTAO_HOVER)],
               foreground=[("disabled", "#94a3b8")])
    estilo.configure("Primario.TButton", background=PRIMARIA, foreground="white", bordercolor=PRIMARIA,
                     lightcolor=PRIMARIA, darkcolor=PRIMARIA, font=(FONTE, 10, "bold"), padding=(16, 9))
    estilo.map("Primario.TButton", background=[("active", PRIMARIA_ESCURA), ("disabled", "#93c5fd")],
               foreground=[("disabled", "white")])
    estilo.configure("Perigo.TButton", foreground=PERIGO, font=(FONTE, 10, "bold"))
    estilo.configure("Grande.TButton", padding=(18, 12), font=(FONTE, 11, "bold"))

    # ---- menu lateral
    estilo.configure("Menu.TFrame", background=MENU)
    estilo.configure("Menu.TLabel", background=MENU, foreground="#e2e8f0")
    estilo.configure("MenuTitulo.TLabel", background=MENU, foreground="white", font=(FONTE, 13, "bold"))
    estilo.configure("MenuSutil.TLabel", background=MENU, foreground="#94a3b8", font=(FONTE, 9))
    estilo.configure("Item.TButton", background=MENU, foreground="#cbd5e1", anchor="w", padding=(18, 12),
                     font=(FONTE, 11), bordercolor=MENU, lightcolor=MENU, darkcolor=MENU, relief="flat")
    estilo.map("Item.TButton", background=[("active", MENU_HOVER)], foreground=[("active", "white")])
    estilo.configure("ItemAtivo.TButton", background=MENU_ATIVO, foreground="white", anchor="w", padding=(18, 12),
                     font=(FONTE, 11, "bold"), bordercolor=MENU_ATIVO, lightcolor=MENU_ATIVO, darkcolor=MENU_ATIVO)
    estilo.map("ItemAtivo.TButton", background=[("active", MENU_ATIVO)])
    estilo.configure("Rodape.TButton", background=MENU, foreground="#cbd5e1", anchor="w", padding=(18, 7),
                     font=(FONTE, 10), bordercolor=MENU, lightcolor=MENU, darkcolor=MENU)
    estilo.map("Rodape.TButton", background=[("active", MENU_HOVER)], foreground=[("active", "white")])

    # ---- campos
    estilo.configure("TCombobox", background=BOTAO, arrowcolor=TEXTO, arrowsize=16)
    estilo.map("TCombobox", background=[("active", BOTAO_HOVER), ("readonly", BOTAO)])
    for campo in ("TEntry", "TCombobox", "TSpinbox"):
        estilo.configure(campo, padding=7, fieldbackground="white", bordercolor="#cbd5e1",
                         lightcolor="#cbd5e1", darkcolor="#cbd5e1", insertcolor=TEXTO)
        estilo.map(campo, bordercolor=[("focus", PRIMARIA)], lightcolor=[("focus", PRIMARIA)],
                   darkcolor=[("focus", PRIMARIA)])
    estilo.configure("Grande.TEntry", padding=10, font=("Consolas", 22, "bold"))
    estilo.configure("Grande.TCombobox", padding=10, font=("Consolas", 22, "bold"))
    estilo.map("TCombobox", fieldbackground=[("readonly", "white")], selectbackground=[("readonly", "white")],
               selectforeground=[("readonly", TEXTO)])

    # ---- tabelas
    estilo.configure("Treeview", rowheight=32, font=(FONTE, 10), background="white", fieldbackground="white",
                     bordercolor=BORDA, lightcolor=BORDA, darkcolor=BORDA, borderwidth=0)
    estilo.map("Treeview", background=[("selected", "#dbeafe")], foreground=[("selected", TEXTO)])
    estilo.configure("Treeview.Heading", font=(FONTE, 10, "bold"), background="#f1f5f9", foreground=SUTIL,
                     relief="flat", padding=(8, 8), bordercolor=BORDA, lightcolor="#f1f5f9", darkcolor="#f1f5f9")
    estilo.map("Treeview.Heading", background=[("active", "#e2e8f0")])

    # ---- abas internas (configurações) e barra de progresso
    estilo.configure("TNotebook", background=FUNDO, borderwidth=0, tabmargins=(0, 0, 0, 0), bordercolor=BORDA,
                     lightcolor=BORDA, darkcolor=BORDA)
    estilo.configure("TNotebook.Tab", padding=(20, 9), font=(FONTE, 10, "bold"), background="#dde5ef",
                     foreground=SUTIL, borderwidth=1, bordercolor=BORDA, lightcolor="#dde5ef", darkcolor="#dde5ef")
    estilo.map("TNotebook.Tab",
               background=[("selected", PRIMARIA), ("active", "#c9d6e6")],
               foreground=[("selected", "white")],
               lightcolor=[("selected", PRIMARIA)], darkcolor=[("selected", PRIMARIA)],
               bordercolor=[("selected", PRIMARIA)],
               padding=[("selected", (20, 9)), ("!selected", (20, 9))],
               expand=[("selected", (0, 0, 0, 0)), ("!selected", (0, 0, 0, 0))])   # só muda de cor (não "sobe")
    estilo.configure("Horizontal.TProgressbar", troughcolor="#e2e8f0", background=PRIMARIA, bordercolor="#e2e8f0",
                     lightcolor=PRIMARIA, darkcolor=PRIMARIA, thickness=10)
    estilo.configure("Vertical.TScrollbar", background="#e2e8f0", troughcolor="#f8fafc", bordercolor="#f8fafc",
                     arrowcolor=SUTIL, relief="flat")
    estilo.configure("TLabelframe", background=CARTAO, bordercolor=BORDA, lightcolor=BORDA, darkcolor=BORDA)
    estilo.configure("TLabelframe.Label", background=CARTAO, foreground=SUTIL, font=(FONTE, 10, "bold"))
    estilo.configure("Rodape.TFrame", background=RODAPE)
    estilo.configure("Rodape.TLabel", background=RODAPE, foreground=SUTIL, font=(FONTE, 9))
    estilo.configure("Link.TLabel", background=RODAPE, foreground=PRIMARIA, font=(FONTE, 9, "underline"))


def _marcadores(raiz, estilo) -> None:
    """Caixas de marcar e botões de opção no visual do aplicativo (imagens PNG com fundo transparente)."""
    imagens = {n: tk.PhotoImage(file=str(caminho(f"{n}.png")))
               for n in ("chave_off", "chave_on", "radio_off", "radio_on")}
    raiz._imagens_estilo = imagens                    # evita que o Tk descarte as imagens
    for tipo, base in (("chave", "Checkbutton"), ("radio", "Radiobutton")):
        elemento = f"App.{base}.indicator"
        estilo.element_create(elemento, "image", imagens[f"{tipo}_off"],
                              ("selected", "!disabled", imagens[f"{tipo}_on"]),
                              ("selected", imagens[f"{tipo}_on"]), sticky="w")
        estilo.layout(f"T{base}", [(f"{base}.padding", {"sticky": "nswe", "children": [
            (elemento, {"side": "left", "sticky": ""}),
            (f"{base}.focus", {"side": "left", "sticky": "w", "children": [(f"{base}.label", {"sticky": "nswe"})]}),
        ]})])
        estilo.configure(f"T{base}", padding=(0, 4))
        for prefixo, fundo in (("", FUNDO), ("Cartao.", CARTAO)):
            estilo.map(f"{prefixo}T{base}", background=[("active", fundo), ("pressed", fundo)],
                       foreground=[("disabled", "#94a3b8")])
    # botões de escolha em "segmentos" (ex.: Horista | Diarista | Mensalista)
    estilo.configure("Segmento.TButton", padding=(16, 8), font=(FONTE, 10, "bold"))
    estilo.configure("Segmento.Toolbutton", padding=(16, 9), font=(FONTE, 10, "bold"), background=BOTAO,
                     foreground=TEXTO, bordercolor="#b8c4d4", relief="flat", borderwidth=1, anchor="center")
    estilo.map("Segmento.Toolbutton", background=[("selected", PRIMARIA), ("active", BOTAO_HOVER)],
               foreground=[("selected", "white")], bordercolor=[("selected", PRIMARIA)])
