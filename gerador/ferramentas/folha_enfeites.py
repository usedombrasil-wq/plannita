"""Folha de conferência da biblioteca de enfeites: cada enfeite chapado e com contorno, em vários temas.
Uso: .venv/bin/python ferramentas/folha_enfeites.py <pasta-de-saída>"""
import io, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pypdfium2 as pdfium
from reportlab.pdfgen import canvas
from reportlab.lib.colors import white
from plannita.enfeites import CATALOGO, DA_CLIENTE, desenhar
from plannita.tema import tema_da_receita


TEMAS = {
    "rosa": {"base": "livre"},
    "girassol": {"base": "livre", "fundo": "#FBF3DC", "papel": "#FFFDF6", "tinta": "#4A3A1E", "marca": "#E8B83A",
                 "acentos": ["#E8B83A", "#7FA35B", "#F2D98A", "#B9CF8E", "#D9A441", "#9DBF7A"]},
    "dark_pastel": {"base": "dark_pastel"},
}
COLS, CEL = 10, 92


def folha(nome_tema, rt):
    t = tema_da_receita(rt)
    linhas = (len(DA_CLIENTE) + COLS - 1) // COLS
    W, H = COLS * CEL + 40, linhas * CEL * 2 + 70
    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(W, H))
    c.setFillColor(t.fundo); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(t.tinta); c.setFont(t.f_negrito, 14); c.drawString(20, H - 30, f"Enfeites ({len(DA_CLIENTE)}) · tema {nome_tema} · em cima chapado, embaixo com contorno (figurinha)")
    for k, nome in enumerate(DA_CLIENTE):
        col, lin = k % COLS, k // COLS
        x = 20 + col * CEL + CEL / 2; y = H - 60 - lin * CEL * 2 - CEL / 2
        desenhar(c, nome, x, y + 6, 28, t, k)
        desenhar(c, nome, x, y - CEL + 10, 28, t, k, contorno=white)
        c.setFillColor(t.suave); c.setFont(t.f_texto, 7.5); c.drawCentredString(x, y - CEL - 30, CATALOGO[nome][1])
    c.showPage(); c.save()
    return pdfium.PdfDocument(buf.getvalue())[0].render(scale=1.6).to_pil()


if __name__ == "__main__":
    saida = sys.argv[1] if len(sys.argv) > 1 else "saida/enfeites"; os.makedirs(saida, exist_ok=True)
    for n, rt in TEMAS.items():
        folha(n, rt).save(os.path.join(saida, f"enfeites-{n}.png")); print("ok", n)
