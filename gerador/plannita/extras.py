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
    """matérias citadas no planner para virar as abas do caderno (mesma ordem e mesmas cores do planner)"""
    from .planner import materias_da_receita
    return materias_da_receita(rec)


# ===================================================================== caderno
def gerar_caderno(receita):
    inicio = time.time(); rec = _receita_ok(receita); cfg = rec.extras.caderno
    mats = list(cfg.materias) or _materias_do_planner(rec) or PADRAO_MATERIAS
    t = tema_da_receita(rec.tema.model_dump(exclude_none=True)); f = formato_de(rec.formato)
    P = Planner(t, f, rec.ano, rec.mes_inicio, rec.semana_comeca, rec.nome or "")
    P.abas = [(m, f"c{k}") for k, m in enumerate(mats)]; P.abas_min = 7
    for m in _materias_do_planner(rec): P.cor_materia(m)       # mesma ordem de cores do planner
    P.abas_cores = [P.cor_materia(m) for m in mats]
    n = cfg.paginas_por_materia; nome1 = (rec.nome or "").split(" ")[0]
    P.tem_meses = False
    for k, m in enumerate(mats): P.secao(m, f"c{k}", f"{n} páginas {cfg.estilo}s", n + 1, grupo="Matérias", cor=P.cor_materia(m))

    P.add("capa", lambda c: (desenhar_capa(c, t, f, "Meu caderno", rec.capa.titulo, rec.nome or None, ano=rec.ano), link(c, "indice", 0, 0, f.w, f.h)))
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


# figurinhas de frase (guia visual, seção 6): etiqueta, texto em curva, retrô bold e carimbo; sempre com contorno branco
def _frase_etiqueta(t, texto, k, tam=20):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    fonte = t.f_negrito; w = stringWidth(texto, fonte, tam) + 56; h = tam * 2.2; cor = t.acentos[k % len(t.acentos)]

    def fn(c, cx, cy):
        from .adorno import etiqueta
        caixa(c, cx - w / 2 - 6, cy - h / 2 - 6, w + 12, h + 12, h / 2, fill="#FFFFFF")
        etiqueta(c, cx, cy, texto, t, tam, fundo=cor, cor=t.txt_acento, largura_max=w)
    return w + 12, h + 12, fn


def _frase_curva(t, texto, k, tam=19):
    """texto em arco por cima de um enfeite, sobre um disco"""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    fonte = t.f_titulo; larg = stringWidth(texto, fonte, tam)
    R = max(52, larg / math.pi * 1.25); cor = t.acentos[k % len(t.acentos)]
    enf = (list(t.enfeites) or ["coracao"])[k % max(1, len(t.enfeites) or 1)]

    def fn(c, cx, cy):
        c.saveState(); c.setFillColor("#FFFFFF"); c.circle(cx, cy, R + tam * 0.9 + 6, fill=1, stroke=0)
        c.setFillColor(t.tinto(cor, 0.35)); c.circle(cx, cy, R + tam * 0.9, fill=1, stroke=0); c.restoreState()
        desenhar(c, enf, cx, cy - R * 0.08, R * 0.5, t, k, contorno="#FFFFFF")
        ang_total = larg / R; a = math.pi / 2 + ang_total / 2
        for ch in texto:
            wc = stringWidth(ch, fonte, tam); a -= wc / R / 2
            x = cx + R * math.cos(a); y = cy + R * math.sin(a)
            c.saveState(); c.translate(x, y); c.rotate(math.degrees(a) - 90)
            c.setFont(fonte, tam); c.setFillColor(t.tinta); c.drawCentredString(0, -tam * 0.3, ch); c.restoreState()
            a -= wc / R / 2
    d = 2 * (R + tam * 0.9 + 6)
    return d, d, fn


def _frase_retro(t, texto, k, tam=24):
    """letra display bold (Shrikhand), com sombra chapada e contorno branco"""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from . import fontes
    fonte = fontes.titulo("Shrikhand")[0]; cor = t.acentos[k % len(t.acentos)]
    ls = quebrar_curto(texto); w = max(stringWidth(l, fonte, tam) for l in ls) + 40; h = len(ls) * tam * 1.15 + 34

    def fn(c, cx, cy):
        caixa(c, cx - w / 2, cy - h / 2, w, h, 18, fill="#FFFFFF")
        caixa(c, cx - w / 2 + 6, cy - h / 2 + 6, w - 12, h - 12, 14, fill=cor)
        y = cy + (len(ls) - 1) * tam * 0.575 - tam * 0.34
        for l in ls:
            txt(c, cx + 2, y - 2, l, fonte, tam, t.tinta, "center"); txt(c, cx, y, l, fonte, tam, "#FFFFFF", "center"); y -= tam * 1.15
    return w, h, fn


