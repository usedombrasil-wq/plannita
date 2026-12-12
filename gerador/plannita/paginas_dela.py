"""Protótipo: 1 ou 2 páginas de dentro, tiradas do PDF da própria pessoa, para a prévia (depois da capa e do índice).

Só entra página em que o que ela contou aparece ESCRITO de verdade: as palavras dela (matérias, contas, hábitos...) são
procuradas no texto do PDF pronto. Página só com título e linhas em branco não passa. Sem IA: usa o PDF já gerado.

candidatas(P, rec)        -> {"palavras": [...], "paginas": [{secao, rotulo, pagina}]}
escolher(pdf, cand, n=2)  -> [{secao, rotulo, pagina, palavras, corte}]   (pode voltar vazio)
imagens(pdf, escolhidas)  -> [(página inteira num iPad, recorte de perto para o celular)]   (PNG em bytes)"""
import io

from .mockup import ipad
from .verificar import TRAVA_PDFIUM

FORA = {"calendario_ano", "notas", "divisoria", "sessao_livre", "figurinhas_kit",
        "edital"}               # os tópicos do edital são sugestão da Plannita: não foi ela que contou
NEUTROS = {"dias", "periodos", "intervalos", "formas", "colunas", "campos"}             # parâmetros que não dizem nada sobre ela
COMUNS = {"notas", "outros", "outras entradas", "metas do mês", "prioridades"}
LARG, ALT = 460, 300            # recorte do celular, em pontos do PDF: a letra fica perto de 8 px na tela
TOPO, LADO = 62, 48             # o título e as abas laterais não contam como conteúdo dela
MINIMO, NOVAS = 3, 2            # palavras dela à vista no recorte, e quantas a outra página ainda não mostrou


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
    """onde cada palavra dela está escrita no miolo da página: [(palavra, x0, y0, x1, y1)], com y contado de cima"""
    larg, alt = pagina.get_size(); texto = pagina.get_textpage(); achados = []
    tudo = texto.get_text_bounded().lower()
    for w in palavras:
        if w.lower() not in tudo: continue
        busca = texto.search(w, match_whole_word=True)
        while (o := busca.get_next()):
            caixas = [texto.get_rect(i) for i in range(texto.count_rects(*o))]
            if not caixas: continue
            x0, x1 = min(c[0] for c in caixas), max(c[2] for c in caixas)
            y0, y1 = alt - max(c[3] for c in caixas), alt - min(c[1] for c in caixas)
            if y0 >= TOPO and x1 <= larg - LADO: achados.append((w, x0, y0, x1, y1))
    texto.close()
    return achados, larg, alt


def _melhor_corte(achados, larg, alt, vistas):
    """janela de LARG x ALT que mostra mais palavras dela ainda não vistas: (nota, palavras na janela, recorte)"""
    novos = [a for a in achados if a[0] not in vistas]
    melhor = None
    for x in {a[1] for a in novos}:
        for y in {a[2] for a in novos}:
            cx, cy = max(0, min(x - 34, larg - LARG)), max(0, min(y - 48, alt - ALT))
            dentro = {a[0] for a in achados if a[1] >= cx and a[3] <= cx + LARG - 10 and a[2] >= cy + 20 and a[4] <= cy + ALT - 8}
            chave = (len(dentro - vistas) - cy / 100, -cx)           # perto do topo a página se explica: descer 100 pt só por 1 palavra a mais
            if melhor is None or chave > melhor[0]: melhor = (chave, dentro, (cx, cy, cx + LARG, cy + ALT))
    if not melhor: return 0, set(), None
    return len(melhor[1] - vistas) + .25 * len(melhor[1] & vistas), melhor[1], melhor[2]


def escolher(pdf, cand, n=2):
    import pypdfium2 as pdfium
    if not cand["palavras"]: return []
    with TRAVA_PDFIUM:
        doc = pdfium.PdfDocument(pdf)
        lidas = [(c, *_achar(doc[c["pagina"]], cand["palavras"])) for c in cand["paginas"]]
        doc.close()
    saida, vistas = [], set()
    while len(saida) < n:
        notas = [(*_melhor_corte(a, w, h, vistas), c) for c, a, w, h in lidas if c["pagina"] not in {s["pagina"] for s in saida}]
        notas = [x for x in notas if len(x[1]) >= MINIMO and len(x[1] - vistas) >= NOVAS]
        if not notas: break
        _, dentro, corte, c = max(notas, key=lambda x: x[0])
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
