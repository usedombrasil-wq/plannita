"""Renderiza capa + página do mês de vários temas, nos dois formatos, e junta numa imagem por tema.
Uso: .venv/bin/python ferramentas/amostra_temas.py <pasta-de-saída>"""
import io, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont
from plannita.tema import tema_da_receita, desenhar_capa
from plannita.formato import DEITADO, EM_PE
from plannita.motor import Planner, pagina_mes

TEMAS = {
    "1-zen": ({"base": "zen"}, "Planner de estudos 2027", "Biomedicina · 3º semestre"),
    "2-visao": ({"base": "visao"}, "Caderno de visão 2027", "2027"),
    "3-dark_pastel": ({"base": "dark_pastel"}, "Vestibular de medicina", "Bia · 2027"),
    "4-syllabus": ({"base": "syllabus"}, "Syllabus de 75 dias", "o semestre de você"),
    "5-plannita_2027": ({"base": "plannita_2027"}, "Plannita 2027", "planner digital"),
    "6-livre-nuvens": ({"base": "livre", "fundo": "#F3F7FC", "papel": "#FFFFFF", "tinta": "#2E3A59", "marca": "#7DA7D9",
                        "acentos": ["#BFD7F2", "#D9CCF2", "#F6D6E4", "#CFE8F0", "#E6E0F7", "#FBE3C8"],
                        "fonte_titulo": "Quicksand", "fonte_texto": "Quicksand", "enfeites": ["nuvem", "estrela"], "capa": "padrao"},
                       "Meu ano nas nuvens", "Lara · 2027"),
    "7-livre-girassol": ({"base": "livre", "fundo": "#FBF3DC", "papel": "#FFFDF6", "tinta": "#4A3A1E", "marca": "#E8B83A",
                          "acentos": ["#E8B83A", "#7FA35B", "#F2D98A", "#B9CF8E", "#D9A441", "#9DBF7A"],
                          "fonte_titulo": "Fredoka", "fonte_texto": "Quicksand", "enfeites": ["girassol", "folha"], "capa": "canto"},
                         "Plantões & residência", "Júlia · 2027"),
    "8-zen-lua": ({"base": "zen", "acentos": ["#C9D3E3", "#A9B7CF", "#D8D3C5", "#B4BFD4", "#9FAAC2", "#CDC6B5"], "enfeites": ["lua", "estrela"]},
                  "Diário da lua", "Nina · 2027"),
}


def render(tema_rt, f, titulo, sub):
    t = tema_da_receita(tema_rt)
    P = Planner(t, f, 2027, 1, "segunda", "")
    P.secao("Mês", "m0"); P.secao("Metas", "x"); P.secao("Hábitos", "y")
    P.add("capa", lambda c: desenhar_capa(c, t, f, titulo, sub, None))
    P.add("m0", lambda c: pagina_mes(P, c, 0, ["Foco do mês", "Provas", "Notas"]))
    for k in ["indice", "x", "y"] + [f"m{i}" for i in range(1, 12)]: P.add(k, lambda c: None)  # destinos vazios só pra amostra
    buf = io.BytesIO(); P.montar(buf, titulo)
    pdf = pdfium.PdfDocument(buf.getvalue())
    return [pdf[k].render(scale=0.5).to_pil().convert("RGB") for k in range(2)], t


def main(saida):
    os.makedirs(saida, exist_ok=True)
    for nome, (rt, titulo, sub) in TEMAS.items():
        imgs = []
        for f in (DEITADO, EM_PE):
            pags, t = render(rt, f, titulo, sub); imgs += pags
        alt = max(i.height for i in imgs); larg = sum(i.width for i in imgs) + 20 * (len(imgs) + 1)
        folha = Image.new("RGB", (larg, alt + 70), "#F2EEEC"); x = 20
        for im in imgs: folha.paste(im, (x, 50)); x += im.width + 20
        ImageDraw.Draw(folha).text((20, 15), f"{nome}  ·  base {t.base}  ·  enfeites {t.enfeites or '-'}  ·  ajustes: {t.ajustes or '-'}", fill="#333", font=ImageFont.load_default(size=22))
        folha.save(os.path.join(saida, nome + ".png"))
        print("ok", nome, folha.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "saida/amostras")