def _frase_carimbo(t, texto, k, tam=15):
    """carimbo: borda dupla, texto em caixa-alta, levemente girado"""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    fonte = t.f_negrito; ls = quebrar_curto(texto.upper(), 16)
    w = max(stringWidth(l, fonte, tam) for l in ls) + 48; h = len(ls) * tam * 1.25 + 36; cor = t.forte

    def fn(c, cx, cy):
        c.saveState(); c.translate(cx, cy); c.rotate(-6 if k % 2 else 5)
        caixa(c, -w / 2 - 6, -h / 2 - 6, w + 12, h + 12, 10, fill="#FFFFFF")
        caixa(c, -w / 2, -h / 2, w, h, 8, fill=t.papel, stroke=cor, lw=2.4)
        caixa(c, -w / 2 + 6, -h / 2 + 6, w - 12, h - 12, 5, stroke=cor, lw=0.9)
        y = (len(ls) - 1) * tam * 0.625 - tam * 0.34
        for l in ls: txt(c, 0, y, l, fonte, tam, cor, "center"); y -= tam * 1.25
        c.restoreState()
    return w + 30, h + 30, fn


def quebrar_curto(texto, limite=18):
    ps, ls, at = texto.split(), [], ""
    for p in ps:
        if at and len(at) + 1 + len(p) > limite: ls.append(at); at = p
        else: at = (at + " " + p).strip()
    if at: ls.append(at)
    return ls[:3]


ESTILOS_FRASE = [_frase_etiqueta, _frase_curva, _frase_retro, _frase_carimbo]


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
    for j, fr in enumerate((list(cfg.frases) + FRASES)[:8]):   # metade das figurinhas são frases, cada uma num estilo
        estilo = ESTILOS_FRASE[j % len(ESTILOS_FRASE)] if j < 4 else _selo
        w, h, fn = estilo(t, fr, j) if estilo is not _selo else _selo(t, fr, j, enf[j % len(enf)])
        figs.append(_Fig(f"frase-{_slug(fr)}", w, h, fn))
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


def contorno_branco(img, escala=4, pt=3.5):
    """recorte de figurinha: contorno branco uniforme (pt pontos) em volta de tudo que não é transparente"""
    from PIL import Image, ImageFilter
    raio = max(2, int(round(pt * escala)))
    img = img.convert("RGBA"); pad = raio + 2
    base = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0)); base.paste(img, (pad, pad))
    # a arte é o que tem cor (o branco antigo do desenho não conta), pra o contorno sair redondo e igual em volta
    r_, g_, b_, a_ = base.split()
    from PIL import ImageChops
    claro = ImageChops.darker(ImageChops.darker(r_, g_), b_).point(lambda v: 255 if v > 238 else 0)
    arte = ImageChops.subtract(a_.point(lambda v: 255 if v > 24 else 0), claro)
    if not arte.getbbox(): arte = a_.point(lambda v: 255 if v > 24 else 0)   # figurinha toda branca: usa o desenho
    k = 2 * raio + 1
    borda = arte.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(0.8))
    branco = Image.new("RGBA", base.size, (255, 255, 255, 255)); branco.putalpha(borda)
    out = Image.alpha_composite(branco, base)
    out.putalpha(ImageChops.multiply(out.getchannel("A"), borda.point(lambda v: 255 if v > 0 else 0)))
    return out


