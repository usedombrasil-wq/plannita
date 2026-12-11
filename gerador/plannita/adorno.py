"""Adornos das páginas: washi tape, marca-texto do título, selo/carimbo e etiqueta.

Tudo desenhado em código, nas cores do tema. São o "capricho" que tira a cara de formulário:
presentes em toda página, em quantidade média (o motor limita quantas fitas cabem por página).
"""
import math

from .base import txt, caber, cortar, quebrar
from .cores import misturar, clarear, escurecer, contraste
from .enfeites import desenhar


def _borda_serrilhada(p, x0, y0, y1, dente, lado):
    """ponta da fita rasgada: zigue-zague vertical em x0, de y0 a y1"""
    n = max(2, int((y1 - y0) / dente)); h = (y1 - y0) / n
    for k in range(n + 1):
        p.lineTo(x0 + (lado * dente * 0.45 if k % 2 else 0), y0 + k * h)


def washi(c, cx, cy, w, h, cor, ang=0, padrao="listras", t=None, alpha=0.9):
    """pedaço de washi tape centrado em (cx, cy), com as pontas rasgadas e um padrão por cima"""
    c.saveState(); c.translate(cx, cy); c.rotate(ang)
    p = c.beginPath(); x0, x1, y0, y1 = -w / 2, w / 2, -h / 2, h / 2; d = min(5, h / 4)
    p.moveTo(x0, y0); p.lineTo(x1, y0)
    _borda_serrilhada(p, x1, y0, y1, d, -1)
    p.lineTo(x0, y1)
    n = max(2, int(h / d)); hh = h / n
    for k in range(n + 1): p.lineTo(x0 + (d * 0.45 if k % 2 else 0), y1 - k * hh)
    p.close()
    c.setFillColor(cor); c.setFillAlpha(alpha); c.drawPath(p, fill=1, stroke=0)
    c.clipPath(p, stroke=0, fill=0)
    claro = clarear(cor, 0.55); c.setFillAlpha(0.75); c.setStrokeAlpha(0.75)
    if padrao == "listras":
        c.setStrokeColor(claro); c.setLineWidth(h * 0.14)
        xx = x0 - h
        while xx < x1 + h: c.line(xx, y0 - 2, xx + h, y1 + 2); xx += h * 0.55
    elif padrao == "bolinhas":
        c.setFillColor(claro); r = max(1.2, h * 0.09); yy = y0 + h * 0.28; j = 0
        while yy < y1:
            xx = x0 + (h * 0.22 if j % 2 else 0)
            while xx < x1: c.circle(xx, yy, r, fill=1, stroke=0); xx += h * 0.44
            yy += h * 0.44; j += 1
    elif padrao == "xadrez":
        c.setFillColor(claro); passo = h / 3
        xx = x0
        while xx < x1: c.rect(xx, y0, passo / 2, h, fill=1, stroke=0); xx += passo
        c.rect(x0, y0 + h * 0.33, w, h * 0.17, fill=1, stroke=0); c.rect(x0, y0 + h * 0.75, w, h * 0.12, fill=1, stroke=0)
    elif padrao == "enfeite" and t is not None:
        c.setFillAlpha(1); s = h * 0.24; xx = x0 + h * 0.5; k = 0
        while xx < x1 - h * 0.3:
            desenhar(c, (t.enfeites or [t.ornamento])[k % max(1, len(t.enfeites or [1]))], xx, 0, s, t, k + 1); xx += h * 0.95; k += 1
    c.restoreState()


PADROES = ("listras", "bolinhas", "xadrez", "listras", "bolinhas")


def marca_texto(c, x, y, w, h, cor, padrao=None):
    """faixa de marca-texto atrás do título (fica sob a metade de baixo das letras)"""
    c.saveState()
    p = c.beginPath(); p.moveTo(x, y + 1.5); p.lineTo(x + w, y); p.lineTo(x + w - 2, y + h); p.lineTo(x + 2, y + h - 1); p.close()
    c.setFillColor(cor); c.drawPath(p, fill=1, stroke=0)
    if padrao:
        c.clipPath(p, stroke=0, fill=0); c.setFillColor(clarear(cor, 0.45)); r = max(1.1, h * 0.07)
        yy = y + h * 0.3; j = 0
        while yy < y + h:
            xx = x + (h * 0.2 if j % 2 else 0) + 4
            while xx < x + w: c.circle(xx, yy, r, fill=1, stroke=0); xx += h * 0.4
            yy += h * 0.4; j += 1
    c.restoreState()


