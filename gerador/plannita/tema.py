"""Tema: cores, fontes, enfeites e capa. Nasce da receita (`tema_da_receita`).

Bases:
- "livre" ("Deixa com a gente"): tudo vem do que a cliente contou (cores, fontes, enfeites).
- as 5 estéticas do site (zen, visao, dark_pastel, syllabus, plannita_2027): o estilo fica, e as cores e
  os enfeites que ela pediu entram por cima;
- internas (plannita, cachorrinhos): só a IA usa.
Contraste: todo texto fica com pelo menos 4,5:1 sobre o fundo em que aparece (corrigido sozinho).
"""
import datetime, colorsys, math, random
from reportlab.lib.colors import white, Color
from .cores import H, hexa, contraste, ajustar, clarear, escurecer, misturar, luminancia
from . import fontes
from .enfeites import desenhar, DA_CLIENTE, reconhecer
from .base import caixa, txt, caber, cortar, grade

SITE = {"Zen": "zen", "Visão": "visao", "Dark Pastel": "dark_pastel", "Syllabus": "syllabus", "Plannita 2027": "plannita_2027",
        "Deixa com a gente": "livre"}
BASES = ["livre", "zen", "visao", "dark_pastel", "syllabus", "plannita_2027", "plannita", "cachorrinhos"]
CAPAS_LIVRE = ["aura", "cursiva", "textura", "canto", "padrao", "faixa", "selo", "ano", "arcos", "editorial"]   # nomes que a receita aceita (a IA escolhe entre eles)
CAPAS_QUALQUER = ("aura", "cursiva", "textura", "ano", "arcos", "editorial")
# capas de textura (biblioteca fixa feita por IA uma vez, em plannita/biblioteca/capas/<nome>.jpg)
TEXTURAS = ["renda_rosa", "floral_rosa", "floral_azul", "xadrez_amarelo", "xadrez_azul", "poa", "listras_rosa", "listras_verde",
            "aquarela_lilas", "marmore", "linho", "ceu"]   # valem em qualquer base
CAPAS_A = ("ano", "arcos", "editorial")           # composições da família A: valem em qualquer base
FAMILIA_BASE = {"zen": "A", "syllabus": "A"}   # as outras estéticas são B (Visão pode ir para A se ela pedir)
# família A ("Deixa com a gente"): creme, tinta marrom-escuro, serifa; a IA ainda pode trocar as cores
PADRAO_A = dict(fundo="#FAF7F2", papel="#FFFDF9", tinta="#3B332E", caixa="#F5F1EA", botao="#3B332E", marca="#B08968",
                acentos=["#C9A98C", "#A7B89A", "#D9B8B0", "#B7C4CF", "#E3CFA6", "#BFA6B8"])   # 1 destaque + tons suaves
DESCRICAO_CAPAS = {"aura": "PADRÃO: cor sólida ou degradê suave, o ano gigante em serifa fina, o nome em cursiva, 'Planner digital' e um elástico lateral",
                   "cursiva": "degradê claro com o ano por extenso em letra cursiva (dois mil e vinte e sete) e um coração; delicada",
                   "textura": "estampa de fundo (escolha em tema.textura: renda, floral, xadrez, poá, listras, aquarela, mármore, linho, céu) com o título numa etiqueta limpa e um elástico",
                   "canto": "buquê de enfeites num canto, cartão do título ao lado",
                   "padrao": "moldura de enfeites repetidos em volta, título no centro",
                   "faixa": "título escrito numa faixa larga de washi tape, com varal de enfeites",
                   "selo": "título numa etiqueta central, fileiras de enfeites em círculos, fundo xadrez",
                   "ano": "família A: o ano gigante empilhado (20/27) em serifa, título menor e uma faixa de cor",
                   "arcos": "família A: 3 molduras em arco vazias (cole aqui suas fotos) com o título embaixo",
                   "editorial": "família A: faixa larga de cor atravessando a capa com o título grande em serifa"}
# composições desenhadas: os nomes da receita apontam para elas; sem escolha, o código sorteia (fixo por tema)
COMPOSICAO = {"aura": "aura", "cursiva": "cursiva", "textura": "textura", "canto": "buque", "padrao": "moldura", "faixa": "washi", "buque": "buque", "moldura": "moldura",
              "washi": "washi", "selo": "selo", "ano": "ano", "arcos": "arcos", "editorial": "editorial"}
COMPOSICOES = ["aura", "cursiva", "visao2", "buque", "moldura", "washi", "selo"]


