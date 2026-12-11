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
        opcoes = [t.marca] + list(t.acentos) + [t.tinta, t.suave]
        perto = mais_parecida(opcoes, alvo)
        return perto if distancia(perto, alvo) < 32 else misturar(alvo, perto, 0.3)

    def livre(self, k=0, padrao="#F4A6B8"):
        if self.tema is None:
            base = [H("#F4A6B8"), H("#F9D77E"), H("#9ED9C7"), H("#B9A6E8"), H("#A9CFE8"), H("#F7C59F")]
            return base[(self.i + k) % len(base)]
        t = self.tema; n = self.i + k
        return t.marca if n == 0 else t.acentos[n % len(t.acentos)]

    def escuro(self):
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


def _forma(c, tipo, a, ang, borda):
    c.saveState()
    st = 1 if borda else 0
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
        for tipo, a, cor, ang in d.formas: _forma(c, tipo, a, ang, True)
        c.restoreState()
    for tipo, a, cor, ang in d.formas:
        c.saveState(); c.setFillColor(cor); _forma(c, tipo, a, ang, False); c.restoreState()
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
    c1, c2, corpo = k.livre(0), k.livre(2), k.escuro()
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


# ===================================================================== catálogo
# nome -> (função, rótulo, palavras que levam a ele, uso: "cliente" pode ser pedido / "interno" só das estéticas)
CATALOGO = {
    "nuvem": (nuvem, "nuvem", "nuvem nuvens nuvenzinha céu ceu nublado", "cliente"),
    "girassol": (girassol, "girassol", "girassol girassóis girassois", "cliente"),
    "flor": (flor, "flor", "flor flores florzinha floral margarida margaridas rosa rosas tulipa tulipas jardim primavera", "cliente"),
    "folha": (folha, "folha", "folha folhas folhagem natureza mato eucalipto", "cliente"),
    "estrela": (estrela, "estrela", "estrela estrelas estrelinha estrelinhas constelação constelacao astro astros", "cliente"),
    "coracao": (coracao, "coração", "coração coracao corações coracoes coraçãozinho amor love", "cliente"),
    "lua": (lua, "lua", "lua luas lunar noite luar", "cliente"),
    "borboleta": (borboleta, "borboleta", "borboleta borboletas", "cliente"),
    "patinha": (patinha, "patinha", "patinha patinhas pata patas pegada pegadas", "cliente"),
    "cafe": (cafe, "café", "café cafe cafezinho xícara xicara caneca", "cliente"),
    "livro": (livro, "livro", "livro livros leitura ler biblioteca", "cliente"),
    "planta": (planta, "planta", "planta plantas plantinha plantinhas vaso vasinho suculenta suculentas", "cliente"),
    "cereja": (cereja, "cereja", "cereja cerejas", "cliente"),
    "arco_iris": (arco_iris, "arco-íris", "arco-íris arco-iris arcoíris arcoiris arco íris", "cliente"),
    "concha": (concha, "concha", "concha conchas praia mar oceano", "cliente"),
    "brilho": (brilho, "brilho", "brilho brilhos brilhinho glitter brilhante", "cliente"),
    "cachorrinho": (cachorrinho, "cachorrinho", "cachorrinho cachorrinhos cachorro cachorros cão cao dog doguinho", "cliente"),
    "gatinho": (gatinho, "gatinho", "gatinho gatinhos gato gatos gata gatas", "cliente"),
    "osso": (osso, "ossinho", "osso ossinho", "cliente"),
    "enso": (enso, "círculo zen", "zen", "interno"),
}
DA_CLIENTE = [n for n, v in CATALOGO.items() if v[3] == "cliente"]


def desenhar(c, nome, cx, cy, s, tema=None, i=0, contorno=None, ang=0):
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
    for _p in _v[2].split():
        _PALAVRAS[_normal(_p)] = _n
_PALAVRAS["arco iris"] = "arco_iris"


def reconhecer(palavra):
    """Nome do enfeite para a palavra que a cliente usou, ou None se não temos."""
    p = _normal(palavra)
    if p in CATALOGO: return p
    if p in _PALAVRAS: return _PALAVRAS[p]
    if p.endswith("s") and p[:-1] in _PALAVRAS: return _PALAVRAS[p[:-1]]
    return None


REGISTRO = os.environ.get("ENFEITES_REGISTRO") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "registros", "enfeites_pedidos.jsonl")


def palavra_registravel(palavra):
    """Só registramos palavras curtas, sem números nem @ (nada de dado pessoal)."""
    p = _normal(palavra)
    return bool(p) and len(p) <= 30 and len(p.split()) <= 3 and not re.search(r"[0-9@]", str(palavra))


def registrar_faltante(palavra, usado):
    """Enfeite pedido que não existe: anota (data, palavra, o que foi usado) para sabermos quais criar."""
    if not palavra_registravel(palavra): return False
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, "a", encoding="utf-8") as f:
        f.write(json.dumps({"data": datetime.date.today().isoformat(), "palavra": _normal(palavra), "usado": usado or "só cores"}, ensure_ascii=False) + "\n")
    return True
