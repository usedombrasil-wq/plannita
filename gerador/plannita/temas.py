"""Estéticas (temas visuais). Cada tema define cores, fontes, o enfeite dos títulos e a capa."""
import math, random
from .base import *


class Tema:
    def __init__(self, **k):
        self.__dict__.update(k)


def _fontes_base():
    fonte("FredokaSB", "Fredoka-SemiBold"); fonte("QuickM", "Quicksand-Medium"); fonte("QuickB", "Quicksand-Bold")
    fonte("NunitoR", "Nunito-Regular"); fonte("NunitoSB", "Nunito-SemiBold"); fonte("NunitoXB", "Nunito-ExtraBold")
    fonte("CormL", "Cormorant-Light"); fonte("CormSB", "Cormorant-SemiBold"); fonte("CormI", "Cormorant-Italic")
    fonte("DmR", "DMSans-Regular"); fonte("DmM", "DMSans-Medium"); fonte("DmB", "DMSans-Bold")
    fonte("PlayR", "Playfair-Regular"); fonte("PlayB", "Playfair-Bold"); fonte("PlayI", "Playfair-Italic")
    fonte("CavR", "Caveat-Regular"); fonte("CavB", "Caveat-Bold")
    fonte("ManR", "Manrope-Regular"); fonte("ManSB", "Manrope-SemiBold"); fonte("ManXB", "Manrope-ExtraBold")


# ---------------------------------------------------------------- enfeites dos títulos

def enfeite_coracao(t):
    def f(c, x, y, s, i=0): coracao(c, x, y, s * 1.7, t.acentos[i % len(t.acentos)] if i else t.marca)
    return f


def enfeite_cachorro(t):
    cores = [(H("#F2C98B"), H("#D9A066"), H("#FBE7C6")), (H("#FFFFFF"), H("#B07A4F"), H("#FFFFFF")), (H("#A9744F"), H("#7A4E31"), H("#D7B08F")),
             (H("#EFD9B4"), H("#4A3426"), H("#F3E6CF")), (H("#C9C4C2"), H("#8E8786"), H("#EFEDEC"))]
    def f(c, x, y, s, i=0):
        p, o, fo = cores[i % len(cores)]; cachorrinho(c, x, y, s * 0.85, p, o, fo, piscando=(i % 4 == 3))
    return f


def enfeite_enso(t):
    def f(c, x, y, s, i=0):
        c.saveState(); c.setStrokeColor(t.tinta); c.setLineCap(1); n = 40
        for k in range(n):
            a = math.radians(100 + 310 * k / n); b = math.radians(100 + 310 * (k + 1.4) / n)
            c.setLineWidth(max(0.8, s * 0.22 * (1 - 0.6 * k / n))); c.setStrokeAlpha(0.85)
            c.line(x + s * math.cos(a), y + s * math.sin(a), x + s * math.cos(b), y + s * math.sin(b))
        c.restoreState()
    return f


def enfeite_brilho(t):
    def f(c, x, y, s, i=0):
        brilho(c, x, y, s * 0.9, t.acentos[i % len(t.acentos)]); brilho(c, x + s * 1.1, y + s * 0.7, s * 0.45, t.acentos[(i + 2) % len(t.acentos)])
    return f


def enfeite_estrela(t):
    def f(c, x, y, s, i=0): estrela(c, x, y, s, t.marca); estrela(c, x + s * 1.3, y + s * 0.8, s * 0.5, t.marca)
    return f


def enfeite_pata(t):
    def f(c, x, y, s, i=0): patinha(c, x, y, s * 1.5, t.acentos[i % len(t.acentos)])
    return f


# ---------------------------------------------------------------- padrões de fundo das capas

