"""Capas v3 (design/capas-plannita-v3): três modelos desenhados em código, com as figurinhas da biblioteca.

- "inicial": a inicial do nome bem grande e clara ao fundo, o nome em cursiva levemente inclinado por cima,
  duas figurinhas de apoio e "TEMA / ANO" embaixo;
- "estampa": duas figurinhas alternadas em linhas deslocadas e uma etiqueta central livre de desenhos com
  o ano, o nome e o tema;
- "ano": "PLANNITA" no alto, o ano grande em Cormorant Light, o nome em Dancing Script e o tema em DM Sans Medium.

Tudo é medido no "espaço da referência" (o protótipo `reproduzir.cjs`, em pixels: 1911 × 1335 deitado e
1335 × 1911 em pé, y para baixo) e convertido para pontos do PDF por uma escala só (1194 / 1911 = 834 / 1335).
Assim as proporções ficam iguais às capas aprovadas. Os exemplos de "inicial" eram em pé e os de "ano" deitados:
as versões na outra orientação foram reposicionadas à mão e passam pelo teste de sobreposição.

Só entra em ação com a flag CAPAS_V3 e com `modelo_capa` na receita (ver planner.gerar_planner)."""
import functools, io, math, os, unicodedata

from reportlab.lib.colors import Color, white
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics

from . import fontes
from .biblioteca import PASTA as PASTA_BIBLIOTECA, catalogo, kits_do_planner
from .cores import H, ajustar, contraste, luminancia, misturar

MODELOS = ("inicial", "estampa", "ano")
NEUTRAS = ("flores/01-margarida.png", "plannita/02-coracao.png")      # tema sem figurinha na biblioteca
APOIO = "plannita/04-estrelinhas.png"                                  # segunda figurinha quando só a do tema existe
# kits que são estética (não falam do tema dela): servem de enfeite, não de assunto
KITS_ESTETICA = {"universal", "plannita", "zen", "visao", "dark_pastel", "syllabus", "minimalista"}
# o modelo pelo perfil (nichos_exemplo), quando a IA não escolheu: os mesmos pares das sete referências
MODELO_DO_NICHO = {"estudante": "inicial", "financas": "inicial", "concurso": "ano", "bemestar": "ano",
                   "empreendedora": "estampa", "mae_casa": "estampa", "leitura": "estampa"}
PAPEL_ETIQUETA = H("#FFFDF6")
# o "middle" do canvas fica 0,055 em acima do meio entre ascendente e descendente (medido nas 3 fontes contra as
# capas aprovadas: Cormorant 0,0555, Dancing 0,0532, DM Sans ~0,06)
AJUSTE_MEIO = 0.055
LETRA_CLARA = H("#FFFCF6")


# ===================================================================== figurinhas
def figurinhas_da_biblioteca():
    """{"kit/arquivo.png": nome} de tudo que existe no disco"""
    saida = {}
    for kit, d in catalogo().get("figurinhas", {}).items():
        for it in d.get("itens", []):
            rel = f"{kit}/{it['arquivo']}"
            if os.path.exists(caminho(rel)): saida[rel] = it.get("nome") or it["arquivo"]
    return saida


def caminho(rel):
    return os.path.join(PASTA_BIBLIOTECA, "figurinhas", *rel.split("/"))


def _valida(rel):
    return isinstance(rel, str) and rel.count("/") == 1 and ".." not in rel and rel.endswith(".png") and os.path.exists(caminho(rel))


def par_de_figurinhas(rec, pedidas=None):
    """sempre duas figurinhas que existem: as pedidas (válidas), completadas pelo tema dela; sem tema na
    biblioteca, um par neutro (flores e plannita). A capa nunca sai sem figurinha."""
    par = []
    for rel in pedidas or []:
        if _valida(rel) and rel not in par: par.append(rel)
    if len(par) < 2:
        tema = [k for k in kits_do_planner(rec) if k not in KITS_ESTETICA] if rec is not None else []
        cat = catalogo().get("figurinhas", {})
        for k in tema:
            for it in cat.get(k, {}).get("itens", []):
                rel = f"{k}/{it['arquivo']}"
                if _valida(rel) and rel not in par: par.append(rel); break
            if len(par) >= 2: break
        if len(par) == 1 and _valida(APOIO) and APOIO not in par: par.append(APOIO)
        for rel in NEUTRAS:
            if len(par) >= 2: break
            if _valida(rel) and rel not in par: par.append(rel)
    return par[:2]


