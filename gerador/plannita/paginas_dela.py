"""Protótipo: 1 ou 2 páginas de dentro, tiradas do PDF da própria pessoa, para a prévia (depois da capa e do índice).

Só entra página em que o que ela contou aparece ESCRITO de verdade: as palavras dela (matérias, contas, hábitos...) são
procuradas no texto do PDF pronto. Página só com título e linhas em branco não passa. O recorte do celular sempre
começa no título da página e não corta texto no meio; página que não fica legível assim não entra. Sem IA: usa o PDF já gerado.

candidatas(P, rec)        -> {"palavras": [...], "paginas": [{secao, rotulo, pagina}]}
escolher(pdf, cand, n=2)  -> [{secao, rotulo, pagina, palavras, corte}]   (pode voltar vazio)
imagens(pdf, escolhidas)  -> [(página inteira num iPad, recorte de perto para o celular)]   (PNG em bytes)"""
import io

from .mockup import ipad
from .verificar import TRAVA_PDFIUM

FORA = {"calendario_ano", "notas", "divisoria", "sessao_livre", "figurinhas_kit",
        "todo_blocos",          # só o nome dos blocos, e o resto é linha em branco: quase nada dela à vista
        "edital"}               # os tópicos do edital são sugestão da Plannita: não foi ela que contou
NEUTROS = {"dias", "periodos", "intervalos", "formas", "colunas", "campos"}             # parâmetros que não dizem nada sobre ela
COMUNS = {"notas", "outros", "outras entradas", "metas do mês", "prioridades"}
ESQ, CIMA = 18, 12              # o recorte do celular sempre começa no canto do título da página
LARG, FOLGA = 460, 30           # largura do recorte, em pontos do PDF (letra de 7 a 8 px na tela do celular), e quanto ela pode variar
SOME, MAIS = 38, 62             # a borda direita some aos poucos no celular (v2.css): texto nenhum pode ficar ali; para isso o recorte pode alargar mais
ALT, ALT_MIN = 530, 290         # altura: até um pouco depois da última palavra dela
TITULO, TOPO = 62, 82           # até onde vai o título; as palavras dela só contam abaixo dos atalhos (Mês, Gastos...)
LADO = 48                       # as abas laterais não contam
MINIMO, NOVAS = 3, 2            # coisas dela à vista no recorte, e quantas a outra página ainda não mostrou


def _palavras(v):
    if isinstance(v, str): return [v.strip()] if 3 <= len(v.strip()) <= 60 else []
    if isinstance(v, dict): return [x for k in ("nome", "topicos") for x in _palavras(v.get(k))]
    if isinstance(v, (list, tuple)): return [x for i in v for x in _palavras(i)]
    return []


def _dela(bloco, params):
    """o que veio nos parâmetros e não é o texto padrão do bloco (texto solto é título ou tipo: não conta)"""
    saida = []
    for nome, campo in bloco.Params.model_fields.items():
        v = (params or {}).get(nome)
        if nome in NEUTROS or not isinstance(v, (list, tuple)): continue
        padrao = COMUNS | {x.lower() for x in _palavras(campo.get_default(call_default_factory=True))}
        saida += [x for x in _palavras(v) if x.lower() not in padrao]
    return saida


def candidatas(P, rec):
    from .blocos import BLOCOS
    from .planner import _entradas
    pos = {k: i for i, (k, _) in enumerate(P.paginas)}
    fora = {f"p{k}_0" for k, e, _, _, _ in _entradas(rec) if e.bloco in FORA}
    palavras = [e[0] for e in P.etiquetas] + [x for pg in rec.paginas if pg.bloco in BLOCOS and pg.bloco not in FORA for x in _dela(BLOCOS[pg.bloco], pg.params)]
    return {"palavras": list(dict.fromkeys(palavras)),
            "paginas": [{"secao": i, "rotulo": s[0], "pagina": pos[s[1]]} for i, s in enumerate(P.secoes) if s[1] not in fora]}


