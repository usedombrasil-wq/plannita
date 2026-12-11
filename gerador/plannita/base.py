"""Desenho básico: fontes, texto, caixas, linhas, links e formas usadas por todas as páginas."""
import math, os, random
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, Color, white, black

FONTES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fontes")
_registradas = set()


def fonte(alias, arquivo):
    if alias not in _registradas:
        pdfmetrics.registerFont(TTFont(alias, os.path.join(FONTES, arquivo + ".ttf")))
        _registradas.add(alias)


H = HexColor
W, A = 1194, 834  # página do iPad deitado, em pontos

MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
MES_AB = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def clarear(cor, t=0.5):
    return Color(cor.red + (1 - cor.red) * t, cor.green + (1 - cor.green) * t, cor.blue + (1 - cor.blue) * t)


def escurecer(cor, t=0.3):
    return Color(cor.red * (1 - t), cor.green * (1 - t), cor.blue * (1 - t))


def txt(c, x, y, s, f, tam, cor, alinh="left"):
    c.setFont(f, tam); c.setFillColor(cor)
    if alinh == "center": c.drawCentredString(x, y, s)
    elif alinh == "right": c.drawRightString(x, y, s)
    else: c.drawString(x, y, s)


def caber(c, s, f, tam, largura, minimo=9):
    """Diminui o tamanho até o texto caber na largura."""
    while tam > minimo and c.stringWidth(s, f, tam) > largura: tam -= 0.5
    return tam


def cortar(c, s, f, tam, largura):
    if c.stringWidth(s, f, tam) <= largura: return s
    while s and c.stringWidth(s + "…", f, tam) > largura: s = s[:-1]
    return s + "…"


def quebrar(c, s, f, tam, largura):
    linhas, atual = [], ""
    for p in s.split():
        t = (atual + " " + p).strip()
        if c.stringWidth(t, f, tam) <= largura: atual = t
        else:
            if atual: linhas.append(atual)
            atual = p
    if atual: linhas.append(atual)
    return linhas


def quebrar_equilibrado(c, s, f, tam, largura):
    """título em até 2 linhas com as linhas parecidas no tamanho: nunca deixa uma palavra curta sozinha embaixo
    ("Psicologia" / "no céu", e não "Psicologia no" / "céu"). Se não couber em 2, cai na quebra normal."""
    if c.stringWidth(s, f, tam) <= largura: return [s]
    ps = s.split()
    melhor = None
    for i in range(1, len(ps)):
        a, b = " ".join(ps[:i]), " ".join(ps[i:])
        wa, wb = c.stringWidth(a, f, tam), c.stringWidth(b, f, tam)
        if wa > largura or wb > largura: continue
        nota = max(wa, wb) + (largura * 0.25 if len(ps[i:]) == 1 and len(b) <= 4 else 0)   # palavra curta sozinha: evita
        if melhor is None or nota < melhor[0]: melhor = (nota, [a, b])
    return melhor[1] if melhor else quebrar(c, s, f, tam, largura)


def caixa(c, x, y, w, h, r=0, fill=None, stroke=None, lw=1, dash=None, alpha=1):
    c.saveState()
    if fill is not None: c.setFillColor(fill)
    if alpha < 1: c.setFillAlpha(alpha)
    if stroke is not None: c.setStrokeColor(stroke); c.setLineWidth(lw)
    if dash: c.setDash(*dash)
    if r: c.roundRect(x, y, w, h, r, fill=fill is not None, stroke=stroke is not None)
    else: c.rect(x, y, w, h, fill=fill is not None, stroke=stroke is not None)
    c.restoreState()


def linhas(c, x, y0, y1, w, gap, cor, lw=0.7, dash=None):
    c.saveState(); c.setStrokeColor(cor); c.setLineWidth(lw)
    if dash: c.setDash(*dash)
    y = y1 - gap
    while y > y0 + 2:
        c.line(x, y, x + w, y); y -= gap
    c.restoreState()


