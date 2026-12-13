"""Miniaturas das estéticas para a tela do visual (prévia ao vivo, sem IA).

Para cada estética do site e cada formato, desenha um planner padrão com o gerador e junta a capa e uma
página de semana numa imagem só: public/esteticas/<estetica>-<formato>.png. Rodar de novo quando o tema mudar:
    gerador/.venv/bin/python gerador/ferramentas/previas_esteticas.py
"""
import io, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image

from plannita.conversor import receita_padrao
from plannita.planner import gerar_planner
from plannita.tema import SITE
from plannita.verificar import png_paginas

SAIDA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "public", "esteticas")
ALTURA = 300          # px de cada página na miniatura (2x do que aparece na tela)


def miniatura(estetica, formato):
    rec = receita_padrao("bemestar", estetica, "", 2027, formato)
    rec["capa"]["titulo"] = "Meu planner"; rec["capa"]["subtitulo"] = None
    rec["paginas"] = [{"bloco": "semana", "repetir": "semanal"}]
    rec["abas_laterais"] = "meses"
    pdf, _ = gerar_planner(rec)
    # capa (0) e a 3ª semana (sem dias de outro ano): capa, índice, divisória e 12 meses vêm antes (semanas a partir de 15)
    from pypdf import PdfReader
    n = len(PdfReader(io.BytesIO(pdf)).pages)
    capa, semana = [Image.open(io.BytesIO(b)).convert("RGB") for b in png_paginas(pdf, [0, min(n - 1, 17)], 0.6)]
    def alt(im): return im.resize((round(im.width * ALTURA / im.height), ALTURA), Image.LANCZOS)
    capa, semana = alt(capa), alt(semana)
    gap = 12; tela = Image.new("RGB", (capa.width + semana.width + gap, ALTURA), (255, 255, 255))
    tela.paste(capa, (0, 0)); tela.paste(semana, (capa.width + gap, 0))
    return tela


if __name__ == "__main__":
    os.makedirs(SAIDA, exist_ok=True)
    for nome, base in SITE.items():
        if base == "livre": continue          # "Deixa com a gente" é desenhada em CSS com as cores do texto dela
        for fmt in ("deitado", "em_pe"):
            im = miniatura(nome, fmt)
            arq = os.path.join(SAIDA, f"{base}-{fmt}.png")
            im.save(arq, optimize=True)
            print(arq, im.size, os.path.getsize(arq) // 1024, "KB")