def _reconhecer_ia(palavra):
    """enfeite aprovado no admin (parte fixa da biblioteca) para a palavra"""
    from .enfeite_ia import reconhecer_ia
    return reconhecer_ia(palavra)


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

    def tinto(self, cor, k=0.22):
        """fundo colorido suave para caixas e cabeçalhos: o papel puxado para `cor` (no tema escuro, a caixa)"""
        base = self.caixa if self.escuro else self.papel; k = k * (0.7 if self.escuro else 1)
        if getattr(self, "limpo", False):      # página limpa: só um véu de cor, nada de caixa pastel preenchendo
            return misturar(base, cor, min(k, 0.6) * 0.4)
        r = misturar(base, cor, k); f = self.fundo
        while k < 0.7 and abs(r.red - f.red) + abs(r.green - f.green) + abs(r.blue - f.blue) < 0.075:
            k += 0.04; r = misturar(base, cor, k)                     # a caixa não some no fundo da página
        return r

    def ornar(self, c, x, y, s, i=0):
        """enfeite pequeno de título/cartão: o da cliente, se ela pediu; senão o da estética.
        Família A: no máximo 1 por página (o do título); os outros pedidos na mesma página ficam de fora."""
        if self.familia == "A" or getattr(self, "limpo", False):   # página limpa: só o enfeite do título
            if self.ornados >= 1: return
            self.ornados += 1
        nome = self.enfeites[i % len(self.enfeites)] if self.enfeites else self.ornamento
        desenhar(c, nome, x, y, s, self, i)

    def resumo(self):
        return {"base": self.base, "fundo": hexa(self.fundo), "papel": hexa(self.papel), "tinta": hexa(self.tinta), "marca": hexa(self.marca),
                "acentos": [hexa(a) for a in self.acentos], "fonte_titulo": self.fonte_titulo, "fonte_texto": self.fonte_texto,
                "enfeites": list(self.enfeites), "capa": self.capa_estilo, "textura": getattr(self, "textura", None)}


def _sat(cor):
    return colorsys.rgb_to_hls(cor.red, cor.green, cor.blue)[2]


def _saturar(cor, minimo):
    h, l, sat = colorsys.rgb_to_hls(cor.red, cor.green, cor.blue)
    return cor if sat >= minimo else Color(*colorsys.hls_to_rgb(h, l, minimo))


def no_contraste(cor, alvo_cor, fundos, minimo):
    """puxa `cor` para `alvo_cor` até ter contraste `minimo` com todos os `fundos`"""
    k = 0.0; base = cor
    while min(contraste(cor, f) for f in fundos) < minimo and k < 1: k += 0.04; cor = misturar(base, alvo_cor, k)
    return cor


def _firmar(a, ref, papel):
    """acento lavado (cinza demais ou quase da cor do papel) ganha corpo: puxa para a cor de destaque até aparecer.
    "Cores calmas" continuam suaves, mas com contraste."""
    k = 0
    if _sat(a) < 0.22: a = misturar(a, ref, 0.22)
    while contraste(a, papel) < 1.42 and k < 24: a = misturar(a, ref, 0.06); k += 1
    return a


def _destaque(marca, acentos, fundo, papel, escuro):
    """cor forte do tema (títulos, selos, detalhes): a marca, ou o acento mais vivo, com corpo e 3:1 no fundo"""
    base = marca if _sat(marca) >= 0.18 else max(acentos, key=_sat)
    base = _saturar(base, 0.32)
    return ajustar(base, [fundo, papel], 3.0)


