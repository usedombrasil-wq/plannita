"""Order bumps no mesmo tema do planner: caderno digital e figurinhas digitais.

gerar_caderno(receita)     -> (pdf_bytes, info)
gerar_figurinhas(receita)  -> (zip_bytes, info)   ZIP com os PNGs (fundo transparente) e a folha-resumo em PDF"""
import io, math, re, time, unicodedata, zipfile

from .base import txt, caber, cortar, caixa, linhas, link, MESES, MES_AB
from .blocos import BLOCOS, Ctx
from .enfeites import desenhar
from .formato import de as formato_de
from .motor import Planner, DIAS
from .planner import ErroReceita, _desenhar, nome_arquivo
from .tema import tema_da_receita, desenhar_capa

PADRAO_MATERIAS = ["Ideias", "Estudos", "Listas", "Projetos", "Diário", "Rascunhos"]


def _receita_ok(receita):
    from .checagem import checar
    res = checar(receita)
    if not res.ok: raise ErroReceita(res.problemas)
    return res.receita


def _materias_do_planner(rec):
    """matérias citadas no planner (edital, ciclo, horário) para virar as abas do caderno"""
    nomes = []
    for pg in rec.paginas:
        p = pg.params or {}
        if pg.bloco in ("edital", "ciclo_estudos"): nomes += [m.get("nome", "") for m in p.get("materias", []) if isinstance(m, dict)]
    vistos, saida = set(), []
    for n in nomes:
        k = n.strip().lower()
        if k and k not in vistos: vistos.add(k); saida.append(n.strip()[:24])
    return saida[:12]


# ===================================================================== caderno
def gerar_caderno(receita):
    inicio = time.time(); rec = _receita_ok(receita); cfg = rec.extras.caderno
    mats = list(cfg.materias) or _materias_do_planner(rec) or PADRAO_MATERIAS
    t = tema_da_receita(rec.tema.model_dump(exclude_none=True)); f = formato_de(rec.formato)
    P = Planner(t, f, rec.ano, rec.mes_inicio, rec.semana_comeca, rec.nome or "")
    P.abas = [(m, f"c{k}") for k, m in enumerate(mats)]; P.abas_min = 7
    n = cfg.paginas_por_materia; nome1 = (rec.nome or "").split(" ")[0]
    for k, m in enumerate(mats): P.secao(m, f"c{k}", f"{n} páginas {cfg.estilo}s", n + 1)

    P.add("capa", lambda c: (desenhar_capa(c, t, f, "Meu caderno", rec.capa.titulo, rec.nome or None), link(c, "indice", 0, 0, f.w, f.h)))
    ctx_i = Ctx(P=P, t=t, f=f, receita=rec, p=BLOCOS["indice"].Params(), titulo=f"Caderno de {nome1}" if nome1 else "Meu caderno",
                secao="indice")
    P.add("indice", lambda c: _desenhar(P, BLOCOS["indice"], ctx_i, c))
    notas = BLOCOS["notas"]; pn = notas.Params(estilo=cfg.estilo)
    for k, m in enumerate(mats):
        chaves = [f"c{k}"] + [f"c{k}p{j}" for j in range(n)]
        P.add(chaves[0], lambda c, k=k, m=m, ch=chaves: _divisoria(P, c, k, m, ch))
        for j in range(n):
            ctx = Ctx(P=P, t=t, f=f, receita=rec, p=pn, i=j, n=n, mes=k, secao=f"c{k}", titulo=m,
                      ant=chaves[j], prox=chaves[j + 2] if j < n - 1 else None)
            P.add(chaves[j + 1], lambda c, ctx=ctx: _desenhar(P, notas, ctx, c))
    buf = io.BytesIO(); pags = P.montar(buf, f"Caderno · {rec.capa.titulo} · Plannita")
    return buf.getvalue(), {"paginas": pags, "arquivo": nome_arquivo(rec, " caderno"), "materias": mats,
                            "segundos": round(time.time() - inicio, 2)}