def modelo_padrao(rec):
    """o modelo pelo perfil dela; sem nome não dá para fazer a inicial, então vai o ano"""
    m = next((MODELO_DO_NICHO[n] for n in (getattr(rec, "nichos_exemplo", None) or []) if n in MODELO_DO_NICHO), "inicial")
    return "ano" if m == "inicial" and not (getattr(rec, "nome", None) or "").strip() else m


def completar(receita, rec=None):
    """receita (dict) ganha modelo_capa e figurinhas_capa válidos. `rec` (Receita) ajuda a deduzir o tema."""
    if rec is None:
        from .receita import Receita
        try: rec = Receita.model_validate({k: v for k, v in receita.items() if k not in ("modelo_capa", "figurinhas_capa")})
        except Exception: rec = None
    if receita.get("modelo_capa") not in MODELOS:
        receita["modelo_capa"] = modelo_padrao(rec) if rec is not None else ("inicial" if receita.get("nome") else "ano")
    receita["figurinhas_capa"] = par_de_figurinhas(rec, receita.get("figurinhas_capa"))
    return receita


# ===================================================================== cores
def cores(t, rec, modelo=None):
    """(fundo, tinta) da capa a partir das cores da receita: fundo claro e tinta escura da mesma família, como
    nas referências. Cor pedida na receita vale se der leitura; senão, sai da cor de destaque (marca)."""
    tm = rec.tema
    marca = H(tm.marca) if tm.marca else getattr(t, "marca", None) or H("#B08968")
    fundo = H(tm.fundo) if tm.fundo else None
    if fundo is None or luminancia(fundo) < 0.6:
        fundo = misturar(white, marca, 0.2)
        if luminancia(fundo) < 0.6: fundo = misturar(white, marca, 0.12)
    if modelo == "inicial":   # a inicial é clara: o fundo precisa de cor para ela aparecer (referência: #F9D9DF)
        k = 0.0
        while contraste(LETRA_CLARA, fundo) < 1.2 and k < 0.5:
            k += 0.03; fundo = misturar(fundo, marca, 0.03 / (1 - k + 0.03))
    tinta = H(tm.tinta) if tm.tinta else None
    # tinta neutra (cinza, quase preto): nas referências a tinta é sempre da mesma família do fundo, então sai da marca
    if tinta is not None and _neutra(tinta) and not _neutra(marca, 0.12): tinta = None
    if tinta is None or contraste(tinta, fundo) < 4.5 or contraste(tinta, PAPEL_ETIQUETA) < 4.5:
        tinta = _tinta_da_marca(marca, [fundo, PAPEL_ETIQUETA])
    return fundo, tinta


def _tinta_da_marca(marca, contra, minimo=5.0):
    """a cor da marca, funda e viva (como #941E3B, #173378): mesmo matiz, saturação de pelo menos 0,55, e a
    luminosidade descendo até dar leitura sobre o fundo e a etiqueta"""
    import colorsys
    h, l, sat = colorsys.rgb_to_hls(marca.red, marca.green, marca.blue)
    sat = max(sat, 0.55) if sat >= 0.08 else sat
    for k in range(int(min(l, 0.42) * 100), 4, -1):
        cor = Color(*colorsys.hls_to_rgb(h, k / 100, sat))
        if all(contraste(cor, f) >= minimo for f in contra): return cor
    return ajustar(marca, contra, minimo)


def _neutra(cor, limite=0.3):
    import colorsys
    _, l, sat = colorsys.rgb_to_hls(cor.red, cor.green, cor.blue)
    return sat < limite or l < 0.1 or l > 0.95


