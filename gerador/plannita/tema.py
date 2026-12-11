"""Tema: cores, fontes, enfeites e capa. Nasce da receita (`tema_da_receita`).

Bases:
- "livre" ("Deixa com a gente"): tudo vem do que a cliente contou (cores, fontes, enfeites).
- as 5 estéticas do site (zen, visao, dark_pastel, syllabus, plannita_2027): o estilo fica, e as cores e
  os enfeites que ela pediu entram por cima;
- internas (plannita, cachorrinhos): só a IA usa.
Contraste: todo texto fica com pelo menos 4,5:1 sobre o fundo em que aparece (corrigido sozinho).
"""
import math, random
from reportlab.lib.colors import white
from .cores import H, hexa, contraste, ajustar, clarear, escurecer, misturar, luminancia
from . import fontes
from .enfeites import desenhar, DA_CLIENTE, reconhecer
from .base import caixa, txt, caber, cortar, grade

SITE = {"Zen": "zen", "Visão": "visao", "Dark Pastel": "dark_pastel", "Syllabus": "syllabus", "Plannita 2027": "plannita_2027",
        "Deixa com a gente": "livre"}
BASES = ["livre", "zen", "visao", "dark_pastel", "syllabus", "plannita_2027", "plannita", "cachorrinhos"]
CAPAS_LIVRE = ["canto", "padrao", "faixa"]

# Valores de partida de cada base. Na receita, a IA pode trocar cores e acrescentar enfeites.
PRESETS = {
    "livre": dict(fundo="#FFF4F1", papel="#FFFFFF", tinta="#3D2B33", marca="#D94F7A",
                  acentos=["#FF9DB5", "#F9D77E", "#9ED9C7", "#B9A6E8", "#A9CFE8", "#F7C59F"],
                  fonte_titulo="Fredoka", fonte_texto="Quicksand", script="Caveat", ornamento="coracao", padrao={}),
    "plannita": dict(fundo="#FFF4F1", papel="#FFFFFF", tinta="#3D2B33", marca="#D94F7A",
                     acentos=["#FF9DB5", "#F9D77E", "#9ED9C7", "#B9A6E8", "#A9CFE8", "#F7C59F"],
                     fonte_titulo="Fredoka", fonte_texto="Quicksand", script="Caveat", ornamento="coracao", padrao={}),
    "cachorrinhos": dict(fundo="#FFF8EE", papel="#FFFDF8", tinta="#4A3426", marca="#D9A066",
                         acentos=["#F4B6B6", "#F7C59F", "#F7DC8C", "#B8D8BA", "#A9CFE8", "#CDBBE6"],
                         fonte_titulo="Nunito", fonte_texto="Nunito", script="Caveat", ornamento="cachorrinho",
                         padrao={"fundo": "#FBE9D3", "risco": "#F3D7B5"}),
    "zen": dict(fundo="#FAF8F3", papel="#FAF8F3", tinta="#1F1E1C", marca="#8C977F", caixa="#F3F0E8", botao="#1F1E1C",
                acentos=["#C9BFAF", "#A9B4A0", "#D8C3A5", "#B7A99A", "#9FA89A", "#CDB8A5"],
                fonte_titulo="Cormorant", fonte_texto="DM Sans", script="Cormorant Itálico", ornamento="enso", padrao={}),
    "visao": dict(fundo="#F6F1E7", papel="#F6F1E7", tinta="#1E1B1A", marca="#7A1C2B", caixa="#EFE7D8",
                  acentos=["#E9C9CF", "#D9CBB3", "#C7CFB5", "#E2D2C3", "#D1C4D8", "#EAD6B8"],
                  fonte_titulo="Playfair Leve", fonte_texto="DM Sans", script="Caveat Leve", ornamento="coracao",
                  padrao={"fundo": "#EDE3D1", "risco": "#1E1B1A"}),
    "dark_pastel": dict(fundo="#1C1B22", papel="#1C1B22", tinta="#F3F1F7", marca="#F7B6CF", caixa="#26242E", botao="#C9B6F2",
                        acentos=["#F7B6CF", "#C9B6F2", "#A8E6CF", "#FBE3A1", "#A9D3F5", "#F8C4A8"],
                        fonte_titulo="Caveat", fonte_texto="Nunito", script="Caveat", ornamento="brilho",
                        padrao={"risco": "#2E2D38"}),
    "syllabus": dict(fundo="#FFFFFF", papel="#FFFFFF", tinta="#23263A", marca="#D9B45A", caixa="#F4F7FC", botao="#23263A",
                     acentos=["#FBE7A1", "#BFEBD7", "#F9C3D6", "#C9DBF2", "#FBE7A1", "#BFEBD7"],
                     fonte_titulo="Playfair Itálico", fonte_texto="Manrope", script="Playfair Itálico", ornamento="estrela",
                     padrao={"risco": "#7FA6D9", "sub": "#5B84C4"}),
    "plannita_2027": dict(fundo="#FFFFFF", papel="#FFFFFF", tinta="#2B2428", marca="#E58BB0", caixa="#FFF7FA", botao="#4A2C24",
                          acentos=["#F8C8D8", "#D6C8F0", "#BFD9F2", "#C6EADB", "#F9D3C0", "#F8C8D8"],
                          fonte_titulo="Playfair Leve", fonte_texto="DM Sans", script="Playfair Itálico", ornamento="coracao",
                          padrao={"fundo": "#4A2C24", "ponto": "#F8C8D8", "cartao": "#FFF5F8"}),
}