def selo(c, cx, cy, r, t, texto="", enfeite=None, i=0, ang=-8):
    """carimbo redondo com borda de babadinho, anel tracejado, um enfeite e uma frase curta (até 2 linhas).
    Nas páginas limpas (qualidade 3) não entra: nada de enfeite espalhado."""
    if getattr(t, "limpo", False): return
    cor, tx = t.forte, t.forte_txt
    c.saveState(); c.translate(cx, cy); c.rotate(ang)
    n = 18; p = c.beginPath()
    for k in range(n * 8 + 1):
        a = 2 * math.pi * k / (n * 8); rr = r * (1 + 0.06 * math.cos(a * n))
        (p.moveTo if k == 0 else p.lineTo)(rr * math.cos(a), rr * math.sin(a))
    p.close(); c.setFillColor(cor); c.drawPath(p, fill=1, stroke=0)
    c.setStrokeColor(tx); c.setLineWidth(max(0.8, r * 0.025)); c.setDash(3, 2.5); c.circle(0, 0, r * 0.82, fill=0, stroke=1); c.setDash()
    linhas_, tam = [], 0
    if texto:   # a frase inteira, em até 3 linhas: diminui a letra até caber (nunca abaixo de 9 pt)
        tam = r * 0.27
        while True:
            linhas_ = quebrar(c, texto, t.f_titulo, tam, r * 1.18)
            if (len(linhas_) <= 3 and all(c.stringWidth(l, t.f_titulo, tam) <= r * 1.18 for l in linhas_)) or tam <= 9: break
            tam -= 0.5
    if enfeite is not False:
        ey = r * 0.5 if linhas_ else 0
        c.setFillColor(t.caixa if t.escuro else t.papel)
        c.circle(0, ey, r * (0.2 if linhas_ else 0.42), fill=1, stroke=0)
        desenhar(c, enfeite or (t.enfeites[i % len(t.enfeites)] if t.enfeites else t.ornamento), 0, ey, r * (0.14 if linhas_ else 0.3), t, i + 1)
    if linhas_:
        n = len(linhas_); y1 = r * 0.12 if enfeite is not False else (n - 1) * tam * 0.52 - tam * 0.35
        if enfeite is not False and n < 3: y1 -= tam * 0.5 * (3 - n) * 0.6
        for k, ln in enumerate(linhas_): txt(c, 0, y1 - k * tam * 1.05, ln, t.f_titulo, tam, tx, "center")
    c.restoreState()


def etiqueta(c, cx, cy, texto, t, tam=16, fundo=None, cor=None, largura_max=420):
    """etiqueta (tag de presente) com o nome: retângulo com ponta e furinho"""
    fundo = fundo or t.forte; cor = cor or t.forte_txt
    texto = cortar(c, texto, t.f_negrito, tam, largura_max)
    w = c.stringWidth(texto, t.f_negrito, tam) + 54; h = tam * 2.3
    x0, y0 = cx - w / 2, cy - h / 2; ponta = h * 0.45
    c.saveState()
    p = c.beginPath(); p.moveTo(x0 + ponta, y0); p.lineTo(x0 + w - 6, y0); p.curveTo(x0 + w, y0, x0 + w, y0, x0 + w, y0 + 6)
    p.lineTo(x0 + w, y0 + h - 6); p.curveTo(x0 + w, y0 + h, x0 + w, y0 + h, x0 + w - 6, y0 + h); p.lineTo(x0 + ponta, y0 + h)
    p.lineTo(x0, y0 + h / 2); p.close()
    c.setFillColor(fundo); c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(t.papel if not t.escuro else t.fundo); c.circle(x0 + ponta * 0.75, y0 + h / 2, h * 0.1, fill=1, stroke=0)
    c.setStrokeColor(cor); c.setLineWidth(0.8); c.setDash(2.5, 2); c.roundRect(x0 + ponta + 4, y0 + 4, w - ponta - 8, h - 8, 4, fill=0, stroke=1)
    c.restoreState()
    txt(c, x0 + ponta + (w - ponta) / 2, cy - tam * 0.34, texto, t.f_negrito, tam, cor, "center")
    return w, h
