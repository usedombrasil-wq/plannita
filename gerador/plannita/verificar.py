"""Verificação de links internos com pypdf: todo link aponta para um destino que existe no PDF."""
import io, threading
from pypdf import PdfReader
from pypdf.generic import IndirectObject


def _v(o): return o.get_object() if isinstance(o, IndirectObject) else o


def links_quebrados(pdf_bytes):
    """Devolve (nº de links, lista de problemas). Lista vazia = tudo certo."""
    r = PdfReader(io.BytesIO(pdf_bytes))
    destinos = set(r.named_destinations.keys())
    total, quebrados = 0, []
    for n, pg in enumerate(r.pages):
        for a in pg.get("/Annots") or []:
            a = _v(a)
            if a.get("/Subtype") != "/Link": continue
            total += 1
            dest = a.get("/Dest")
            if dest is None and a.get("/A") is not None:
                acao = _v(a["/A"])
                if acao.get("/S") == "/URI": quebrados.append(f"página {n + 1}: link externo ({acao.get('/URI')})"); continue
                dest = acao.get("/D")
            dest = _v(dest)
            if isinstance(dest, (list, tuple)) or hasattr(dest, "__len__") and not isinstance(dest, str):
                continue  # destino explícito (página), sempre existe
            if str(dest) not in destinos: quebrados.append(f"página {n + 1}: destino '{dest}' não existe")
    return total, quebrados


# o pdfium não aceita duas threads ao mesmo tempo (derruba o processo inteiro, com SIGABRT). O serviço FastAPI atende
# em várias threads, então todo uso do pdfium passa por esta trava.
TRAVA_PDFIUM = threading.Lock()


def png_paginas(pdf_bytes, indices, escala=0.6):
    """PNGs (bytes) de algumas páginas, para a prévia."""
    import pypdfium2 as pdfium
    imgs = []
    with TRAVA_PDFIUM:
        doc = pdfium.PdfDocument(pdf_bytes)
        for i in indices:
            if 0 <= i < len(doc): imgs.append(doc[i].render(scale=escala).to_pil().convert("RGB"))
        doc.close()
    saida = []
    for img in imgs:
        b = io.BytesIO(); img.save(b, "PNG", optimize=True); saida.append(b.getvalue())
    return saida


def espaco_vazio(png, fundo, f, escala, topo_conteudo=66, celula=24, alcance=600):
    """fração da área de conteúdo da página (abaixo do título) que ficou SEM USO: células só com a cor do fundo que
    também não estão dentro de uma caixa, tabela ou grade, nem entre duas pautas. Uma célula vazia com traço dos quatro lados (até `alcance`
    pt) é espaço de escrever, não sobra. png: bytes da página renderizada em `escala`; fundo: (r, g, b) 0-255."""
    import io as _io
    from PIL import Image
    im = Image.open(_io.BytesIO(png)).convert("RGB")
    k = im.width / f.w; px = lambda v: int(round(v * k))
    x0, x1, ytop, ybot = px(f.x0), px(f.x1), px(f.h - (f.y1 - topo_conteudo)), px(f.h - f.y0)
    passo = max(4, px(celula)); vazias = total = 0
    dados = im.load(); fr, fg, fb = fundo; W, A = im.size
    tinta = lambda xx, yy: abs(dados[xx, yy][0] - fr) + abs(dados[xx, yy][1] - fg) + abs(dados[xx, yy][2] - fb) > 5
    lim = px(alcance)

    def fechada(cx, cy):
        mx, my = cx + passo // 2, cy + passo // 2

        def acha(dx, dy, lim_):
            xx, yy = mx, my
            for _ in range(lim_):
                xx += dx; yy += dy
                if not (0 <= xx < W and 0 <= yy < A): return False
                if tinta(xx, yy): return True
            return False
        if all(acha(dx, dy, lim) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))): return True   # dentro de caixa
        return acha(0, 1, px(40)) and acha(0, -1, px(40))     # entre duas pautas próximas: espaço de escrever

    for cy in range(ytop, ybot - passo + 1, passo):
        for cx in range(x0, x1 - passo + 1, passo):
            total += 1; vazia = True
            for yy in range(cy, cy + passo):          # pixel a pixel: as linhas finas (0,45 pt) têm 1 px
                for xx in range(cx, cx + passo):
                    if tinta(xx, yy): vazia = False; break
                if not vazia: break
            vazias += vazia and not fechada(cx, cy)
    return vazias / max(1, total)
