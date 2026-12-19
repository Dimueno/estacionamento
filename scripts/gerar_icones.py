"""Gera os ícones do aplicativo (recursos/*.png e icone.ico) com Pillow. Rode só quando quiser mudar o visual."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SAIDA = Path(__file__).resolve().parents[1] / "src" / "estacionamento" / "interface" / "recursos"
AZUL, ESCURO, CINZA = (37, 99, 235, 255), (30, 41, 59, 255), (100, 116, 139, 255)
S = 8   # supersampling para suavizar as bordas


def fonte(tamanho):
    for nome in ("segoeuib.ttf", "arialbd.ttf", "calibrib.ttf"):
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            continue
    return ImageFont.load_default()


def icone_app(tamanho=256):
    g = tamanho * 2
    img = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, g - 1, g - 1), radius=g // 5, fill=AZUL)
    d.rounded_rectangle((g * 0.07, g * 0.07, g * 0.93, g * 0.93), radius=g // 6, outline=(255, 255, 255, 90), width=max(2, g // 64))
    f = fonte(int(g * 0.72))
    caixa = d.textbbox((0, 0), "P", font=f)
    x = (g - (caixa[2] - caixa[0])) / 2 - caixa[0]
    y = (g - (caixa[3] - caixa[1])) / 2 - caixa[1]
    d.text((x, y), "P", font=f, fill=(255, 255, 255, 255))
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def _canvas(tamanho):
    g = tamanho * S
    img = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    return g, img, ImageDraw.Draw(img)


def icone_olho(cortado: bool, tamanho=22):
    """Olho (mostrar senha); com `cortado`, um traço diagonal (ocultar senha)."""
    import math
    g, img, d = _canvas(tamanho)
    lw = round(g * 0.08)
    cx, cy, meia_larg, alt = g / 2, g / 2, g * 0.44, g * 0.26
    topo = [(cx + meia_larg * math.cos(a), cy - alt * math.sin(a) * 1.0)
            for a in [math.pi * i / 40 for i in range(41)]]
    base = [(x, 2 * cy - y) for x, y in reversed(topo)]
    d.line(topo + base + [topo[0]], fill=CINZA, width=lw, joint="curve")
    r = g * 0.13
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=CINZA)
    if cortado:
        d.line((g * 0.18, g * 0.82, g * 0.82, g * 0.18), fill=(255, 255, 255, 255), width=lw * 3)
        d.line((g * 0.18, g * 0.82, g * 0.82, g * 0.18), fill=ESCURO, width=lw)
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def icone_leitor(tamanho=24):
    """Scanner: quatro cantos iguais e código de barras centralizado (tudo simétrico)."""
    g, img, d = _canvas(tamanho)
    lw, comp, margem = round(g * 0.085), round(g * 0.30), round(g * 0.06)
    a, b = margem, g - margem                                  # limites do quadro
    for x0, x1 in ((a, a + comp), (b - comp, b)):              # barras horizontais (topo e base)
        d.rectangle((x0, a, x1, a + lw), fill=ESCURO)
        d.rectangle((x0, b - lw, x1, b), fill=ESCURO)
    for y0, y1 in ((a, a + comp), (b - comp, b)):              # barras verticais (esquerda e direita)
        d.rectangle((a, y0, a + lw, y1), fill=ESCURO)
        d.rectangle((b - lw, y0, b, y1), fill=ESCURO)
    barras = [1, 2, 1, 3, 1, 2, 1, 3, 1, 2, 1]                  # espessuras; começa e termina com fina
    unidade = round(g * 0.026)
    vao = unidade
    total = sum(x * unidade for x in barras) + vao * (len(barras) - 1)
    x = (g - total) // 2
    topo, base = round(g * 0.30), round(g * 0.70)
    for e in barras:
        w = e * unidade
        d.rectangle((x, topo, x + w - 1, base), fill=ESCURO)
        x += w + vao
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def _seta(d, g, x0, x1, y, lw):
    """Seta horizontal para a direita, de x0 a x1, centrada em y."""
    d.line((x0, y, x1 - lw // 2, y), fill=ESCURO, width=lw)
    cab = round(g * 0.17)
    d.line((x1, y, x1 - cab, y - cab), fill=ESCURO, width=lw, joint="curve")
    d.line((x1, y, x1 - cab, y + cab), fill=ESCURO, width=lw, joint="curve")


def _colchete(d, g, x, direita: bool, lw):
    """Colchete vertical (porta) com cantos retos, aberto para o lado da seta."""
    topo, base, prof = round(g * 0.14), round(g * 0.86), round(g * 0.22)
    sinal = -1 if direita else 1
    d.line((x, topo, x, base), fill=ESCURO, width=lw)
    d.line((x, topo, x + sinal * prof, topo), fill=ESCURO, width=lw)
    d.line((x, base, x + sinal * prof, base), fill=ESCURO, width=lw)


def icone_entrada(tamanho=24):
    """Seta entrando na porta (colchete à direita) — mesmo desenho da saída, espelhado."""
    g, img, d = _canvas(tamanho)
    lw = round(g * 0.09)
    _colchete(d, g, round(g * 0.86), True, lw)
    _seta(d, g, round(g * 0.10), round(g * 0.62), g // 2, lw)
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def icone_saida(tamanho=24):
    """Seta saindo da porta (colchete à esquerda)."""
    g, img, d = _canvas(tamanho)
    lw = round(g * 0.09)
    _colchete(d, g, round(g * 0.14), False, lw)
    _seta(d, g, round(g * 0.38), round(g * 0.90), g // 2, lw)
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def chave(ligado, largura=40, altura=22):
    """Interruptor moderno (liga/desliga) no lugar da caixa de marcar."""
    w, h = largura * S, altura * S
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=AZUL if ligado else (203, 213, 225, 255))
    r = h // 2 - round(h * 0.13)
    cx = w - h // 2 if ligado else h // 2
    d.ellipse((cx - r, h // 2 - r, cx + r, h // 2 + r), fill=(255, 255, 255, 255))
    pequeno = img.resize((largura, altura), Image.LANCZOS)
    com_folga = Image.new("RGBA", (largura + 10, altura), (0, 0, 0, 0))   # espaço entre o interruptor e o texto
    com_folga.paste(pequeno, (0, 0))
    return com_folga


def marcador(tipo, ligado, tamanho=20):
    g = tamanho * S
    img = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = int(g * 0.06)
    borda = AZUL if ligado else (148, 163, 184, 255)
    cheio = AZUL if ligado else (255, 255, 255, 255)
    lw = int(g * 0.09)
    if tipo == "check":
        d.rounded_rectangle((m, m, g - m, g - m), radius=int(g * 0.22), fill=cheio, outline=borda, width=lw)
        if ligado:
            d.line((g * 0.26, g * 0.52, g * 0.43, g * 0.69, g * 0.75, g * 0.33), fill="white", width=int(g * 0.12), joint="curve")
    else:
        d.ellipse((m, m, g - m, g - m), fill=(255, 255, 255, 255), outline=borda, width=lw)
        if ligado:
            d.ellipse((g * 0.28, g * 0.28, g * 0.72, g * 0.72), fill=AZUL)
    pequeno = img.resize((tamanho, tamanho), Image.LANCZOS)
    com_folga = Image.new("RGBA", (tamanho + 8, tamanho), (0, 0, 0, 0))     # espaço entre o marcador e o texto
    com_folga.paste(pequeno, (0, 0))
    return com_folga


if __name__ == "__main__":
    SAIDA.mkdir(parents=True, exist_ok=True)
    grande = icone_app(256)
    grande.save(SAIDA / "icone.png")
    grande.save(SAIDA / "icone.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    icone_app(32).save(SAIDA / "icone_menu.png")
    icone_leitor(24).save(SAIDA / "leitor.png")
    icone_olho(False).save(SAIDA / "olho.png")
    icone_olho(True).save(SAIDA / "olho_off.png")
    icone_entrada(24).save(SAIDA / "entrada.png")
    icone_saida(24).save(SAIDA / "saida.png")
    chave(False).save(SAIDA / "chave_off.png")
    chave(True).save(SAIDA / "chave_on.png")
    for tipo in ("check", "radio"):
        for ligado in (False, True):
            marcador(tipo, ligado).save(SAIDA / f"{tipo}_{'on' if ligado else 'off'}.png")
    print("ícones gerados em", SAIDA)