def grade(c, x, y, w, h, passo, cor, lw=0.4, pontos=False, r=0.8):
    c.saveState(); c.setStrokeColor(cor); c.setFillColor(cor); c.setLineWidth(lw)
    if pontos:
        yy = y + passo
        while yy < y + h:
            xx = x + passo
            while xx < x + w:
                c.circle(xx, yy, r, fill=1, stroke=0); xx += passo
            yy += passo
    else:
        xx = x
        while xx <= x + w + 0.1: c.line(xx, y, xx, y + h); xx += passo
        yy = y
        while yy <= y + h + 0.1: c.line(x, yy, x + w, yy); yy += passo
    c.restoreState()


def check(c, x, y, s, cor, lw=1, r=2):
    caixa(c, x, y, s, s, r, stroke=cor, lw=lw)


def link(c, chave, x, y, w, h):
    c.linkAbsolute("", chave, Rect=(x, y, x + w, y + h), thickness=0)


def estrela(c, cx, cy, r, cor, pontas=5, interno=0.45):
    c.saveState(); c.setFillColor(cor)
    p = c.beginPath()
    for i in range(pontas * 2):
        a = math.radians(90 + i * 180 / pontas); rr = r if i % 2 == 0 else r * interno
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
    p.close(); c.drawPath(p, fill=1, stroke=0); c.restoreState()


def brilho(c, cx, cy, r, cor):
    c.saveState(); c.setFillColor(cor); k = 0.12
    p = c.beginPath(); p.moveTo(cx, cy + r)
    p.curveTo(cx + r * k, cy + r * k, cx + r * k, cy + r * k, cx + r, cy); p.curveTo(cx + r * k, cy - r * k, cx + r * k, cy - r * k, cx, cy - r)
    p.curveTo(cx - r * k, cy - r * k, cx - r * k, cy - r * k, cx - r, cy); p.curveTo(cx - r * k, cy + r * k, cx - r * k, cy + r * k, cx, cy + r)
    c.drawPath(p, fill=1, stroke=0); c.restoreState()


_C = [(17, 29), (6, 21, 1, 15, 1, 9), (1, 4, 5, 1, 9.5, 1), (13, 1, 15.5, 3, 17, 6), (18.5, 3, 21, 1, 24.5, 1), (29, 1, 33, 4, 33, 9), (33, 15, 28, 21, 17, 29)]


def coracao(c, cx, cy, w, cor):
    s = w / 34.0; ox, oy = cx - 17 * s, cy + 15 * s
    c.saveState(); c.setFillColor(cor)
    p = c.beginPath(); p.moveTo(ox + 17 * s, oy - 29 * s)
    for seg in _C[1:]:
        p.curveTo(ox + seg[0] * s, oy - seg[1] * s, ox + seg[2] * s, oy - seg[3] * s, ox + seg[4] * s, oy - seg[5] * s)
    p.close(); c.drawPath(p, fill=1, stroke=0); c.restoreState()


def patinha(c, cx, cy, s, cor):
    c.saveState(); c.setFillColor(cor)
    c.ellipse(cx - 0.42 * s, cy - 0.45 * s, cx + 0.42 * s, cy + 0.05 * s, fill=1, stroke=0)
    for dx, dy in [(-0.5, 0.22), (-0.18, 0.45), (0.18, 0.45), (0.5, 0.22)]:
        r = 0.15 * s; c.ellipse(cx + dx * s - r, cy + dy * s - r * 1.2, cx + dx * s + r, cy + dy * s + r * 1.2, fill=1, stroke=0)
    c.restoreState()


def osso(c, cx, cy, s, cor, ang=25):
    c.saveState(); c.translate(cx, cy); c.rotate(ang); c.setFillColor(cor)
    c.roundRect(-0.5 * s, -0.12 * s, s, 0.24 * s, 0.1 * s, fill=1, stroke=0)
    for dx in (-0.5, 0.5):
        for dy in (-0.13, 0.13): c.circle(dx * s, dy * s, 0.16 * s, fill=1, stroke=0)
    c.restoreState()


def elipse(c, cx, cy, rx, ry, cor, ang=0, stroke=None, lw=1):
    c.saveState(); c.translate(cx, cy); c.rotate(ang); c.setFillColor(cor)
    if stroke is not None: c.setStrokeColor(stroke); c.setLineWidth(lw)
    c.ellipse(-rx, -ry, rx, ry, fill=1, stroke=1 if stroke is not None else 0); c.restoreState()