# ===================================================================== desenho no espaço da referência
@functools.lru_cache(maxsize=64)
def _imagem(arq):
    """PNG da biblioteca em RGBA: as figurinhas vêm em paleta (modo P) e, assim, o reportlab trataria a
    transparência como uma cor só e a borda semitransparente sairia cinza. Pixel transparente vira branco
    transparente (a borda das figurinhas é branca), para a interpolação não puxar preto."""
    from PIL import Image
    im = Image.open(arq).convert("RGBA")
    branco = Image.new("RGBA", im.size, (255, 255, 255, 0))
    im = Image.composite(im, branco, im.getchannel("A").point(lambda a: 255 if a else 0))
    return ImageReader(im)


@functools.lru_cache(maxsize=16)
def _metricas(alias):
    face = pdfmetrics.getFont(alias).face
    return face.ascent / 1000, face.descent / 1000


def _fontes():
    return {"Danca": fontes.registrar("DancingScript"), "Fina": fontes.registrar("Cormorant-Light"),
            "Sans": fontes.registrar("DMSans-Medium")}


def _sem_acento(s):
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


class Tela:
    """desenha em pixels da referência (y para baixo, como o canvas) e anota a caixa de cada elemento"""

    def __init__(self, c, f, ref_w, ref_h):
        self.c, self.f = c, f
        self.W, self.H = ref_w, ref_h
        self.k = f.w / ref_w
        self.F = _fontes()
        self.caixas = []          # (tipo, x0, y0, x1, y1) em pixels da referência

    def larg(self, s, fonte, tam, sp=0):
        return self.c.stringWidth(s, self.F[fonte], tam) + sp * len(s)

    def texto(self, s, x, y, fonte, tam, cor, sp=0, rot=0, tipo="texto"):
        """texto centrado em (x, y) com a linha do meio em y (textBaseline 'middle' do canvas)"""
        c, k = self.c, self.k; alias = self.F[fonte]
        asc, desc = _metricas(alias)
        w = self.larg(s, fonte, tam, sp)
        c.saveState(); c.translate(x * k, self.f.h - y * k)
        if rot: c.rotate(-math.degrees(rot))
        base = -((asc + desc) / 2 - AJUSTE_MEIO) * tam * k
        to = c.beginText(); to.setTextOrigin(-w * k / 2, base); to.setFont(alias, tam * k); to.setFillColor(cor)
        if sp: to.setCharSpace(sp * k)
        to.textOut(s)
        if sp: to.setCharSpace(0)
        c.drawText(to); c.restoreState()
        # caixa: largura do texto x altura da tinta (80% do ascendente e do descendente da fonte, a partir da linha de base)
        linha = y + ((asc + desc) / 2 - AJUSTE_MEIO) * tam
        topo, baixo = linha - asc * tam * 0.8, linha - desc * tam * 0.8
        self._caixa(tipo, x, (topo + baixo) / 2, w, baixo - topo, rot)
        return w

    def figura(self, arq, x, y, s, rot=0, evitar=()):
        """figurinha centrada em (x, y), lado maior = s. Com `evitar`, se encostar num desses textos ela
        escorrega para fora (para o lado de onde já está, depois para cima/baixo) até ficar livre, sem sair da página."""
        im = _imagem(arq); iw, ih = im.getSize(); a = s / max(iw, ih)
        w, h = iw * a, ih * a; c, k = self.c, self.k
        if evitar: x, y = self._livre(x, y, w, h, rot, evitar)
        c.saveState(); c.translate(x * k, self.f.h - y * k)
        if rot: c.rotate(-math.degrees(rot))
        c.drawImage(im, -w * k / 2, -h * k / 2, w * k, h * k, mask="auto")
        c.restoreState()
        self._caixa("figurinha", x, y, w, h, rot)

    def _bbox(self, cx, cy, w, h, rot):
        cs, sn = abs(math.cos(rot)), abs(math.sin(rot))
        bw, bh = w * cs + h * sn, w * sn + h * cs
        return cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2

    def _livre(self, x, y, w, h, rot, evitar, folga=14, margem=30):
        obst = [b[1:] for b in self.caixas if b[0] in evitar]
        def ok(cx, cy):
            x0, y0, x1, y1 = self._bbox(cx, cy, w, h, rot)
            if x0 < margem or y0 < margem or x1 > self.W - margem or y1 > self.H - margem: return False
            return all(x1 + folga <= a or x0 - folga >= c_ or y1 + folga <= b or y0 - folga >= d for a, b, c_, d in obst)
        sx = 1 if x >= self.W / 2 else -1; sy = 1 if y >= self.H / 2 else -1
        for passo in range(0, 26):
            d = passo * 20
            for cx, cy in ((x + sx * d, y), (x, y + sy * d), (x + sx * d, y + sy * d), (x - sx * d, y + sy * d)):
                if ok(cx, cy): return cx, cy
        return x, y

    def _caixa(self, tipo, cx, cy, w, h, rot):
        cs, sn = abs(math.cos(rot)), abs(math.sin(rot))
        bw, bh = w * cs + h * sn, w * sn + h * cs
        self.caixas.append((tipo, cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2))

    def retangulo(self, cor):
        self.c.setFillColor(cor); self.c.rect(0, 0, self.f.w, self.f.h, fill=1, stroke=0)

    def etiqueta(self, x0, y0, w, h, r, papel, linha, lw):
        c, k = self.c, self.k
        c.setFillColor(papel); c.setStrokeColor(linha); c.setLineWidth(lw * k)
        c.roundRect(x0 * k, self.f.h - (y0 + h) * k, w * k, h * k, r * k, fill=1, stroke=1)
        self.caixas.append(("etiqueta", x0, y0, x0 + w, y0 + h))


