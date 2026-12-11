"""Mede o espaço em branco de cada página de uma ou mais receitas (meta: até 20% da área de conteúdo).

    .venv/bin/python -m ferramentas.espaco receita.json [...] [--formato em_pe] [--todas]
Sem --todas, mede uma página por seção (a primeira)."""
import json, sys

from plannita.checagem import checar
from plannita.formato import de as formato_de
from plannita.planner import gerar_planner, montar
from plannita.verificar import espaco_vazio, png_paginas

ESCALA = 0.5


def medir(rec, todas=False):
    rec = checar(rec).receita.model_dump(); P = montar(checar(rec).receita)
    chaves = [k for k, _ in P.paginas]
    idx = list(range(2, len(chaves))) if todas else [1] + [chaves.index(s[1]) for s in P.secoes]
    pdf, _ = gerar_planner(rec); f = formato_de(rec["formato"]); t = P.t
    fundo = tuple(round(v * 255) for v in (t.fundo.red, t.fundo.green, t.fundo.blue))
    rot = {s[1]: s[0] for s in P.secoes}; rot['indice'] = 'Índice'
    return [(rot.get(chaves[i], chaves[i]), round(espaco_vazio(png, fundo, f, ESCALA), 3))
            for i, png in zip(idx, png_paginas(pdf, idx, ESCALA))]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fmt = sys.argv[sys.argv.index("--formato") + 1] if "--formato" in sys.argv else None
    for arq in args:
        if arq in ("em_pe", "deitado"): continue
        rec = json.load(open(arq, encoding="utf-8"))
        if fmt: rec["formato"] = fmt
        for nome, v in medir(rec, "--todas" in sys.argv):
            print(f"{arq.split('/')[-1]:28s} {rec['formato']:8s} {nome:16s} {v:5.0%}{'  <-- acima de 20%' if v > 0.2 else ''}")