def tema_da_receita(rt=None):
    """rt = dict `tema` da receita (já validado pelo schema). Devolve um Tema pronto e com contraste garantido."""
    rt = dict(rt or {})
    base = rt.get("base", "livre")
    if base not in PRESETS: raise ValueError(f"base de tema desconhecida: {base}")
    p = dict(PRESETS[base])
    familia = rt.get("familia") or FAMILIA_BASE.get(base, "B")
    if familia == "A" and base == "livre":
        p.update(PADRAO_A)
        if not rt.get("fontes") and not rt.get("fonte_titulo"): rt["fontes"] = "elegante"
    if rt.get("fontes") in fontes.COMBINACOES:   # combinação pronta; fonte_titulo/fonte_texto explícitas ainda mandam
        p["fonte_titulo"], p["fonte_texto"], p["script"] = fontes.COMBINACOES[rt["fontes"]]
    p.update({k: v for k, v in rt.items() if v not in (None, "", []) and k not in ("fontes", "familia")})
    ajustes = []

    fundo, papel, tinta = H(p["fundo"]), H(p["papel"]), H(p["tinta"])
    acentos = [H(a) for a in (list(p["acentos"]) + list(PRESETS[base]["acentos"]))[:6]]
    # marca: a da receita; se ela trouxe acentos e não marca, o primeiro acento (não o rosa da base)
    marca = H(rt.get("marca") or (rt["acentos"][0] if rt.get("acentos") else None) or p.get("marca") or hexa(acentos[0]))
    escuro = luminancia(fundo) < 0.2
    caixa_ = H(p["caixa"]) if p.get("caixa") else (clarear(fundo, 0.06) if escuro else papel)
    forte = _destaque(marca, acentos, fundo, papel, escuro)
    if not escuro: acentos = [_firmar(a, forte, papel) for a in acentos]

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
    forte_txt = white if contraste(white, forte) >= contraste(escuro_txt, forte) else escuro_txt
    if contraste(forte_txt, forte) < 4.5: forte_txt = ajustar(forte_txt, forte, 4.5)

    ft, tam = fontes.titulo(p["fonte_titulo"])
    fx, fb = fontes.texto(p["fonte_texto"])
    fs = fontes.script(p.get("script", "Caveat"))

    enfeites = []
    for e in (rt.get("enfeites") or ([rt["enfeite"]] if rt.get("enfeite") else []))[:6]:
        if e.startswith("ia:"):                             # desenhado pela IA (experimento), se ainda existe
            from .enfeite_ia import modelo_de
            if modelo_de(e) and e not in enfeites: enfeites.append(e)
            continue
        e = e if e in DA_CLIENTE else (reconhecer(e) or _reconhecer_ia(e))   # id do catálogo ou a palavra dela ("morangos")
        if (e in DA_CLIENTE or (e or "").startswith("ia:")) and e not in enfeites: enfeites.append(e)
    capa_estilo = rt.get("capa") if base == "livre" or rt.get("capa") in CAPAS_QUALQUER else base
    if base == "visao" and capa_estilo == "visao": capa_estilo = "visao2"        # Visão refeita (qualidade 3)
    if base == "livre":
        if capa_estilo in COMPOSICAO: capa_estilo = COMPOSICAO[capa_estilo]
        else:   # vazio: escolha estável (mesmo tema -> mesma capa; prévia = PDF final)
            import zlib
            k = zlib.crc32(("|".join(enfeites) + "|".join(hexa(a) for a in acentos)).encode())
            # qualidade 3: a capa padrão é a "aura" (cor/degradê + ano gigante); às vezes a cursiva
            capa_estilo = ("aura", "aura", "cursiva")[k % 3]

    t = Tema(base=base, estilo=base, fundo=fundo, papel=papel, tinta=tinta, suave=suave, linha=linha, caixa=caixa_,
             marca=marca, marca_txt=marca_txt, forte=forte, forte_txt=forte_txt, botao=botao, botao_txt=botao_txt, acentos=acentos, txt_acento=txt_acento,
             escuro=escuro, f_titulo=ft, tam_titulo=tam, f_texto=fx, f_negrito=fb, f_script=fs,
             fonte_titulo=p["fonte_titulo"], fonte_texto=p["fonte_texto"], enfeites=enfeites[:3],
             ornamento=p.get("ornamento", "coracao"), padrao={k: H(v) for k, v in p.get("padrao", {}).items()},
             capa_estilo=capa_estilo, ajustes=ajustes, familia=familia, ornados=0, ano=None)
    t.textura = rt.get("textura") if rt.get("textura") in TEXTURAS else None
    if capa_estilo == "textura" and not t.textura:            # sem estampa escolhida: uma fixa por tema
        import zlib
        t.textura = TEXTURAS[zlib.crc32("|".join(hexa(a) for a in acentos).encode()) % len(TEXTURAS)]
    if base == "livre" and not t.enfeites: t.enfeites = []
    if familia == "A":
        t.enfeites = t.enfeites[:1]                       # enfeite mínimo: um só motivo, pequeno
        # contraste de leitura (WCAG AA, 4,5:1) no creme: texto suave, linhas e texto sobre as cores suaves
        t.suave = no_contraste(t.suave, t.tinta, (t.fundo, t.papel), 4.5)
        t.linha_forte = no_contraste(t.linha, t.tinta, (t.fundo, t.papel), 4.5)
        t.txt_acento = t.tinta if not t.escuro else t.txt_acento
    limpar(t)
    # texto também sobre os fundos tingidos das caixas e cartões (até tinto 0,4): 4,5:1
    tingidos = [t.tinto(a, k) for a in t.acentos for k in (0.16, 0.34, 0.4)] + [t.destaque_claro]
    t.tinta = ajustar(t.tinta, [t.fundo, t.papel, t.caixa] + tingidos, 4.5)
    t.suave = ajustar(t.suave, [t.fundo, t.papel, t.caixa] + tingidos, 4.5)
    return t


def limpar(t):
    """Páginas internas no nível das referências (rodada de qualidade 3), nas duas famílias:
    papel branco ou creme, linhas finas quase pretas, texto preto e UMA cor de destaque por planner (abas dos meses,
    pílulas, marcações). As outras cores do tema ficam em `t.paleta`: só as matérias e as seções usam (etiquetas e
    abas próprias). A capa usa `t.capa_cores` (o tema inteiro, antes da limpeza)."""
    t.capa_cores = dict(fundo=t.fundo, papel=t.papel, caixa=t.caixa, acentos=list(t.acentos), txt_acento=t.txt_acento, linha=t.linha)
    t.paleta = list(t.acentos)
    base = t.forte
    if not t.escuro:
        papel = t.papel if luminancia(t.papel) > 0.86 else misturar(white, t.papel, 0.3)
        if luminancia(papel) < 0.86: papel = H("#FFFDFA")
        t.papel = papel; t.fundo = papel; t.caixa = papel
        t.destaque = misturar(papel, base, 0.62 if t.familia == "B" else 0.5)
        t.destaque_claro = misturar(papel, base, 0.2)
        k = 0.5
        while contraste(misturar(papel, t.tinta, k), papel) < 4.6 and k < 1: k += 0.04
        t.linha = misturar(papel, t.tinta, k)                   # linha fina de escrever (fina, mas lida: 4,5:1)
        t.linha_forte = misturar(papel, t.tinta, 0.85)          # fio de cabeçalho
    else:
        t.destaque = misturar(t.fundo, base, 0.8)
        t.destaque_claro = misturar(t.fundo, base, 0.3)
        t.linha_forte = misturar(t.fundo, t.tinta, 0.6)
    # texto sobre o destaque (aba ativa, pílula cheia): a tinta, ou o destaque clareia até dar 4,5:1
    k = 0
    while contraste(t.tinta, t.destaque) < 4.5 and k < 20:
        t.destaque = misturar(t.destaque, t.papel if not t.escuro else white, 0.1); k += 1
    t.destaque_txt = t.tinta
    t.acentos = [t.destaque] * 6
    t.txt_acento = t.tinta
    t.limpo = True
    t.etiquetas = cores_etiqueta(t)


