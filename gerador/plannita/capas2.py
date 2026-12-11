"""Capas da rodada de qualidade 3 (referências br-01, br-12, br-16), desenhadas em código:

- "aura": cor sólida ou degradê suave (linearGradient/radialGradient do reportlab), o ano gigante em serifa fina,
  "Planner digital" pequeno, o nome dela, um elástico lateral com sombra e, às vezes, um laço;
- "cursiva": degradê claro e o ano por extenso em letra cursiva ("dois mil e vinte e sete"), com um coração;
- "visao": preto, creme e vinho com contraste forte, a zebra ocupando metade da capa e o título grande.

Sem fotos e sem arte de terceiros: tudo é forma, cor e letra."""
import math
from reportlab.lib.colors import white, black, Color

from .base import txt, caber, cortar, quebrar, caixa
from .cores import H, misturar, contraste, luminancia, escurecer, clarear
from . import fontes

CAPAS_NOVAS = ("aura", "cursiva", "visao")

UNIDADES = ["", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove"]
DEZ_A_DEZENOVE = ["dez", "onze", "doze", "treze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"]
DEZENAS = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"]


def ano_por_extenso(ano):
    """2027 -> 'dois mil e vinte e sete' (anos de 2000 a 2099)"""
    resto = int(ano) - 2000
    if resto == 0: return "dois mil"
    if resto < 10: d = UNIDADES[resto]
    elif resto < 20: d = DEZ_A_DEZENOVE[resto - 10]
    else:
        d = DEZENAS[resto // 10] + (f" e {UNIDADES[resto % 10]}" if resto % 10 else "")
    return f"dois mil e {d}"


def _fonte_ano():
    return fontes.registrar("Playfair-Regular")      # serifa de alto contraste, traço fino


def _fonte_fina():
    return fontes.registrar("Cormorant-Light")


def _cursiva():
    return fontes.registrar("DancingScript")


def _sans(t):
    return t.f_negrito


def espacado(c, x, y, s, fonte, tam, cor, esp=2.0, alinha="center"):
    from .tema import espacado as esp_
    return esp_(c, x, y, s, fonte, tam, cor, esp, alinha)


def degrade(c, x, y, w, h, cor_a, cor_b, tipo="linear", centro=None):
    """pinta o retângulo com um degradê suave de `cor_a` (alto) para `cor_b` (baixo); tipo 'radial' faz a aura"""
    c.saveState(); p = c.beginPath(); p.rect(x, y, w, h); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(cor_b); c.rect(x, y, w, h, fill=1, stroke=0)
    if tipo == "radial":
        cx, cy = centro or (x + w * 0.5, y + h * 0.28)
        c.radialGradient(cx, cy, max(w, h) * 0.85, (cor_b, misturar(cor_a, cor_b, 0.45), cor_a), (0, 0.45, 1), extend=True)
    else:
        c.linearGradient(x, y + h, x, y, (cor_a, cor_b), (0, 1), extend=True)
    c.restoreState()


def elastico(c, x, y0, y1, cor, largura=15):
    """elástico lateral: faixa vertical com dois fios de brilho e a sombra à esquerda"""
    c.saveState()
    c.setFillColor(black); c.setFillAlpha(0.13); c.rect(x - 5, y0, 5, y1 - y0, fill=1, stroke=0)
    c.setFillAlpha(0.06); c.rect(x - 10, y0, 5, y1 - y0, fill=1, stroke=0)
    c.setFillAlpha(1); c.setFillColor(cor); c.rect(x, y0, largura, y1 - y0, fill=1, stroke=0)
    c.setStrokeColor(clarear(cor, 0.35)); c.setLineWidth(0.8)
    for k in (0.3, 0.7): c.line(x + largura * k, y0, x + largura * k, y1)
    c.setStrokeColor(escurecer(cor, 0.25)); c.setLineWidth(0.6); c.line(x + largura, y0, x + largura, y1)
    c.restoreState()


def laco(c, cx, cy, s, cor, contorno=None):
    """laço de fita (desenho próprio): duas alças, nó e duas pontas"""
    contorno = contorno or escurecer(cor, 0.35)
    c.saveState(); c.setFillColor(cor); c.setStrokeColor(contorno); c.setLineWidth(max(0.6, s * 0.05)); c.setLineJoin(1)
    for lado in (-1, 1):
        p = c.beginPath(); p.moveTo(cx, cy)
        p.curveTo(cx + lado * s * 0.5, cy + s * 0.75, cx + lado * s * 1.25, cy + s * 0.55, cx + lado * s * 1.05, cy + s * 0.05)
        p.curveTo(cx + lado * s * 0.95, cy - s * 0.3, cx + lado * s * 0.45, cy - s * 0.25, cx, cy)
        p.close(); c.drawPath(p, fill=1, stroke=1)
    for lado in (-1, 1):
        p = c.beginPath(); p.moveTo(cx - lado * s * 0.08, cy - s * 0.05)
        p.curveTo(cx + lado * s * 0.15, cy - s * 0.6, cx + lado * s * 0.45, cy - s * 1.0, cx + lado * s * 0.6, cy - s * 1.35)
        p.lineTo(cx + lado * s * 0.32, cy - s * 1.22); p.lineTo(cx + lado * s * 0.2, cy - s * 1.42)
        p.curveTo(cx + lado * s * 0.1, cy - s * 0.9, cx, cy - s * 0.4, cx - lado * s * 0.02, cy - s * 0.12)
        p.close(); c.drawPath(p, fill=1, stroke=1)
    c.roundRect(cx - s * 0.2, cy - s * 0.2, s * 0.4, s * 0.36, s * 0.12, fill=1, stroke=1)
    c.restoreState()


def coracao_linha(c, cx, cy, s, cor, lw=1.2):
    c.saveState(); c.setStrokeColor(cor); c.setLineWidth(lw); c.setLineCap(1)
    p = c.beginPath(); p.moveTo(cx, cy - s * 0.55)
    p.curveTo(cx - s * 0.9, cy + s * 0.05, cx - s * 0.55, cy + s * 0.75, cx, cy + s * 0.28)
    p.curveTo(cx + s * 0.55, cy + s * 0.75, cx + s * 0.9, cy + s * 0.05, cx + s * 0.02, cy - s * 0.55)
    c.drawPath(p, fill=0, stroke=1); c.restoreState()


def _cor_capa(t):
    """a cor principal da capa: a marca do tema, suavizada para virar fundo (br: lilás, rosa antigo, malva)"""
    base = t.marca if hasattr(t, "marca") else t.forte
    return base


def _texto_sobre(fundo):
    """branco sobre cor média (como nas capas de referência); escuro sobre cor muito clara"""
    return white if luminancia(fundo) < 0.62 else H("#2A2426")


def capa_aura(c, t, f, titulo, sub, nome):
    """cor sólida/degradê + ano gigante em serifa fina + 'Planner digital' + elástico (+ laço)"""
    w, h = f.w, f.h; base = _cor_capa(t)
    claro = misturar(white, base, 0.55); escuro_ = misturar(base, black, 0.08)
    topo, fim = (misturar(white, base, 0.72), misturar(white, base, 0.95)) if luminancia(base) > 0.35 else (misturar(base, white, 0.18), escuro_)
    degrade(c, 0, 0, w, h, topo, fim)
    cor_txt = _texto_sobre(misturar(topo, fim, 0.5))
    ano = str(t.ano or ""); fa = _fonte_ano()
    ex = w - (w * 0.13 if not f.em_pe else w * 0.16)                # elástico
    area_x0, area_x1 = w * 0.08, ex - 26
    if ano:
        if f.em_pe:   # em pé: "20" em cima de "27", enormes
            tam = min((area_x1 - area_x0) / (c.stringWidth("20", fa, 100) / 100) * 0.86, h * 0.26)
            cx = (area_x0 + area_x1) / 2; yb = h * 0.47
            txt(c, cx, yb + tam * 0.78, ano[:2], fa, tam, cor_txt, "center"); txt(c, cx, yb, ano[2:], fa, tam, cor_txt, "center")
            y_info = yb - tam * 0.3
        else:         # deitado: o ano numa linha só, enorme
            tam = min((area_x1 - area_x0) / (c.stringWidth(ano, fa, 100) / 100) * 0.82, h * 0.4)
            cx = (area_x0 + area_x1) / 2; yb = h * 0.47
            txt(c, cx, yb, ano, fa, tam, cor_txt, "center")
            y_info = yb - 62
    else:
        cx = (area_x0 + area_x1) / 2; y_info = h * 0.45
    # nome em cursiva, o título dela pequeno e "PLANNER DIGITAL"
    fc = _cursiva()
    if nome:
        txt(c, cx, y_info - 4, cortar(c, nome.split(" ")[0], fc, 34, area_x1 - area_x0), fc, 34, cor_txt, "center")
    tit = cortar(c, titulo, _fonte_fina(), 26, area_x1 - area_x0 - 40)
    txt(c, cx, y_info - 50, tit, _fonte_fina(), 26, cor_txt, "center")
    espacado(c, cx, 54, "PLANNER DIGITAL", _sans(t), 10, cor_txt, 2.4)
    elastico(c, ex, 0, h, misturar(base, black, 0.12) if luminancia(base) > 0.25 else misturar(base, white, 0.25))
    if t.familia == "B" or "laco" in (t.enfeites or []):
        laco(c, ex + 7, h * 0.16, 22, misturar(base, H("#E8A0B4"), 0.5) if luminancia(base) < 0.6 else H("#E7A1B6"))


def capa_cursiva(c, t, f, titulo, sub, nome):
    """degradê claro (aura rosada embaixo) e o ano por extenso em cursiva, com um coração"""
    w, h = f.w, f.h; base = _cor_capa(t)
    degrade(c, 0, 0, w, h, H("#F4F2F3"), misturar(white, base, 0.75), "radial", (w * 0.45, h * 0.08))
    tinta = H("#231F20")
    ex = w - (w * 0.13 if not f.em_pe else w * 0.16)
    cx = (w * 0.06 + ex - 20) / 2
    frase = ano_por_extenso(t.ano) if t.ano else titulo
    fc = _cursiva(); larg = (ex - 20) - w * 0.1
    partes = frase.split(" ")
    # "dois mil" / "e vinte" / "e sete": linhas curtas deixam a cursiva grande, como nas capas de referência
    linhas = [" ".join(partes[i:i + 2]) for i in range(0, len(partes), 2)] if len(partes) > 3 else [frase]
    tam = min(caber(c, max(linhas, key=len), fc, 120 if f.em_pe else 92, larg, 30), 120)
    y = h * 0.5 + (len(linhas) - 1) * tam * 1.05 / 2
    coracao_linha(c, cx, y + tam * 0.95, tam * 0.42, tinta, 1.6)
    for k, ln in enumerate(linhas): txt(c, cx, y - k * tam * 1.05, ln, fc, tam, tinta, "center")
    yb = y - len(linhas) * tam * 1.05 - 10
    if titulo and t.ano: txt(c, cx, yb - 8, cortar(c, titulo, _fonte_fina(), 30, larg), _fonte_fina(), 30, tinta, "center")
    if nome: espacado(c, cx, yb - 50, nome.split(" ")[0].upper()[:24], _sans(t), 12, tinta, 2.4)
    espacado(c, cx, 54, "PLANNER DIGITAL", _sans(t), 10, tinta, 2.2)
    elastico(c, ex, 0, h, misturar(base, H("#7A4A5A"), 0.6), 13)


def capa_visao2(c, t, f, titulo, sub, nome):
    """Visão: preto, creme e vinho, zebra ocupando metade da capa, título grande em serifa sobre o creme"""
    from .tema import zebra
    w, h = f.w, f.h
    creme, preto, vinho = H("#F3ECDF"), H("#151314"), H("#6E1426")
    c.setFillColor(creme); c.rect(0, 0, w, h, fill=1, stroke=0)
    if f.em_pe:   # zebra na metade de cima, título embaixo
        zebra(c, 0, h * 0.5, w, h * 0.5, creme, preto, 11)
        c.setFillColor(vinho); c.rect(0, h * 0.5 - 14, w, 14, fill=1, stroke=0)
        area = (w * 0.09, 70, w * 0.82, h * 0.5 - 60)
    else:         # zebra na metade esquerda, título à direita
        zebra(c, 0, 0, w * 0.5, h, creme, preto, 11)
        c.setFillColor(vinho); c.rect(w * 0.5, 0, 14, h, fill=1, stroke=0)
        area = (w * 0.5 + 60, 90, w * 0.5 - 130, h - 180)
    ax, ay, aw, ah = area
    ft = fontes.registrar("Playfair-Bold")
    tam, linhas_ = _bloco_titulo(c, titulo, ft, aw, ah * 0.62, 96 if f.em_pe else 80, 34)
    # bloco: etiqueta, título, fio, subtítulo — centrado na altura da área
    alto = 30 + len(linhas_) * tam * 1.02 + 34 + (40 if sub else 0)
    yt = ay + ah / 2 + alto / 2 - 30 - tam * 0.78
    espacado(c, ax, yt + tam * 0.78 + 16, f"PLANNER {t.ano or ''}".strip(), _sans(t), 11, vinho, 3, "left")
    for k, ln in enumerate(linhas_): txt(c, ax, yt - k * tam * 1.02, ln, ft, tam, preto)
    yb = yt - (len(linhas_) - 1) * tam * 1.02 - 34
    c.setStrokeColor(vinho); c.setLineWidth(2.2); c.line(ax, yb, ax + 96, yb)
    if sub: txt(c, ax, yb - 36, cortar(c, sub, _cursiva(), 28, aw), _cursiva(), 28, vinho)
    if nome: espacado(c, ax, ay + 10, nome.upper()[:32], _sans(t), 10.5, preto, 2.4, "left")


def _bloco_titulo(c, titulo, fonte, larg, alto, tmax, tmin):
    tam = tmax
    while tam >= tmin:
        ls = quebrar(c, titulo, fonte, tam, larg)
        if len(ls) <= 3 and len(ls) * tam * 1.02 <= alto and all(c.stringWidth(l, fonte, tam) <= larg for l in ls):
            return tam, ls
        tam -= 2
    return tmin, quebrar(c, titulo, fonte, tmin, larg)[:3]


def capa_textura(c, t, f, titulo, sub, nome):
    """estampa da biblioteca fixa (feita por IA uma vez) cobrindo a capa, o título numa etiqueta limpa e o elástico"""
    import os
    from reportlab.lib.utils import ImageReader
    w, h = f.w, f.h; base = _cor_capa(t)
    arq = os.path.join(os.path.dirname(__file__), "biblioteca", "capas", f"{t.textura}.jpg")
    if os.path.exists(arq):
        img = ImageReader(arq); iw, ih = img.getSize(); esc = max(w / iw, h / ih)
        c.saveState(); p = c.beginPath(); p.rect(0, 0, w, h); c.clipPath(p, stroke=0, fill=0)
        c.drawImage(img, (w - iw * esc) / 2, (h - ih * esc) / 2, iw * esc, ih * esc); c.restoreState()
    else:                                                           # sem a imagem: cai num degradê, nunca quebra
        degrade(c, 0, 0, w, h, misturar(white, base, 0.7), misturar(white, base, 0.9))
    ex = w - (w * 0.13 if not f.em_pe else w * 0.16)
    cx = (w * 0.06 + ex - 22) / 2
    lw = min((ex - 22 - w * 0.06) * 0.86, 520); lh = lw * (0.82 if f.em_pe else 0.62); cy = h * 0.53
    x0, y0 = cx - lw / 2, cy - lh / 2
    papel = H("#FFFDF9"); tinta = H("#2E2628"); linha = misturar(base, tinta, 0.35)
    c.saveState(); c.setFillColor(black); c.setFillAlpha(0.13)                     # sombra macia da etiqueta
    for k in range(4): c.roundRect(x0 + 3 + k, y0 - 5 - k, lw, lh, 18, stroke=0, fill=1)
    c.restoreState()
    c.setFillColor(papel); c.roundRect(x0, y0, lw, lh, 18, stroke=0, fill=1)
    c.setStrokeColor(linha); c.setLineWidth(0.8); c.roundRect(x0 + 9, y0 + 9, lw - 18, lh - 18, 12, stroke=1, fill=0)
    if t.ano: espacado(c, cx, y0 + lh - 46, str(t.ano), _fonte_fina(), 20, linha, 6)
    ff = _fonte_fina(); tam, ls = _bloco_titulo(c, titulo or "Meu planner", ff, lw - 70, lh * 0.42, 46, 24)
    yt = cy + (len(ls) - 1) * tam * 1.02 / 2 + tam * 0.18
    for k, l in enumerate(ls): txt(c, cx, yt - k * tam * 1.02, l, ff, tam, tinta, "center")
    yb = yt - (len(ls) - 1) * tam * 1.02
    if nome: txt(c, cx, yb - 44, cortar(c, nome.split(" ")[0], _cursiva(), 30, lw - 80), _cursiva(), 30, linha, "center")
    espacado(c, cx, y0 + 30, "PLANNER DIGITAL", _sans(t), 9.5, tinta, 2.4)
    elastico(c, ex, 0, h, misturar(base, black, 0.15) if luminancia(base) > 0.25 else misturar(base, white, 0.25))
    if t.familia == "B" or "laco" in (t.enfeites or []):
        laco(c, ex + 7, h * 0.16, 22, misturar(base, H("#E8A0B4"), 0.5))


DESENHO = {"aura": capa_aura, "cursiva": capa_cursiva, "visao": capa_visao2, "textura": capa_textura}
