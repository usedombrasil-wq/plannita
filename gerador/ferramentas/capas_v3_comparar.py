"""Capas v3: gera as sete personas de referência e os casos difíceis pelo gerador real (gerar_planner, flag ligada)
e monta folhas lado a lado "referência x resultado".

    .venv/bin/python ferramentas/capas_v3_comparar.py [pasta das referências] [-o saida/capas_v3]

A pasta das referências é a design/capas-plannita-v3 (padrão: ~/Documents/plannita-v2/design/capas-plannita-v3).
As personas ficam em testes/capas_v3_personas.json: são fictícias e só servem para comparar."""
import argparse, io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw, ImageFont

from plannita.planner import gerar_planner
from plannita.verificar import png_paginas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERSONAS = os.path.join(RAIZ, "testes", "capas_v3_personas.json")
FONTE = os.path.join(RAIZ, "fontes", "DMSans-Medium.ttf")


def receita(p):
    return {"ano": p.get("ano", 2027), "nome": p.get("nome"), "formato": p["formato"],
            "tema": {k: p[k] for k in ("fundo", "tinta", "marca") if p.get(k)},
            "capa": {"titulo": p["titulo"]}, "paginas": [{"bloco": "notas"}],
            "nichos_exemplo": p.get("nichos_exemplo", []), "figurinhas_kits": p.get("figurinhas_kits", []),
            "modelo_capa": p.get("modelo"), "figurinhas_capa": p.get("figurinhas", [])}


def capa_png(rec, largura=640):
    pdf, info = gerar_planner(rec, capas_v3=True)
    im = Image.open(io.BytesIO(png_paginas(pdf, [0], 1.0)[0])).convert("RGB")
    return im.resize((largura, round(im.height * largura / im.width)), Image.LANCZOS), info


def rotulo(im, texto):
    alto = 46; nova = Image.new("RGB", (im.width, im.height + alto), "white"); nova.paste(im, (0, alto))
    ImageDraw.Draw(nova).text((12, 12), texto, fill=(60, 50, 50), font=ImageFont.truetype(FONTE, 20))
    return nova


def lado_a_lado(imgs, gap=24):
    w = sum(i.width for i in imgs) + gap * (len(imgs) + 1); h = max(i.height for i in imgs) + gap * 2
    folha = Image.new("RGB", (w, h), (238, 235, 232)); x = gap
    for i in imgs: folha.paste(i, (x, gap)); x += i.width + gap
    return folha


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("refs", nargs="?", default=os.path.expanduser("~/Documents/plannita-v2/design/capas-plannita-v3"))
    ap.add_argument("-o", "--saida", default=os.path.join(RAIZ, "saida", "capas_v3"))
    a = ap.parse_args(); os.makedirs(a.saida, exist_ok=True)
    dados = json.load(open(PERSONAS, encoding="utf-8"))
    for p in dados["personas"]:
        res, info = capa_png(receita(p))
        ref = Image.open(os.path.join(a.refs, "exemplos", p["id"], "capa.png")).convert("RGB")
        ref = ref.resize(res.size, Image.LANCZOS)
        lado_a_lado([rotulo(ref, f"Referência · {p['id']}"), rotulo(res, f"Gerador · {info['modelo_capa']} · {p['formato']}")]) \
            .save(os.path.join(a.saida, f"{p['id']}.png"))
        print("ok", p["id"])
    for p in dados["dificeis"]:
        imgs = []
        for modelo in ("inicial", "estampa", "ano"):
            for fmt in ("em_pe", "deitado"):
                im, _ = capa_png(receita({**p, "modelo": modelo, "formato": fmt}), 420 if fmt == "deitado" else 300)
                imgs.append(rotulo(im, f"{modelo} · {'em pé' if fmt == 'em_pe' else 'deitado'}"))
        lado_a_lado(imgs, 16).save(os.path.join(a.saida, f"dificil-{p['id']}.png"))
        print("ok", p["id"])


if __name__ == "__main__":
    main()
