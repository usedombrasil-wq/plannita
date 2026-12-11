"""Exemplos preenchidos da prévia (qualidade 3): 7 nichos x 4 páginas (semana, to-do, rotina e uma página do nicho),
feitos UMA vez e guardados como imagens em public/exemplos-preenchidos/<nicho>/<pagina>.png.

Como funciona: o gerador desenha o planner em branco (em pé) e, enquanto desenha, este script anota onde ficam as
linhas de escrever e as bolinhas de tarefa de cada página. Depois escreve por cima com letra de mão, marca-texto
amarelo, checks, pílulas, 2 ou 3 figurinhas do tema e, se houver, 1 ou 2 "fotos coladas" (imagens de objetos geradas
por IA, guardadas em ferramentas/exemplos_fotos/<nicho>-*.png). Por fim põe a página num iPad (plannita.mockup).

    PYTHONPATH=. .venv/bin/python -m ferramentas.exemplos_preenchidos [nicho ...] [--saida DIR]
"""
import glob, io, json, os, random, sys
from unittest import mock

from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen.canvas import Canvas

from plannita.extras import _lista_figurinhas, _pdf_soltas, _pngs
from plannita.formato import de as formato_de
from plannita.mockup import ipad
from plannita.planner import gerar_planner, montar
from plannita.receita import Receita
from plannita.tema import tema_da_receita
from plannita.verificar import png_paginas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(os.path.dirname(RAIZ), "public", "exemplos-preenchidos")
FOTOS = os.path.join(RAIZ, "ferramentas", "exemplos_fotos")
ESCALA = 1.7
TINTA = [(38, 52, 105), (30, 30, 34)]          # caneta azul e preta
MARCA_TEXTO = (255, 230, 70, 120)

