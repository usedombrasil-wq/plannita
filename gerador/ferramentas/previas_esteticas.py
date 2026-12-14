"""Miniaturas das estéticas para a tela do visual (prévia ao vivo, sem IA).

Para cada estética do site e cada formato, desenha um planner padrão com o gerador e guarda a capa inteira e o
topo de uma semana em zoom: public/esteticas/<estetica>-<formato>-capa.png e -semana.png. Rodar de novo quando o tema mudar:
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
LARGURA = 622         # px do zoom da semana (2x dos ~311 px que ele ocupa num celular de 375 px)
ALT_CAPA = 240        # px da capa (2x de 120)
PROPORCAO = 1.83      # largura/altura do recorte da semana


def miniatura(estetica, formato):
    """-> (capa inteira, recorte de cima da semana: título e primeiros dias, em zoom)"""
    rec = receita_padrao("bemestar", estetica, "", 2027, formato)
    rec["capa"]["titulo"] = "Meu planner"; rec["capa"]["subtitulo"] = None
    rec["paginas"] = [{"bloco": "semana", "repetir": "semanal"}]
    rec["abas_laterais"] = "meses"
    pdf, _ = gerar_planner(rec)
    # capa (0) e a 3ª semana (sem dias de outro ano): capa, índice, divisória e 12 meses vêm antes (semanas a partir de 15)
    capa, semana = [Image.open(io.BytesIO(b)).convert("RGB") for b in png_paginas(pdf, [0, 17], 2.0)]
    capa = capa.resize((round(capa.width * ALT_CAPA / capa.height), ALT_CAPA), Image.LANCZOS)
    w = round(semana.width * (0.58 if formato == "deitado" else 0.62)); h = round(w / PROPORCAO)
    semana = semana.crop((0, 0, w, h)).resize((LARGURA, round(LARGURA / PROPORCAO)), Image.LANCZOS)
    return capa, semana


if __name__ == "__main__":
    os.makedirs(SAIDA, exist_ok=True)
    for arq in os.listdir(SAIDA): os.remove(os.path.join(SAIDA, arq))
    for nome, base in SITE.items():
        if base == "livre": continue          # "Deixa com a gente" é desenhada em CSS com as cores do texto dela
        for fmt in ("deitado", "em_pe"):
            for parte, im in zip(("capa", "semana"), miniatura(nome, fmt)):
                arq = os.path.join(SAIDA, f"{base}-{fmt}-{parte}.png")
                im.save(arq, optimize=True)
                print(arq, im.size, os.path.getsize(arq) // 1024, "KB")