ETIQUETAS_BASE = ["#C9A7D8", "#E8A6B8", "#9CC5A1", "#93BEDF", "#F2B48C", "#E9CF7A", "#B8A1E3", "#8FCFC7",
                  "#D9A38F", "#A9B7E8", "#C7C48A", "#E3A3D0"]


def cores_etiqueta(t, n=12):
    """12 cores bem diferentes entre si para as etiquetas (matérias, negócio): as do tema primeiro, depois a lista base.
    Todas com o texto preto legível por cima (mais claras se preciso)."""
    from .cores import distancia
    saida = []
    for cor in list(getattr(t, "paleta", [])) + [H(x) for x in ETIQUETAS_BASE]:
        hh, ll, ss = colorsys.rgb_to_hls(cor.red, cor.green, cor.blue)
        if ss < 0.25 or ll < 0.3 or ll > 0.9: continue           # cinzas, quase pretos e quase brancos não viram etiqueta
        if luminancia(cor) < 0.28: cor = misturar(cor, white, 0.45)
        if all(distancia(cor, o) > 14 for o in saida): saida.append(cor)
        if len(saida) >= n: break
    for x in ETIQUETAS_BASE:                     # garante 12 (a 13ª matéria em diante repete a lista)
        if len(saida) >= n: break
        if H(x) not in saida: saida.append(H(x))
    return saida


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
    from .base import quebrar_equilibrado
    ls = quebrar_equilibrado(c, titulo, t.f_titulo, tam, largura)[:2]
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


# --------------------------------------------------------------------- capas da base livre: 4 composições
def _escala(m):
    """tamanhos harmônicos dos enfeites da capa (proporção áurea): grande, médio, pequeno"""
    g = m * 0.105; return g, g * 0.62, g * 0.38


def _fora(ret, x, y, s, folga=14):
    """o enfeite (raio ~s) não encosta no retângulo do título"""
    rx, ry, rw, rh = ret
    return not (rx - s - folga < x < rx + rw + s + folga and ry - s - folga < y < ry + rh + s + folga)


def _titulo_grande(c, t, titulo, largura, tmax, tmin=40):
    """o maior tamanho em que o título cabe em 1 ou 2 linhas (prefere quebrar a encolher), com as 2 linhas equilibradas"""
    from .base import quebrar, quebrar_equilibrado as quebrar_eq
    tam = tmax
    while tam > tmin:
        ls = quebrar_eq(c, titulo, t.f_titulo, tam, largura)
        if len(ls) <= 2 and all(c.stringWidth(l, t.f_titulo, tam) <= largura for l in ls): return ls, tam
        tam -= 2
    return quebrar_eq(c, titulo, t.f_titulo, tmin, largura)[:2], tmin


def _escrever_titulo(c, t, cx, ytopo, linhas_, tam, cor):
    """desenha as linhas a partir do topo; devolve a base da última"""
    y = ytopo - tam * 0.8
    for ln in linhas_: txt(c, cx, y, cortar(c, ln, t.f_titulo, tam, 2000), t.f_titulo, tam, cor, "center"); y -= tam * 1.08
    return y + tam * 1.08


def _cartao_capa(c, t, f, cx, cy, bw, titulo, sub, nome, fundo=None, borda=True, bh_min=0):
    """caixa do título: título grande na fonte de destaque, subtítulo cursivo e o nome numa etiqueta pendurada.
    Devolve o retângulo ocupado (com a etiqueta), para os enfeites não encostarem."""
    from .adorno import etiqueta
    ls, tam = _titulo_grande(c, t, titulo, bw - 80, 96 if not f.em_pe else 84)
    alto = tam * (0.95 + 1.08 * (len(ls) - 1)) + (56 if sub else 0)
    bh = max(bh_min, alto + 110)
    bx, by = cx - bw / 2, cy - bh / 2
    caixa(c, bx + 6, by - 6, bw, bh, 30, fill=misturar(t.fundo, t.forte, 0.18))            # sombra chapada
    caixa(c, bx, by, bw, bh, 30, fill=fundo or (t.papel if not t.escuro else t.caixa), stroke=t.forte if borda else None, lw=2.5)
    caixa(c, bx + 10, by + 10, bw - 20, bh - 20, 22, stroke=misturar(t.papel, t.forte, 0.45), lw=1, dash=(4, 3))
    yl = _escrever_titulo(c, t, cx, cy + alto / 2 + 6, ls, tam, t.tinta)
    if sub: txt(c, cx, yl - 46, cortar(c, sub, t.f_script, 32, bw - 60), t.f_script, 32, t.forte, "center")
    ocupado = [bx, by, bw, bh]
    if nome:
        _, eh = etiqueta(c, cx, by, nome, t, 22)
        ocupado = [bx, by - eh / 2, bw, bh + eh / 2]
    return ocupado