def _divisoria(P, c, k, materia, chaves):
    t, f = P.t, P.f
    P.moldura(c, f"c{k}", k)
    cor = t.acentos[k % len(t.acentos)]; cx = f.x0 + f.largura / 2; cy = f.y0 + f.altura * 0.58
    bw, bh = min(520, f.largura - 60), 230
    caixa(c, cx - bw / 2, cy - bh / 2, bw, bh, 26, fill=cor)
    caixa(c, cx - bw / 2 + 10, cy - bh / 2 + 10, bw - 20, bh - 20, 20, fill=t.caixa)
    if t.enfeites: desenhar(c, t.enfeites[k % len(t.enfeites)], cx, cy + 58, 26, t, k + 1)
    tam = caber(c, materia, t.f_titulo, 40, bw - 60, 18)
    txt(c, cx, cy - 14, materia, t.f_titulo, tam, t.tinta, "center")
    txt(c, cx, cy - 46, f"{len(chaves) - 1} páginas · toque para começar", t.f_texto, 12, t.suave, "center")
    link(c, chaves[1], cx - bw / 2, cy - bh / 2, bw, bh)
    y = cy - bh / 2 - 40
    for r in ("Professor(a)", "Objetivo", "Datas importantes"):
        if y - 30 < f.y0: break
        txt(c, cx - bw / 2, y, r + ":", t.f_negrito, 11, t.suave)
        wl = c.stringWidth(r + ":", t.f_negrito, 11) + 8
        c.setStrokeColor(t.linha); c.setLineWidth(0.8); c.line(cx - bw / 2 + wl, y - 2, cx + bw / 2, y - 2); y -= 36


# ===================================================================== figurinhas
GERAIS = ["Hoje", "Importante", "Feito!", "Lembrete", "Não esquecer", "Prazo", "Aniversário", "Pausa", "Foco"]
POR_BLOCO = {
    "edital": ["Simulado", "Questões", "Revisão", "Edital"], "ciclo_estudos": ["Estudar", "Ciclo"],
    "cornell": ["Prova", "Trabalho", "Aula", "Entrega"], "grade_horario": ["Prova", "Trabalho"],
    "orcamento_mes": ["Pago", "Salário", "Conta", "Guardei!"], "dividas": ["Quitada!", "Parcela"],
    "desafio_economia": ["Guardei!"], "escala_plantoes": ["Plantão", "Folga", "Troca"],
    "treino": ["Treino", "Descanso"], "leitura": ["Lendo", "Terminei!"], "diario": ["Dia bom", "Gratidão"],
    "rotina": ["Rotina", "Autocuidado"],
}
FRASES = ["Um dia de cada vez", "Você consegue!", "Orgulho de mim", "Respira fundo", "Missão cumprida", "Bora!"]


class _Fig:
    def __init__(self, nome, w, h, fn): self.nome, self.w, self.h, self.fn = nome, w, h, fn