def caber_linhas(tela, s, fonte, tam, maxw, sp=0, minimo=0.62, max_linhas=2):
    """(tamanho, linhas): o texto inteiro, nunca cortado. Diminui até `minimo` do tamanho; se ainda não couber,
    quebra em 2 linhas equilibradas; uma palavra só que não cabe diminui o quanto precisar."""
    if tela.larg(s, fonte, tam, sp) <= maxw: return tam, [s]
    um = tam * maxw / tela.larg(s, fonte, tam, sp)
    palavras = s.split()
    if um >= tam * minimo or len(palavras) < 2 or max_linhas < 2: return um, [s]
    melhor = None
    for i in range(1, len(palavras)):
        ls = [" ".join(palavras[:i]), " ".join(palavras[i:])]
        maior = max(tela.larg(x, fonte, tam, sp) for x in ls)
        if melhor is None or maior < melhor[0]: melhor = (maior, ls)
    t2 = min(tam * 0.86, tam * maxw / melhor[0])
    return (t2, melhor[1]) if t2 > um else (um, [s])


# ===================================================================== os três modelos
def _textos(rec):
    """(nome dela como ela escreveu, tema = título da capa)"""
    return " ".join((rec.nome or "").split()), " ".join((rec.capa.titulo or "").split())


def _inicial(tela, rec, figs, fundo, tinta):
    W, Hh = tela.W, tela.H; X, Y = W / 2, Hh / 2
    em_pe = Hh > W
    nome, titulo = _textos(rec)
    exib = nome or titulo or "Planner"
    ano = str(rec.ano)
    tela.retangulo(fundo)
    letra = _sem_acento(exib.strip()[0]).upper()
    if em_pe:
        tela.texto(letra, X, Y - 65, "Fina", 1190, LETRA_CLARA, tipo="fundo")
        f1, f2 = (X + 305, Y - 344, 235, .23), (X - 290, Y + 325, 135, -.25)
        y_nome, rodape = Y + 30, Hh - 197
        maxw = W * 0.84
    else:   # deitado: mesma composição, um pouco menor para o rodapé respirar; figurinhas abrem para os lados
        tela.texto(letra, X, Y - 70, "Fina", 1080, LETRA_CLARA, tipo="fundo")
        f1, f2 = (X + 420, Y - 300, 215, .23), (X - 420, Y + 245, 135, -.25)
        y_nome, rodape = Y + 5, Hh - 150
        maxw = W * 0.62
    tam, linhas = caber_linhas(tela, exib, "Danca", 310, maxw)
    passo = tam * 0.95
    for i, ln in enumerate(linhas):
        dy = (i - (len(linhas) - 1) / 2) * passo
        tela.texto(ln, X - math.sin(.12) * dy, y_nome + dy, "Danca", tam, tinta, rot=-.12, tipo="nome")
    tela.figura(figs[0], *f1[:3], f1[3], evitar=("nome",)); tela.figura(figs[1], *f2[:3], f2[3], evitar=("nome", "figurinha"))
    base = f"{titulo.upper()}   /   {ano}" if (nome and titulo) else ano
    t, ls = caber_linhas(tela, base, "Sans", 39, W * 0.86, sp=9, minimo=0.7)
    if len(ls) > 1 or t < 39 * 0.7:   # tema comprido: o tema numa linha e o ano na de baixo
        t, ls = caber_linhas(tela, titulo.upper(), "Sans", 39, W * 0.86, sp=9, minimo=0.55, max_linhas=1)
        ls = ls + [ano]
    for i, ln in enumerate(ls):
        tela.texto(ln, X, rodape + (i - (len(ls) - 1)) * t * 1.45, "Sans", t, tinta, sp=t * 9 / 39, tipo="tema")