def _cap_moldura(c, t, f, titulo, sub, nome, nomes):
    w, h = f.w, f.h; m = min(w, h); B = m * 0.16
    c.setFillColor(t.tinto(t.acentos[0], 0.45)); c.rect(0, 0, w, h, fill=1, stroke=0)
    caixa(c, B, B, w - 2 * B, h - 2 * B, 36, fill=t.fundo)
    caixa(c, B + 10, B + 10, w - 2 * B - 20, h - 2 * B - 20, 28, stroke=t.forte, lw=1.2, dash=(5, 4))
    passo = B * 0.72; s = passo * 0.3; k = 0
    nl = int((w + passo) / passo); nr = int((h + passo) / passo)
    for j in range(nr + 1):
        for i in range(nl + 1):
            x = i * passo + (passo / 2 if j % 2 else 0) - passo * 0.25; y = j * passo + passo * 0.3
            if B - s * 0.6 < x < w - B + s * 0.6 and B - s * 0.6 < y < h - B + s * 0.6: continue
            if x > w - 34 and 0.19 * h < y < 0.81 * h: continue          # deixa as abas da capa livres
            desenhar(c, nomes[k % len(nomes)], x, y, s, t, k, ang=12 if (i + j) % 2 else -12); k += 1
    _cartao_capa(c, t, f, w / 2, h / 2 + 10, (w - 2 * B) * 0.84, titulo, sub, nome, bh_min=(h - 2 * B) * (0.5 if f.em_pe else 0.62))


def _cap_buque(c, t, f, titulo, sub, nome, nomes):
    w, h = f.w, f.h; m = min(w, h); G, M, P = _escala(m)
    cx, cy = (w * 0.57, h * 0.45) if not f.em_pe else (w * 0.5, h * 0.44)
    ret = _cartao_capa(c, t, f, cx, cy, w * (0.6 if not f.em_pe else 0.8), titulo, sub, nome, bh_min=h * (0.4 if not f.em_pe else 0.32))
    # buquê no canto de cima: um grande, três médios em leque, pequenos fechando o arco
    ox, oy = m * 0.17, h - m * 0.17
    pecas = [(0, 0, G, 0)] + [(math.cos(math.radians(a)) * G * 1.55, math.sin(math.radians(a)) * G * 1.55, M, k + 1)
                              for k, a in enumerate((-80, -35, 10))]
    pecas += [(math.cos(math.radians(a)) * G * 2.45, math.sin(math.radians(a)) * G * 2.45, P, k + 4) for k, a in enumerate((-95, -62, -30, 2))]
    for dx, dy, s, k in pecas:
        x, y = ox + dx, oy + dy
        if _fora(ret, x, y, s): desenhar(c, nomes[k % len(nomes)], x, y, s, t, k, ang=(k * 23) % 30 - 15)
    # eco menor no canto oposto (mesma escala, sem o grande)
    ex, ey = w - m * 0.2, m * 0.16
    for dx, dy, s, k in [(0, 0, M, 1), (-M * 1.7, M * 0.4, P, 2), (M * 0.2, M * 1.65, P, 3)]:
        if _fora(ret, ex + dx, ey + dy, s): desenhar(c, nomes[k % len(nomes)], ex + dx, ey + dy, s, t, k, ang=-10)


def _cap_washi(c, t, f, titulo, sub, nome, nomes):
    from .adorno import washi
    w, h = f.w, f.h; m = min(w, h); G, M, P = _escala(m)
    passo = m * 0.07; c.setFillColor(t.tinto(t.acentos[1], 0.5))
    for j in range(int(h / passo) + 2):
        for i in range(int(w / passo) + 2): c.circle(i * passo + (passo / 2 if j % 2 else 0), j * passo, 2.2, fill=1, stroke=0)
    cy = h * (0.47 if not f.em_pe else 0.5)
    ls, tam = _titulo_grande(c, t, titulo, w * 0.82, 110 if not f.em_pe else 92, 48)
    fh = tam * (0.95 + 1.08 * (len(ls) - 1)) + tam * 0.75
    washi(c, w / 2, cy, w * 1.15, fh, t.acentos[0], ang=-2.5, padrao="listras", t=t, alpha=1)
    c.saveState(); c.translate(w / 2, cy); c.rotate(-2.5)
    _escrever_titulo(c, t, 0, (tam * (0.95 + 1.08 * (len(ls) - 1))) / 2 + 4, ls, tam, t.txt_acento); c.restoreState()
    if sub: txt(c, w / 2, cy - fh / 2 - 56, cortar(c, sub, t.f_script, 36, w * 0.8), t.f_script, 36, t.forte, "center")
    if nome:
        from .adorno import etiqueta
        etiqueta(c, w / 2, cy - fh / 2 - 122, nome, t, 22)
    # varal com enfeites do mesmo tamanho, pendurados em intervalos iguais
    ya = cy + fh / 2 + (h - cy - fh / 2) * 0.52; n = 5 if not f.em_pe else 4
    c.saveState(); c.setStrokeColor(t.forte); c.setLineWidth(1.4)
    p = c.beginPath(); p.moveTo(-10, ya + M * 1.4); p.curveTo(w * 0.3, ya - M * 0.8, w * 0.7, ya - M * 0.8, w + 10, ya + M * 1.4); c.drawPath(p, fill=0, stroke=1)
    c.restoreState()
    for k in range(n):
        u = (k + 1) / (n + 1); xx = w * u
        yy = (1 - u) ** 3 * (ya + M * 1.4) + 3 * (1 - u) ** 2 * u * (ya - M * 0.8) + 3 * (1 - u) * u ** 2 * (ya - M * 0.8) + u ** 3 * (ya + M * 1.4)
        c.setStrokeColor(t.forte); c.setLineWidth(1); c.line(xx, yy, xx, yy - M * 0.55)
        desenhar(c, nomes[k % len(nomes)], xx, yy - M * 0.55 - M * 0.75, M * 0.85, t, k)
    yb = (cy - fh / 2 - 150) * 0.5     # embaixo: três médios centrados, mesma escala do varal
    sb = min(M * 0.85, (yb - 22) / 1.3)
    if sb > 12:
        for k in range(3): desenhar(c, nomes[(k + 1) % len(nomes)], w / 2 + (k - 1) * M * 3.2, yb, sb * (1.3 if k == 1 else 1), t, k + 2, ang=(k - 1) * 12)


