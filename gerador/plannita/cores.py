"""Cores: hex, contraste (WCAG), ajuste automático e a cor do tema mais parecida com uma cor-alvo."""
import math
from reportlab.lib.colors import HexColor, Color

H = HexColor


def hexa(cor):
    return "#{:02X}{:02X}{:02X}".format(*(round(v * 255) for v in (cor.red, cor.green, cor.blue)))


def _lin(v):
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def luminancia(cor):
    return 0.2126 * _lin(cor.red) + 0.7152 * _lin(cor.green) + 0.0722 * _lin(cor.blue)


def contraste(a, b):
    la, lb = luminancia(a), luminancia(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def misturar(a, b, t):
    """t=0 -> a, t=1 -> b"""
    return Color(a.red + (b.red - a.red) * t, a.green + (b.green - a.green) * t, a.blue + (b.blue - a.blue) * t)


def clarear(cor, t=0.5):
    return misturar(cor, Color(1, 1, 1), t)


def escurecer(cor, t=0.3):
    return misturar(cor, Color(0, 0, 0), t)


def ajustar(cor, contra, minimo=4.5):
    """Escurece ou clareia `cor` (o mínimo possível) até ter contraste `minimo` com todas as cores de `contra`."""
    contra = contra if isinstance(contra, (list, tuple)) else [contra]
    if all(contraste(cor, f) >= minimo for f in contra): return cor
    fundo_claro = sum(luminancia(f) for f in contra) / len(contra) > 0.18
    alvo = Color(0, 0, 0) if fundo_claro else Color(1, 1, 1)
    for k in range(1, 41):
        nova = misturar(cor, alvo, k / 40)
        if all(contraste(nova, f) >= minimo for f in contra): return nova
    return alvo


def texto_sobre(fundo, preferida, minimo=4.5):
    """Cor de texto para pôr sobre `fundo`: a preferida se passar; senão a preferida ajustada."""
    return ajustar(preferida, fundo, minimo)


# ---- distância perceptual (CIELAB), para achar a cor do tema mais parecida com a cor natural de um enfeite
def _lab(cor):
    r, g, b = (_lin(v) for v in (cor.red, cor.green, cor.blue))
    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047
    y = (r * 0.2126 + g * 0.7152 + b * 0.0722)
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def distancia(a, b):
    return math.dist(_lab(a), _lab(b))


def mais_parecida(opcoes, alvo):
    return min(opcoes, key=lambda c: distancia(c, alvo))