# ----------------------------------------------------------------------------- os 7 exemplos
NICHOS = {
    "estudante": {
        "tema": {"base": "livre", "familia": "A", "acentos": ["#B9A6E8"], "marca": "#6B5CA5", "enfeites": ["estrela"]},
        "pagina_nicho": {"bloco": "materias", "params": {"materias": ["Anatomia", "Bioquímica", "Histologia"], "folhas_cornell": 1,
                                                          "resumo": False, "provas": False}},
        "chave_nicho": "Anatomia",
        "semana": ["Aula 8h · Anatomia", "Lab de bioquímica", "Monitoria 14h", "Prova de histo!", "Grupo de estudo",
                   "Revisar caderno", "Descansar :)", "Entregar relatório"],
        "lista": ["Resumo cap. 4", "Lista de exercícios", "Imprimir apostila", "Mandar e-mail pro prof.", "Revisar flashcards",
                  "Comprar jaleco", "Ler artigo", "Separar marca-textos", "Agendar monitoria"],
        "nicho": ["Ossos do crânio", "frontal, parietal, temporal", "occipital, esfenoide", "etmoide", "Suturas: coronal,",
                  "sagital, lambdoide", "Fontanelas no bebê", "Revisar no atlas p. 32", "Pergunta pra monitoria"],
        "pilulas": ["PROVA", "ENTREGA"], "frase": "um dia de cada vez",
    },
    "concurso": {
        "tema": {"base": "livre", "familia": "A", "acentos": ["#A9CFE8"], "marca": "#2F5D8A", "enfeites": ["livro"]},
        "pagina_nicho": {"bloco": "ciclo_estudos", "params": {"materias": [{"nome": "Português", "horas": 3}, {"nome": "Direito constitucional", "horas": 2},
                         {"nome": "Raciocínio lógico", "horas": 2}, {"nome": "Informática", "horas": 1}]}},
        "chave_nicho": "Ciclo",
        "semana": ["Português 2h", "Questões de crase", "Direito const. 1h30", "Simulado 40 questões", "Revisão espaçada",
                   "Raciocínio lógico", "Folga!", "Corrigir simulado"],
        "lista": ["Baixar edital novo", "Resolver 30 questões", "Revisar erros", "Resumo de regência", "Pagar inscrição",
                  "Mapa mental de direitos", "Assistir aula 12", "Organizar ciclo"],
        "nicho": ["30 questões de crase", "Resumo de regência", "Revisar art. 5º", "Lógica: 20 questões", "Simulado sábado",
                  "Foi bem, errei pouco", "Faltou tempo pra info", "Próxima: mais lógica"], "pilulas": ["SIMULADO", "REVISÃO"], "frase": "constância vence",
    },
    "mae_casa": {
        "tema": {"base": "livre", "familia": "B", "acentos": ["#A7C4A0"], "marca": "#5E7F57", "enfeites": ["coracao"]},
        "pagina_nicho": {"bloco": "ficha", "params": {}}, "chave_nicho": "Ficha",
        "semana": ["Natação do Theo 17h", "Mercado da semana", "Vacina do Pipoca", "Reunião da escola", "Faxina leve",
                   "Almoço na vó", "Cinema em família", "Conta de luz"],
        "lista": ["Comprar fraldas", "Lista do mercado", "Levar o Pipoca no banho", "Lavar cortinas", "Agendar pediatra",
                  "Separar roupas de doação", "Pagar escola", "Presente da Lia"],
        "nicho": ["Pipoca", "vira-lata caramelo", "3 anos", "ração 2x ao dia", "ama bolinha", "veterinária: Dra. Lu",
                  "banho a cada 15 dias", "vacina em março"],
        "pilulas": ["ESCOLA", "PET"], "frase": "casa leve, coração leve",
    },
    "empreendedora": {
        "tema": {"base": "livre", "familia": "B", "acentos": ["#E8B4A0"], "marca": "#B5654A", "enfeites": ["laco"]},
        "pagina_nicho": {"bloco": "negocio", "params": {"nome": "Minha loja", "tipo": "loja_roupas", "paginas": ["pedidos"]}},
        "chave_nicho": "Pedidos",
        "semana": ["Postar look do dia", "Fotos da coleção", "Envio de 6 pedidos", "Live às 20h", "Repor estoque",
                   "Responder directs", "Folga", "Fechar caixa"],
        "lista": ["Comprar embalagens", "Etiquetas de envio", "Fotografar vestidos", "Cobrar fornecedor", "Legenda do post",
                  "Trocar tamanho da Bia", "Atualizar planilha", "Ideias de reels"],
        "nicho": ["#1023 · Carla", "vestido floral M", "#1024 · Ju", "calça wide 38", "#1025 · Mari", "cropped P",
                  "#1026 · Bia", "troca: M -> G"],
        "pilulas": ["ENVIO", "LIVE"], "frase": "feito é melhor que perfeito",
    },
    "financas": {
        "tema": {"base": "livre", "familia": "A", "acentos": ["#9ED9C7"], "marca": "#2E7D6B", "enfeites": ["estrela"]},
        "pagina_nicho": {"bloco": "orcamento_mes", "params": {}}, "chave_nicho": "Orçamento",
        "semana": ["Pagar aluguel", "Mercado R$ 180", "Dia sem gastar", "Guardar R$ 50", "Conta de luz",
                   "Feira R$ 40", "Planejar o mês", "Revisar fatura"],
        "lista": ["Cancelar assinatura", "Negociar internet", "Separar reserva", "Anotar gastos do fim de semana",
                  "Pagar boleto da facul", "Vender o que não uso", "Juntar pra viagem"],
        "nicho": ["Salário", "Freela", "Aluguel", "Mercado", "Transporte", "Lazer", "Guardei"],
        "pilulas": ["PAGO", "GUARDEI"], "frase": "cada real conta",
    },
    "bemestar": {
        "tema": {"base": "livre", "familia": "B", "acentos": ["#F4A6B8"], "marca": "#C2185B", "enfeites": ["flor"]},
        "pagina_nicho": {"bloco": "reflexao_mensal", "params": {}}, "chave_nicho": "Reflexão",
        "semana": ["Yoga 7h", "Caminhada", "Skincare + leitura", "Terapia 18h", "Jantar com a Ju",
                   "Feira e flores", "Dia do sofá", "Planejar a semana"],
        "lista": ["Beber 2L de água", "Dormir antes da meia-noite", "Ligar pra mãe", "Organizar o quarto", "Meditar 10 min",
                  "Ler 20 páginas", "Caminhar no parque"],
        "nicho": ["Voltei a caminhar", "e dormi melhor", "Me cobrei demais", "no trabalho", "Lição: pedir ajuda",
                  "e respeitar meu tempo", "leve", "Mais pausas"],
        "pilulas": ["EU", "PAUSA"], "frase": "devagar também é caminho",
    },
    "leitura": {
        "tema": {"base": "livre", "familia": "A", "acentos": ["#D9B8B0"], "marca": "#7A3E48", "enfeites": ["livro"]},
        "pagina_nicho": {"bloco": "leitura_review", "params": {}}, "chave_nicho": "Review",
        "semana": ["Ler 30 páginas", "Clube do livro 19h", "Terminar o romance", "Biblioteca", "Resenha no caderno",
                   "Sebo com a Mari", "Ler no parque", "Escolher o próximo"],
        "lista": ["Devolver livro", "Anotar citações", "Lista de desejos", "Organizar estante", "Marcar clube",
                  "Comprar marcador", "Escrever resenha"],
        "nicho": ["A casa do lago", "R. Moreira", "romance", "312", "02/03", "19/03", "Final emocionante,",
                  "chorei no cap. 18", "Personagem favorita:", "a avó Lúcia"],
        "pilulas": ["LIDO", "CLUBE"], "frase": "mais um capítulo",
    },
}

