"""Fontes: lista fechada (todas do Google Fonts, licença SIL OFL 1.1: fontes/OFL.txt e fontes/licencas/).
A receita escolhe pelo nome da família. Todas com os acentos do português (ç, ã, õ, é, ê...), conferidos no teste.
DM Serif Display, Dancing Script e Shrikhand vieram do repositório google/fonts em 11/12/2026. Fraunces veio do repositório
oficial da fonte (undercasetype/Fraunces), na versão estática "72pt Soft SemiBold": a variável do Google Fonts sai no
peso Black no PDF. Dancing Script é variável e sai no peso normal (o que queremos)."""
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
    "Manrope": ("Manrope-ExtraBold", 28), "DM Serif Display": ("DMSerifDisplay-Regular", 34),
    "Fraunces": ("Fraunces72ptSoft-SemiBold", 34), "Shrikhand": ("Shrikhand-Regular", 28),
}
# família do texto -> (normal, negrito)
TEXTO = {
    "Quicksand": ("Quicksand-Medium", "Quicksand-Bold"), "Nunito": ("Nunito-Regular", "Nunito-SemiBold"),
    "DM Sans": ("DMSans-Regular", "DMSans-Medium"), "Manrope": ("Manrope-Regular", "Manrope-SemiBold"),
}
# as 6 combinações do seletor (guia visual, seção 3): título, texto, cursiva de detalhe. Só títulos e capa mudam.
COMBINACOES = {
    "elegante": ("DM Serif Display", "DM Sans", "Playfair Itálico"),   # família A: serifa editorial
    "editorial": ("Fraunces", "DM Sans", "Cormorant Itálico"),         # família A: serifa macia
    "caderno": ("Caveat", "Quicksand", "Caveat"),                       # A ou B: letra à mão
    "romantica": ("Playfair Itálico", "DM Sans", "Dancing Script"),     # família A: serifa itálica + cursiva
    "fofa": ("Fredoka", "Quicksand", "Caveat"),                         # família B: a da marca
    "retro": ("Shrikhand", "Nunito", "Caveat"),                         # família B: display arredondada bold
}
# nome no seletor do site e família de visual de cada combinação
NOMES = {"elegante": "Elegante", "editorial": "Editorial suave", "caderno": "Caderno", "romantica": "Romântica",
         "fofa": "Fofa", "retro": "Retrô"}
FAMILIA = {"elegante": "A", "editorial": "A", "caderno": "A", "romantica": "A", "fofa": "B", "retro": "B"}
# letra cursiva de detalhe
SCRIPT = {"Caveat": "Caveat-Bold", "Playfair Itálico": "Playfair-Italic", "Cormorant Itálico": "Cormorant-Italic", "Caveat Leve": "Caveat-Regular",
          "Dancing Script": "DancingScript"}


def titulo(familia):
    arq, tam = TITULO[familia]; return _reg(arq, arq), tam


def texto(familia):
    n, b = TEXTO[familia]; return _reg(n, n), _reg(b, b)


def script(nome):
    arq = SCRIPT[nome]; return _reg(arq, arq)


def registrar(arquivo):
    return _reg(arquivo, arquivo)