def _achar(pagina, palavras):
    """onde cada palavra dela está escrita no miolo da página: [(palavra, x0, y0, x1, y1)], com y contado de cima,
    e as caixas de todo texto da página (para o recorte não cortar nenhum no meio)"""
    larg, alt = pagina.get_size(); texto = pagina.get_textpage(); achados = []
    de_cima = lambda c: (c[0], alt - c[3], c[2], alt - c[1])
    caixas = [de_cima(texto.get_rect(i)) for i in range(texto.count_rects())]
    tudo = texto.get_text_bounded().lower()
    for w in dict.fromkeys(p.lower() for p in palavras):
        if w not in tudo: continue
        busca = texto.search(w, match_whole_word=True)
        while (o := busca.get_next()):
            cs = [de_cima(texto.get_rect(i)) for i in range(texto.count_rects(*o))]
            if not cs: continue
            a = (w, min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs))
            if a[2] >= TOPO and a[3] <= larg - LADO: achados.append(a)
    texto.close()
    # "Viagem" dentro de "Viagem de dezembro" é a mesma coisa dela, não duas
    dentro = lambda a, b: len(a[0]) < len(b[0]) and a[1] >= b[1] - 1 and a[3] <= b[3] + 1 and a[2] >= b[2] - 3 and a[4] <= b[4] + 3
    return [a for a in achados if not any(dentro(a, b) for b in achados)], caixas, larg, alt


def _corte(achados, caixas, larg, alt):
    """recorte que começa no título e desce até as coisas dela: (palavras à vista, recorte) ou (vazio, None) se não ficar legível"""
    vistos = [a for a in achados if a[3] <= ESQ + LARG + FOLGA - 8 and a[4] <= CIMA + ALT - 20]
    if not vistos: return set(), None
    baixo = min(max(CIMA + ALT_MIN, max(a[4] for a in vistos) + 30), CIMA + ALT, alt)
    for c in sorted(caixas, key=lambda c: -c[1]):                                       # nem a última linha fica pela metade
        if c[1] < baixo < c[3] + 3: baixo = c[1] - 4
    faixa = [c for c in caixas if c[1] < baixo and c[0] >= ESQ]
    if not any(c[3] <= TITULO and c[0] < larg / 3 for c in faixa): return set(), None   # sem título à vista, não serve
    for livre, mais in ((SOME, MAIS), (4, FOLGA)):                                      # 1º sem texto na borda que some; se não der, só sem cortar
        for dir in sorted(range(ESQ + LARG - FOLGA, ESQ + LARG + mais + 1, 2), key=lambda d: abs(d - ESQ - LARG)):
            if any(c[0] < dir < c[2] + livre for c in faixa): continue                  # cortaria (ou apagaria) um texto no meio
            if any(a[4] <= baixo and a[3] > dir - livre for a in achados): continue     # lista dela cortada do lado direito
            return {a[0] for a in vistos if a[4] <= baixo}, (ESQ, CIMA, dir, baixo)
    return set(), None


def escolher(pdf, cand, n=2):
    import pypdfium2 as pdfium
    if not cand["palavras"]: return []
    with TRAVA_PDFIUM:
        doc = pdfium.PdfDocument(pdf)
        lidas = [(c, *_corte(*_achar(doc[c["pagina"]], cand["palavras"]))) for c in cand["paginas"]]
        doc.close()
    saida, vistas = [], set()
    while len(saida) < n:
        boas = [x for x in lidas if len(x[1]) >= MINIMO and len(x[1] - vistas) >= NOVAS and x[0]["pagina"] not in {s["pagina"] for s in saida}]
        if not boas: break
        c, dentro, corte = max(boas, key=lambda x: len(x[1] - vistas) + .25 * len(x[1] & vistas))
        vistas |= dentro
        saida.append({**c, "palavras": sorted(dentro), "corte": corte})
    return saida


def imagens(pdf, escolhidas):
    import pypdfium2 as pdfium
    pares = []
    with TRAVA_PDFIUM:
        doc = pdfium.PdfDocument(pdf)
        for e in escolhidas:
            pg = doc[e["pagina"]]; w, h = pg.get_size(); x0, y0, x1, y1 = e["corte"]
            pares.append((pg.render(scale=1.0).to_pil().convert("RGB"),
                          pg.render(scale=2.3, crop=(x0, h - y1, w - x1, y0)).to_pil().convert("RGB")))
        doc.close()
    saida = []
    for inteira, perto in pares:
        a, b = io.BytesIO(), io.BytesIO()
        inteira.save(a, "PNG"); perto.save(b, "PNG", optimize=True)
        saida.append((ipad(a.getvalue()), b.getvalue()))
    return saida
