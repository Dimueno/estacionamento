"""Gera os prints das telas para o README (docs/prints). Requer Pillow (pip install pillow).

Usa um banco temporário populado com os dados de exemplo; não mexe no seu banco real.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from PIL import ImageGrab  # noqa: E402

from estacionamento.composicao import criar_contexto  # noqa: E402
from estacionamento.interface.app import Aplicacao  # noqa: E402
from estacionamento.interface.componentes.dialogo_cliente import DialogoCliente  # noqa: E402
from estacionamento.interface.componentes.dialogo_recibo import DialogoRecibo  # noqa: E402
from estacionamento.interface.componentes.dialogos_operacao import DialogoSaida  # noqa: E402
from estacionamento.interface.componentes.dialogo_nota import DialogoTomador  # noqa: E402
from estacionamento.interface.componentes.dialogos import DialogoLeitor  # noqa: E402
from estacionamento.nucleo.entidades import FormaPagamento, TipoCliente  # noqa: E402

SAIDA = RAIZ / "docs" / "prints"


def capturar(app, nome: str, janela=None) -> None:
    janela = janela or app
    if hasattr(janela, "ajustar"):
        janela.ajustar()
    janela.lift()
    app.update()
    time.sleep(0.7)
    app.update()
    x, y, l, a = janela.winfo_rootx(), janela.winfo_rooty(), janela.winfo_width(), janela.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + l, y + a)).save(SAIDA / f"{nome}.png")
    print("salvo:", SAIDA / f"{nome}.png")


def main() -> None:
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass
    for antigo in SAIDA.glob("*.png"):
        antigo.unlink()
    SAIDA.mkdir(parents=True, exist_ok=True)
    pasta = Path(tempfile.mkdtemp())
    banco = pasta / "prints.db"
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "popular_dados_exemplo.py"), "--banco", str(banco)], check=True)

    contexto = criar_contexto(banco, pasta_recibos=pasta / "recibos")
    app = Aplicacao(contexto)
    app.geometry("1280x800+20+10")
    app.attributes("-topmost", True)
    erros: list[str] = []
    app.report_callback_exception = lambda *e: erros.append(repr(e[1]))
    capturar(app, "01-login")

    app.entrar(contexto.autenticacao.entrar("admin", "admin123"))
    principal = app.container.winfo_children()[0]
    capturar(app, "02-patio")

    patio = principal.telas["patio"]
    abertos = contexto.estacionamento.listar_no_patio()
    cliente = contexto.clientes.buscar_por_placa("QWE1R23")

    # Pátio com o seletor de serviço (Horista / Diarista / Mensalista) ao lado da placa
    patio.placa_entrada.set("NOV1A23")
    patio._entrada()                                   # mostra a escolha do serviço dentro do quadro de entrada
    capturar(app, "03-patio-servico")
    patio._cancelar_escolha()
    patio.placa_entrada.set("")

    # cadastro de cliente
    d = DialogoCliente(app, app, cliente)
    capturar(app, "04-cadastro-cliente", d)
    d.destroy()

    # prévia do recibo de entrada
    ticket = next(t for t in abertos if t.tipo_cliente is TipoCliente.HORISTA)
    d = DialogoRecibo(app, contexto, contexto.impressao.recibo_de_entrada(ticket), "Recibo de entrada")
    capturar(app, "05-recibo-entrada", d)
    d.destroy()

    # saída com pagamento (diarista com desconto, se houver) e recibo de saída
    d = DialogoSaida(app, app, ticket.placa)
    d.painel.forma.set(FormaPagamento.DINHEIRO.value)
    d.painel._montar_area()
    d.painel.recebido.set("50,00")
    capturar(app, "06-saida-dinheiro-troco", d)
    d.painel.forma.set(FormaPagamento.PIX.value)
    d.painel._montar_area()
    capturar(app, "06b-saida-pix-qrcode", d)
    d.painel.forma.set(FormaPagamento.CARTAO_CREDITO.value)
    d.painel._montar_area()
    d.painel._simular_cartao()
    capturar(app, "06c-saida-cartao", d)
    previsao = contexto.estacionamento.prever_saida(ticket.placa)
    d.destroy()
    from estacionamento.nucleo.entidades import Tomador
    for placa, doc, nome in (("ATD1A11", "11222333000181", "EMPRESA EXEMPLO LTDA"), ("ATD2B22", "52998224725", "MARIA DA SILVA")):
        venda = contexto.segunda_via.buscar(contexto.autenticacao.entrar("admin", "admin123"), placa)[0]
        contexto.notas.emitir(contexto.autenticacao.entrar("admin", "admin123"), venda.ticket_id, Tomador(
            nome=nome, documento=doc, email="fiscal@exemplo.com", cep="30130000", logradouro="AV AFONSO PENA",
            numero="1500", bairro="CENTRO", cidade="BELO HORIZONTE", uf="MG"))
    d = DialogoTomador(app, app, cliente, None, "ATD1A11")
    capturar(app, "07b-nota-fiscal-tomador", d)
    d.destroy()
    previsao.ticket.saida = previsao.saida      # só para a prévia (nada é gravado)
    d = DialogoRecibo(app, contexto, contexto.impressao.recibo_de_saida(
        previsao.ticket, previsao.cobranca, FormaPagamento.DINHEIRO, None, "Maria Operadora",
        previsao.cobranca.valor + 10, 10, "", None), "Recibo de saída")
    capturar(app, "07-recibo-saida", d)
    d.destroy()

    d = DialogoLeitor(app)
    capturar(app, "08-leitor", d)
    d.destroy()

    for chave, nome in (("clientes", "09-clientes"), ("caixa", "10-caixa"), ("relatorios", "11-relatorios"),
                        ("config", "12-configuracoes")):
        principal.mostrar(chave)
        tela = principal.telas[chave]
        if chave == "relatorios":
            tela.tipo.set("Ocupação por horário")
            tela._gerar()
        capturar(app, nome)
        if chave == "caixa":
            tela._consultar()
            abas = tela.winfo_children()[3]
            abas.select(1)
            tela.tv_caixas.selection_set(tela.tv_caixas.get_children()[0])
            capturar(app, "15-caixa-historico")
            abas.select(2)
            tela.s_texto.set("ATD")
            tela._buscar_vendas()
            capturar(app, "19-caixa-segunda-via")
        if chave == "config":
            tela.abas.select(1)
            capturar(app, "13-config-precos-descontos")
            tela.abas.select(2)
            capturar(app, "14-config-impressao")
            tela.abas.select(3)
            capturar(app, "18-config-pagamentos-fiscal")
            tela.abas.select(4)
            capturar(app, "16-config-usuarios")
            tela.abas.select(5)
            capturar(app, "17-config-backup")
    app.destroy()
    if erros:
        print("ERROS na interface:", erros)
        sys.exit(1)


if __name__ == "__main__":
    main()
