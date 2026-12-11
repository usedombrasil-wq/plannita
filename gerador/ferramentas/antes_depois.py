"""Folha de comparação: capa, índice, página de estudo (ciclo/edital), mês e semana de uma receita.

    .venv/bin/python -m ferramentas.antes_depois receita.json saida.png
    .venv/bin/python -m ferramentas.antes_depois --juntar antes.png depois.png saida.png
"""
import io, json, sys

from PIL import Image, ImageDraw

from plannita.checagem import checar
from plannita.planner import gerar_planner, montar
from plannita.verificar import png_paginas

ESTUDO = ("ciclo_estudos", "edital", "grade_horario", "cornell", "escala_plantoes", "orcamento_mes")


def indices(rec):
    P = montar(checar(rec).receita); chaves = [k for k, _ in P.paginas]
    est = None
    for b in ESTUDO:
        k = next((i for i, p in enumerate(rec["paginas"]) if p["bloco"] == b), None)
        if k is not None and f"p{k}_0" in chaves: est = chaves.index(f"p{k}_0"); break
    sem = "sem1" if "sem1" in chaves else ("sem0" if "sem0" in chaves else None)
    return [i for i in (0, 1, est, chaves.index("m0") if "m0" in chaves else None, chaves.index(sem) if sem else None) if i is not None]


def folha(rec, escala=0.5):
    pdf, _ = gerar_planner(rec)
    ims = [Image.open(io.BytesIO(b)).convert("RGB") for b in png_paginas(pdf, indices(rec), escala)]
    h = max(i.height for i in ims); w = sum(i.width for i in ims) + 10 * (len(ims) - 1)
    c = Image.new("RGB", (w, h), "#E8E2DD"); x = 0
    for i in ims: c.paste(i, (x, 0)); x += i.width + 10
    return c


def juntar(antes, depois, saida):
    a, d = Image.open(antes), Image.open(depois); w = max(a.width, d.width)
    c = Image.new("RGB", (w, a.height + d.height + 70), "#FFFFFF"); g = ImageDraw.Draw(c)
    g.text((8, 6), "ANTES", fill="#3D2B33"); c.paste(a, (0, 28))
    g.text((8, a.height + 40), "DEPOIS", fill="#3D2B33"); c.paste(d, (0, a.height + 62))
    c.save(saida)


if __name__ == "__main__":
    if sys.argv[1] == "--juntar": juntar(*sys.argv[2:5])
    else:
        with open(sys.argv[1], encoding="utf-8") as f: folha(json.load(f)).save(sys.argv[2])
