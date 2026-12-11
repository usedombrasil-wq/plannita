"""Junta algumas páginas de um PDF numa imagem só, para conferir.
Uso: .venv/bin/python ferramentas/folha_paginas.py arquivo.pdf saida.png [páginas, ex.: 1,2,5,40] [colunas]"""
import sys
import pypdfium2 as pdfium
from PIL import Image


def folha(pdf_bytes, paginas, cols=4, larg=560):
    doc = pdfium.PdfDocument(pdf_bytes)
    imgs = []
    for p in paginas:
        if 0 <= p < len(doc):
            pg = doc[p]; esc = larg / pg.get_width()
            imgs.append(pg.render(scale=esc).to_pil().convert("RGB"))
    alt = max(i.height for i in imgs); rows = (len(imgs) + cols - 1) // cols
    out = Image.new("RGB", (cols * (larg + 16) + 16, rows * (alt + 16) + 16), "#E9E4E1")
    for k, im in enumerate(imgs):
        r, c = divmod(k, cols); out.paste(im, (16 + c * (larg + 16), 16 + r * (alt + 16)))
    return out


if __name__ == "__main__":
    pdf = open(sys.argv[1], "rb").read()
    n = len(pdfium.PdfDocument(pdf))
    pags = [int(x) - 1 for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else list(range(min(n, 8)))
    folha(pdf, pags, int(sys.argv[4]) if len(sys.argv) > 4 else 4).save(sys.argv[2])
