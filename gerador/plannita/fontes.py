"""Fontes: lista fechada (todas OFL, em fontes/). A receita escolhe pelo nome da família."""
import os
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

PASTA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fontes")
_ok = set()


def _reg(alias, arquivo):
    if alias not in _ok:
        pdfmetrics.registerFont(TTFont(alias, os.path.join(PASTA, arquivo + ".ttf"))); _ok.add(alias)
    return alias


# família -> (arquivo do título, tamanho base do título)
TITULO = {
    "Fredoka": ("Fredoka-SemiBold", 30), "Quicksand": ("Quicksand-Bold", 30), "Nunito": ("Nunito-ExtraBold", 28),
    "Cormorant": ("Cormorant-Light", 40), "Playfair": ("Playfair-Bold", 32), "Playfair Itálico": ("Playfair-Italic", 34),
    "Playfair Leve": ("Playfair-Regular", 34), "Caveat": ("Caveat-Bold", 40), "DM Sans": ("DMSans-Bold", 28),
    "Manrope": ("Manrope-ExtraBold", 28),
}
# família do texto -> (normal, negrito)
TEXTO = {
    "Quicksand": ("Quicksand-Medium", "Quicksand-Bold"), "Nunito": ("Nunito-Regular", "Nunito-SemiBold"),
    "DM Sans": ("DMSans-Regular", "DMSans-Medium"), "Manrope": ("Manrope-Regular", "Manrope-SemiBold"),
}
# combinações prontas (provisórias, até chegarem as referências visuais): título, texto, cursiva
COMBINACOES = {
    "fofa": ("Fredoka", "Quicksand", "Caveat"),           # redondinha, alegre
    "elegante": ("Playfair Leve", "DM Sans", "Playfair Itálico"),  # serifada, delicada
    "caderno": ("Caveat", "Nunito", "Caveat"),            # escrita à mão
}
# letra cursiva de detalhe
SCRIPT = {"Caveat": "Caveat-Bold", "Playfair Itálico": "Playfair-Italic", "Cormorant Itálico": "Cormorant-Italic", "Caveat Leve": "Caveat-Regular"}


def titulo(familia):
    arq, tam = TITULO[familia]; return _reg(arq, arq), tam


def texto(familia):
    n, b = TEXTO[familia]; return _reg(n, n), _reg(b, b)


def script(nome):
    arq = SCRIPT[nome]; return _reg(arq, arq)


def registrar(arquivo):
    return _reg(arquivo, arquivo)