class Tema:
    def __init__(self, **k): self.__dict__.update(k)

    def ornar(self, c, x, y, s, i=0):
        """enfeite pequeno de título/cartão: o da cliente, se ela pediu; senão o da estética"""
        nome = self.enfeites[i % len(self.enfeites)] if self.enfeites else self.ornamento
        desenhar(c, nome, x, y, s, self, i)

    def resumo(self):
        return {"base": self.base, "fundo": hexa(self.fundo), "papel": hexa(self.papel), "tinta": hexa(self.tinta), "marca": hexa(self.marca),
                "acentos": [hexa(a) for a in self.acentos], "fonte_titulo": self.fonte_titulo, "fonte_texto": self.fonte_texto,
                "enfeites": list(self.enfeites), "capa": self.capa_estilo}


def tema_da_receita(rt=None):
    """rt = dict `tema` da receita (já validado pelo schema). Devolve um Tema pronto e com contraste garantido."""
    rt = dict(rt or {})
    base = rt.get("base", "livre")
    if base not in PRESETS: raise ValueError(f"base de tema desconhecida: {base}")
    p = dict(PRESETS[base]); p.update({k: v for k, v in rt.items() if v not in (None, "", [])})
    ajustes = []

    fundo, papel, tinta = H(p["fundo"]), H(p["papel"]), H(p["tinta"])
    acentos = [H(a) for a in (list(p["acentos"]) + list(PRESETS[base]["acentos"]))[:6]]
    # marca: a da receita; se ela trouxe acentos e não marca, o primeiro acento (não o rosa da base)
    marca = H(rt.get("marca") or (rt["acentos"][0] if rt.get("acentos") else None) or p.get("marca") or hexa(acentos[0]))
    escuro = luminancia(fundo) < 0.2
    caixa_ = H(p["caixa"]) if p.get("caixa") else (clarear(fundo, 0.06) if escuro else papel)

    # texto principal: 4,5:1 sobre fundo, papel e caixas
    t2 = ajustar(tinta, [fundo, papel, caixa_], 4.5)
    if t2 != tinta: ajustes.append("tinta escurecida/clareada para dar leitura")
    tinta = t2
    suave = ajustar(misturar(tinta, papel, 0.42), [fundo, papel, caixa_], 4.5)
    linha = misturar(papel, tinta, 0.14 if not escuro else 0.2)
    if escuro: linha = misturar(fundo, tinta, 0.12)

    # texto sobre as abas coloridas: tinta (ou quase preto) com 4,5:1 em todos os acentos; se não der, clareia os acentos
    escuro_txt = H("#26232E")
    txt_acento = tinta if all(contraste(tinta, a) >= 4.5 for a in acentos) else escuro_txt
    novos = []
    for a in acentos:
        if contraste(txt_acento, a) < 4.5:
            k = 0
            while contraste(txt_acento, a) < 4.5 and k < 30: a = clarear(a, 0.08); k += 1
            ajustes.append("acento clareado para o texto das abas")
        novos.append(a)
    acentos = novos

    # botão (aba ativa da barra): texto branco ou escuro com 4,5:1
    botao = H(p["botao"]) if p.get("botao") else escurecer(marca, 0.15)
    botao_txt = white if contraste(white, botao) >= contraste(escuro_txt, botao) else escuro_txt
    if contraste(botao_txt, botao) < 4.5:
        botao = ajustar(botao, botao_txt, 4.5); ajustes.append("cor do botão ajustada")
    # marca como cor de título grande: 3:1 (texto grande) sobre o fundo
    marca_txt = ajustar(marca, [fundo, papel], 3.0)

    ft, tam = fontes.titulo(p["fonte_titulo"])
    fx, fb = fontes.texto(p["fonte_texto"])
    fs = fontes.script(p.get("script", "Caveat"))

    enfeites = []
    for e in (rt.get("enfeites") or ([rt["enfeite"]] if rt.get("enfeite") else []))[:6]:
        e = e if e in DA_CLIENTE else reconhecer(e)          # aceita o id do catálogo ou a palavra dela ("morangos")
        if e in DA_CLIENTE and e not in enfeites: enfeites.append(e)
    capa_estilo = rt.get("capa") if base == "livre" else base
    if base == "livre" and capa_estilo not in CAPAS_LIVRE: capa_estilo = "canto"

    t = Tema(base=base, estilo=base, fundo=fundo, papel=papel, tinta=tinta, suave=suave, linha=linha, caixa=caixa_,
             marca=marca, marca_txt=marca_txt, botao=botao, botao_txt=botao_txt, acentos=acentos, txt_acento=txt_acento,
             escuro=escuro, f_titulo=ft, tam_titulo=tam, f_texto=fx, f_negrito=fb, f_script=fs,
             fonte_titulo=p["fonte_titulo"], fonte_texto=p["fonte_texto"], enfeites=enfeites[:3],
             ornamento=p.get("ornamento", "coracao"), padrao={k: H(v) for k, v in p.get("padrao", {}).items()},
             capa_estilo=capa_estilo, ajustes=ajustes)
    if base == "livre" and not t.enfeites: t.enfeites = []
    return t


