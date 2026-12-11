"""Biblioteca de enfeites: motivos desenhados em código (sem imagens de terceiros, sem personagens).

Uso:  desenhar(c, "nuvem", cx, cy, s, tema, i)    # s = meio tamanho (raio aproximado), i = variação de cor
       desenhar(..., contorno=cor)                 # estilo figurinha: contorno único em volta do desenho

As cores saem do tema da cliente:
- partes "naturais" (miolo do girassol, folha, café) usam a cor do tema mais parecida com a cor natural;
  se o tema não tiver nada parecido, usam a cor natural puxada para o tema;
- partes "livres" (coração, estrela, flor, nuvem) giram pelos acentos do tema.
"""
import datetime, json, math, os, re, unicodedata
from reportlab.lib.colors import Color, white
from .cores import H, clarear, escurecer, misturar, mais_parecida, distancia


# ===================================================================== cores do enfeite
class _Cores:
    def __init__(self, tema, i):
        self.tema, self.i = tema, i

    def natural(self, alvo):
        alvo = H(alvo)
        if self.tema is None: return alvo
        t = self.tema
        opcoes = [t.marca] + list(getattr(t, "paleta", t.acentos)) + [t.tinta, t.suave]
        perto = mais_parecida(opcoes, alvo)
        return perto if distancia(perto, alvo) < 32 else misturar(alvo, perto, 0.3)

    def livre(self, k=0, padrao="#F4A6B8"):
        if self.tema is None:
            base = [H("#F4A6B8"), H("#F9D77E"), H("#9ED9C7"), H("#B9A6E8"), H("#A9CFE8"), H("#F7C59F")]
            return base[(self.i + k) % len(base)]
        t = self.tema; n = self.i + k
        ac = getattr(t, "paleta", t.acentos); return t.marca if n == 0 else ac[n % len(ac)]

    def escuro(self):
        """cor de olhos, lente, miolo: sempre escura, mesmo em tema de fundo escuro (onde a tinta é clara)"""
        if self.tema is None: return H("#4A3426")
        from .cores import luminancia
        c = min((self.tema.tinta, self.tema.fundo), key=luminancia)
        return c if luminancia(c) < 0.2 else H("#3B2F33")

    def sobre_fundo(self):
        """cor de partes finas que ficam direto sobre o fundo (corpo da borboleta, olivas do estetoscópio): contrasta com o fundo"""
        return H("#4A3426") if self.tema is None else self.tema.tinta


# ===================================================================== gravador de formas
class _Desenho:
    """Guarda as formas para poder desenhar o contorno único (passada 1) e depois as cores (passada 2)."""
    def __init__(self):
        self.formas, self.antes, self.depois = [], [], []

    def circulo(self, x, y, r, cor): self.formas.append(("c", (x, y, r), cor, 0))
    def elipse(self, x, y, rx, ry, cor, ang=0): self.formas.append(("e", (x, y, rx, ry), cor, ang))
    def ret(self, x, y, w, h, r, cor): self.formas.append(("r", (x, y, w, h, r), cor, 0))
    def caminho(self, fn, cor, x=0, y=0, ang=0, par_impar=False): self.formas.append(("p", (fn, x, y, par_impar), cor, ang))
    def traco(self, pts, cor, largura, curva=False, ang=0): self.formas.append(("l", (pts, curva, largura), cor, ang))


def _forma(c, tipo, a, ang, borda):
    """borda: None na passada das cores; a espessura do contorno na passada do contorno"""
    c.saveState()
    st = 1 if borda else 0
    if tipo == "l":  # traço (tubo, cabo): no contorno vira um traço mais largo por baixo
        pts, curva, largura = a
        if ang: c.rotate(ang)
        c.setLineWidth(largura + (2 * borda if borda else 0)); c.setLineCap(1); c.setLineJoin(1)
        p = c.beginPath(); p.moveTo(*pts[0])
        if curva:
            for k in range(1, len(pts) - 2, 3): p.curveTo(*pts[k], *pts[k + 1], *pts[k + 2])
        else:
            for pt in pts[1:]: p.lineTo(*pt)
        c.drawPath(p, fill=0, stroke=1); c.restoreState(); return
    if tipo == "c": c.circle(a[0], a[1], a[2], fill=1, stroke=st)
    elif tipo == "e":
        c.translate(a[0], a[1]); c.rotate(ang); c.ellipse(-a[2], -a[3], a[2], a[3], fill=1, stroke=st)
    elif tipo == "r": c.roundRect(a[0], a[1], a[2], a[3], a[4], fill=1, stroke=st)
    else:
        fn, x, y, pi = a
        c.translate(x, y); c.rotate(ang)
        p = c.beginPath(); fn(p); c.drawPath(p, fill=1, stroke=st, fillMode=(0 if pi else 1))
    c.restoreState()


def _render(c, d, contorno, lw):
    for fn in d.antes: fn(c)
    if contorno is not None:
        c.saveState(); c.setFillColor(contorno); c.setStrokeColor(contorno); c.setLineWidth(lw * 2); c.setLineJoin(1); c.setLineCap(1)
        for tipo, a, cor, ang in d.formas: _forma(c, tipo, a, ang, lw)
        c.restoreState()
    for tipo, a, cor, ang in d.formas:
        c.saveState(); c.setFillColor(cor); c.setStrokeColor(cor); _forma(c, tipo, a, ang, None); c.restoreState()
    for fn in d.depois: fn(c)


def _linha(cor, lw, *pts, curva=False):
    def f(c):
        c.saveState(); c.setStrokeColor(cor); c.setLineWidth(lw); c.setLineCap(1); c.setLineJoin(1)
        p = c.beginPath(); p.moveTo(*pts[0])
        if curva:
            for k in range(1, len(pts) - 2, 3): p.curveTo(*pts[k], *pts[k + 1], *pts[k + 2])
        else:
            for pt in pts[1:]: p.lineTo(*pt)
        c.drawPath(p, fill=0, stroke=1); c.restoreState()
    return f


# ===================================================================== formas reaproveitadas
def _nuvem_formas(d, s, cor, ox=0, oy=0, k=1.0):
    s *= k
    d.circulo(ox - 0.42 * s, oy - 0.08 * s, 0.36 * s, cor)
    d.circulo(ox + 0.02 * s, oy + 0.14 * s, 0.48 * s, cor)
    d.circulo(ox + 0.46 * s, oy - 0.04 * s, 0.36 * s, cor)
    d.ret(ox - 0.8 * s, oy - 0.44 * s, 1.62 * s, 0.5 * s, 0.25 * s, cor)


def _folha_path(L, w):
    """folha com a base em (0,0) e a ponta em (0,L)"""
    def fn(p):
        p.moveTo(0, 0); p.curveTo(w, 0.25 * L, w * 0.8, 0.75 * L, 0, L); p.curveTo(-w * 0.8, 0.75 * L, -w, 0.25 * L, 0, 0); p.close()
    return fn


def _rot(x, y, ang):
    a = math.radians(ang); return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


# ===================================================================== os enfeites
def nuvem(d, s, k):
    cor = k.livre(0)
    cor = clarear(cor, 0.35) if k.tema is not None else H("#DDEBF7")
    _nuvem_formas(d, s, cor)