ROTINA = {"lembretes": None}


def receita_de(nicho):
    n = NICHOS[nicho]
    pags = [{"bloco": "semana", "repetir": "semanal"}, {"bloco": "todo_blocos"}, {"bloco": "rotina"}, n["pagina_nicho"]]
    return {"versao": 1, "nome": "Exemplo", "ano": 2027, "formato": "em_pe", "tema": n["tema"],
            "capa": {"titulo": "Meu planner"}, "paginas": pags, "frases": [n["frase"]] * 4}


# ----------------------------------------------------------------------------- desenho + anotação das linhas
def desenhar_e_mapear(rec):
    """gera o PDF e devolve (pdf, {página: {"linhas": [...], "bolas": [...]}})"""
    mapa = {}
    orig_line, orig_circle = Canvas.line, Canvas.circle

    def line(self, x1, y1, x2, y2):
        if abs(y1 - y2) < 0.01 and abs(x2 - x1) >= 40 and getattr(self, "_lineWidth", 1) < 0.6:   # só pauta fina
            mapa.setdefault(self.getPageNumber() - 1, {"linhas": [], "bolas": []})["linhas"].append((min(x1, x2), max(x1, x2), y1))
        return orig_line(self, x1, y1, x2, y2)

    def circle(self, x, y, r, stroke=1, fill=0):
        if 3.5 <= r <= 5 and stroke and not fill:
            mapa.setdefault(self.getPageNumber() - 1, {"linhas": [], "bolas": []})["bolas"].append((x, y, r))
        return orig_circle(self, x, y, r, stroke=stroke, fill=fill)

    with mock.patch.object(Canvas, "line", line), mock.patch.object(Canvas, "circle", circle):
        pdf, info = gerar_planner(rec)
    return pdf, mapa


# ----------------------------------------------------------------------------- escrita à mão
def _fonte(tam, negrito=False):
    return ImageFont.truetype(os.path.join(RAIZ, "fontes", "Caveat-Bold.ttf" if negrito else "Caveat-Regular.ttf"), int(tam))