def zebra(c, x, y, w, h, fundo, risco, semente=7):
    rnd = random.Random(semente)
    c.saveState(); p = c.beginPath(); p.rect(x, y, w, h); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(fundo); c.rect(x, y, w, h, fill=1, stroke=0); c.setFillColor(risco)
    yy0 = y - 60
    while yy0 < y + h + 60:
        x0 = x - 40 + rnd.uniform(-30, 30)
        while x0 < x + w + 20:
            L = rnd.uniform(w * 0.35, w * 0.9); amp = rnd.uniform(6, 16); fr = rnd.uniform(0.008, 0.02); ph = rnd.uniform(0, 6)
            incl = rnd.uniform(-0.35, -0.1); lar = rnd.uniform(9, 17); topo = []; base = []
            for s_ in range(37):
                t = s_ / 36; xx = x0 + L * t
                cy = yy0 + amp * math.sin(fr * xx + ph) + incl * (xx - x); tw = lar * (0.12 + 0.88 * math.sin(math.pi * t) ** 0.6)
                topo.append((xx, cy + tw)); base.append((xx, cy - tw))
            pp = c.beginPath(); pp.moveTo(*topo[0])
            for pt in topo[1:]: pp.lineTo(*pt)
            for pt in reversed(base): pp.lineTo(*pt)
            pp.close(); c.drawPath(pp, fill=1, stroke=0)
            x0 += L + rnd.uniform(-60, 10)
        yy0 += 40 + rnd.uniform(-6, 6)
    c.restoreState()


def xadrez(c, x, y, w, h, cor, passo=34):
    c.saveState(); p = c.beginPath(); p.rect(x, y, w, h); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(white); c.rect(x, y, w, h, fill=1, stroke=0); c.setFillColor(cor); c.setFillAlpha(0.45)
    xx = x
    while xx < x + w: c.rect(xx, y, passo / 2, h, fill=1, stroke=0); xx += passo
    yy = y
    while yy < y + h: c.rect(x, yy, w, passo / 2, fill=1, stroke=0); yy += passo
    c.restoreState()


# ---------------------------------------------------------------- capas

def _bloco_nome(c, t, cx, y, nome, cor=None):
    cor = cor or t.suave
    if nome: txt(c, cx, y, cortar(c, nome, t.f_negrito, 15, 420), t.f_negrito, 15, cor, "center")
    else:
        txt(c, cx - 170, y, "nome:", t.f_texto, 12, cor); c.setStrokeColor(cor); c.setLineWidth(0.8); c.line(cx - 125, y - 2, cx + 170, y - 2)


def capa_plannita(c, t, titulo, sub, nome):
    c.setFillColor(t.fundo); c.rect(0, 0, W, A, fill=1, stroke=0)
    rnd = random.Random(2)
    for k in range(40): coracao(c, rnd.uniform(0, W), rnd.uniform(0, A), rnd.uniform(14, 30), clarear(t.acentos[k % 6], 0.35))
    caixa(c, W / 2 - 340, A / 2 - 200, 680, 400, 40, fill=t.papel)
    coracao(c, W / 2, A / 2 + 110, 60, t.marca)
    tam = caber(c, titulo, t.f_titulo, 54, 600)
    txt(c, W / 2, A / 2 + 10, titulo, t.f_titulo, tam, t.marca, "center")
    txt(c, W / 2, A / 2 - 34, sub, t.f_negrito, 17, t.suave, "center")
    _bloco_nome(c, t, W / 2, A / 2 - 120, nome)