def girassol(d, s, k):
    petala = k.natural("#F2C230"); miolo = k.natural("#6B4226")
    for j in range(14):
        a = 360 * (j + 0.5) / 14; x, y = _rot(0.55 * s, 0, a); d.elipse(x, y, 0.36 * s, 0.15 * s, escurecer(petala, 0.12), a)
    for j in range(14):
        a = 360 * j / 14; x, y = _rot(0.58 * s, 0, a); d.elipse(x, y, 0.38 * s, 0.16 * s, petala, a)
    d.circulo(0, 0, 0.36 * s, miolo)
    ponto = misturar(miolo, petala, 0.35)
    def pontos(c):
        c.saveState(); c.setFillColor(ponto)
        for x in (-0.16, 0, 0.16):
            for y in (-0.16, 0, 0.16):
                if x * x + y * y < 0.05: c.circle(x * s, y * s, 0.035 * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(pontos)


def flor(d, s, k):
    cor = k.livre(0); miolo = k.natural("#F6C945")
    if distancia(miolo, cor) < 15: miolo = clarear(k.escuro(), 0.55)
    for j in range(5):
        x, y = _rot(0, 0.46 * s, 72 * j); d.circulo(x, y, 0.36 * s, cor)
    d.circulo(0, 0, 0.27 * s, miolo)


def folha(d, s, k):
    cor = k.natural("#7FA35B")
    d.caminho(_folha_path(1.8 * s, 0.62 * s), cor, 0, -0.9 * s, 0)
    nerv = escurecer(cor, 0.25)
    d.depois.append(_linha(nerv, max(0.6, 0.06 * s), (0, -0.95 * s), (0, 0.6 * s)))
    for y, lado in ((-0.35, 1), (-0.1, -1), (0.15, 1), (0.35, -1)):
        d.depois.append(_linha(nerv, max(0.5, 0.045 * s), (0, y * s), (lado * 0.28 * s, (y + 0.22) * s)))


def estrela(d, s, k):
    cor = k.livre(0)
    def fn(p):
        for j in range(10):
            a = math.radians(90 + j * 36); r = s if j % 2 == 0 else s * 0.47
            (p.moveTo if j == 0 else p.lineTo)(r * math.cos(a), r * math.sin(a))
        p.close()
    d.caminho(fn, cor)


_CORACAO = [(17, 29), (6, 21, 1, 15, 1, 9), (1, 4, 5, 1, 9.5, 1), (13, 1, 15.5, 3, 17, 6), (18.5, 3, 21, 1, 24.5, 1), (29, 1, 33, 4, 33, 9), (33, 15, 28, 21, 17, 29)]


def coracao(d, s, k):
    cor = k.livre(0); e = 2 * s / 34.0
    def fn(p):
        ox, oy = -17 * e, 15 * e
        p.moveTo(ox + 17 * e, oy - 29 * e)
        for g in _CORACAO[1:]: p.curveTo(ox + g[0] * e, oy - g[1] * e, ox + g[2] * e, oy - g[3] * e, ox + g[4] * e, oy - g[5] * e)
        p.close()
    d.caminho(fn, cor)


def lua(d, s, k):
    cor = k.natural("#F3D77A")
    def fn(p):
        R = 0.92 * s
        for j in range(0, 49):
            a = math.radians(60 + 240 * j / 48); x, y = R * math.cos(a), R * math.sin(a)
            (p.moveTo if j == 0 else p.lineTo)(x, y)
        for j in range(0, 49):
            f = math.radians(-90 + 180 * j / 48)
            p.lineTo(0.5 * R - 0.72 * R * math.cos(f), 0.866 * R * math.sin(f))
        p.close()
    d.caminho(fn, cor, 0.05 * s, 0, -20)


def borboleta(d, s, k):
    c1, c2, corpo = k.livre(0), k.livre(2), k.sobre_fundo()
    for lado in (-1, 1):
        d.elipse(lado * 0.42 * s, 0.24 * s, 0.42 * s, 0.33 * s, c1, lado * 25)
        d.elipse(lado * 0.3 * s, -0.3 * s, 0.28 * s, 0.22 * s, c2, -lado * 30)
    d.ret(-0.07 * s, -0.5 * s, 0.14 * s, 0.95 * s, 0.07 * s, corpo)
    lw = max(0.6, 0.05 * s)
    for lado in (-1, 1):
        d.depois.append(_linha(corpo, lw, (0, 0.42 * s), (lado * 0.1 * s, 0.7 * s), (lado * 0.25 * s, 0.78 * s), (lado * 0.3 * s, 0.82 * s), curva=True))
    def pintas(c):
        c.saveState(); c.setFillColor(clarear(c2, 0.45))
        for lado in (-1, 1): c.circle(lado * 0.5 * s, 0.3 * s, 0.1 * s, fill=1, stroke=0)
        c.setFillColor(corpo)
        for lado in (-1, 1): c.circle(lado * 0.3 * s, 0.82 * s, 0.05 * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(pintas)


def patinha(d, s, k):
    cor = k.livre(0); s2 = s * 1.15
    d.elipse(0, -0.2 * s2, 0.42 * s2, 0.32 * s2, cor)
    for dx, dy in [(-0.5, 0.22), (-0.18, 0.45), (0.18, 0.45), (0.5, 0.22)]:
        d.elipse(dx * s2, dy * s2, 0.15 * s2, 0.18 * s2, cor)


def cafe(d, s, k):
    caneca = k.livre(0); bebida = k.natural("#6B4226")
    def alca(p):
        p.circle(0, 0, 0.27 * s); p.circle(0, 0, 0.14 * s)
    d.caminho(alca, caneca, 0.38 * s, -0.12 * s, par_impar=True)
    d.ret(-0.55 * s, -0.62 * s, 0.86 * s, 0.98 * s, 0.16 * s, caneca)
    d.elipse(-0.12 * s, 0.27 * s, 0.36 * s, 0.07 * s, bebida)
    vapor = clarear(k.escuro(), 0.45); lw = max(0.6, 0.07 * s)
    for x in (-0.25, 0.02):
        d.depois.append(_linha(vapor, lw, (x * s, 0.45 * s), ((x - 0.1) * s, 0.6 * s), ((x + 0.12) * s, 0.7 * s), (x * s, 0.9 * s), curva=True))


def livro(d, s, k):
    capa = k.livre(0); papel = H("#FFFDF7")
    def capa_fn(p):
        p.moveTo(-0.95 * s, -0.5 * s); p.curveTo(-0.5 * s, -0.42 * s, -0.2 * s, -0.6 * s, 0, -0.64 * s)
        p.curveTo(0.2 * s, -0.6 * s, 0.5 * s, -0.42 * s, 0.95 * s, -0.5 * s)
        p.lineTo(0.95 * s, 0.55 * s); p.lineTo(-0.95 * s, 0.55 * s); p.close()
    d.caminho(capa_fn, capa)
    for lado in (-1, 1):
        def pag(p, l=lado):
            p.moveTo(0, -0.52 * s); p.curveTo(l * 0.3 * s, -0.42 * s, l * 0.6 * s, -0.36 * s, l * 0.86 * s, -0.4 * s)
            p.lineTo(l * 0.86 * s, 0.62 * s); p.curveTo(l * 0.6 * s, 0.68 * s, l * 0.3 * s, 0.62 * s, 0, 0.48 * s); p.close()
        d.caminho(pag, papel)
    risco = clarear(k.escuro(), 0.6); lw = max(0.5, 0.04 * s)
    for lado in (-1, 1):
        for y in (0.3, 0.12, -0.06, -0.24):
            d.depois.append(_linha(risco, lw, (lado * 0.16 * s, y * s), (lado * 0.7 * s, (y + 0.04) * s)))
    d.depois.append(_linha(escurecer(capa, 0.2), max(0.6, 0.05 * s), (0, -0.5 * s), (0, 0.47 * s)))


def planta(d, s, k):
    vaso = k.natural("#D9825B"); verde = k.natural("#7FA35B")
    for x, y, ang, L in ((0, -0.3, 0, 1.15), (-0.12, -0.32, 42, 0.95), (0.12, -0.32, -42, 0.95), (-0.18, -0.34, 72, 0.7), (0.18, -0.34, -72, 0.7)):
        d.caminho(_folha_path(L * s, 0.3 * s), verde if L > 0.9 else escurecer(verde, 0.12), x * s, y * s, ang)
    def vaso_fn(p):
        p.moveTo(-0.36 * s, -0.95 * s); p.lineTo(0.36 * s, -0.95 * s); p.lineTo(0.46 * s, -0.36 * s); p.lineTo(-0.46 * s, -0.36 * s); p.close()
    d.caminho(vaso_fn, vaso)
    d.ret(-0.54 * s, -0.42 * s, 1.08 * s, 0.2 * s, 0.06 * s, escurecer(vaso, 0.08))


def cereja(d, s, k):
    fruta = k.natural("#D9434F"); cabo = k.natural("#6E8B3D")
    lw = max(0.7, 0.07 * s)
    d.antes.append(_linha(cabo, lw, (-0.32 * s, -0.05 * s), (-0.25 * s, 0.3 * s), (0, 0.6 * s), (0.12 * s, 0.68 * s), curva=True))
    d.antes.append(_linha(cabo, lw, (0.3 * s, -0.15 * s), (0.3 * s, 0.25 * s), (0.2 * s, 0.55 * s), (0.12 * s, 0.68 * s), curva=True))
    d.circulo(-0.34 * s, -0.36 * s, 0.34 * s, fruta)
    d.circulo(0.3 * s, -0.46 * s, 0.34 * s, fruta)
    d.caminho(_folha_path(0.6 * s, 0.2 * s), cabo, 0.12 * s, 0.68 * s, -70)
    def brilhos(c):
        c.saveState(); c.setFillColor(white); c.setFillAlpha(0.75)
        for x, y in ((-0.46, -0.24), (0.18, -0.34)): c.ellipse(x * s - 0.07 * s, y * s - 0.04 * s, x * s + 0.07 * s, y * s + 0.04 * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(brilhos)


def arco_iris(d, s, k):
    faixas = [k.livre(j) for j in range(4)] if k.tema is not None else [H("#F4A6A6"), H("#F9D77E"), H("#9ED9C7"), H("#A9CFE8")]
    y0, R, b = -0.3 * s, 0.95 * s, 0.17 * s
    for j, cor in enumerate(faixas):
        ro, ri = R - j * b, R - (j + 1) * b
        def fn(p, ro=ro, ri=ri):
            p.moveTo(-ro, y0); p.arcTo(-ro, y0 - ro, ro, y0 + ro, 180, -180)
            p.lineTo(ri, y0); p.arcTo(-ri, y0 - ri, ri, y0 + ri, 0, 180); p.close()
        d.caminho(fn, cor)
    branco = H("#FFFFFF") if k.tema is None or not k.tema.escuro else clarear(k.tema.caixa, 0.85)
    for lado in (-1, 1): _nuvem_formas(d, s, branco, lado * 0.66 * s, y0 - 0.02 * s, 0.38)


def concha(d, s, k):
    cor = k.natural("#F4B39C"); ribs = escurecer(cor, 0.22)
    hy, R, n = -0.72 * s, 1.18 * s, 7
    angs = [math.radians(148 - (148 - 32) * j / n) for j in range(n + 1)]
    pts = [(R * math.cos(a), hy + R * math.sin(a)) for a in angs]
    def fn(p):
        p.moveTo(0, hy); p.lineTo(*pts[0])
        for j in range(n):
            am = (angs[j] + angs[j + 1]) / 2; cx, cy = R * 1.1 * math.cos(am), hy + R * 1.1 * math.sin(am)
            p.curveTo(cx, cy, cx, cy, *pts[j + 1])
        p.lineTo(0, hy); p.close()
    d.caminho(fn, cor)
    d.ret(-0.24 * s, hy - 0.12 * s, 0.48 * s, 0.2 * s, 0.06 * s, escurecer(cor, 0.08))
    for j in range(1, n):
        x, y = pts[j]; d.depois.append(_linha(ribs, max(0.5, 0.045 * s), (0, hy + 0.1 * s), (x * 0.92, hy + (y - hy) * 0.92)))


def brilho(d, s, k):
    cor = k.livre(0); q = 0.12
    def fn(p):
        p.moveTo(0, s); p.curveTo(s * q, s * q, s * q, s * q, s, 0); p.curveTo(s * q, -s * q, s * q, -s * q, 0, -s)
        p.curveTo(-s * q, -s * q, -s * q, -s * q, -s, 0); p.curveTo(-s * q, s * q, -s * q, s * q, 0, s); p.close()
    d.caminho(fn, cor)


def osso(d, s, k):
    cor = k.livre(0) if k.tema is None else clarear(k.livre(0), 0.2)
    def fn(p):
        p.roundRect(-0.6 * s, -0.13 * s, 1.2 * s, 0.26 * s, 0.1 * s)
    d.caminho(fn, cor, ang=25)
    for dx in (-0.6, 0.6):
        for dy in (-0.15, 0.15):
            x, y = _rot(dx * s, dy * s, 25); d.circulo(x, y, 0.18 * s, cor)


def cachorrinho(d, s, k):
    pelo = k.natural("#F2C98B"); orelha = escurecer(pelo, 0.18); focinho = clarear(pelo, 0.55); olho = k.escuro()
    s = s * 0.8
    for lado in (-1, 1): d.elipse(lado * 0.92 * s, 0.05 * s, 0.32 * s, 0.62 * s, orelha, lado * 18)
    d.elipse(0, 0, s, 0.9 * s, pelo)
    d.elipse(0, -0.38 * s, 0.48 * s, 0.34 * s, focinho)
    def rosto(c):
        c.saveState(); c.setFillColor(H("#F4A6A6"))
        for lado in (-1, 1): c.ellipse(lado * 0.62 * s - 0.14 * s, -0.37 * s, lado * 0.62 * s + 0.14 * s, -0.19 * s, fill=1, stroke=0)
        c.setFillColor(olho)
        for lado in (-1, 1): c.circle(lado * 0.36 * s, 0.08 * s, 0.11 * s, fill=1, stroke=0)
        c.ellipse(-0.13 * s, -0.31 * s, 0.13 * s, -0.13 * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(rosto)


def gatinho(d, s, k):
    pelo = k.natural("#C9C4C2"); olho = k.escuro(); s = s * 0.8
    for lado in (-1, 1):
        def orelha(p, l=lado):
            p.moveTo(l * 0.2 * s, 0.75 * s); p.lineTo(l * 0.8 * s, 1.15 * s); p.lineTo(l * 0.92 * s, 0.35 * s); p.close()
        d.caminho(orelha, pelo)
    d.elipse(0, 0, s, 0.85 * s, pelo)
    def rosto(c):
        c.saveState(); c.setFillColor(H("#F4A6A6"))
        for lado in (-1, 1): c.ellipse(lado * 0.6 * s - 0.14 * s, -0.34 * s, lado * 0.6 * s + 0.14 * s, -0.16 * s, fill=1, stroke=0)
        c.setFillColor(olho)
        for lado in (-1, 1): c.ellipse(lado * 0.36 * s - 0.09 * s, 0.02 * s, lado * 0.36 * s + 0.09 * s, 0.22 * s, fill=1, stroke=0)
        p = c.beginPath(); p.moveTo(-0.09 * s, -0.12 * s); p.lineTo(0.09 * s, -0.12 * s); p.lineTo(0, -0.22 * s); p.close(); c.drawPath(p, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(rosto)


def enso(d, s, k):
    """círculo zen pincelado (enfeite próprio da estética Zen)"""
    tinta = k.escuro()
    def f(c):
        c.saveState(); c.setStrokeColor(tinta); c.setLineCap(1); n = 40
        for j in range(n):
            a = math.radians(100 + 310 * j / n); b = math.radians(100 + 310 * (j + 1.4) / n)
            c.setLineWidth(max(0.8, s * 0.22 * (1 - 0.6 * j / n))); c.setStrokeAlpha(0.85)
            c.line(s * math.cos(a), s * math.sin(a), s * math.cos(b), s * math.sin(b))
        c.restoreState()
    d.depois.append(f)


# ===================================================================== enfeites da ampliação (dez/2026)
def _heart_fn(e):
    """coração centrado em (0,0), ponta em (0,-14e)"""
    def fn(p):
        ox, oy = -17 * e, 15 * e
        p.moveTo(ox + 17 * e, oy - 29 * e)
        for g in _CORACAO[1:]: p.curveTo(ox + g[0] * e, oy - g[1] * e, ox + g[2] * e, oy - g[3] * e, ox + g[4] * e, oy - g[5] * e)
        p.close()
    return fn


def _rosto(d, s, olho, y=0.08, dx=0.26, boca=True, bochecha="#F4A6A6"):
    def f(c):
        c.saveState(); c.setFillColor(H(bochecha))
        for lado in (-1, 1): c.ellipse(lado * (dx + 0.2) * s - 0.11 * s, (y - 0.2) * s, lado * (dx + 0.2) * s + 0.11 * s, (y - 0.06) * s, fill=1, stroke=0)
        c.setFillColor(olho)
        for lado in (-1, 1): c.circle(lado * dx * s, y * s, 0.065 * s, fill=1, stroke=0)
        c.setFillColor(white)
        for lado in (-1, 1): c.circle(lado * dx * s + 0.02 * s, (y + 0.025) * s, 0.02 * s, fill=1, stroke=0)
        if boca:
            c.setStrokeColor(olho); c.setLineWidth(max(0.5, 0.04 * s)); c.setLineCap(1)
            c.arc(-0.1 * s, (y - 0.3) * s, 0, (y - 0.18) * s, 200, 140); c.arc(0, (y - 0.3) * s, 0.1 * s, (y - 0.18) * s, 200, 140)
        c.restoreState()
    d.depois.append(f)


def ursinho(d, s, k):
    pelo = k.natural("#C8956A"); claro = clarear(pelo, 0.45)
    for lado in (-1, 1): d.circulo(lado * 0.56 * s, 0.52 * s, 0.27 * s, pelo)
    for lado in (-1, 1): d.circulo(lado * 0.56 * s, 0.52 * s, 0.14 * s, claro)
    d.circulo(0, 0, 0.72 * s, pelo)
    d.elipse(0, -0.24 * s, 0.3 * s, 0.22 * s, claro)
    olho = k.escuro()
    def focinho(c):
        c.saveState(); c.setFillColor(olho); c.ellipse(-0.09 * s, -0.17 * s, 0.09 * s, -0.05 * s, fill=1, stroke=0); c.restoreState()
    d.depois.append(focinho)
    _rosto(d, s, olho, y=0.12, dx=0.28)


def coelhinho(d, s, k):
    pelo = clarear(k.livre(0), 0.45); dentro = escurecer(k.livre(0), 0.05)
    for lado in (-1, 1): d.elipse(lado * 0.24 * s, 0.55 * s, 0.17 * s, 0.42 * s, pelo, -lado * 10)
    for lado in (-1, 1): d.elipse(lado * 0.24 * s, 0.55 * s, 0.08 * s, 0.3 * s, dentro, -lado * 10)
    d.elipse(0, -0.15 * s, 0.62 * s, 0.52 * s, pelo)
    olho = k.escuro()
    def nariz(c):
        c.saveState(); c.setFillColor(dentro); c.ellipse(-0.07 * s, -0.24 * s, 0.07 * s, -0.14 * s, fill=1, stroke=0); c.restoreState()
    d.depois.append(nariz)
    _rosto(d, s, olho, y=-0.04, dx=0.26)


def morango(d, s, k):
    fruta = k.natural("#E0485A"); folha_ = k.natural("#6FAE5B"); semente = clarear(k.natural("#F3D77A"), 0.2)
    def corpo(p):
        p.moveTo(0, -0.88 * s); p.curveTo(-0.55 * s, -0.55 * s, -0.78 * s, 0.25 * s, -0.42 * s, 0.46 * s)
        p.curveTo(-0.15 * s, 0.6 * s, 0.15 * s, 0.6 * s, 0.42 * s, 0.46 * s); p.curveTo(0.78 * s, 0.25 * s, 0.55 * s, -0.55 * s, 0, -0.88 * s); p.close()
    d.caminho(corpo, fruta)
    for ang in (115, 65, -65, -115, 180):
        d.caminho(_folha_path(0.36 * s, 0.13 * s), folha_, 0, 0.5 * s, ang)
    d.traco([(0, 0.5 * s), (0.05 * s, 0.85 * s)], folha_, max(0.8, 0.08 * s))
    def sementes(c):
        c.saveState(); c.setFillColor(semente)
        for x, y in ((-0.3, 0.1), (0, 0.15), (0.3, 0.1), (-0.18, -0.2), (0.18, -0.2), (0, -0.48), (-0.4, -0.12), (0.4, -0.12)):
            c.ellipse(x * s - 0.035 * s, y * s - 0.055 * s, x * s + 0.035 * s, y * s + 0.055 * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(sementes)


def _laco_formas(d, s, cor, ox=0, oy=0, k=1.0):
    s *= k; esc = escurecer(cor, 0.12)
    for lado in (-1, 1):
        def rabo(p, l=lado):
            p.moveTo(l * 0.06 * s, -0.05 * s); p.lineTo(l * 0.42 * s, -0.82 * s); p.lineTo(l * 0.3 * s, -0.7 * s)
            p.lineTo(l * 0.18 * s, -0.84 * s); p.lineTo(-l * 0.02 * s, -0.1 * s); p.close()
        d.caminho(rabo, esc, ox, oy)
    for lado in (-1, 1):
        def alca(p, l=lado):
            p.moveTo(0, 0); p.curveTo(l * 0.3 * s, 0.6 * s, l * 0.98 * s, 0.52 * s, l * 0.88 * s, 0)
            p.curveTo(l * 0.98 * s, -0.52 * s, l * 0.3 * s, -0.6 * s, 0, 0); p.close()
        d.caminho(alca, cor, ox, oy)
    d.ret(ox - 0.16 * s, oy - 0.18 * s, 0.32 * s, 0.36 * s, 0.1 * s, esc)


def laco(d, s, k):
    cor = k.livre(0); _laco_formas(d, s, cor)
    dobra = escurecer(cor, 0.2); lw = max(0.5, 0.04 * s)
    for lado in (-1, 1): d.depois.append(_linha(dobra, lw, (lado * 0.25 * s, 0.12 * s), (lado * 0.55 * s, 0.2 * s), (lado * 0.6 * s, 0.05 * s), (lado * 0.62 * s, -0.02 * s), curva=True))


def vela(d, s, k):
    cera = k.livre(0); chama = k.natural("#F6B53C")
    d.elipse(0, -0.86 * s, 0.46 * s, 0.1 * s, k.livre(2))
    d.ret(-0.25 * s, -0.86 * s, 0.5 * s, 1.05 * s, 0.08 * s, cera)
    d.elipse(0, 0.19 * s, 0.25 * s, 0.07 * s, clarear(cera, 0.3))
    def gota_(p):
        p.moveTo(0, 0.88 * s); p.curveTo(0.22 * s, 0.58 * s, 0.2 * s, 0.32 * s, 0, 0.3 * s); p.curveTo(-0.2 * s, 0.32 * s, -0.22 * s, 0.58 * s, 0, 0.88 * s); p.close()
    d.caminho(gota_, chama)
    def miolo(c):
        c.saveState(); c.setFillColor(H("#FCE9A6")); c.ellipse(-0.07 * s, 0.34 * s, 0.07 * s, 0.56 * s, fill=1, stroke=0); c.restoreState()
    d.depois.append(miolo)
    d.depois.append(_linha(k.escuro(), max(0.5, 0.04 * s), (0, 0.2 * s), (0, 0.33 * s)))


def notas(d, s, k):
    cor = escurecer(k.livre(0), 0.25)
    d.elipse(-0.42 * s, -0.58 * s, 0.24 * s, 0.17 * s, cor, 20)
    d.elipse(0.36 * s, -0.42 * s, 0.24 * s, 0.17 * s, cor, 20)
    d.ret(-0.24 * s, -0.58 * s, 0.09 * s, 1.18 * s, 0.03 * s, cor)
    d.ret(0.54 * s, -0.42 * s, 0.09 * s, 1.1 * s, 0.03 * s, cor)
    def viga(p):
        p.moveTo(-0.24 * s, 0.6 * s); p.lineTo(0.63 * s, 0.76 * s); p.lineTo(0.63 * s, 0.54 * s); p.lineTo(-0.24 * s, 0.38 * s); p.close()
    d.caminho(viga, cor)


def fones(d, s, k):
    cor = k.livre(0); almofada = clarear(cor, 0.45)
    y0, ro, ri = -0.1 * s, 0.78 * s, 0.64 * s
    def arco_(p):
        p.moveTo(-ro, y0); p.arcTo(-ro, y0 - ro, ro, y0 + ro, 180, -180); p.lineTo(ri, y0); p.arcTo(-ri, y0 - ri, ri, y0 + ri, 0, 180); p.close()
    d.caminho(arco_, escurecer(cor, 0.1))
    for lado in (-1, 1):
        d.ret(lado * 0.72 * s - 0.2 * s, -0.62 * s, 0.4 * s, 0.66 * s, 0.16 * s, cor)
        d.ret(lado * 0.72 * s + (0.0 if lado < 0 else -0.14 * s), -0.54 * s, 0.14 * s, 0.5 * s, 0.07 * s, almofada)


def camera(d, s, k):
    cor = k.livre(0); lente = k.escuro()
    d.ret(-0.45 * s, 0.32 * s, 0.45 * s, 0.26 * s, 0.08 * s, escurecer(cor, 0.1))
    d.ret(-0.88 * s, -0.58 * s, 1.76 * s, 1.04 * s, 0.2 * s, cor)
    d.ret(-0.88 * s, -0.2 * s, 1.76 * s, 0.22 * s, 0, clarear(cor, 0.35))
    d.circulo(0, -0.07 * s, 0.4 * s, lente)
    d.circulo(0, -0.07 * s, 0.26 * s, clarear(lente, 0.4))
    d.ret(0.48 * s, 0.2 * s, 0.24 * s, 0.14 * s, 0.04 * s, H("#FCE9A6"))
    def brilho_(c):
        c.saveState(); c.setFillColor(white); c.setFillAlpha(0.8); c.circle(-0.09 * s, 0.03 * s, 0.07 * s, fill=1, stroke=0); c.restoreState()
    d.depois.append(brilho_)


def aviao(d, s, k):
    corpo = clarear(k.livre(1), 0.35); asa = k.livre(0); ang = -40
    def asas(p):
        p.moveTo(-0.1 * s, 0.18 * s); p.lineTo(-0.95 * s, -0.12 * s); p.lineTo(-0.95 * s, -0.3 * s); p.lineTo(-0.1 * s, -0.12 * s)
        p.lineTo(0.1 * s, -0.12 * s); p.lineTo(0.95 * s, -0.3 * s); p.lineTo(0.95 * s, -0.12 * s); p.lineTo(0.1 * s, 0.18 * s); p.close()
    def cauda(p):
        p.moveTo(-0.08 * s, -0.55 * s); p.lineTo(-0.4 * s, -0.78 * s); p.lineTo(-0.4 * s, -0.9 * s); p.lineTo(0.4 * s, -0.9 * s); p.lineTo(0.4 * s, -0.78 * s); p.lineTo(0.08 * s, -0.55 * s); p.close()
    def fuselagem(p): p.roundRect(-0.14 * s, -0.92 * s, 0.28 * s, 1.84 * s, 0.14 * s)
    d.caminho(asas, asa, ang=ang); d.caminho(cauda, asa, ang=ang); d.caminho(fuselagem, corpo, ang=ang)
    def janelas(c):
        c.saveState(); c.rotate(ang); c.setFillColor(escurecer(asa, 0.2))
        for y in (0.55, 0.38, 0.21): c.circle(0, y * s, 0.045 * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(janelas)


def mala(d, s, k):
    cor = k.livre(0); faixa = escurecer(cor, 0.15)
    def alca(p):
        p.roundRect(-0.28 * s, 0.38 * s, 0.56 * s, 0.36 * s, 0.12 * s); p.roundRect(-0.16 * s, 0.38 * s, 0.32 * s, 0.22 * s, 0.06 * s)
    d.caminho(alca, faixa, par_impar=True)
    for x in (-0.48, 0.48): d.circulo(x * s, -0.78 * s, 0.09 * s, k.sobre_fundo())
    d.ret(-0.78 * s, -0.72 * s, 1.56 * s, 1.16 * s, 0.14 * s, cor)
    for x in (-0.48, 0.36): d.ret(x * s, -0.72 * s, 0.12 * s, 1.16 * s, 0, faixa)
    d.circulo(0.05 * s, -0.05 * s, 0.17 * s, k.livre(2))
    d.ret(-0.62 * s, 0.12 * s, 0.3 * s, 0.18 * s, 0.05 * s, k.livre(3))


def onda(d, s, k):
    mar = k.natural("#5FA8D3"); espuma = clarear(mar, 0.55)
    def agua(p):
        p.moveTo(-0.95 * s, -0.65 * s); p.lineTo(-0.95 * s, 0.0); p.curveTo(-0.6 * s, 0.62 * s, 0.1 * s, 0.78 * s, 0.42 * s, 0.36 * s)
        p.curveTo(0.22 * s, 0.46 * s, -0.04 * s, 0.26 * s, 0.12 * s, 0.05 * s); p.curveTo(0.36 * s, -0.12 * s, 0.7 * s, 0.0, 0.95 * s, 0.14 * s)
        p.lineTo(0.95 * s, -0.65 * s); p.close()
    d.caminho(agua, mar)
    def faixa(p):
        p.moveTo(-0.95 * s, -0.65 * s); p.lineTo(-0.95 * s, -0.32 * s); p.curveTo(-0.5 * s, -0.12 * s, 0.4 * s, -0.42 * s, 0.95 * s, -0.22 * s); p.lineTo(0.95 * s, -0.65 * s); p.close()
    d.caminho(faixa, escurecer(mar, 0.12))
    d.depois.append(_linha(espuma, max(0.7, 0.07 * s), (-0.7 * s, 0.12 * s), (-0.45 * s, 0.5 * s), (0.0, 0.6 * s), (0.25 * s, 0.42 * s), curva=True))
    def bolhas(c):
        c.saveState(); c.setFillColor(espuma)
        for x, y, r in ((0.55, 0.32, 0.06), (0.7, 0.45, 0.04), (0.42, 0.55, 0.035)): c.circle(x * s, y * s, r * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(bolhas)


def montanha(d, s, k):
    pedra = k.natural("#8FA6B8"); neve = H("#FFFFFF")
    def atras(p): p.moveTo(-0.1 * s, -0.66 * s); p.lineTo(0.48 * s, 0.5 * s); p.lineTo(1.0 * s, -0.66 * s); p.close()
    def frente(p): p.moveTo(-0.98 * s, -0.66 * s); p.lineTo(-0.25 * s, 0.78 * s); p.lineTo(0.48 * s, -0.66 * s); p.close()
    d.caminho(atras, clarear(pedra, 0.3)); d.caminho(frente, pedra)
    def topo(p):
        p.moveTo(-0.46 * s, 0.37 * s); p.lineTo(-0.25 * s, 0.78 * s); p.lineTo(-0.04 * s, 0.37 * s)
        p.lineTo(-0.14 * s, 0.44 * s); p.lineTo(-0.25 * s, 0.34 * s); p.lineTo(-0.36 * s, 0.44 * s); p.close()
    d.caminho(topo, neve)
    def topo2(p):
        p.moveTo(0.33 * s, 0.2 * s); p.lineTo(0.48 * s, 0.5 * s); p.lineTo(0.63 * s, 0.2 * s); p.lineTo(0.55 * s, 0.25 * s); p.lineTo(0.48 * s, 0.18 * s); p.lineTo(0.41 * s, 0.25 * s); p.close()
    d.caminho(topo2, neve)


def cacto(d, s, k):
    verde = k.natural("#7FB069"); vaso = k.natural("#D9825B")
    d.ret(-0.62 * s, -0.1 * s, 0.28 * s, 0.6 * s, 0.14 * s, verde)
    d.ret(-0.62 * s, -0.1 * s, 0.5 * s, 0.26 * s, 0.13 * s, verde)
    d.ret(0.34 * s, 0.1 * s, 0.28 * s, 0.55 * s, 0.14 * s, verde)
    d.ret(0.12 * s, 0.1 * s, 0.5 * s, 0.26 * s, 0.13 * s, verde)
    d.ret(-0.22 * s, -0.6 * s, 0.44 * s, 1.42 * s, 0.22 * s, verde)
    d.circulo(0, 0.84 * s, 0.1 * s, k.livre(0))
    def vaso_fn(p): p.moveTo(-0.38 * s, -0.95 * s); p.lineTo(0.38 * s, -0.95 * s); p.lineTo(0.47 * s, -0.5 * s); p.lineTo(-0.47 * s, -0.5 * s); p.close()
    d.caminho(vaso_fn, vaso)
    d.ret(-0.54 * s, -0.56 * s, 1.08 * s, 0.17 * s, 0.05 * s, escurecer(vaso, 0.08))
    espinho = clarear(verde, 0.5); lw = max(0.5, 0.035 * s)
    for x, y in ((-0.1, 0.5), (0.1, 0.2), (-0.1, -0.1), (0.1, -0.35), (-0.48, 0.3), (0.48, 0.45)):
        d.depois.append(_linha(espinho, lw, ((x - 0.04) * s, y * s), ((x + 0.04) * s, (y + 0.05) * s)))


def tulipa(d, s, k):
    flor_ = k.livre(0); verde = k.natural("#6FAE5B")
    d.traco([(0, -0.95 * s), (0, 0.1 * s)], verde, max(0.8, 0.08 * s))
    d.caminho(_folha_path(0.8 * s, 0.22 * s), verde, 0, -0.9 * s, 30)
    d.caminho(_folha_path(0.7 * s, 0.2 * s), verde, 0, -0.9 * s, -35)
    def copa(p):
        p.moveTo(-0.36 * s, 0.78 * s); p.lineTo(-0.18 * s, 0.52 * s); p.lineTo(0, 0.84 * s); p.lineTo(0.18 * s, 0.52 * s); p.lineTo(0.36 * s, 0.78 * s)
        p.curveTo(0.44 * s, 0.25 * s, 0.26 * s, 0.02 * s, 0, 0.02 * s); p.curveTo(-0.26 * s, 0.02 * s, -0.44 * s, 0.25 * s, -0.36 * s, 0.78 * s); p.close()
    d.caminho(copa, flor_)
    d.depois.append(_linha(escurecer(flor_, 0.15), max(0.5, 0.04 * s), (0, 0.1 * s), (0, 0.62 * s)))


def rosa(d, s, k):
    cor = k.livre(0); verde = k.natural("#6FAE5B")
    d.caminho(_folha_path(0.6 * s, 0.22 * s), verde, -0.3 * s, -0.45 * s, 120)
    d.caminho(_folha_path(0.6 * s, 0.22 * s), verde, 0.3 * s, -0.45 * s, -120)
    d.circulo(0, 0, 0.62 * s, escurecer(cor, 0.06))
    for j in range(6):
        x, y = _rot(0, 0.4 * s, 60 * j + 15); d.circulo(x, y, 0.3 * s, cor)
    d.circulo(0, 0, 0.36 * s, clarear(cor, 0.12))
    esp = escurecer(cor, 0.25); lw = max(0.6, 0.05 * s)
    def espiral(c):
        c.saveState(); c.setStrokeColor(esp); c.setLineWidth(lw); c.setLineCap(1)
        p = c.beginPath(); n = 40
        for j in range(n + 1):
            a = math.radians(j * 22); r = 0.04 * s + 0.26 * s * j / n
            (p.moveTo if j == 0 else p.lineTo)(r * math.cos(a), r * math.sin(a))
        c.drawPath(p, fill=0, stroke=1); c.restoreState()
    d.depois.append(espiral)


def margarida(d, s, k):
    petala = clarear(k.livre(1), 0.35); miolo = k.natural("#F2C230")
    for j in range(12):
        a = 360 * j / 12; x, y = _rot(0.5 * s, 0, a); d.elipse(x, y, 0.34 * s, 0.12 * s, petala, a)
    d.circulo(0, 0, 0.24 * s, miolo)


def cerejeira(d, s, k):
    cor = k.natural("#F6B8C8"); centro = escurecer(cor, 0.25)
    def petala(p):
        p.moveTo(0, 0); p.curveTo(0.3 * s, 0.15 * s, 0.34 * s, 0.6 * s, 0.13 * s, 0.82 * s); p.lineTo(0, 0.72 * s)
        p.lineTo(-0.13 * s, 0.82 * s); p.curveTo(-0.34 * s, 0.6 * s, -0.3 * s, 0.15 * s, 0, 0); p.close()
    for j in range(5): d.caminho(petala, cor, ang=72 * j)
    d.circulo(0, 0, 0.14 * s, centro)
    def estames(c):
        c.saveState(); c.setStrokeColor(centro); c.setFillColor(centro); c.setLineWidth(max(0.5, 0.03 * s))
        for j in range(5):
            x, y = _rot(0, 0.32 * s, 72 * j + 36); c.line(0, 0, x, y); c.circle(x, y, 0.04 * s, fill=1, stroke=0)
        c.restoreState()
    d.depois.append(estames)


def arco(d, s, k):
    """arco (tiara) de cabelo com lacinho"""
    cor = k.livre(0); y0, ro, ri = -0.4 * s, 0.82 * s, 0.68 * s
    def faixa(p):
        p.moveTo(-ro, y0); p.arcTo(-ro, y0 - ro, ro, y0 + ro, 180, -180); p.lineTo(ri, y0); p.arcTo(-ri, y0 - ri, ri, y0 + ri, 0, 180); p.close()
    d.caminho(faixa, cor)
    for lado in (-1, 1): d.circulo(lado * 0.75 * s, y0, 0.07 * s, cor)
    _laco_formas(d, s, k.livre(2), 0.3 * s, 0.32 * s, 0.42)


def estetoscopio(d, s, k):
    tubo = k.livre(0); metal = k.natural("#B9C2CC"); lw = max(1.2, 0.1 * s)
    d.traco([(-0.42 * s, 0.82 * s), (-0.42 * s, 0.3 * s), (-0.2 * s, 0.1 * s), (0, 0.1 * s)], tubo, lw, curva=True)
    d.traco([(0.42 * s, 0.82 * s), (0.42 * s, 0.3 * s), (0.2 * s, 0.1 * s), (0, 0.1 * s)], tubo, lw, curva=True)
    d.traco([(0, 0.1 * s), (0, -0.35 * s), (0.1 * s, -0.75 * s), (0.45 * s, -0.75 * s), (0.62 * s, -0.75 * s), (0.62 * s, -0.55 * s), (0.62 * s, -0.42 * s)], tubo, lw, curva=True)
    for lado in (-1, 1): d.circulo(lado * 0.42 * s, 0.86 * s, 0.09 * s, k.sobre_fundo())
    d.circulo(0.62 * s, -0.36 * s, 0.24 * s, metal)
    d.circulo(0.62 * s, -0.36 * s, 0.14 * s, clarear(metal, 0.45))


def seringa(d, s, k):
    """seringa fofa (área da saúde), sem nada de sangue"""
    vidro = clarear(k.livre(4), 0.55); liquido = k.livre(0); cinza = k.natural("#B9C2CC"); ang = 35
    for fn, cor in (
        (lambda p: p.rect(-0.98 * s, -0.22 * s, 0.09 * s, 0.44 * s), cinza),
        (lambda p: p.rect(-0.92 * s, -0.05 * s, 0.36 * s, 0.1 * s), cinza),
        (lambda p: p.rect(-0.62 * s, -0.28 * s, 0.07 * s, 0.56 * s), cinza),
        (lambda p: p.roundRect(-0.56 * s, -0.17 * s, 1.0 * s, 0.34 * s, 0.05 * s), vidro),
        (lambda p: p.rect(-0.1 * s, -0.12 * s, 0.52 * s, 0.24 * s), liquido),
        (lambda p: p.rect(0.44 * s, -0.08 * s, 0.14 * s, 0.16 * s), cinza),
    ): d.caminho(fn, cor, ang=ang)
    d.traco([(0.58 * s, 0), (0.96 * s, 0)], cinza, max(0.6, 0.04 * s), ang=ang)
    def marcas(c):
        c.saveState(); c.rotate(ang); c.setStrokeColor(escurecer(vidro, 0.3)); c.setLineWidth(max(0.4, 0.03 * s))
        for x in (-0.4, -0.25, -0.1, 0.05, 0.2): c.line(x * s, 0.17 * s, x * s, 0.06 * s)
        c.restoreState()
    d.depois.append(marcas)


def balanca(d, s, k):
    ouro = k.natural("#D4A84B"); esc = escurecer(ouro, 0.2); lw = max(0.5, 0.035 * s)
    for lado in (-1, 1):
        d.antes.append(_linha(esc, lw, (lado * 0.72 * s, 0.52 * s), (lado * 0.38 * s, -0.12 * s)))
        d.antes.append(_linha(esc, lw, (lado * 0.72 * s, 0.52 * s), (lado * 1.0 * s, -0.12 * s)))
    d.ret(-0.42 * s, -0.88 * s, 0.84 * s, 0.15 * s, 0.05 * s, ouro)
    d.ret(-0.05 * s, -0.75 * s, 0.1 * s, 1.35 * s, 0.03 * s, ouro)
    d.ret(-0.78 * s, 0.48 * s, 1.56 * s, 0.09 * s, 0.04 * s, ouro)
    d.circulo(0, 0.68 * s, 0.09 * s, ouro)
    for lado in (-1, 1):
        cx = lado * 0.69 * s
        def prato(p, cx=cx):
            p.moveTo(cx - 0.32 * s, -0.12 * s); p.arcTo(cx - 0.32 * s, -0.44 * s, cx + 0.32 * s, 0.2 * s, 180, 180); p.close()  # meia-tigela
        d.caminho(prato, ouro)


def lapis(d, s, k):
    corpo = k.livre(0); ang = 35
    for fn, cor in (
        (lambda p: p.roundRect(-1.0 * s, -0.15 * s, 0.2 * s, 0.3 * s, 0.07 * s), k.natural("#F4A6B8")),
        (lambda p: p.rect(-0.84 * s, -0.15 * s, 0.17 * s, 0.3 * s), k.natural("#C9CED6")),
        (lambda p: p.rect(-0.68 * s, -0.15 * s, 1.14 * s, 0.3 * s), corpo),
        (lambda p: (p.moveTo(0.45 * s, -0.15 * s), p.lineTo(0.88 * s, 0), p.lineTo(0.45 * s, 0.15 * s), p.close()), H("#F2D2A2")),
        (lambda p: (p.moveTo(0.74 * s, -0.05 * s), p.lineTo(0.88 * s, 0), p.lineTo(0.74 * s, 0.05 * s), p.close()), k.escuro()),
    ): d.caminho(fn, cor, ang=ang)
    def faixa(c):
        c.saveState(); c.rotate(ang); c.setFillColor(clarear(corpo, 0.3)); c.rect(-0.68 * s, -0.03 * s, 1.13 * s, 0.06 * s, fill=1, stroke=0); c.restoreState()
    d.depois.append(faixa)


def regua(d, s, k):
    cor = k.livre(1); ang = -20
    d.caminho(lambda p: p.roundRect(-0.95 * s, -0.24 * s, 1.9 * s, 0.48 * s, 0.07 * s), cor, ang=ang)
    def marcas(c):
        c.saveState(); c.rotate(ang); c.setStrokeColor(escurecer(cor, 0.4)); c.setLineWidth(max(0.4, 0.03 * s))
        for j in range(17):
            x = -0.8 * s + j * 0.1 * s; L = 0.2 if j % 4 == 0 else (0.13 if j % 2 == 0 else 0.08)
            c.line(x, 0.24 * s, x, (0.24 - L) * s)
        c.restoreState()
    d.depois.append(marcas)


def maca(d, s, k):
    fruta = k.natural("#E0485A"); verde = k.natural("#6FAE5B"); cabo = k.natural("#7A5236")
    d.caminho(lambda p: p.roundRect(-0.04 * s, 0.35 * s, 0.08 * s, 0.32 * s, 0.03 * s), cabo, ang=-10)
    def corpo(p):
        p.moveTo(0, 0.42 * s); p.curveTo(-0.35 * s, 0.62 * s, -0.85 * s, 0.45 * s, -0.8 * s, -0.1 * s)
        p.curveTo(-0.75 * s, -0.65 * s, -0.35 * s, -0.92 * s, 0, -0.72 * s); p.curveTo(0.35 * s, -0.92 * s, 0.75 * s, -0.65 * s, 0.8 * s, -0.1 * s)
        p.curveTo(0.85 * s, 0.45 * s, 0.35 * s, 0.62 * s, 0, 0.42 * s); p.close()
    d.caminho(corpo, fruta)
    d.caminho(_folha_path(0.45 * s, 0.16 * s), verde, 0.04 * s, 0.55 * s, -65)
    def brilho_(c):
        c.saveState(); c.setFillColor(white); c.setFillAlpha(0.6); c.ellipse(-0.55 * s, -0.05 * s, -0.4 * s, 0.25 * s, fill=1, stroke=0); c.restoreState()
    d.depois.append(brilho_)


def cha(d, s, k):
    xicara = k.livre(0); bebida = k.natural("#C98A4B")
    d.elipse(-0.075 * s, -0.66 * s, 0.85 * s, 0.13 * s, k.livre(2))
    def alca(p): p.circle(0, 0, 0.22 * s); p.circle(0, 0, 0.11 * s)
    d.caminho(alca, xicara, 0.56 * s, -0.05 * s, par_impar=True)
    def copo(p):
        p.moveTo(-0.7 * s, 0.25 * s); p.lineTo(0.55 * s, 0.25 * s); p.curveTo(0.55 * s, -0.42 * s, 0.25 * s, -0.62 * s, -0.075 * s, -0.62 * s)
        p.curveTo(-0.4 * s, -0.62 * s, -0.7 * s, -0.42 * s, -0.7 * s, 0.25 * s); p.close()
    d.caminho(copo, xicara)
    d.elipse(-0.075 * s, 0.25 * s, 0.6 * s, 0.08 * s, bebida)
    fio = clarear(k.escuro(), 0.4)
    d.depois.append(_linha(fio, max(0.5, 0.03 * s), (0.25 * s, 0.25 * s), (0.42 * s, -0.1 * s)))
    def etiqueta(c):
        c.saveState(); c.setFillColor(k.livre(1)); c.roundRect(0.34 * s, -0.3 * s, 0.18 * s, 0.22 * s, 0.03 * s, fill=1, stroke=0); c.restoreState()
    d.depois.append(etiqueta)
    vapor = clarear(k.escuro(), 0.45); lw = max(0.6, 0.06 * s)
    for x in (-0.3, 0.0):
        d.depois.append(_linha(vapor, lw, (x * s, 0.4 * s), ((x - 0.1) * s, 0.55 * s), ((x + 0.12) * s, 0.65 * s), (x * s, 0.85 * s), curva=True))


def donut(d, s, k):
    massa = k.natural("#E3B07B"); cobertura = k.livre(0)
    def anel(p): p.circle(0, 0, 0.82 * s); p.circle(0, 0, 0.22 * s)
    d.caminho(anel, massa, par_impar=True)
    def glace(p):
        n = 48
        for j in range(n + 1):
            a = math.radians(360 * j / n); r = 0.68 * s + 0.05 * s * math.sin(a * 7)
            (p.moveTo if j == 0 else p.lineTo)(r * math.cos(a), r * math.sin(a))
        p.close(); p.circle(0, 0, 0.3 * s)
    d.caminho(glace, cobertura, par_impar=True)
    cores = [k.livre(1), k.livre(2), k.livre(3), H("#FFFFFF")]
    def granulado(c):
        c.saveState()
        for j, (r, a, g) in enumerate(((0.5, 20, 30), (0.45, 75, -20), (0.55, 130, 60), (0.48, 190, 10), (0.52, 240, -45), (0.47, 300, 80), (0.42, 340, -10), (0.58, 100, 15))):
            x, y = _rot(r * s, 0, a); c.saveState(); c.translate(x, y); c.rotate(g); c.setFillColor(cores[j % len(cores)])
            c.roundRect(-0.07 * s, -0.025 * s, 0.14 * s, 0.05 * s, 0.025 * s, fill=1, stroke=0); c.restoreState()
        c.restoreState()
    d.depois.append(granulado)


def sorvete(d, s, k):
    casquinha = k.natural("#E3B07B"); bola = k.livre(0)
    def cone(p): p.moveTo(-0.4 * s, -0.05 * s); p.lineTo(0.4 * s, -0.05 * s); p.lineTo(0, -0.95 * s); p.close()
    d.caminho(cone, casquinha)
    d.circulo(0, 0.28 * s, 0.44 * s, bola)
    def pingos(p):
        p.moveTo(-0.46 * s, 0.05 * s); p.curveTo(-0.46 * s, -0.12 * s, -0.3 * s, -0.12 * s, -0.28 * s, 0.0)
        p.curveTo(-0.24 * s, -0.25 * s, -0.08 * s, -0.25 * s, -0.06 * s, -0.02 * s); p.curveTo(0.0, -0.14 * s, 0.18 * s, -0.14 * s, 0.2 * s, -0.02 * s)
        p.curveTo(0.24 * s, -0.2 * s, 0.44 * s, -0.16 * s, 0.46 * s, 0.05 * s); p.lineTo(0.46 * s, 0.2 * s); p.lineTo(-0.46 * s, 0.2 * s); p.close()
    d.caminho(pingos, bola)
    d.circulo(0.08 * s, 0.76 * s, 0.11 * s, k.natural("#E0485A"))
    grade_ = escurecer(casquinha, 0.2); lw = max(0.5, 0.035 * s)
    for j in (-0.2, 0.0, 0.2):
        d.depois.append(_linha(grade_, lw, ((j - 0.2) * s, -0.1 * s), ((j + 0.15) * s, -0.6 * s)))
        d.depois.append(_linha(grade_, lw, ((j + 0.2) * s, -0.1 * s), ((j - 0.15) * s, -0.6 * s)))


def planeta(d, s, k):
    corpo = k.livre(0); anel = k.livre(2); ang = -18
    def anel_todo(p):
        p.ellipse(-0.98 * s, -0.3 * s, 1.96 * s, 0.6 * s); p.ellipse(-0.74 * s, -0.17 * s, 1.48 * s, 0.34 * s)
    d.caminho(anel_todo, anel, ang=ang, par_impar=True)
    d.circulo(0, 0, 0.52 * s, corpo)
    def anel_frente(p):
        p.moveTo(-0.98 * s, 0); p.arcTo(-0.98 * s, -0.3 * s, 0.98 * s, 0.3 * s, 180, 180); p.lineTo(0.74 * s, 0)
        p.arcTo(-0.74 * s, -0.17 * s, 0.74 * s, 0.17 * s, 0, -180); p.close()
    d.caminho(anel_frente, anel, ang=ang)
    def listras(c):
        c.saveState(); c.setStrokeColor(clarear(corpo, 0.35)); c.setLineWidth(max(0.6, 0.06 * s)); c.setLineCap(1)
        c.line(-0.3 * s, 0.38 * s, 0.3 * s, 0.42 * s); c.line(-0.42 * s, 0.24 * s, -0.05 * s, 0.27 * s); c.restoreState()
    d.depois.append(listras)


def cometa(d, s, k):
    cor = k.livre(0)
    def cauda(p):
        p.moveTo(0.22 * s, 0.6 * s); p.curveTo(-0.2 * s, 0.35 * s, -0.55 * s, -0.1 * s, -0.92 * s, -0.78 * s)
        p.curveTo(-0.4 * s, -0.3 * s, 0.0, 0.05 * s, 0.6 * s, 0.2 * s); p.close()
    d.caminho(cauda, clarear(cor, 0.3))
    def cauda2(p):
        p.moveTo(0.3 * s, 0.48 * s); p.curveTo(-0.05 * s, 0.25 * s, -0.3 * s, -0.05 * s, -0.55 * s, -0.5 * s)
        p.curveTo(-0.2 * s, -0.15 * s, 0.1 * s, 0.12 * s, 0.5 * s, 0.3 * s); p.close()
    d.caminho(cauda2, clarear(cor, 0.1))
    def est(p):
        for j in range(10):
            a = math.radians(90 + j * 36); r = 0.38 * s if j % 2 == 0 else 0.18 * s
            (p.moveTo if j == 0 else p.lineTo)(0.42 * s + r * math.cos(a), 0.42 * s + r * math.sin(a))
        p.close()
    d.caminho(est, cor)


def trevo(d, s, k):
    verde = k.natural("#6FAE5B"); e = 0.03 * s
    d.traco([(0, 0), (0.15 * s, -0.4 * s), (0.25 * s, -0.7 * s), (0.45 * s, -0.95 * s)], escurecer(verde, 0.1), max(0.8, 0.08 * s), curva=True)
    for a in (45, 135, 225, 315):
        x, y = 0.42 * s * math.cos(math.radians(a)), 0.42 * s * math.sin(math.radians(a))
        d.caminho(_heart_fn(e), verde, x, y, a - 90)
    nerv = clarear(verde, 0.35); lw = max(0.5, 0.035 * s)
    for a in (45, 135, 225, 315):
        x, y = 0.5 * s * math.cos(math.radians(a)), 0.5 * s * math.sin(math.radians(a))
        d.depois.append(_linha(nerv, lw, (0, 0), (x, y)))


def gota(d, s, k):
    agua = k.natural("#7CC4E8")
    def fn(p):
        p.moveTo(0, 0.92 * s); p.curveTo(0.15 * s, 0.56 * s, 0.62 * s, 0.16 * s, 0.62 * s, -0.25 * s)
        p.curveTo(0.62 * s, -0.63 * s, 0.31 * s, -0.86 * s, 0, -0.86 * s); p.curveTo(-0.31 * s, -0.86 * s, -0.62 * s, -0.63 * s, -0.62 * s, -0.25 * s)
        p.curveTo(-0.62 * s, 0.16 * s, -0.15 * s, 0.56 * s, 0, 0.92 * s); p.close()
    d.caminho(fn, agua)
    d.depois.append(_linha(H("#FFFFFF"), max(0.7, 0.08 * s), (-0.36 * s, -0.12 * s), (-0.38 * s, -0.4 * s), (-0.22 * s, -0.58 * s), (-0.1 * s, -0.6 * s), curva=True))


def cofrinho(d, s, k):
    """porquinho de moeda simples, chapado (pedido do kit: "uns cofrinhos")"""
    corpo = k.livre(0); escuro_ = escurecer(corpo, 0.18); moeda = k.natural("#F2C14E"); olho = k.escuro()
    for x in (-0.42, -0.12, 0.2, 0.48):                                        # perninhas
        d.ret((x - 0.09) * s, -0.72 * s, 0.18 * s, 0.3 * s, 0.07 * s, escuro_)
    d.elipse(0.02 * s, -0.08 * s, 0.86 * s, 0.6 * s, corpo)                   # corpo
    d.caminho(lambda p: (p.moveTo(0.3 * s, 0.4 * s), p.lineTo(0.5 * s, 0.8 * s), p.lineTo(0.62 * s, 0.32 * s), p.close()), escuro_)  # orelha
    d.elipse(0.82 * s, -0.06 * s, 0.17 * s, 0.22 * s, escuro_)                 # focinho
    d.circulo(0.79 * s, 0.0, 0.035 * s, olho); d.circulo(0.86 * s, -0.11 * s, 0.035 * s, olho)
    d.circulo(0.42 * s, 0.16 * s, 0.065 * s, olho)                             # olho
    d.circulo(-0.2 * s, 0.74 * s, 0.2 * s, moeda)                              # moeda entrando
    d.ret(-0.38 * s, 0.47 * s, 0.36 * s, 0.07 * s, 0.035 * s, escurecer(corpo, 0.35))  # fenda da moeda
    d.depois.append(_linha(escurecer(moeda, 0.25), max(0.6, 0.05 * s), (-0.2 * s, 0.64 * s), (-0.2 * s, 0.86 * s)))
    d.depois.append(_linha(escurecer(corpo, 0.3), max(0.6, 0.05 * s), (-0.84 * s, 0.02 * s), (-0.98 * s, 0.12 * s), (-0.94 * s, -0.06 * s), (-1.04 * s, 0.0), curva=True))


# ===================================================================== catálogo
# nome -> (função, rótulo, palavras/frases que levam a ele separadas por vírgula, uso)
# uso: "cliente" pode ser pedido pela cliente; "interno" é só das estéticas
CATALOGO = {
    "nuvem": (nuvem, "nuvem", "nuvem, nuvens, nuvenzinha, céu, nublado", "cliente"),
    "girassol": (girassol, "girassol", "girassol, girassóis", "cliente"),
    "flor": (flor, "flor", "flor, flores, florzinha, floral, jardim, primavera", "cliente"),
    "folha": (folha, "folha", "folha, folhas, folhagem, natureza, eucalipto", "cliente"),
    "estrela": (estrela, "estrela", "estrela, estrelas, estrelinha, estrelinhas, constelação, astro, astros", "cliente"),
    "coracao": (coracao, "coração", "coração, corações, coraçãozinho, amor, love", "cliente"),
    "lua": (lua, "lua", "lua, luas, lunar, noite, luar", "cliente"),
    "borboleta": (borboleta, "borboleta", "borboleta, borboletas", "cliente"),
    "patinha": (patinha, "patinha", "patinha, patinhas, pata, patas, pegada, pegadas", "cliente"),
    "cafe": (cafe, "café", "café, cafezinho, caneca", "cliente"),
    "livro": (livro, "livro", "livro, livros, leitura, ler, biblioteca", "cliente"),
    "planta": (planta, "planta", "planta, plantas, plantinha, plantinhas, vaso, vasinho, suculenta, suculentas", "cliente"),
    "cereja": (cereja, "cereja", "cereja, cerejas", "cliente"),
    "arco_iris": (arco_iris, "arco-íris", "arco-íris, arco íris, arcoíris", "cliente"),
    "concha": (concha, "concha", "concha, conchas", "cliente"),
    "brilho": (brilho, "brilho", "brilho, brilhos, brilhinho, glitter, brilhante", "cliente"),
    "cachorrinho": (cachorrinho, "cachorrinho", "cachorrinho, cachorrinhos, cachorro, cachorros, cão, dog, doguinho", "cliente"),
    "gatinho": (gatinho, "gatinho", "gatinho, gatinhos, gato, gatos, gata, gatas", "cliente"),
    "osso": (osso, "ossinho", "osso, ossinho", "cliente"),
    "ursinho": (ursinho, "ursinho", "ursinho, ursinhos, urso, ursos, ursinho de pelúcia, pelúcia", "cliente"),
    "coelhinho": (coelhinho, "coelhinho", "coelhinho, coelhinhos, coelho, coelhos, coelha", "cliente"),
    "morango": (morango, "morango", "morango, morangos", "cliente"),
    "laco": (laco, "laço", "laço, laços, lacinho, lacinhos, fita, coquette", "cliente"),
    "vela": (vela, "vela", "vela, velas, velinha, velas aromáticas", "cliente"),
    "notas": (notas, "notas musicais", "notas musicais, nota musical, música, músicas, musical", "cliente"),
    "fones": (fones, "fones de ouvido", "fones de ouvido, fone de ouvido, fones, fone, headphone", "cliente"),
    "camera": (camera, "câmera", "câmera, câmeras, câmera fotográfica, fotografia", "cliente"),
    "aviao": (aviao, "avião", "avião, aviões, aviãozinho, viagem, viagens, viajar", "cliente"),
    "mala": (mala, "mala", "mala, malas, mala de viagem, bagagem", "cliente"),
    "onda": (onda, "onda", "onda, ondas, praia, praias, mar, oceano, surf", "cliente"),
    "montanha": (montanha, "montanha", "montanha, montanhas, trilha, trilhas, serra", "cliente"),
    "cacto": (cacto, "cacto", "cacto, cactos, cactus", "cliente"),
    "tulipa": (tulipa, "tulipa", "tulipa, tulipas", "cliente"),
    "rosa": (rosa, "rosa (flor)", "rosa, rosa flor, rosas, flor rosa, roseira", "cliente"),
    "margarida": (margarida, "margarida", "margarida, margaridas", "cliente"),
    "cerejeira": (cerejeira, "flor de cerejeira", "cerejeira, cerejeiras, flor de cerejeira, flores de cerejeira, sakura", "cliente"),
    "arco": (arco, "arco de cabelo", "arco, arco de cabelo, arquinho, tiara, tiaras", "cliente"),
    "estetoscopio": (estetoscopio, "estetoscópio", "estetoscópio, enfermagem, medicina, saúde, área da saúde", "cliente"),
    "seringa": (seringa, "seringa", "seringa, seringas, vacina, vacinas, injeção", "cliente"),
    "balanca": (balanca, "balança da justiça", "balança da justiça, justiça, direito, advocacia, oab", "cliente"),
    "lapis": (lapis, "lápis", "lápis, lapiseira, caneta, canetas, material escolar, escola, estudos", "cliente"),
    "regua": (regua, "régua", "régua, réguas", "cliente"),
    "maca": (maca, "maçã", "maçã, maçãs, maçãzinha", "cliente"),
    "cha": (cha, "xícara de chá", "chá, chazinho, xícara de chá, xícara, xícaras", "cliente"),
    "donut": (donut, "donut", "donut, donuts, rosquinha, rosquinhas", "cliente"),
    "sorvete": (sorvete, "sorvete", "sorvete, sorvetes, sorvetinho, casquinha", "cliente"),
    "planeta": (planeta, "planeta", "planeta, planetas, espaço, universo, galáxia", "cliente"),
    "cometa": (cometa, "cometa", "cometa, cometas, estrela cadente", "cliente"),
    "trevo": (trevo, "trevo", "trevo, trevos, trevo de quatro folhas, sorte", "cliente"),
    "cofrinho": (cofrinho, "cofrinho", "cofrinho, cofrinhos, porquinho, porquinhos, cofre, poupança, poupar, economia, economizar, moeda, moedas, cofrinho de moedas", "cliente"),
    "gota": (gota, "gota", "gota, gotas, gotinha, água, beber água, hidratação, chuva", "cliente"),
    "enso": (enso, "círculo zen", "círculo zen, enso", "interno"),
}
DA_CLIENTE = [n for n, v in CATALOGO.items() if v[3] == "cliente"]


def desenhar(c, nome, cx, cy, s, tema=None, i=0, contorno=None, ang=0):
    if nome.startswith("ia:"):   # desenhado pela IA (experimento): SVG sanitizado, mesmas cores e contorno
        from .enfeite_ia import modelo_de
        from .svg_enfeite import desenhar_svg
        m = modelo_de(nome)
        if m: return desenhar_svg(c, m, cx, cy, s, tema, i, contorno, ang)
        nome = "coracao"
    fn = CATALOGO[nome][0]
    d = _Desenho(); fn(d, s, _Cores(tema, i))
    c.saveState(); c.translate(cx, cy)
    if ang: c.rotate(ang)
    _render(c, d, contorno, max(0.8, s * 0.07))
    c.restoreState()


# ===================================================================== palavra pedida -> enfeite
def _normal(s):
    s = unicodedata.normalize("NFKD", str(s).lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z -]", "", s).strip()


_PALAVRAS = {}
for _n, _v in CATALOGO.items():
    for _p in _v[2].split(","):
        _PALAVRAS[_normal(_p)] = _n


# palavras que não dizem o objeto: "cacto em vaso" -> procura "cacto" e "vaso"
_VAZIAS = {"de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas", "com", "e", "o", "a", "os", "as", "um", "uma",
           "meu", "minha", "meus", "minhas", "pra", "para", "por", "bem", "muito", "muitos", "muitas", "tipo", "estilo",
           "fofo", "fofa", "fofinho", "fofinha", "pequeno", "pequena", "grande", "rosa", "azul", "verde", "lilas", "amarelo"}


def _formas(p):
    """a palavra e as formas dela que valem procurar: plural, diminutivo e aumentativo simples."""
    out = [p]
    for fim, trocas in (("zinhos", ("",)), ("zinhas", ("",)), ("zinho", ("",)), ("zinha", ("",)),
                        ("inhos", ("o",)), ("inhas", ("a",)), ("inho", ("o",)), ("inha", ("a",)),
                        ("oes", ("ao",)), ("aes", ("ao",)), ("ais", ("al",)), ("eis", ("el",)), ("ns", ("m",)),
                        ("es", ("", "e")), ("s", ("",)), ("ao", ("",))):
        if p.endswith(fim) and len(p) - len(fim) >= 3:
            out += [p[: -len(fim)] + t for t in trocas]
    return list(dict.fromkeys(out))


def _direto(p):
    if p in CATALOGO: return p
    for f in _formas(p):
        if f in _PALAVRAS: return _PALAVRAS[f]
    return None


def reconhecer(palavra, parecida=True):
    """Nome do enfeite da biblioteca para a palavra que a cliente usou, ou None se não temos.
    Procura, nesta ordem: a palavra (e os sinônimos do catálogo), plural/diminutivo, cada palavra de uma expressão
    ("cacto em vaso" -> cacto) e, com parecida=True, um erro de digitação ("girasol" -> girassol)."""
    p = _normal(palavra)
    if not p: return None
    n = _direto(p)
    if n: return n
    partes = [w for w in p.replace("-", " ").split() if w not in _VAZIAS and len(w) >= 3]
    if len(partes) > 1 or (partes and partes[0] != p):
        for w in partes:          # a primeira palavra costuma ser o objeto ("cacto em vaso", "gato preto")
            n = _direto(w)
            if n: return n
    if parecida:
        import difflib
        for w in partes or [p]:
            if len(w) < 5: continue
            perto = difflib.get_close_matches(w, list(_PALAVRAS), n=1, cutoff=0.86)
            if perto: return _PALAVRAS[perto[0]]
    return None


REGISTRO = os.environ.get("ENFEITES_REGISTRO") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "registros", "enfeites_pedidos.jsonl")


def palavra_registravel(palavra):
    """Só registramos palavras curtas, sem números nem @ (nada de dado pessoal)."""
    p = _normal(palavra)
    return bool(p) and len(p) <= 30 and len(p.split()) <= 3 and not re.search(r"[0-9@]", str(palavra))


def registrar_faltante(palavra, usado):
    """Enfeite pedido que não existe: anota (data, palavra, o que foi usado) para sabermos quais criar."""
    if not palavra_registravel(palavra): return False
    from . import banco
    if banco.ativo():
        banco.executar("insert into palavras_sem_enfeite (data, palavra, usado) values (%s, %s, %s)",
                       (datetime.date.today(), _normal(palavra), usado or "só cores"))
        return True
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, "a", encoding="utf-8") as f:
        f.write(json.dumps({"data": datetime.date.today().isoformat(), "palavra": _normal(palavra), "usado": usado or "só cores"}, ensure_ascii=False) + "\n")
    return True


def resolver(palavras):
    """Palavras que a cliente pediu -> (enfeites que temos, palavras sem enfeite)."""
    tem, falta = [], []
    for w in palavras or []:
        n = w if w in DA_CLIENTE else reconhecer(w)
        if n in DA_CLIENTE:
            if n not in tem: tem.append(n)
        elif _normal(w) and _normal(w) not in falta: falta.append(_normal(w))
    return tem, falta


def registrar_pedido(palavras, usados):
    """Chamar UMA vez por pedido, quando a receita nasce (não a cada prévia ou download, senão a contagem infla).
    palavras: o que ela pediu de enfeite; usados: os enfeites que a receita usou no lugar."""
    _, falta = resolver(palavras)
    no_lugar = ", ".join(CATALOGO[u][1] for u in (usados or []) if u in CATALOGO) or None
    return [w for w in falta if registrar_faltante(w, no_lugar)]