# ===================================================================== padrões de fundo
def zebra(c, x, y, w, h, fundo, risco, semente=7):
    rnd = random.Random(semente)
    c.saveState(); p = c.beginPath(); p.rect(x, y, w, h); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(fundo); c.rect(x, y, w, h, fill=1, stroke=0); c.setFillColor(risco)
    yy0 = y - 60
    while yy0 < y + h + 60:
        x0 = x - 40 + rnd.uniform(-30, 30)
        while x0 < x + w + 20:
            L = rnd.uniform(w * 0.35, w * 0.9); amp = rnd.uniform(6, 16); fr = rnd.uniform(0.008, 0.02); ph = rnd.uniform(0, 6)
            incl = rnd.uniform(-0.35, -0.1); lar = rnd.uniform(9, 17); topo, base = [], []
            for s_ in range(37):
                tt = s_ / 36; xx = x0 + L * tt
                cy = yy0 + amp * math.sin(fr * xx + ph) + incl * (xx - x); tw = lar * (0.12 + 0.88 * math.sin(math.pi * tt) ** 0.6)
                topo.append((xx, cy + tw)); base.append((xx, cy - tw))
            pp = c.beginPath(); pp.moveTo(*topo[0])
            for pt in topo[1:]: pp.lineTo(*pt)
            for pt in reversed(base): pp.lineTo(*pt)
            pp.close(); c.drawPath(pp, fill=1, stroke=0)
            x0 += L + rnd.uniform(-60, 10)
        yy0 += 40 + rnd.uniform(-6, 6)
    c.restoreState()


def xadrez(c, x, y, w, h, cor, passo=34, fundo=white):
    c.saveState(); p = c.beginPath(); p.rect(x, y, w, h); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(fundo); c.rect(x, y, w, h, fill=1, stroke=0); c.setFillColor(cor); c.setFillAlpha(0.45)
    xx = x
    while xx < x + w: c.rect(xx, y, passo / 2, h, fill=1, stroke=0); xx += passo
    yy = y
    while yy < y + h: c.rect(x, yy, w, passo / 2, fill=1, stroke=0); yy += passo
    c.restoreState()