def cachorrinho(c, cx, cy, s, pelo=H("#F2C98B"), orelha=H("#D9A066"), focinho=H("#FBE7C6"), contorno=H("#4A3426"), piscando=False):
    lw = max(0.6, s * 0.045)
    for lado in (-1, 1): elipse(c, cx + lado * 0.92 * s, cy + 0.05 * s, 0.32 * s, 0.62 * s, orelha, lado * 18, contorno, lw)
    elipse(c, cx, cy, s, 0.9 * s, pelo, 0, contorno, lw)
    elipse(c, cx, cy - 0.38 * s, 0.48 * s, 0.34 * s, focinho)
    for lado in (-1, 1): elipse(c, cx + lado * 0.62 * s, cy - 0.28 * s, 0.14 * s, 0.09 * s, H("#F4A6A6"))
    c.setFillColor(contorno); ex, ey, er = 0.36 * s, 0.08 * s, 0.11 * s
    c.circle(cx - ex, cy + ey, er, fill=1, stroke=0)
    if piscando:
        c.saveState(); c.setStrokeColor(contorno); c.setLineWidth(lw * 1.3); c.setLineCap(1)
        c.arc(cx + ex - er, cy + ey - er, cx + ex + er, cy + ey + er, 20, 140); c.restoreState()
    else: c.circle(cx + ex, cy + ey, er, fill=1, stroke=0)
    c.setFillColor(white); c.circle(cx - ex + 0.035 * s, cy + ey + 0.04 * s, 0.035 * s, fill=1, stroke=0)
    if not piscando: c.circle(cx + ex + 0.035 * s, cy + ey + 0.04 * s, 0.035 * s, fill=1, stroke=0)
    elipse(c, cx, cy - 0.22 * s, 0.13 * s, 0.09 * s, contorno)
    c.saveState(); c.setStrokeColor(contorno); c.setLineWidth(lw); c.setLineCap(1)
    c.line(cx, cy - 0.3 * s, cx, cy - 0.4 * s)
    c.arc(cx - 0.2 * s, cy - 0.5 * s, cx, cy - 0.3 * s, 200, 140); c.arc(cx, cy - 0.5 * s, cx + 0.2 * s, cy - 0.3 * s, 200, 140)
    c.restoreState()


def gatinho(c, cx, cy, s, pelo=H("#C9C4C2"), contorno=H("#4A3426")):
    lw = max(0.6, s * 0.045)
    for lado in (-1, 1):
        c.saveState(); c.setFillColor(pelo); c.setStrokeColor(contorno); c.setLineWidth(lw)
        p = c.beginPath(); p.moveTo(cx + lado * 0.2 * s, cy + 0.75 * s); p.lineTo(cx + lado * 0.8 * s, cy + 1.15 * s); p.lineTo(cx + lado * 0.92 * s, cy + 0.35 * s); p.close()
        c.drawPath(p, fill=1, stroke=1); c.restoreState()
    elipse(c, cx, cy, s, 0.85 * s, pelo, 0, contorno, lw)
    for lado in (-1, 1): elipse(c, cx + lado * 0.6 * s, cy - 0.25 * s, 0.14 * s, 0.09 * s, H("#F4A6A6"))
    c.setFillColor(contorno)
    for lado in (-1, 1): c.ellipse(cx + lado * 0.36 * s - 0.09 * s, cy + 0.02 * s, cx + lado * 0.36 * s + 0.09 * s, cy + 0.22 * s, fill=1, stroke=0)
    p = c.beginPath(); p.moveTo(cx - 0.09 * s, cy - 0.12 * s); p.lineTo(cx + 0.09 * s, cy - 0.12 * s); p.lineTo(cx, cy - 0.22 * s); p.close(); c.drawPath(p, fill=1, stroke=0)
    c.saveState(); c.setStrokeColor(contorno); c.setLineWidth(lw * 0.7)
    for lado in (-1, 1):
        for dy in (-0.2, -0.3): c.line(cx + lado * 0.35 * s, cy + dy * s, cx + lado * 1.05 * s, cy + (dy - 0.05) * s)
    c.restoreState()