def _estampa(tela, rec, figs, fundo, tinta):
    W, Hh = tela.W, tela.H; X, Y = W / 2, Hh / 2
    nome, titulo = _textos(rec)
    exib, tema = (nome, titulo) if nome else (titulo or "Meu planner", "")
    tela.retangulo(fundo)
    for n in range(-1, 10):
        par = int(math.fmod(n, 2))                      # o % do JavaScript: -1 % 2 = -1
        for j in range(-1, 10):
            xx, yy = X + 270 * (j - 3) + par * 135, Y + 235 * (n - 4)
            if abs(xx - X) < 600 and abs(yy - Y) < 415: continue   # área livre em volta da etiqueta
            tela.figura(figs[(n + j + 10) % 2], xx, yy, 125, .21 if par else -.19)
    tela.etiqueta(X - 497, Y - 320, 994, 640, 90, PAPEL_ETIQUETA, tinta, 4)
    tela.texto(str(rec.ano), X, Y - 209, "Sans", 43, tinta, sp=12, tipo="ano")
    tam, linhas = caber_linhas(tela, exib, "Danca", 226, 830)
    y_nome = Y - 15
    if len(linhas) > 1:   # duas linhas: o bloco cabe entre o ano e o tema, com folga (acento em maiúscula incluído)
        asc, desc = _metricas(tela.F["Danca"])
        livre_de, livre_ate = Y - 209 + 43 * 0.5 + 24, Y + 200 - 34 * 0.75 - 24
        alto = lambda t: 0.9 * t * (len(linhas) - 1) + (asc - desc) * 0.8 * t
        tam = min(tam, tam * (livre_ate - livre_de) / alto(tam))
        m = ((asc + desc) / 2 - AJUSTE_MEIO) * tam                       # do meio da linha à linha de base
        y_primeira = (livre_de + livre_ate) / 2 - alto(tam) / 2 - m + 0.8 * asc * tam   # topo do bloco = livre_de
        y_nome = y_primeira + 0.9 * tam * (len(linhas) - 1) / 2
    passo = tam * 0.9
    for i, ln in enumerate(linhas):
        tela.texto(ln, X, y_nome + (i - (len(linhas) - 1) / 2) * passo, "Danca", tam, tinta, tipo="nome")
    if tema:
        t, ls = caber_linhas(tela, tema.upper(), "Sans", 34, 860, sp=8, minimo=0.62)
        for i, ln in enumerate(ls):
            tela.texto(ln, X, Y + 200 + (i - (len(ls) - 1) / 2) * t * 1.4, "Sans", t, tinta, sp=t * 8 / 34, tipo="tema")