def _cap_selo(c, t, f, titulo, sub, nome, nomes):
    w, h = f.w, f.h; m = min(w, h); G, M, P = _escala(m)
    xadrez(c, 0, 0, w, h, t.acentos[0], passo=m * 0.06, fundo=t.fundo)
    bw = w * (0.62 if not f.em_pe else 0.8)
    # etiqueta central de borda recortada (babado) atrás do cartão
    cx, cy = w / 2, h / 2
    ret = _cartao_capa(c, t, f, cx, cy, bw, titulo, sub, None, borda=True, bh_min=h * (0.34 if not f.em_pe else 0.26))
    rx, ry, rw, rh = ret
    # fileiras de enfeites iguais, em cima e embaixo do cartão, espaçadas por igual
    n = 5 if not f.em_pe else 4; s = M * 0.95
    for lado, yy in ((1, ry + rh + (h - ry - rh) * 0.42), (-1, ry * 0.5)):
        for k in range(n):
            xx = w / 2 + (k - (n - 1) / 2) * (min(bw, w - 150) * 0.84 / (n - 1))
            c.setFillColor(t.papel if not t.escuro else t.caixa); c.circle(xx, yy, s * 1.45, fill=1, stroke=0)
            c.setStrokeColor(t.acentos[(k + 1) % len(t.acentos)]); c.setLineWidth(2); c.circle(xx, yy, s * 1.45, fill=0, stroke=1)
            desenhar(c, nomes[(k + (lado < 0)) % len(nomes)], xx, yy, s, t, k)
    if nome:
        from .adorno import etiqueta
        etiqueta(c, cx, ry, nome, t, 22)


def capa_livre(c, t, f, titulo, sub, nome):
    w, h = f.w, f.h
    c.setFillColor(t.fundo); c.rect(0, 0, w, h, fill=1, stroke=0)
    nomes = t.enfeites or ["coracao"]
    {"moldura": _cap_moldura, "buque": _cap_buque, "washi": _cap_washi, "selo": _cap_selo}.get(t.capa_estilo, _cap_buque)(
        c, t, f, titulo, sub, nome, nomes)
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
    # título é o herói (pendência do kit): o maior que couber em até 2 linhas, e não mais 60 pt fixos
    ls, tam = _titulo_grande(c, t, titulo, bw - 110, 104 if not f.em_pe else 92, 50)
    alto = tam * (0.95 + 1.08 * (len(ls) - 1))
    yl = _escrever_titulo(c, t, w / 2, h / 2 + alto / 2 + 40, ls, tam, t.tinta)
    txt(c, w / 2, yl - 44, cortar(c, sub, t.f_negrito, 18, bw - 80), t.f_negrito, 18, t.padrao.get("sub", t.suave), "center")
    _nome(c, t, w / 2, y0 + 56, nome)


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


# --------------------------------------------------------------------- capas da família A (clean editorial)
def espacado(c, cx, y, texto, fonte, tam, cor, esp=2.2, alinha="center"):
    """caixa-alta espaçada (subtítulos da família A)"""
    texto = texto.upper(); larg = c.stringWidth(texto, fonte, tam) + esp * (len(texto) - 1)
    x = cx - larg / 2 if alinha == "center" else (cx - larg if alinha == "right" else cx)
    to = c.beginText(); to.setTextOrigin(x, y); to.setFont(fonte, tam); to.setCharSpace(esp); to.setFillColor(cor)
    to.textOut(texto); to.setCharSpace(0); c.drawText(to)   # Tc vale até ser zerado: zera no fim      # um texto só (com espaçamento): copiar e buscar no PDF funcionam
    return larg


def arco_foto(c, t, x, y, w, h, texto="cole aqui sua foto", lw=0.75, fill=None):
    """moldura em arco (topo redondo) para a cliente colar a foto no app dela; vazia, sem imagem"""
    r = w / 2
    p = c.beginPath(); p.moveTo(x, y); p.lineTo(x, y + h - r); p.arcTo(x, y + h - 2 * r, x + w, y + h, 180, -180)
    p.lineTo(x + w, y); p.close()
    c.saveState(); c.setStrokeColor(t.tinta); c.setLineWidth(lw)
    if fill is not None: c.setFillColor(fill)
    c.drawPath(p, fill=1 if fill is not None else 0, stroke=1); c.restoreState()
    if texto: txt(c, x + w / 2, y + h * 0.42, texto, t.f_texto, max(9, min(11, w / 12)), t.suave, "center")


def _etiqueta_nome(c, t, cx, y, nome):
    """nome numa etiqueta pequena e discreta (a capa da família A não grita o nome)"""
    if not nome: return
    tam = 11; s = cortar(c, nome.upper(), t.f_negrito, tam, 300)
    w = c.stringWidth(s, t.f_negrito, tam) + 8 * len(s) * 0.25 + 36
    caixa(c, cx - w / 2, y - 9, w, 28, 14, stroke=t.tinta, lw=0.75)
    espacado(c, cx, y, s, t.f_negrito, tam, t.tinta, esp=2)