def preencher(png, mapa, f, textos, rnd, figurinhas=(), fotos=(), pilulas=(), cor_pilula=(240, 200, 210), faixa=(0.3, 0.55)):
    im = Image.open(io.BytesIO(png)).convert("RGBA"); k = im.width / f.w
    camada = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(camada)
    px = lambda x, y: (x * k, (f.h - y) * k)
    linhas = [l for l in mapa.get("linhas", []) if l[2] < f.h - 96]       # abaixo do título
    # junta as linhas em colunas (mesmo começo), de cima para baixo
    cols = {}
    for x1, x2, y in linhas: cols.setdefault((round(x1 / 6), round(x2 / 6)), []).append((x1, x2, y))
    ordem = sorted(cols.values(), key=lambda v: (round(v[0][0] / 120), -max(l[2] for l in v)))
    fila = list(textos); escritos = []
    fonte = _fonte(15 * k)
    for col in ordem:
        col.sort(key=lambda l: -l[2])
        alvo_ = rnd.uniform(*faixa); seguindo = rnd.random() < 0.7    # escreve em blocos de 2 a 4 linhas, pela página toda
        for j, (x1, x2, y) in enumerate(col):
            if not fila: fila = list(textos); rnd.shuffle(fila)
            seguindo = rnd.random() < (0.62 if seguindo else alvo_ * 0.55)
            if not seguindo: continue
            s = fila.pop(0); larg = (x2 - x1 - 8) * k
            while fonte.getlength(s) > larg and len(s) > 3: s = s[:-1]
            tinta = TINTA[0] if rnd.random() < 0.8 else TINTA[1]
            x0, yb = px(x1 + 5 + rnd.uniform(0, 4), y + 2.5)
            if pilulas and rnd.random() < 0.07 and (x2 - x1) > 160:
                p = rnd.choice(pilulas); fp = _fonte(11 * k, True); wp = fp.getlength(p) + 14 * k
                d.rounded_rectangle((x0, yb - 15 * k, x0 + wp, yb - 1 * k), radius=7 * k, fill=cor_pilula + (255,))
                d.text((x0 + 7 * k, yb - 15.5 * k), p, font=fp, fill=(60, 40, 50, 255)); x0 += wp + 6 * k
            d.text((x0, yb - 19 * k), s, font=fonte, fill=tinta + (255,))
            escritos.append((x0, yb, fonte.getlength(s), x1, y))
    # marca-texto em 2 escritos
    marca = Image.new("RGBA", im.size, (0, 0, 0, 0)); dm = ImageDraw.Draw(marca)
    for x0, yb, w, *_ in rnd.sample(escritos, min(2, len(escritos))):
        dm.rounded_rectangle((x0 - 3 * k, yb - 13 * k, x0 + w + 3 * k, yb - 1 * k), radius=3 * k, fill=MARCA_TEXTO)
    im = Image.alpha_composite(im, marca)
    # checks nas bolinhas de tarefa ao lado de linhas escritas
    feitos = {(round(x1), round(y)) for *_, x1, y in escritos}
    for x, y, r in mapa.get("bolas", []):
        if any(abs(x + 10 - fx) < 6 and abs(y - 5 - fy) < 3 for fx, fy in feitos) and rnd.random() < 0.6:
            cx, cy = px(x, y)
            d.line([(cx - 4 * k, cy), (cx - 1 * k, cy + 4 * k), (cx + 6 * k, cy - 6 * k)], fill=TINTA[0] + (255,), width=int(2 * k))
    im = Image.alpha_composite(im, camada)
    # fotos coladas (com fita) e figurinhas
    for (foto, (fx, fy, fw, ang)) in fotos:
        ft = Image.open(foto).convert("RGB"); ft.thumbnail((int(fw * k), int(fw * k)))
        pol = Image.new("RGBA", (ft.width + int(16 * k), ft.height + int(40 * k)), (255, 255, 255, 255))
        pol.paste(ft, (int(8 * k), int(8 * k)))
        fita = Image.new("RGBA", (int(60 * k), int(18 * k)), (240, 225, 190, 190))
        pol.alpha_composite(fita, ((pol.width - fita.width) // 2, 0))
        pol = pol.rotate(ang, expand=True, resample=Image.BICUBIC)
        sombra = Image.new("RGBA", pol.size, (0, 0, 0, 60)); sombra.putalpha(pol.getchannel("A").point(lambda v: 50 if v else 0))
        x0, y0 = px(fx, fy); im.alpha_composite(sombra, (int(x0 + 4), int(y0 + 6))); im.alpha_composite(pol, (int(x0), int(y0)))
    for (fig, (gx, gy, gw, ang)) in figurinhas:
        g = Image.open(io.BytesIO(fig)).convert("RGBA"); g.thumbnail((int(gw * k), int(gw * k)))
        g = g.rotate(ang, expand=True, resample=Image.BICUBIC); x0, y0 = px(gx, gy)
        im.alpha_composite(g, (int(x0), int(y0)))
    b = io.BytesIO(); im.convert("RGB").save(b, "PNG", optimize=True); return b.getvalue()


# ----------------------------------------------------------------------------- um nicho
def fazer(nicho, saida=SAIDA, semente=7):
    n = NICHOS[nicho]; rec = receita_de(nicho)
    rec_ok = Receita.model_validate(rec); P = montar(rec_ok); f = formato_de("em_pe")
    chaves = [kk for kk, _ in P.paginas]; secs = {s[0]: chaves.index(s[1]) for s in P.secoes}
    alvo = {"semana": secs["Semana"] + 1, "todo": secs["To-do"], "rotina": secs["Rotina"],
            "nicho": next(i for r, i in secs.items() if n["chave_nicho"] in r)}
    pdf, mapa = desenhar_e_mapear(rec)
    t = tema_da_receita(rec["tema"]); figs = [g for g in _lista_figurinhas(rec_ok, t)][:12]
    pngs_fig = [b for _, b in _pngs(_pdf_soltas(figs), figs, escala=3)]
    # figurinhas feitas por IA para o nicho (ferramentas/imagens_ia.py) entram primeiro, com o mesmo contorno branco
    from plannita.extras import contorno_branco
    ia = []
    for arq in sorted(glob.glob(os.path.join(RAIZ, "ferramentas", "exemplos_figurinhas", f"{nicho}-[0-9]*.png"))):
        b = io.BytesIO(); contorno_branco(Image.open(arq), 1, 6).save(b, "PNG"); ia.append(b.getvalue())
    if ia: pngs_fig = [x for par in zip(ia, pngs_fig) for x in par] + ia[len(pngs_fig):]
    fotos = sorted(glob.glob(os.path.join(FOTOS, f"{nicho}-*.jpg")))
    os.makedirs(os.path.join(saida, nicho), exist_ok=True)
    textos = {"semana": n["semana"] + n["lista"], "todo": n["lista"], "rotina": n["semana"], "nicho": n["nicho"] or n["lista"]}
    cor_p = tuple(int(n["tema"]["acentos"][0][i:i + 2], 16) for i in (1, 3, 5))
    for j, (nome, pag) in enumerate(alvo.items()):
        rnd = random.Random(semente + j)
        png = png_paginas(pdf, [pag], ESCALA)[0]
        figs_pag = [(pngs_fig[(j * 2 + q) % len(pngs_fig)], pos) for q, pos in enumerate(
            [(f.w - 160, f.h - 70, 70, -8), (f.w - 150, 130, 80, 10)])] if pngs_fig else []
        fts = []
        if fotos and nome in ("semana", "nicho"):
            fts = [(fotos[(j // 3) % len(fotos)], (f.w - 330, 330 if nome == "semana" else 420, 190, -5))]
        cheio = preencher(png, mapa.get(pag, {}), f, textos[nome] if textos[nome] else n["lista"], rnd, figs_pag, fts,
                          n["pilulas"], cor_p, (0.15, 0.35) if nome == "rotina" else (0.3, 0.55))
        with open(os.path.join(saida, nicho, f"{nome}.png"), "wb") as arq: arq.write(ipad(cheio, largura=1100))
    return [os.path.join(saida, nicho, f"{x}.png") for x in alvo]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = sys.argv[sys.argv.index("--saida") + 1] if "--saida" in sys.argv else SAIDA
    if "--saida" in sys.argv: args.remove(saida)
    for nicho in args or list(NICHOS):
        print(nicho, fazer(nicho, saida))