def espalhar(c, t, w, h, n, tam, semente, evitar=None, nomes=None, i0=0):
    """enfeites espalhados pela página, sem cair dentro do retângulo `evitar` (x, y, w, h)"""
    rnd = random.Random(semente); nomes = nomes or t.enfeites or [t.ornamento]; feitos = 0; tent = 0
    while feitos < n and tent < n * 30:
        tent += 1
        x, y, s = rnd.uniform(30, w - 30), rnd.uniform(30, h - 30), rnd.uniform(*tam)
        if evitar:
            ex, ey, ew, eh = evitar
            if ex - s < x < ex + ew + s and ey - s < y < ey + eh + s: continue
        desenhar(c, nomes[feitos % len(nomes)], x, y, s, t, i0 + feitos, ang=rnd.uniform(-18, 18)); feitos += 1


# ===================================================================== capas
def _nome(c, t, cx, y, nome, cor=None, largura=420):
    cor = cor or t.suave
    if nome: txt(c, cx, y, cortar(c, nome, t.f_negrito, 15, largura), t.f_negrito, 15, cor, "center")
    else:
        txt(c, cx - 170, y, "nome:", t.f_texto, 12, cor); c.setStrokeColor(cor); c.setLineWidth(0.8); c.line(cx - 125, y - 2, cx + 170, y - 2)


def _titulo_centro(c, t, cx, y, titulo, largura, tam, cor):
    """título em até 2 linhas, centralizado; devolve o y da última linha"""
    tam = caber(c, titulo, t.f_titulo, tam, largura, minimo=tam * 0.62)
    if c.stringWidth(titulo, t.f_titulo, tam) <= largura:
        txt(c, cx, y, titulo, t.f_titulo, tam, cor, "center"); return y
    from .base import quebrar
    ls = quebrar(c, titulo, t.f_titulo, tam, largura)[:2]
    for k, ln in enumerate(ls): txt(c, cx, y + (len(ls) - 1 - k) * tam * 1.1 - (len(ls) - 1) * tam * 0.55, ln, t.f_titulo, tam, cor, "center")
    return y - (len(ls) - 1) * tam * 0.55


def _abas_capa(c, t, w, h):
    n = 10; ah = (h * 0.62) / n; y0 = h * 0.81
    for k in range(n): caixa(c, w - 26, y0 - (k + 1) * ah + 3, 40, ah - 6, 8, fill=t.acentos[k % len(t.acentos)])


def _cartao(c, t, f, bw, bh, titulo, sub, nome, borda=None, cy=None, cor_titulo=None):
    w, h = f.w, f.h; cy = cy or h / 2; bx, by = w / 2 - bw / 2, cy - bh / 2
    caixa(c, bx, by, bw, bh, 32, fill=t.papel if not t.escuro else t.caixa, stroke=borda, lw=3 if borda else 1)
    _titulo_centro(c, t, w / 2, cy + bh * 0.12, titulo, bw - 80, 54, cor_titulo or t.tinta)
    txt(c, w / 2, cy - bh * 0.12, cortar(c, sub, t.f_negrito, 17, bw - 60), t.f_negrito, 17, t.suave, "center")
    if nome is not None: _nome(c, t, w / 2, cy - bh * 0.34, nome, largura=bw - 60)
    return bx, by