def _ano(tela, rec, figs, fundo, tinta, dy=None):
    W, Hh = tela.W, tela.H; X, Y = W / 2, Hh / 2
    em_pe = Hh > W
    if em_pe and dy is None:
        # em pé: o conjunto ano + nome + tema fica centrado na altura (abaixo de "PLANNITA"). Mede numa tela de
        # rascunho, desloca tudo, e as figurinhas acompanham o conjunto (uma acima, outra abaixo).
        from reportlab.pdfgen import canvas as _cv
        rasc = Tela(_cv.Canvas(io.BytesIO(), pagesize=(tela.f.w, tela.f.h)), tela.f, W, Hh)
        _ano(rasc, rec, figs, fundo, tinta, dy=0)
        conjunto = [b for b in rasc.caixas if b[0] in ("ano", "nome", "tema", "figurinha")]
        topo_c, fim_c = min(b[2] for b in conjunto), max(b[4] for b in conjunto)
        dy = Hh * 0.5 - (topo_c + fim_c) / 2            # o conjunto inteiro, figurinhas incluídas, no meio da página
        fim_marca = max(b[4] for b in rasc.caixas if b[0] == "marca")
        dy = max(dy, fim_marca + 50 - topo_c)            # nunca encosta no "PLANNITA"
    dy = dy or 0
    nome, titulo = _textos(rec)
    exib, tema = (nome, titulo) if nome else (titulo or "Meu planner", "")
    tela.retangulo(fundo)
    if not em_pe:
        topo, y_ano, t_ano, y_nome, t_nome, rodape = 166, Y - 133, 575, Y + 248, 191, Hh - 170
        maxw = 1000
    else:   # em pé: o ano um pouco menor, o tema logo abaixo do nome (o conjunto é centrado acima)
        topo, y_ano, t_ano, y_nome, t_nome, rodape = 190, Y - 180 + dy, 520, Y + 205 + dy, 180, 0
        maxw = W * 0.86
    tela.texto("P L A N N I T A", X, topo, "Sans", 36, tinta, sp=6, tipo="marca")
    tela.texto(str(rec.ano), X, y_ano, "Fina", t_ano, tinta, tipo="ano")
    tam, linhas = caber_linhas(tela, exib, "Danca", t_nome, maxw, minimo=0.5)
    passo = tam * 0.92
    if len(linhas) > 1:   # duas linhas: o bloco sobe o quanto der, sempre com folga embaixo do ano
        asc, desc = _metricas(tela.F["Danca"]); m = ((asc + desc) / 2 - AJUSTE_MEIO) * tam
        fim_ano = max(b[4] for b in tela.caixas if b[0] == "ano")
        y_nome = max(y_nome - passo * 0.35, fim_ano + 24 - m + 0.8 * asc * tam)
    for i, ln in enumerate(linhas):
        tela.texto(ln, X, y_nome + i * passo, "Danca", tam, tinta, tipo="nome")
    if tema:
        t, ls = caber_linhas(tela, tema.upper(), "Sans", 39, W * 0.86, sp=9, minimo=0.6)
        fim_nome = max(b[4] for b in tela.caixas if b[0] == "nome")
        y0 = max(rodape - (len(ls) - 1) * t * 1.45, fim_nome + (90 if em_pe else 40) + t * 0.5)
        for i, ln in enumerate(ls):
            tela.texto(ln, X, y0 + i * t * 1.45, "Sans", t, tinta, sp=t * 9 / 39, tipo="tema")
    if not em_pe:
        f1, f2 = (X - 625, Y + 130, 270, -.21), (X + 615, Y - 230, 190, .18)
    else:   # acompanham o conjunto: a 2a no alto à direita do ano, a 1a embaixo à esquerda do tema
        bloco = [b for b in tela.caixas if b[0] in ("ano", "nome", "tema")]
        topo_b, fim_b = min(b[2] for b in bloco), max(b[4] for b in bloco)
        f1, f2 = (X - 330, fim_b + 150, 250, -.21), (X + 345, topo_b - 110, 185, .18)
    texto = ("nome", "ano", "tema", "marca")
    tela.figura(figs[0], *f1[:3], f1[3], evitar=texto); tela.figura(figs[1], *f2[:3], f2[3], evitar=texto + ("figurinha",))


DESENHO = {"inicial": _inicial, "estampa": _estampa, "ano": _ano}


def desenhar(c, t, f, rec, modelo=None):
    """desenha a capa v3 da receita (Receita validada) no canvas `c`; devolve a Tela (com as caixas, para os testes)"""
    modelo = modelo if modelo in MODELOS else (rec.modelo_capa or modelo_padrao(rec))
    figs = par_de_figurinhas(rec, rec.figurinhas_capa)
    tela = Tela(c, f, *((1335, 1911) if f.em_pe else (1911, 1335)))
    fundo, tinta = cores(t, rec, modelo)
    DESENHO[modelo](tela, rec, [caminho(x) for x in figs], fundo, tinta)
    tela.modelo, tela.figurinhas = modelo, figs
    return tela