def _slug(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "figurinha"


def _pilula(t, texto, k, tam=20):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    w = stringWidth(texto, t.f_negrito, tam) + 34; h = tam + 20; cor = t.acentos[k % len(t.acentos)]

    def fn(c, cx, cy):
        caixa(c, cx - w / 2 - 5, cy - h / 2 - 5, w + 10, h + 10, h / 2 + 5, fill="#FFFFFF")
        caixa(c, cx - w / 2, cy - h / 2, w, h, h / 2, fill=cor)
        txt(c, cx, cy - tam * 0.34, texto, t.f_negrito, tam, t.txt_acento, "center")
    return w + 10, h + 10, fn


def _selo(t, texto, k, enfeite=None, tam=22):
    """frase num cartão arredondado, com um enfeite em cima"""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    fonte = t.f_script or t.f_titulo
    w = max(150, stringWidth(texto, fonte, tam) + 44); h = 74 if enfeite else 58; cor = t.acentos[k % len(t.acentos)]

    def fn(c, cx, cy):
        caixa(c, cx - w / 2 - 6, cy - h / 2 - 6, w + 12, h + 12, 22, fill="#FFFFFF")
        caixa(c, cx - w / 2, cy - h / 2, w, h, 18, fill=t.caixa if not t.escuro else t.fundo, stroke=cor, lw=3)
        txt(c, cx, cy - h / 2 + 18, texto, fonte, tam, t.tinta, "center")
        if enfeite: desenhar(c, enfeite, cx, cy + h / 2 - 4, 15, t, k, contorno="#FFFFFF")
    return w + 12, h + 30, fn


def _lista_figurinhas(rec, t):
    figs, k = [], 0
    enf = list(t.enfeites) or ["coracao", "estrela", "brilho"]
    var = math.ceil(15 / len(enf))
    for e in enf:
        for v in range(var):
            if len([g for g in figs if g.nome.startswith("enfeite")]) >= 15: break
            s = 34 if v % 2 == 0 else 26
            figs.append(_Fig(f"enfeite-{e}-{v + 1}", s * 2.6, s * 2.6,
                             lambda c, cx, cy, e=e, v=v, s=s: desenhar(c, e, cx, cy, s, t, v, contorno="#FFFFFF")))
    cfg = rec.extras.figurinhas
    for j, fr in enumerate((list(cfg.frases) + FRASES)[:6]):
        w, h, fn = _selo(t, fr, j, enf[j % len(enf)]); figs.append(_Fig(f"frase-{_slug(fr)}", w, h, fn))
    nome1 = (rec.nome or "").split(" ")[0]
    for j, s in enumerate([nome1, rec.capa.titulo][: 2 if nome1 else 1]):
        if not s: continue
        w, h, fn = _selo(t, s, j + 3, enf[(j + 1) % len(enf)]); figs.append(_Fig(f"nome-{_slug(s)}", w, h, fn))
    for j, d in enumerate(DIAS[0]):
        w, h, fn = _pilula(t, d, j, 18); figs.append(_Fig(f"dia-{_slug(d)}", w, h, fn))
    blocos = {pg.bloco for pg in rec.paginas}
    palavras = list(cfg.palavras) + [p for b in POR_BLOCO if b in blocos for p in POR_BLOCO[b]] + GERAIS
    vistos = set()
    for p in palavras:
        if p.lower() in vistos: continue
        vistos.add(p.lower()); w, h, fn = _pilula(t, p, k); k += 1; figs.append(_Fig(f"etiqueta-{_slug(p)}", w, h, fn))
    for j, m in enumerate(MESES):
        w, h, fn = _pilula(t, m, j, 18); figs.append(_Fig(f"mes-{j + 1:02d}-{_slug(m)}", w, h, fn))
    return figs[:60]


def _pdf_soltas(figs, margem=10):
    """um PDF com uma figurinha por página, do tamanho dela (vira PNG transparente)"""
    from reportlab.pdfgen import canvas
    buf = io.BytesIO(); c = canvas.Canvas(buf)
    for g in figs:
        c.setPageSize((g.w + 2 * margem, g.h + 2 * margem)); g.fn(c, g.w / 2 + margem, g.h / 2 + margem); c.showPage()
    c.save(); return buf.getvalue()


def _pngs(pdf, figs, escala=4):
    import pypdfium2 as pdfium
    from .verificar import TRAVA_PDFIUM
    with TRAVA_PDFIUM:   # pdfium: uma thread por vez
        doc = pdfium.PdfDocument(pdf)
        imgs = [doc[i].render(scale=escala, fill_color=(255, 255, 255, 0), may_draw_forms=False).to_pil().convert("RGBA")
                for i in range(len(figs))]
        doc.close()
    saida = []
    for i, (g, img) in enumerate(zip(figs, imgs)):
        caixa_ = img.getchannel("A").getbbox()
        if caixa_: img = img.crop(caixa_)
        b = io.BytesIO(); img.save(b, "PNG", optimize=True); saida.append((f"{i + 1:02d}-{g.nome}.png", b.getvalue()))
    return saida


def _folha(rec, t, f, figs):
    """folha-resumo: todas as figurinhas em páginas do mesmo formato do planner, para copiar com o laço do app"""
    from reportlab.pdfgen import canvas
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(f.w, f.h)); c.setTitle("Figurinhas · Plannita"); c.setAuthor("Plannita")
    margem, gap = 40, 18; y = None; pag = 0

    def nova():
        nonlocal y, pag
        if pag: c.showPage()
        pag += 1; c.setFillColor(t.fundo); c.rect(0, 0, f.w, f.h, fill=1, stroke=0)
        txt(c, margem, f.h - 56, "Suas figurinhas", t.f_titulo, 26, t.tinta)
        txt(c, margem, f.h - 78, "use o laço do seu app para copiar e colar no planner", t.f_texto, 12, t.suave)
        y = f.h - 104

    nova(); x = margem; alt = 0
    for g in figs:
        if x + g.w > f.w - margem: x = margem; y -= alt + gap; alt = 0
        if y - g.h < margem: nova(); x = margem; alt = 0
        g.fn(c, x + g.w / 2, y - g.h / 2); x += g.w + gap; alt = max(alt, g.h)
    c.save(); return buf.getvalue(), pag


def gerar_figurinhas(receita):
    inicio = time.time(); rec = _receita_ok(receita)
    t = tema_da_receita(rec.tema.model_dump(exclude_none=True)); f = formato_de(rec.formato)
    figs = _lista_figurinhas(rec, t)
    pngs = _pngs(_pdf_soltas(figs), figs)
    folha, pags = _folha(rec, t, f, figs)
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dado in pngs: z.writestr(f"figurinhas/{nome}", dado)
        z.writestr("folha-de-figurinhas.pdf", folha)
    return zbuf.getvalue(), {"figurinhas": len(pngs), "folha_pdf": folha, "folha_paginas": pags,
                             "arquivo": nome_arquivo(rec, " figurinhas")[:-4] + ".zip", "segundos": round(time.time() - inicio, 2)}