def capa_cachorro(c, t, titulo, sub, nome):
    c.setFillColor(H("#FBE9D3")); c.rect(0, 0, W, A, fill=1, stroke=0)
    for i, yy in enumerate(range(0, A + 70, 70)):
        for xx in range(-70, W + 70, 70):
            if (xx // 70 + i) % 2 == 0: patinha(c, xx + (35 if i % 2 else 0), yy, 12, H("#F3D7B5"))
            else: osso(c, xx + (35 if i % 2 else 0), yy, 18, H("#F3D7B5"))
    caixa(c, W / 2 - 340, A / 2 - 230, 680, 460, 40, fill=t.papel, stroke=t.marca, lw=3)
    f = enfeite_cachorro(t)
    for i in range(5): f(c, W / 2 - 200 + i * 100, A / 2 + 120, 40, i)
    tam = caber(c, titulo, t.f_titulo, 48, 600)
    txt(c, W / 2, A / 2 - 10, titulo, t.f_titulo, tam, t.tinta, "center")
    txt(c, W / 2, A / 2 - 50, sub, t.f_negrito, 17, t.marca, "center")
    _bloco_nome(c, t, W / 2, A / 2 - 150, nome)


def capa_zen(c, t, titulo, sub, nome):
    c.setFillColor(t.papel); c.rect(0, 0, W, A, fill=1, stroke=0)
    enfeite_enso(t)(c, W / 2, A / 2 + 130, 120)
    tam = caber(c, titulo, t.f_titulo, 60, 900)
    txt(c, W / 2, A / 2 - 60, titulo, t.f_titulo, tam, t.tinta, "center")
    txt(c, W / 2, A / 2 - 100, sub, t.f_negrito, 15, t.suave, "center")
    _bloco_nome(c, t, W / 2, 110, nome)


def capa_itgirl(c, t, titulo, sub, nome):
    zebra(c, 0, 0, W * 0.46, A, H("#EDE3D1"), H("#1E1B1A"), 3)
    c.setFillColor(t.marca); c.rect(W * 0.46, 0, W * 0.54, A, fill=1, stroke=0)
    bx, by, bw, bh = W * 0.46 - 60, A / 2 - 90, 480, 210
    caixa(c, bx, by, bw, bh, 0, fill=t.papel); caixa(c, bx + 10, by + 10, bw - 20, bh - 20, 0, stroke=t.tinta, lw=1)
    tam = caber(c, titulo.upper(), t.f_titulo, 28, bw - 60)
    txt(c, bx + bw / 2, by + 130, titulo.upper(), t.f_titulo, tam, t.tinta, "center")
    txt(c, bx + bw / 2, by + 86, sub, "PlayI", 26, t.marca, "center")
    _bloco_nome(c, t, bx + bw / 2, by + 40, nome, t.suave)
    txt(c, W * 0.73, 100, "meu ano, minhas regras", t.f_script, 32, t.papel, "center")


def capa_dark(c, t, titulo, sub, nome):
    c.setFillColor(t.fundo); c.rect(0, 0, W, A, fill=1, stroke=0); grade(c, 0, 0, W, A, 22, t.linha, 0.5)
    rnd = random.Random(3)
    for k in range(18): brilho(c, rnd.uniform(80, W - 80), rnd.choice([rnd.uniform(80, A / 2 - 120), rnd.uniform(A / 2 + 150, A - 70)]), rnd.uniform(6, 16), t.acentos[k % 6])
    tam = caber(c, titulo, t.f_titulo, 96, 1000)
    txt(c, W / 2, A / 2 + 30, titulo, t.f_titulo, tam, t.tinta, "center")
    txt(c, W / 2, A / 2 - 24, sub, t.f_negrito, 16, t.suave, "center")
    for i, cor in enumerate(t.acentos): caixa(c, W / 2 - 138 + i * 46 + 6, A / 2 - 80, 34, 14, 7, fill=cor)
    caixa(c, W / 2 - 200, 110, 400, 54, 14, fill=t.caixa)
    _bloco_nome(c, t, W / 2, 132, nome)


def capa_xadrez(c, t, titulo, sub, nome):
    xadrez(c, 0, 0, W, A, H("#7FA6D9"))
    caixa(c, W / 2 - 360, A / 2 - 250, 720, 500, 24, fill=t.papel)
    for cy in (A / 2 + 250, A / 2 - 250):
        caixa(c, W / 2 - 46, cy - 14, 92, 28, 6, fill=t.marca); caixa(c, W / 2 - 30, cy - 6, 60, 12, 4, fill=escurecer(t.marca, 0.2))
    for (x, y, r) in [(250, 640, 20), (940, 600, 14), (300, 200, 12), (900, 210, 22)]: estrela(c, x, y, r, t.marca)
    tam = caber(c, titulo, t.f_titulo, 60, 620)
    txt(c, W / 2, A / 2 + 50, titulo, t.f_titulo, tam, t.tinta, "center")
    txt(c, W / 2, A / 2, sub, t.f_negrito, 18, H("#5B84C4"), "center")
    _bloco_nome(c, t, W / 2, A / 2 - 120, nome)


def capa_sonhos(c, t, titulo, sub, nome):
    choc = H("#4A2C24"); c.setFillColor(choc); c.rect(0, 0, W, A, fill=1, stroke=0)
    rnd = random.Random(5)
    for yy in range(30, A, 60):
        for xx in range(30 + (yy // 60 % 2) * 30, W, 60):
            if rnd.random() < 0.18: coracao(c, xx, yy, 18, H("#E58BB0"))
            else: c.setFillColor(H("#F8C8D8")); c.circle(xx, yy, 6, fill=1, stroke=0)
    caixa(c, W / 2 - 300, A / 2 - 150, 600, 300, 26, fill=H("#FFF5F8"))
    caixa(c, W / 2 - 288, A / 2 - 138, 576, 276, 20, stroke=H("#E58BB0"), lw=1.2, dash=(5, 4))
    tam = caber(c, titulo, t.f_titulo, 52, 520)
    txt(c, W / 2, A / 2 + 40, titulo, t.f_titulo, tam, choc, "center")
    txt(c, W / 2, A / 2 - 2, sub.upper(), t.f_negrito, 14, H("#E58BB0"), "center")
    coracao(c, W / 2, A / 2 - 44, 30, H("#E58BB0"))
    _bloco_nome(c, t, W / 2, A / 2 - 100, nome, choc)


# ---------------------------------------------------------------- catálogo

def carregar(nome):
    _fontes_base()
    claro = dict(escuro=False)
    if nome == "plannita":
        t = Tema(nome="plannita", fundo=H("#FFF4F1"), papel=H("#FFFFFF"), tinta=H("#3D2B33"), suave=H("#8A5A6B"), linha=H("#F0D6DD"), caixa=H("#FFFFFF"),
                 marca=H("#D94F7A"), botao=H("#C23D67"), botao_txt=white,
                 acentos=[H("#FF9DB5"), H("#F9D77E"), H("#9ED9C7"), H("#B9A6E8"), H("#A9CFE8"), H("#F7C59F")],
                 f_titulo="FredokaSB", f_texto="QuickM", f_negrito="QuickB", f_script="CavB", tam_titulo=30, capa=capa_plannita, **claro)
        t.enfeite = enfeite_coracao(t)
    elif nome == "cachorrinhos":
        t = Tema(nome="cachorrinhos", fundo=H("#FFF8EE"), papel=H("#FFFDF8"), tinta=H("#4A3426"), suave=H("#A07E64"), linha=H("#EADBC8"), caixa=H("#FFFFFF"),
                 marca=H("#D9A066"), botao=H("#8B5E3C"), botao_txt=white,
                 acentos=[H("#F4B6B6"), H("#F7C59F"), H("#F7DC8C"), H("#B8D8BA"), H("#A9CFE8"), H("#CDBBE6")],
                 f_titulo="NunitoXB", f_texto="NunitoR", f_negrito="NunitoSB", f_script="CavB", tam_titulo=28, capa=capa_cachorro, **claro)
        t.enfeite = enfeite_cachorro(t)
    elif nome == "zen":
        t = Tema(nome="zen", fundo=H("#FAF8F3"), papel=H("#FAF8F3"), tinta=H("#1F1E1C"), suave=H("#6E6A63"), linha=H("#D9D4CA"), caixa=H("#F3F0E8"),
                 marca=H("#8C977F"), botao=H("#1F1E1C"), botao_txt=white,
                 acentos=[H("#C9BFAF"), H("#A9B4A0"), H("#D8C3A5"), H("#B7A99A"), H("#9FA89A"), H("#CDB8A5")],
                 f_titulo="CormL", f_texto="DmR", f_negrito="DmM", f_script="CormI", tam_titulo=40, capa=capa_zen, **claro)
        t.enfeite = enfeite_enso(t)
    elif nome == "it_girl":
        t = Tema(nome="it_girl", fundo=H("#F6F1E7"), papel=H("#F6F1E7"), tinta=H("#1E1B1A"), suave=H("#5B5552"), linha=H("#D8CCB8"), caixa=H("#EFE7D8"),
                 marca=H("#7A1C2B"), botao=H("#7A1C2B"), botao_txt=white,
                 acentos=[H("#E9C9CF"), H("#D9CBB3"), H("#C7CFB5"), H("#E2D2C3"), H("#D1C4D8"), H("#EAD6B8")],
                 f_titulo="PlayB", f_texto="DmR", f_negrito="DmB", f_script="CavR", tam_titulo=32, capa=capa_itgirl, **claro)
        t.enfeite = enfeite_coracao(t)
    elif nome == "dark_pastel":
        t = Tema(nome="dark_pastel", fundo=H("#1C1B22"), papel=H("#1C1B22"), tinta=H("#F3F1F7"), suave=H("#A9A6B8"), linha=H("#2E2D38"), caixa=H("#26242E"),
                 marca=H("#F7B6CF"), botao=H("#C9B6F2"), botao_txt=H("#26232E"),
                 acentos=[H("#F7B6CF"), H("#C9B6F2"), H("#A8E6CF"), H("#FBE3A1"), H("#A9D3F5"), H("#F8C4A8")],
                 f_titulo="CavB", f_texto="NunitoR", f_negrito="NunitoSB", f_script="CavB", tam_titulo=40, capa=capa_dark, escuro=True)
        t.enfeite = enfeite_brilho(t)
    elif nome == "xadrez":
        t = Tema(nome="xadrez", fundo=H("#FFFFFF"), papel=H("#FFFFFF"), tinta=H("#23263A"), suave=H("#6B6F85"), linha=H("#DDE3EE"), caixa=H("#F4F7FC"),
                 marca=H("#D9B45A"), botao=H("#23263A"), botao_txt=white,
                 acentos=[H("#FBE7A1"), H("#BFEBD7"), H("#F9C3D6"), H("#C9DBF2"), H("#FBE7A1"), H("#BFEBD7")],
                 f_titulo="PlayI", f_texto="ManR", f_negrito="ManSB", f_script="PlayI", tam_titulo=34, capa=capa_xadrez, **claro)
        t.enfeite = enfeite_estrela(t)
    elif nome == "vida_dos_sonhos":
        t = Tema(nome="vida_dos_sonhos", fundo=H("#FFFFFF"), papel=H("#FFFFFF"), tinta=H("#2B2428"), suave=H("#8C8389"), linha=H("#E3DDE0"), caixa=H("#FFF7FA"),
                 marca=H("#E58BB0"), botao=H("#4A2C24"), botao_txt=white,
                 acentos=[H("#F8C8D8"), H("#D6C8F0"), H("#BFD9F2"), H("#C6EADB"), H("#F9D3C0"), H("#F8C8D8")],
                 f_titulo="PlayR", f_texto="DmR", f_negrito="DmB", f_script="PlayI", tam_titulo=34, capa=capa_sonhos, **claro)
        t.enfeite = enfeite_coracao(t)
    else:
        raise ValueError(f"estética desconhecida: {nome}")
    # texto escuro sobre as cores de acento (todas claras)
    t.txt_acento = H("#26232E") if t.escuro else t.tinta
    return t


ESTETICAS = ["plannita", "cachorrinhos", "zen", "it_girl", "dark_pastel", "xadrez", "vida_dos_sonhos"]