# ===================================================================== IA (só com a flag CAPAS_V3)
def schema_ia():
    """campos extras do schema da IA (structured outputs)"""
    ids = sorted(figurinhas_da_biblioteca())
    return {
        "modelo_capa": {"type": "string", "enum": list(MODELOS),
                        "description": "modelo da capa pelo perfil dela: inicial, estampa ou ano"},
        "figurinhas_capa": {"type": "array", "items": {"type": "string", "enum": ids},
                            "description": "exatamente 2 figurinhas da biblioteca: a 1a do tema dela, a 2a de apoio"},
    }


def texto_prompt():
    """parte fixa do prompt de sistema (vai no cache)"""
    por_kit = {}
    for rel, nome in sorted(figurinhas_da_biblioteca().items()):
        por_kit.setdefault(rel.split("/")[0], []).append(f"{rel} ({nome})")
    lista = "\n".join(f"- {k}: " + ", ".join(v) for k, v in por_kit.items())
    return f"""## Capa (campos modelo_capa e figurinhas_capa)
A capa usa o nome, o ano, o título da capa e as cores do tema. Escolha o modelo pelo perfil dela:
- inicial: a inicial do nome bem grande e clara ao fundo, o nome em cursiva por cima e duas figurinhas. Combina com
  estudante, faculdade, finanças pessoais e perfis delicados. Precisa do nome dela: sem nome, use estampa ou ano.
- estampa: as duas figurinhas repetidas em linhas e uma etiqueta no meio com ano, nome e tema. Combina com casa,
  família, pet, loja ou negócio, leitura e perfis fofos.
- ano: o ano bem grande em letra fina, o nome em cursiva e o tema. Combina com concurso, metas do ano, bem-estar,
  rotina calma e perfis mais sóbrios ou minimalistas.
figurinhas_capa: exatamente 2, da lista abaixo. A primeira fala do tema dela (estetoscópio para medicina, sacola para
loja, livros para concurso, patinha para pet, plantinha para finanças); a segunda é de apoio e combina com a primeira
(coração, estrelinhas, flor, laço). Se nada da lista combinar com o tema dela, use o par neutro
flores/01-margarida.png e plannita/02-coracao.png. Num ajuste, repita modelo_capa e figurinhas_capa da receita atual,
a não ser que ela peça para mudar a capa.
Figurinhas (kit/arquivo e o que é):
{lista}"""


def para_ia(rec):
    """receita (dict) -> os dois campos no formato da IA (exemplos do prompt e receita atual num ajuste)"""
    m = rec.get("modelo_capa")
    if m not in MODELOS:
        m = next((MODELO_DO_NICHO[n] for n in rec.get("nichos_exemplo") or [] if n in MODELO_DO_NICHO), "inicial")
        if m == "inicial" and not rec.get("nome"): m = "ano"
    figs = [x for x in rec.get("figurinhas_capa") or [] if _valida(x)]
    if len(figs) < 2:
        cat = catalogo().get("figurinhas", {})
        for k in list(rec.get("figurinhas_kits") or []) + list(rec.get("gostos") or []):
            it = next(iter(cat.get(k, {}).get("itens", [])), None)
            if it and _valida(f"{k}/{it['arquivo']}") and f"{k}/{it['arquivo']}" not in figs: figs.append(f"{k}/{it['arquivo']}")
            if len(figs) >= 2: break
        for x in ((APOIO,) if figs else NEUTRAS):
            if len(figs) < 2 and x not in figs: figs.append(x)
    return {"modelo_capa": m, "figurinhas_capa": figs[:2]}


def da_ia(d):
    """formato da IA -> os dois campos da receita (só o que é válido; completar() fecha o resto)"""
    out = {}
    if d.get("modelo_capa") in MODELOS: out["modelo_capa"] = d["modelo_capa"]
    figs = [x for x in dict.fromkeys(d.get("figurinhas_capa") or []) if _valida(x)][:2]
    if figs: out["figurinhas_capa"] = figs
    return out
