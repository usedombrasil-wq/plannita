"""Verificação de links internos com pypdf: todo link aponta para um destino que existe no PDF."""
import io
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


def png_paginas(pdf_bytes, indices, escala=0.6):
    """PNGs (bytes) de algumas páginas, para a prévia."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(pdf_bytes); saida = []
    for i in indices:
        if 0 <= i < len(doc):
            b = io.BytesIO(); doc[i].render(scale=escala).to_pil().convert("RGB").save(b, "PNG", optimize=True); saida.append(b.getvalue())
    return saida