def capa_livre(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h; m = min(w, h)
    c.setFillColor(t.fundo); c.rect(0, 0, w, h, fill=1, stroke=0)
    bw, bh = min(640, w * 0.74), min(330, h * 0.34)
    evitar = (w / 2 - bw / 2 - 10, h / 2 - bh / 2 - 10, bw + 20, bh + 20)
    estilo = t.capa_estilo; nomes = t.enfeites or ["coracao"]
    if estilo == "padrao":
        passo = m * 0.11; k = 0
        for j, yy in enumerate(range(int(passo / 2), int(h + passo), int(passo))):
            for xx in range(int(passo / 2 + (passo / 2 if j % 2 else 0)), int(w + passo), int(passo)):
                desenhar(c, nomes[k % len(nomes)], xx, yy, passo * 0.26, t, k, ang=(k * 37) % 30 - 15); k += 1
        _cartao(c, t, f, bw, bh, titulo, sub, nome, borda=t.marca)
    elif estilo == "faixa":
        fw = w * 0.3 if not f.em_pe else w
        if f.em_pe:
            c.setFillColor(t.acentos[0]); c.rect(0, h * 0.68, w, h * 0.32, fill=1, stroke=0)
            for k in range(4): desenhar(c, nomes[k % len(nomes)], w * (0.16 + 0.23 * k), h * 0.84, m * 0.08, t, k + 1)
            _cartao(c, t, f, bw, bh, titulo, sub, nome, borda=t.marca, cy=h * 0.42)
        else:
            c.setFillColor(t.acentos[0]); c.rect(0, 0, fw, h, fill=1, stroke=0)
            for k in range(4): desenhar(c, nomes[k % len(nomes)], fw / 2, h * (0.16 + 0.23 * k), m * 0.08, t, k + 1)
            bw2 = (w - fw) * 0.78
            bx = fw + (w - fw - bw2) / 2; by = h / 2 - bh / 2
            caixa(c, bx, by, bw2, bh, 32, fill=t.papel, stroke=t.marca, lw=3)
            _titulo_centro(c, t, bx + bw2 / 2, h / 2 + bh * 0.12, titulo, bw2 - 80, 54, t.tinta)
            txt(c, bx + bw2 / 2, h / 2 - bh * 0.12, sub, t.f_negrito, 17, t.suave, "center")
            _nome(c, t, bx + bw2 / 2, h / 2 - bh * 0.34, nome, largura=bw2 - 60)
    else:  # canto: um enfeite grande no alto, um médio embaixo, alguns pequenos espalhados
        desenhar(c, nomes[0], w * 0.17, h * 0.79, m * 0.13, t, 0)
        desenhar(c, nomes[1 % len(nomes)], w * 0.74, h / 2 - bh / 2 - 8, m * 0.07, t, 1)
        if f.em_pe: desenhar(c, nomes[0], w * 0.24, h * 0.2, m * 0.1, t, 3, ang=12)
        espalhar(c, t, w - 60, h, 9 if f.em_pe else 7, (m * 0.018, m * 0.032), 11, evitar=evitar, nomes=nomes, i0=2)
        _cartao(c, t, f, bw, bh, titulo, sub, nome, borda=t.marca)
    _abas_capa(c, t, w, h)


def capa_plannita(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h
    c.setFillColor(t.fundo); c.rect(0, 0, w, h, fill=1, stroke=0)
    bw, bh = min(680, w * 0.8), 400
    rnd = random.Random(2); nomes = t.enfeites or ["coracao"]
    for k in range(40):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        if abs(x - w / 2) < bw / 2 + 10 and abs(y - h / 2) < bh / 2 + 10: continue
        desenhar(c, nomes[k % len(nomes)], x, y, rnd.uniform(7, 15), t, k + 1)
    caixa(c, w / 2 - bw / 2, h / 2 - bh / 2, bw, bh, 40, fill=t.papel)
    t.ornar(c, w / 2, h / 2 + 110, 30)
    _titulo_centro(c, t, w / 2, h / 2 + 10, titulo, bw - 80, 54, t.marca_txt)
    txt(c, w / 2, h / 2 - 34, sub, t.f_negrito, 17, t.suave, "center")
    _nome(c, t, w / 2, h / 2 - 120, nome)


def capa_cachorrinhos(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h
    from .base import patinha, osso, cachorrinho
    c.setFillColor(t.padrao["fundo"]); c.rect(0, 0, w, h, fill=1, stroke=0)
    for i, yy in enumerate(range(0, int(h) + 70, 70)):
        for xx in range(-70, int(w) + 70, 70):
            if (xx // 70 + i) % 2 == 0: patinha(c, xx + (35 if i % 2 else 0), yy, 12, t.padrao["risco"])
            else: osso(c, xx + (35 if i % 2 else 0), yy, 18, t.padrao["risco"])
    bw, bh = min(680, w * 0.8), 460
    caixa(c, w / 2 - bw / 2, h / 2 - bh / 2, bw, bh, 40, fill=t.papel, stroke=t.marca, lw=3)
    pelos = ["#F2C98B", "#FFFFFF", "#A9744F", "#EFD9B4", "#C9C4C2"]
    for i in range(5): cachorrinho(c, w / 2 - 200 * bw / 680 + i * 100 * bw / 680, h / 2 + 120, 34 * bw / 680, H(pelos[i]), escurecer(H(pelos[i]), 0.2), clarear(H(pelos[i]), 0.5))
    _titulo_centro(c, t, w / 2, h / 2 - 10, titulo, bw - 80, 48, t.tinta)
    txt(c, w / 2, h / 2 - 50, sub, t.f_negrito, 17, t.marca_txt, "center")
    _nome(c, t, w / 2, h / 2 - 150, nome)
    if t.enfeites:
        for k, (x, y) in enumerate([(w / 2 - bw / 2 + 40, h / 2 + bh / 2 - 40), (w / 2 + bw / 2 - 40, h / 2 - bh / 2 + 40)]): t.ornar(c, x, y, 18, k)


def capa_zen(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h
    c.setFillColor(t.papel); c.rect(0, 0, w, h, fill=1, stroke=0)
    cy = h / 2 + (130 if not f.em_pe else 180)
    desenhar(c, "enso", w / 2, cy, 120, t)
    if t.enfeites:
        desenhar(c, t.enfeites[0], w / 2, cy, 48, t, 0)
        for k, (x, y) in enumerate([(70, h - 70), (w - 70, 70)]):
            desenhar(c, t.enfeites[k % len(t.enfeites)], x, y, 16, t, k + 1); desenhar(c, t.enfeites[(k + 1) % len(t.enfeites)], x + (34 if k == 0 else -34), y + (-22 if k == 0 else 22), 9, t, k + 2)
    _titulo_centro(c, t, w / 2, cy - 190, titulo, w - 200, 60, t.tinta)
    txt(c, w / 2, cy - 230, sub, t.f_negrito, 15, t.suave, "center")
    _nome(c, t, w / 2, 110, nome)


def capa_visao(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h; zw = w * (0.46 if not f.em_pe else 0.38)
    zebra(c, 0, 0, zw, h, t.padrao["fundo"], t.padrao["risco"], 3)
    c.setFillColor(t.marca); c.rect(zw, 0, w - zw, h, fill=1, stroke=0)
    bw, bh = min(480, w * 0.6), 210
    bx, by = zw - 60, h / 2 - 90
    if bx + bw > w - 30: bx = w - 30 - bw
    caixa(c, bx, by, bw, bh, 0, fill=t.papel); caixa(c, bx + 10, by + 10, bw - 20, bh - 20, 0, stroke=t.tinta, lw=1)
    tam = caber(c, titulo.upper(), t.f_titulo, 28, bw - 60)
    txt(c, bx + bw / 2, by + 130, titulo.upper(), t.f_titulo, tam, t.tinta, "center")
    txt(c, bx + bw / 2, by + 86, cortar(c, sub, t.f_script, 26, bw - 40), t.f_script, 26, t.marca_txt, "center")
    _nome(c, t, bx + bw / 2, by + 40, nome, t.suave, bw - 60)
    cx_vinho = zw + (w - zw) / 2
    txt(c, cx_vinho, 100, "meu ano, minhas regras", t.f_script, 32, t.papel, "center")
    if t.enfeites:
        for k in range(3): desenhar(c, t.enfeites[k % len(t.enfeites)], cx_vinho - 80 + k * 80, 175, 16 if k != 1 else 22, t, k + 1)
        desenhar(c, t.enfeites[0], bx + bw - 26, by + bh + 2, 22, t, 0)


def capa_dark(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h
    c.setFillColor(t.fundo); c.rect(0, 0, w, h, fill=1, stroke=0); grade(c, 0, 0, w, h, 22, t.padrao.get("risco", t.linha), 0.5)
    rnd = random.Random(3)
    for k in range(18):
        x = rnd.uniform(80, w - 80); y = rnd.choice([rnd.uniform(80, h / 2 - 120), rnd.uniform(h / 2 + 150, h - 70)])
        nome_e = "brilho" if (not t.enfeites or k % 2 == 0) else t.enfeites[(k // 2) % len(t.enfeites)]
        desenhar(c, nome_e, x, y, rnd.uniform(6, 16) * (1.4 if nome_e != "brilho" else 1), t, k)
    _titulo_centro(c, t, w / 2, h / 2 + 30, titulo, w - 140, 96, t.tinta)
    txt(c, w / 2, h / 2 - 24, sub, t.f_negrito, 16, t.suave, "center")
    for i, cor in enumerate(t.acentos): caixa(c, w / 2 - 138 + i * 46 + 6, h / 2 - 80, 34, 14, 7, fill=cor)
    caixa(c, w / 2 - 200, 110, 400, 54, 14, fill=t.caixa)
    _nome(c, t, w / 2, 132, nome)


def capa_syllabus(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h
    xadrez(c, 0, 0, w, h, t.padrao["risco"], fundo=t.papel)
    bw, bh = min(720, w * 0.82), min(500, h * 0.5)
    caixa(c, w / 2 - bw / 2, h / 2 - bh / 2, bw, bh, 24, fill=t.papel)
    for cy in (h / 2 + bh / 2, h / 2 - bh / 2):
        caixa(c, w / 2 - 46, cy - 14, 92, 28, 6, fill=t.marca); caixa(c, w / 2 - 30, cy - 6, 60, 12, 4, fill=escurecer(t.marca, 0.2))
    x0, y0 = w / 2 - bw / 2, h / 2 - bh / 2
    for k, (fx, fy, r) in enumerate([(0.1, 0.88, 20), (0.92, 0.8, 14), (0.15, 0.08, 12), (0.88, 0.12, 22)]):
        nome_e = t.enfeites[k % len(t.enfeites)] if t.enfeites else "estrela"
        desenhar(c, nome_e, x0 + fx * bw, y0 + fy * bh, r * (1.2 if t.enfeites else 1), t, 0 if not t.enfeites else k)
    _titulo_centro(c, t, w / 2, h / 2 + 50, titulo, bw - 100, 60, t.tinta)
    txt(c, w / 2, h / 2, sub, t.f_negrito, 18, t.padrao.get("sub", t.suave), "center")
    _nome(c, t, w / 2, h / 2 - 120, nome)


def capa_plannita_2027(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h; choc = t.padrao["fundo"]; ponto = t.padrao["ponto"]
    c.setFillColor(choc); c.rect(0, 0, w, h, fill=1, stroke=0)
    rnd = random.Random(5); k = 0
    for yy in range(30, int(h), 60):
        for xx in range(30 + (yy // 60 % 2) * 30, int(w), 60):
            if rnd.random() < 0.18:
                nome_e = t.enfeites[k % len(t.enfeites)] if t.enfeites else "coracao"
                desenhar(c, nome_e, xx, yy, 9 if nome_e == "coracao" else 10, t, 0 if not t.enfeites else k); k += 1
            else: c.setFillColor(ponto); c.circle(xx, yy, 6, fill=1, stroke=0)
    bw, bh = min(600, w * 0.74), 300
    caixa(c, w / 2 - bw / 2, h / 2 - bh / 2, bw, bh, 26, fill=t.padrao["cartao"])
    caixa(c, w / 2 - bw / 2 + 12, h / 2 - bh / 2 + 12, bw - 24, bh - 24, 20, stroke=t.marca, lw=1.2, dash=(5, 4))
    ft = t.f_titulo; t.f_titulo = t.f_script                      # capa da Plannita 2027: título em itálico
    _titulo_centro(c, t, w / 2, h / 2 + 40, titulo, bw - 80, 52, choc); t.f_titulo = ft
    txt(c, w / 2, h / 2 - 2, cortar(c, sub.upper(), t.f_negrito, 14, bw - 60), t.f_negrito, 14, t.marca_txt, "center")
    t.ornar(c, w / 2, h / 2 - 44, 15)
    _nome(c, t, w / 2, h / 2 - 100, nome, choc)


CAPAS = {"livre": capa_livre, "plannita": capa_plannita, "cachorrinhos": capa_cachorrinhos, "zen": capa_zen, "visao": capa_visao,
         "dark_pastel": capa_dark, "syllabus": capa_syllabus, "plannita_2027": capa_plannita_2027}


def desenhar_capa(c, t, f, titulo, sub, nome):
    CAPAS[t.base](c, t, f, titulo, sub, nome)