def _fundo_estetica(c, t, x, y, w, h):
    """a padronagem/cor da estética num retângulo (metade do número na capa Ano gigante, faixa editorial).
    Devolve a cor de fundo dominante, para escolher a cor do texto por cima."""
    pd = t.padrao or {}
    c.saveState(); pth = c.beginPath(); pth.rect(x, y, w, h); c.clipPath(pth, stroke=0, fill=0)
    if t.base == "syllabus":
        xadrez(c, x, y, w, h, pd["risco"], fundo=t.papel); dom = misturar(t.papel, pd["risco"], 0.25)
    elif t.base == "visao":
        zebra(c, x, y, w, h, pd["fundo"], pd["risco"], 3); dom = pd["fundo"]
    elif t.base == "dark_pastel":
        c.setFillColor(t.fundo); c.rect(x, y, w, h, fill=1, stroke=0); grade(c, x, y, w, h, 22, pd.get("risco", t.linha), 0.5); dom = t.fundo
    elif t.base in ("cachorrinhos", "plannita_2027") and pd.get("fundo") is not None:
        c.setFillColor(pd["fundo"]); c.rect(x, y, w, h, fill=1, stroke=0); dom = pd["fundo"]
    else:
        dom = t.tinto(t.acentos[0], 0.55); c.setFillColor(dom); c.rect(x, y, w, h, fill=1, stroke=0)
    c.restoreState()
    return dom


def _cor_sobre(t, fundo):
    return t.tinta if contraste(t.tinta, fundo) >= contraste(t.papel, fundo) else t.papel


def _caber_titulo(c, t, titulo, larg, alto, tmax, tmin, linhas_max=3):
    """maior tamanho (de tmax até tmin) em que o título cabe em até `linhas_max` linhas equilibradas na caixa"""
    from .base import quebrar, quebrar_equilibrado
    tam = tmax
    while tam >= tmin:
        ls = quebrar_equilibrado(c, titulo, t.f_titulo, tam, larg)
        if len(ls) > 2: ls = quebrar(c, titulo, t.f_titulo, tam, larg)
        sozinha = len(ls) > 2 and any(len(l) <= 3 for l in ls)      # "Rumo / ao / INSS": prefere 2 linhas menores
        if (not sozinha and len(ls) <= linhas_max and all(c.stringWidth(l, t.f_titulo, tam) <= larg for l in ls)
                and tam * (0.95 + 1.05 * (len(ls) - 1)) <= alto): return ls, tam
        tam -= 2
    return None, tmin


def capa_ano(c, t, f, titulo, sub, nome):
    """"Ano gigante": metade com o ano empilhado (20 / 27) sobre a padronagem da estética; a outra metade é do
    título, grande (no mínimo 1/3 da altura dos algarismos do ano), legível em miniatura"""
    w, h = f.w, f.h; ano = str(t.ano or datetime.date.today().year)
    c.setFillColor(t.fundo); c.rect(0, 0, w, h, fill=1, stroke=0)
    if not f.em_pe:
        nx, ny, nw, nh = 0, 0, w * 0.42, h
        tx, ty, tw, th = nw, 0, w - nw - 30, h
    else:
        nx, ny, nw, nh = 0, h * 0.5, w, h * 0.5
        tx, ty, tw, th = 0, 0, w - 30, h * 0.5
    dom = _fundo_estetica(c, t, nx, ny, nw, nh); cor_num = _cor_sobre(t, dom)
    T = min(nh * (0.4 if not f.em_pe else 0.42), caber(c, ano[:2], t.f_titulo, 400, nw * 0.78, minimo=100))
    larg, alto = tw * 0.86, th * 0.66
    nmax = 4 if len(titulo.split()) > 4 else 3
    while True:   # o título manda: se não couber com 1/3 do ano, o ano diminui
        ls, tt = _caber_titulo(c, t, titulo, larg, alto, T * 0.62, T * 0.36, nmax)
        if ls or T < 80: break
        T *= 0.92
    if not ls: ls, tt = _titulo_grande(c, t, titulo, larg, 60, 30)
    for k, par in enumerate((ano[:2], ano[2:])):
        txt(c, nx + nw / 2, ny + nh / 2 + (0.06 if k == 0 else -0.76) * T, par, t.f_titulo, T, cor_num, "center")
    cx = tx + tw / 2
    bloco = tt * (0.95 + 1.05 * (len(ls) - 1)) + (70 if sub else 30)
    ytop = ty + th / 2 + bloco / 2 + 10
    y = ytop - tt * 0.8
    for ln in ls: txt(c, cx, y, ln, t.f_titulo, tt, t.tinta, "center"); y -= tt * 1.05
    yl = y + tt * 1.05
    c.setStrokeColor(t.tinta); c.setLineWidth(0.9); c.line(cx - 50, yl - 30, cx + 50, yl - 30)
    if sub: espacado(c, cx, yl - 62, cortar(c, sub, t.f_negrito, 14, larg * 0.7), t.f_negrito, 14, t.tinta, 2.6)
    _etiqueta_nome(c, t, cx, ty + 48, nome)
    _abas_capa(c, t, w, h)