def guia_goodnotes(t, f=None):
    """PDF de 1 página: como importar as figurinhas no app (3 passos)"""
    from reportlab.pdfgen import canvas
    from .base import caixa
    w, h = 834, 1194
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(w, h)); c.setTitle("Como usar suas figurinhas · Plannita")
    c.setFillColor(t.papel); c.rect(0, 0, w, h, fill=1, stroke=0)
    txt(c, 70, h - 120, "Como usar suas figurinhas", t.f_titulo, 34, t.tinta)
    txt(c, 70, h - 154, "3 passos, uma vez só. Depois é só arrastar pra página.", t.f_texto, 15, t.suave)
    passos = [
        ("Salve os arquivos", ["Abra o ZIP no iPad (toque nele no app Arquivos) ou no tablet.",
                               "A pasta figurinhas tem um PNG por figurinha, com fundo transparente",
                               "e contorno branco, como figurinha de papel."]),
        ("Importe no GoodNotes", ["Abra o planner, toque no ícone de Elementos (a estrelinha) e em +.",
                                  "Crie uma coleção, por exemplo \"Minhas figurinhas\".",
                                  "Toque em Importar, escolha os PNGs da pasta figurinhas e confirme."]),
        ("Use no planner", ["Com a ferramenta Elementos aberta, toque na figurinha e arraste pra página.",
                            "Mude o tamanho pelos cantos. Ela fica salva na coleção para todos os meses.",
                            "Outros apps: use \"inserir imagem\" ou o laço para colar da folha-de-figurinhas.pdf."]),
    ]
    y = h - 230
    for k, (tit, linhas_) in enumerate(passos):
        caixa(c, 70, y - 190, w - 140, 190, 16, stroke=t.linha_forte, lw=0.8)
        c.setFillColor(t.destaque); c.circle(120, y - 50, 28, fill=1, stroke=0)
        txt(c, 120, y - 61, str(k + 1), t.f_titulo, 30, t.tinta, "center")
        txt(c, 170, y - 58, tit, t.f_titulo, 22, t.tinta)
        for j, l in enumerate(linhas_): txt(c, 170, y - 98 - j * 24, l, t.f_texto, 13.5, t.tinta)
        y -= 230
    txt(c, w / 2, 70, "Plannita · figurinhas digitais pra uso pessoal", t.f_texto, 11, t.suave, "center")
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
        img = contorno_branco(img, escala)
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


def _da_biblioteca(rec):
    """figurinhas ilustradas da biblioteca fixa (rodada final): os kits do planner dela + universal e laços"""
    from reportlab.lib.utils import ImageReader
    from .biblioteca import kits_do_planner, figurinhas
    kits = kits_do_planner(rec)
    for k in ("universal", "lacos", "estrelas_lua"):
        if len(kits) < 8 and k not in kits: kits.append(k)
    figs, arquivos = [], []
    for kit, _, nome, arq in figurinhas(kits):
        img = ImageReader(arq); iw, ih = img.getSize(); e = 88 / max(iw, ih)
        figs.append(_Fig(f"{kit}-{_slug(nome)}", iw * e, ih * e,
                         lambda c, cx, cy, img=img, w=iw * e, h=ih * e: c.drawImage(img, cx - w / 2, cy - h / 2, w, h, mask="auto")))
        arquivos.append(arq)
    return figs, arquivos


def gerar_figurinhas(receita):
    inicio = time.time(); rec = _receita_ok(receita)
    t = tema_da_receita(rec.tema.model_dump(exclude_none=True)); f = formato_de(rec.formato)
    ilustradas, arquivos = _da_biblioteca(rec)
    # as ilustradas vêm da biblioteca; as desenhadas em código ficam só as de texto (frases, nome, dias, etiquetas, meses)
    texto = [g for g in _lista_figurinhas(rec, t) if not g.nome.startswith("enfeite") or not ilustradas]
    figs = ilustradas + texto
    def _rgba(a):   # a biblioteca guarda em paleta (leve); a cliente recebe RGBA, que todo app aceita
        from PIL import Image
        b = io.BytesIO(); Image.open(a).convert("RGBA").save(b, "PNG", optimize=True); return b.getvalue()
    pngs = [(f"{i + 1:02d}-{g.nome}.png", _rgba(a)) for i, (g, a) in enumerate(zip(ilustradas, arquivos))]
    pngs += [(f"{len(pngs) + i + 1:02d}-{n.split('-', 1)[1]}", b) for i, (n, b) in enumerate(_pngs(_pdf_soltas(texto), texto))]
    folha, pags = _folha(rec, t, f, figs)
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dado in pngs: z.writestr(f"figurinhas/{nome}", dado)
        z.writestr("folha-de-figurinhas.pdf", folha)
        z.writestr("como-usar-no-goodnotes.pdf", guia_goodnotes(t))
    return zbuf.getvalue(), {"figurinhas": len(pngs), "folha_pdf": folha, "folha_paginas": pags,
                             "arquivo": nome_arquivo(rec, " figurinhas")[:-4] + ".zip", "segundos": round(time.time() - inicio, 2)}