def capa_editorial(c, t, f, titulo, sub, nome):
    """"Faixa editorial": faixa larga de cor (ou a padronagem da estética) atravessando a capa, com o título grande
    em serifa por cima; ano pequeno em caixa-alta espaçada no alto, subtítulo e nome embaixo"""
    w, h = f.w, f.h; ano = str(t.ano or datetime.date.today().year)
    c.setFillColor(t.fundo); c.rect(0, 0, w, h, fill=1, stroke=0)
    fh = h * (0.42 if not f.em_pe else 0.34); fy = h * 0.5 - fh / 2 + (0 if not f.em_pe else h * 0.04)
    dom = _fundo_estetica(c, t, 0, fy, w, fh)
    larg = w * 0.8; alto = fh * 0.82
    ls, tt = _caber_titulo(c, t, titulo, larg, alto, fh * 0.5, 34)
    if not ls: ls, tt = _titulo_grande(c, t, titulo, larg, 60, 30)
    if t.base in ("syllabus", "visao"):          # padronagem forte: cartão de papel atrás do título
        lw = max(c.stringWidth(l, t.f_titulo, tt) for l in ls) + 70
        bh = tt * (0.95 + 1.05 * (len(ls) - 1)) + 50
        caixa(c, w / 2 - lw / 2, h * 0.5 - bh / 2 + (fy + fh / 2 - h * 0.5), lw, bh, 6, fill=t.papel); dom = t.papel
    cor = _cor_sobre(t, dom)
    bloco = tt * (0.95 + 1.05 * (len(ls) - 1)); y = fy + fh / 2 + bloco / 2 - tt * 0.8
    for ln in ls: txt(c, w / 2, y, ln, t.f_titulo, tt, cor, "center"); y -= tt * 1.05
    c.setStrokeColor(t.tinta); c.setLineWidth(0.9)
    c.line(w * 0.1, fy + fh + 18, w * 0.9, fy + fh + 18); c.line(w * 0.1, fy - 18, w * 0.9, fy - 18)
    espacado(c, w / 2, fy + fh + 44, f"planner {ano}", t.f_negrito, 15, t.tinta, 4)
    if sub: espacado(c, w / 2, fy - 52, cortar(c, sub, t.f_negrito, 14, w * 0.7), t.f_negrito, 14, t.tinta, 2.6)
    t.ornar(c, w / 2, fy - 96, 13)
    _etiqueta_nome(c, t, w / 2, 56, nome)
    _abas_capa(c, t, w, h)


def capa_arcos(c, t, f, titulo, sub, nome):
    """"Arcos": três molduras em arco vazias (cole aqui suas fotos) e o título embaixo"""
    w, h = f.w, f.h
    c.setFillColor(t.fundo); c.rect(0, 0, w, h, fill=1, stroke=0)
    n = 3; gap = w * 0.035
    if f.em_pe: aw = (w * 0.84 - 2 * gap) / 3; ah = aw * 1.75; yb = h * 0.42
    else: aw = min((w * 0.7 - 2 * gap) / 3, h * 0.28); ah = aw * 1.45; yb = h * 0.4
    x0 = w / 2 - (n * aw + (n - 1) * gap) / 2
    for k in range(n):
        alto = ah * (1.12 if k == 1 else 1)                            # o do meio mais alto, todos na mesma base
        arco_foto(c, t, x0 + k * (aw + gap), yb, aw, alto,
                  "cole aqui sua foto" if k == 1 else "", fill=t.tinto(t.acentos[k % len(t.acentos)], 0.28))
    ls, tt = _titulo_grande(c, t, titulo, w * 0.84, 96 if not f.em_pe else 84, 46)
    yl = _escrever_titulo(c, t, w / 2, yb - 26, ls, tt, t.tinta)
    if sub: espacado(c, w / 2, yl - 44, cortar(c, sub, t.f_negrito, 13, w * 0.6), t.f_negrito, 13, t.tinta, 2.6)
    ano = str(t.ano or "")
    if ano: txt(c, w / 2, h - 70, ano, t.f_titulo, 22, t.tinta, "center")
    _etiqueta_nome(c, t, w / 2, 64, nome)
    _abas_capa(c, t, w, h)


CAPAS = {"livre": capa_livre, "plannita": capa_plannita, "cachorrinhos": capa_cachorrinhos, "zen": capa_zen, "visao": capa_visao,
         "dark_pastel": capa_dark, "syllabus": capa_syllabus, "plannita_2027": capa_plannita_2027}


def desenhar_capa(c, t, f, titulo, sub, nome, ano=None):
    """a capa usa o tema inteiro (as cores de antes da limpeza das páginas internas)"""
    from .capas2 import DESENHO
    t.ano = ano
    guardado = {k: getattr(t, k) for k in getattr(t, "capa_cores", {})}
    for k, v in getattr(t, "capa_cores", {}).items(): setattr(t, k, v)
    limpo = getattr(t, "limpo", False); t.limpo = False
    try:
        if t.capa_estilo in ("aura", "cursiva", "textura"): return DESENHO[t.capa_estilo](c, t, f, titulo, sub, nome)
        if t.capa_estilo == "visao2": return DESENHO["visao"](c, t, f, titulo, sub, nome)
        if t.capa_estilo in CAPAS_A:
            return {"ano": capa_ano, "arcos": capa_arcos, "editorial": capa_editorial}[t.capa_estilo](c, t, f, titulo, sub, nome)
        CAPAS[t.base](c, t, f, titulo, sub, nome)
    finally:
        for k, v in guardado.items(): setattr(t, k, v)
        t.limpo = limpo
