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
        # quadros: a frase certa em cada quadro da página do nicho (palavras-chave, resumo, anotações), sem sorteio
        "quadros": [["Ossos do neurocrânio", "Suturas do crânio", "O que são fontanelas?"],
                    ["Fontanelas: espaços entre os ossos do crânio do bebê", "O neurocrânio protege o encéfalo"],
                    ["O neurocrânio tem 8 ossos", "Pares: parietal e temporal", "Ímpares: frontal, occipital, esfenoide e etmoide",
                     "Suturas: coronal, sagital e lambdoide", ("PROVA", "Revisar no atlas p. 32")]],
        "pilulas": ["PROVA", "ENTREGA", "AULA"], "frase": "um dia de cada vez",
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
                  "Foi bem, errei pouco", "Faltou tempo pra info", "Próxima: mais lógica"], "pilulas": ["SIMULADO", "REVISÃO", "PROVA"], "frase": "constância vence",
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
        "pilulas": ["ESCOLA", "PET", "MÉDICO"], "frase": "casa leve, coração leve",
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
        "pilulas": ["ENVIO", "LIVE", "REUNIÃO"], "frase": "feito é melhor que perfeito",
        "tabela": [["12/03", "Carla", "vestido floral M", "89", "ok", "ok"], ["12/03", "Ju", "calça wide 38", "120", "ok", ""],
                   ["13/03", "Mari", "cropped P", "59", "", ""]],
    },
    "financas": {
        "tema": {"base": "livre", "familia": "A", "acentos": ["#9ED9C7"], "marca": "#2E7D6B", "enfeites": ["estrela"]},
        "pagina_nicho": {"bloco": "orcamento_mes", "params": {}}, "chave_nicho": "Orçamento",
        "semana": ["Pagar aluguel", "Mercado R$ 180", "Dia sem gastar", "Guardar R$ 50", "Conta de luz",
                   "Feira R$ 40", "Planejar o mês", "Revisar fatura"],
        "lista": ["Cancelar assinatura", "Negociar internet", "Separar reserva", "Anotar gastos do fim de semana",
                  "Pagar boleto da facul", "Vender o que não uso", "Juntar pra viagem"],
        "nicho": ["Salário", "Freela", "Aluguel", "Mercado", "Transporte", "Lazer", "Guardei"],
        "pilulas": ["PAGO", "GUARDEI", "VENCE"], "frase": "cada real conta",
    },
    "bemestar": {
        "tema": {"base": "livre", "familia": "B", "acentos": ["#F4A6B8"], "marca": "#C2185B", "enfeites": ["flor"]},
        "pagina_nicho": {"bloco": "reflexao_mensal", "params": {}}, "chave_nicho": "Reflexão",
        "semana": ["Yoga 7h", "Caminhada", "Skincare + leitura", "Terapia 18h", "Jantar com a Ju",
                   "Feira e flores", "Dia do sofá", "Planejar a semana"],
        "lista": ["Beber 2L de água", "Dormir antes da meia-noite", "Ligar pra mãe", "Organizar o quarto", "Meditar 10 min",
                  "Ler 20 páginas", "Caminhar no parque"],
        # quadros: deu certo, não deu, lições, meu mês em uma palavra, próximo mês
        "quadros": [["Voltei a caminhar", "Dormi melhor"], ["Me cobrei demais"], ["Pedir ajuda", ("PAUSA", "Respeitar meu tempo")],
                    ["Leveza"], ["Fazer mais pausas"]],
        "foto_nicho": (140, 113, 78),           # x, topo e largura: no vazio embaixo de "Áreas da vida", sem cobrir texto
        "pilulas": ["EU", "PAUSA", "TERAPIA"], "frase": "devagar também é caminho",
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
        "pilulas": ["LIDO", "CLUBE", "META"], "frase": "mais um capítulo",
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
        if abs(x1 - x2) < 0.01 and abs(y2 - y1) >= 40 and getattr(self, "_lineWidth", 1) < 0.6:   # colunas de tabela
            mapa.setdefault(self.getPageNumber() - 1, {"linhas": [], "bolas": []}).setdefault("verticais", []).append((x1, min(y1, y2), max(y1, y2)))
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


def blocos_da_pagina(mapa, f):
    """linhas de escrever -> blocos (colunas de linhas com o mesmo espaçamento; um salto maior abre outro bloco).
    Linhas muito espaçadas (divisórias entre dias) não são de escrever e ficam de fora."""
    cols = {}
    for x1, x2, y in mapa.get("linhas", []):
        if y < f.h - 96: cols.setdefault((round(x1), round(x2)), []).append(y)
    blocos = []
    for (x1, x2), ys in cols.items():
        ys = sorted(set(round(y, 1) for y in ys), reverse=True)
        if len(ys) < 2:
            continue
        passo = min(ys[i] - ys[i + 1] for i in range(len(ys) - 1))
        if passo > 60: continue
        atual = [ys[0]]
        for a, b in zip(ys, ys[1:]):
            if a - b > passo * 1.4: blocos.append({"x1": x1, "x2": x2, "ys": atual, "passo": passo}); atual = []
            atual.append(b)
        blocos.append({"x1": x1, "x2": x2, "ys": atual, "passo": passo})
    for b in blocos: b["topo"], b["base"] = b["ys"][0] + b["passo"] * 0.8, b["ys"][-1]
    return sorted(blocos, key=lambda b: (round(b["x1"] / 150), -b["topo"]))


def quantos(nome, b, rnd):
    """quantos itens escrever no bloco: pouco texto, como num planner de verdade"""
    n = len(b["ys"])
    if nome == "semana": return min(n, rnd.choice([1, 2, 2]) if n <= 8 else 4)
    if nome == "todo": return min(n, rnd.choice([2, 3, 4]))
    if nome == "rotina": return min(n, rnd.choice([0, 1, 1, 2]) if n <= 6 else 3)
    return min(n, rnd.choice([3, 4, 5]) if n > 8 else 2)


def _sobrepoe(a, b, folga=6):
    return not (a[2] + folga < b[0] or b[2] + folga < a[0] or a[3] + folga < b[1] or b[3] + folga < a[1])


def _linhas_tabela(mapa, f):
    """tabela de linhas altas (pedidos, orçamento): linhas que cruzam a página e as colunas"""
    largas = [(x1, x2, y) for x1, x2, y in mapa.get("linhas", []) if x2 - x1 > f.largura * 0.7]
    if len(largas) < 3: return None
    hs = sorted({round(y, 1) for _, _, y in largas}, reverse=True)
    xa, xb = min(l[0] for l in largas), max(l[1] for l in largas)
    vs = sorted({round(x, 1) for x, _, _ in mapa.get("verticais", []) if xa + 5 < x < xb - 5})
    return hs, [xa] + vs + [xb]


def _encurtar(s, fonte, larg):
    while fonte.getlength(s) > larg and len(s) > 3: s = s[:-1]
    return s


CURTAS = ["Água", "Ler", "Sono"]               # hábitos: ao lado da foto só cabe uma palavra


def _frase_inteira(s, pagina, vizinhas, textos, larg, k):
    """(frase, fonte) para uma linha em que o texto não coube: nunca corta palavra. Tenta a própria frase, depois uma que ainda não
    está na página, depois uma que não está no mesmo quadro; por último, uma palavra curta. A letra pode diminuir até 15%"""
    outras = sorted(dict.fromkeys(textos), key=len, reverse=True)
    for opcoes in ([s], [x for x in outras if x not in pagina], outras, CURTAS):
        for tam in (18.5, 17, 15.8):
            fonte = _fonte(tam * k, True)
            for x in opcoes:
                if x not in vizinhas and fonte.getlength(x) <= larg: return x, fonte
    raise ValueError(f"nenhuma frase cabe inteira no lugar de {s!r}")


def preencher(png, mapa, f, nome, textos, rnd, figurinhas=(), fotos=(), pilulas=(), cores_pilula=((240, 200, 210),), tabela=None, quadros=None):
    im = Image.open(io.BytesIO(png)).convert("RGBA"); k = im.width / f.w
    camada = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(camada)
    px = lambda x, y: (x * k, (f.h - y) * k)
    blocos = blocos_da_pagina(mapa, f)
    grade = _linhas_tabela(mapa, f) if tabela else None
    if grade:   # metades da tabela viram lugar de figurinha (sem escrita: ys vazio)
        hs, bordas = grade; meio = (hs[0] + hs[-1]) / 2
        blocos += [{"x1": bordas[0], "x2": bordas[-1], "ys": [], "passo": 0, "topo": hs[0], "base": meio},
                   {"x1": bordas[0], "x2": bordas[-1], "ys": [], "passo": 0, "topo": meio, "base": hs[-1]}]
    # lugares ocupados (em pt, retângulos x0, y0, x1, y1 com y para cima): fotos primeiro
    ocupado = [(fx - 4, fy - fw * 1.25, fx + fw + 24, fy + 8) for _, (fx, fy, fw, _) in fotos]
    # figurinhas grandes AO LADO do conteúdo: no fim de blocos largos, reservando a direita do bloco
    tam = 138 if nome != "rotina" else 112
    reserva = {}
    cand = [b for b in blocos if b["x2"] - b["x1"] >= tam + 120 and b["topo"] - b["base"] >= tam * 0.55]
    rnd.shuffle(cand)
    for b in sorted(cand, key=lambda b: -(b["topo"] - b["base"])):
        if len(reserva) >= len(figurinhas): break
        cy = (b["topo"] + b["base"]) / 2
        r = (b["x2"] - tam - 2, cy - tam / 2, b["x2"] - 2, cy + tam / 2)
        if r[3] > f.h - 100 or r[1] < 20 or any(_sobrepoe(r, o, 20) for o in ocupado): continue
        reserva[id(b)] = r; ocupado.append(r)
    fila = list(textos); rnd.shuffle(fila); escritos = []; linhas = []
    fonte = _fonte(18.5 * k, True); fp = _fonte(12 * k, True)
    if quadros and len(quadros) != len(blocos): raise ValueError(f"{nome}: {len(blocos)} quadros na página, {len(quadros)} com frases")
    for b, frases in zip(blocos, quadros or ()):                             # frases escolhidas: cada uma no seu quadro
        for y, s in zip(b["ys"], frases):
            p, s = s if isinstance(s, tuple) else (None, s)
            x0, yb = px(b["x1"] + 5 + rnd.uniform(0, 3), y + 2.5); pilula = None
            if p: pilula = (x0, fp.getlength(p) + 14 * k, p); x0 += pilula[1] + 6 * k
            ate = min([b["x2"] - 6] + [o[0] - 8 for o in ocupado if b["x1"] < o[0] < b["x2"] and o[1] - 10 < y + 20 and y - 4 < o[3] + 10])
            if fonte.getlength(s) > ate * k - x0: raise ValueError(f"não cabe na linha: {s!r}")
            linhas.append({"s": s, "curta": s, "x0": x0, "yb": yb, "x1": b["x1"], "y": y, "bloco": id(b), "pilula": pilula,
                           "tinta": TINTA[0] if rnd.random() < 0.8 else TINTA[1]})
    for b in () if quadros else blocos:
        n = quantos(nome, b, rnd)
        limite = (reserva[id(b)][0] - 8) if id(b) in reserva else b["x2"] - 6
        for o in ocupado[:len(fotos)]:                                   # não escreve por baixo da foto
            if o[0] > b["x1"] and _sobrepoe(o, (b["x1"], b["base"], b["x2"], b["topo"])): limite = min(limite, o[0] - 6)
        for y in b["ys"][:n]:
            if not fila: fila = list(textos); rnd.shuffle(fila)
            usados = {e["curta"] for e in linhas}
            s = next((t for t in fila if t not in usados), fila[0]); fila.remove(s)
            x0, yb = px(b["x1"] + 5 + rnd.uniform(0, 3), y + 2.5); pilula = None
            if pilulas and rnd.random() < (0.32 if nome in ("semana", "todo", "rotina") else 0.15) and limite - b["x1"] > 150:
                p = rnd.choice(pilulas); wp = fp.getlength(p) + 14 * k
                pilula = (x0, wp, p); x0 += wp + 6 * k
            # só a figurinha ou a foto na altura DESTA linha tira espaço dela ("curta" só decide o sorteio das próximas frases)
            ate = min([b["x2"] - 6] + [o[0] - 8 for o in ocupado if b["x1"] < o[0] < b["x2"] and o[1] - 10 < y + 20 and y - 4 < o[3] + 10])
            linhas.append({"s": s, "curta": _encurtar(s, fonte, limite * k - x0), "x0": x0, "yb": yb, "larg": ate * k - x0, "x1": b["x1"], "y": y, "bloco": id(b),
                           "pilula": pilula, "tinta": TINTA[0] if rnd.random() < 0.8 else TINTA[1]})
    prontas = [e for e in linhas if e["curta"] == e["s"]]                    # as que já estavam inteiras ficam como estão
    for e in linhas:
        s, letra, x0, yb = e["s"], fonte, e["x0"], e["yb"]
        if e["curta"] != s:
            vizinhas = {o["s"] for o in prontas if o["bloco"] == e["bloco"]}
            s, letra = _frase_inteira(s, {o["s"] for o in prontas}, vizinhas, textos, e["larg"], k); prontas.append({**e, "s": s})
        if e["pilula"]:
            xp, wp, p = e["pilula"]
            d.rounded_rectangle((xp, yb - 15.5 * k, xp + wp, yb - 1 * k), radius=7.5 * k, fill=cores_pilula[pilulas.index(p) % len(cores_pilula)] + (255,))
            d.text((xp + 7 * k, yb - 15.8 * k), p, font=fp, fill=(55, 38, 48, 255))
        d.text((x0, yb - 22 * k + fonte.getmetrics()[0] - letra.getmetrics()[0]), s, font=letra, fill=e["tinta"] + (255,))
        escritos.append((x0, yb, letra.getlength(s), e["x1"], e["y"], s))
    if grade:   # tabela: célula por célula nas primeiras linhas; "ok" vira check na caixinha
        hs, bordas = grade
        pares = list(zip(hs, hs[1:])); alt = sorted(a_ - b_ for a_, b_ in pares)[len(pares) // 2]
        pares = [(a_, b_) for a_, b_ in pares if abs((a_ - b_) - alt) < alt * 0.2]      # só linhas de altura normal
        pares = [(hs[0] + alt, hs[0])] + pares        # a 1ª linha fica sob o traço grosso do cabeçalho (fora do mapa)
        for linha, (ya, yb_) in zip(tabela, pares):
            cy = (ya + yb_) / 2
            for (c0, c1), val in zip(zip(bordas, bordas[1:]), linha):
                if not val: continue
                if val == "ok":
                    cx, cyy = px((c0 + c1) / 2, cy)
                    d.line([(cx - 5 * k, cyy), (cx - 1 * k, cyy + 5 * k), (cx + 8 * k, cyy - 8 * k)], fill=TINTA[0] + (255,), width=int(2.4 * k))
                    continue
                x0, yb = px(c0 + 6, cy - 7)
                if fonte.getlength(val) > (c1 - c0 - 10) * k: raise ValueError(f"não cabe na tabela: {val!r}")
                d.text((x0, yb - 22 * k), val, font=fonte, fill=TINTA[0] + (255,))
                escritos.append((x0, yb, fonte.getlength(val), c0, cy, val))
    # marca-texto em 2 ou 3 itens
    marca = Image.new("RGBA", im.size, (0, 0, 0, 0)); dm = ImageDraw.Draw(marca)
    for x0, yb, w, *_ in rnd.sample(escritos, min(rnd.choice([2, 3]), len(escritos))):
        dm.rounded_rectangle((x0 - 3 * k, yb - 14 * k, x0 + w + 3 * k, yb - 1 * k), radius=3 * k, fill=MARCA_TEXTO)
    im = Image.alpha_composite(im, marca)
    # checks nas bolinhas de tarefa ao lado de linhas escritas
    feitos = [] if quadros else [(e[3], e[4]) for e in escritos]             # planos para o mês que vem ainda não estão feitos
    for x, y, r in mapa.get("bolas", []):
        if any(abs(x + 10 - fx) < 8 and abs(y - 5 - fy) < 4 for fx, fy in feitos) and rnd.random() < 0.55:
            cx, cy = px(x, y)
            d.line([(cx - 4 * k, cy), (cx - 1 * k, cy + 4 * k), (cx + 6 * k, cy - 6 * k)], fill=TINTA[0] + (255,), width=int(2.2 * k))
    im = Image.alpha_composite(im, camada)
    # fotos coladas (polaroide com fita)
    for (foto, (fx, fy, fw, ang)) in fotos:
        ft = Image.open(foto).convert("RGB"); ft.thumbnail((int(fw * k), int(fw * k)))
        m = k * fw / 170                                                     # moldura e fita na proporção da foto
        pol = Image.new("RGBA", (ft.width + int(16 * m), ft.height + int(40 * m)), (255, 255, 255, 255))
        pol.paste(ft, (int(8 * m), int(8 * m)))
        fita = Image.new("RGBA", (int(60 * m), int(18 * m)), (240, 225, 190, 190))
        pol.alpha_composite(fita, ((pol.width - fita.width) // 2, 0))
        pol = pol.rotate(ang, expand=True, resample=Image.BICUBIC)
        sombra = Image.new("RGBA", pol.size, (0, 0, 0, 60)); sombra.putalpha(pol.getchannel("A").point(lambda v: 50 if v else 0))
        x0, y0 = px(fx, fy); im.alpha_composite(sombra, (int(x0 + 4), int(y0 + 6))); im.alpha_composite(pol, (int(x0), int(y0)))
    # figurinhas grandes nos lugares reservados, com sombrinha
    for fig, r in zip(figurinhas, reserva.values()):
        g = Image.open(io.BytesIO(fig)).convert("RGBA"); lado = int((r[2] - r[0]) * k)
        g.thumbnail((lado, lado), Image.LANCZOS); g = g.rotate(rnd.uniform(-9, 9), expand=True, resample=Image.BICUBIC)
        cx, cy = px((r[0] + r[2]) / 2, (r[1] + r[3]) / 2); x0, y0 = int(cx - g.width / 2), int(cy - g.height / 2)
        sombra = Image.new("RGBA", g.size, (0, 0, 0, 0)); sombra.putalpha(g.getchannel("A").point(lambda v: 40 if v > 40 else 0))
        im.alpha_composite(sombra, (x0 + 3, y0 + 5)); im.alpha_composite(g, (x0, y0))
    b = io.BytesIO(); im.convert("RGB").save(b, "PNG", optimize=True)
    return b.getvalue(), [(yb - 22 * k, yb + 5 * k) for _, yb, *_ in escritos]


def zoom(png, f, nome, escritas=()):
    """recorte de meia página (a parte de cima, onde está o mais bonito) pra prévia no celular; termina antes de uma linha
    escrita à mão que ficaria pela metade (escritas = [(topo, base)] em pixels da página)"""
    im = Image.open(io.BytesIO(png)).convert("RGB"); k = im.width / f.w
    topo = 20 * k; alt = im.height * 0.52
    fim = topo + alt
    for a, b in sorted(escritas, reverse=True):
        if a < fim < b: fim = a
    c = im.crop((0, int(topo), im.width, int(fim)))
    c.thumbnail((1100, 1100), Image.LANCZOS)
    m = Image.new("L", c.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, c.width - 1, c.height - 1), radius=28, fill=255)
    o = Image.new("RGBA", c.size, (0, 0, 0, 0)); o.paste(c, (0, 0), m)
    b = io.BytesIO(); o.save(b, "PNG", optimize=True); return b.getvalue()


# ----------------------------------------------------------------------------- um nicho
KITS_DO_NICHO = {"estudante": ["faculdade", "syllabus", "plannita"], "concurso": ["concurso", "universal"],
                 "mae_casa": ["casa", "pet", "bebe"], "empreendedora": ["moda", "plannita"], "financas": ["financas", "universal"],
                 "bemestar": ["zen", "flores"], "leitura": ["leitura", "livros"]}


def figurinhas_do_nicho(nicho, rec_ok):
    """figurinhas da biblioteca feita por IA (plannita/biblioteca); se ainda não houver, as do teste da rodada 3 e,
    por último, as desenhadas em código"""
    from plannita.extras import contorno_branco
    arqs = []
    for kit in KITS_DO_NICHO[nicho]:
        arqs += sorted(glob.glob(os.path.join(RAIZ, "plannita", "biblioteca", "figurinhas", kit, "[0-9]*.png")))
    if not arqs: arqs = sorted(glob.glob(os.path.join(RAIZ, "ferramentas", "exemplos_figurinhas", f"{nicho}-[0-9]*.png")))
    random.Random(nicho).shuffle(arqs)
    saida = []
    for a in arqs[:12]:
        b = io.BytesIO(); Image.open(a).convert("RGBA").save(b, "PNG"); saida.append(b.getvalue())
    if len(saida) < 3:
        t = tema_da_receita(rec_ok.tema.model_dump()); figs = _lista_figurinhas(rec_ok, t)[:6]
        saida += [b for _, b in _pngs(_pdf_soltas(figs), figs, escala=3)]
    return saida
def fazer(nicho, saida=SAIDA, semente=7):
    n = NICHOS[nicho]; rec = receita_de(nicho)
    rec_ok = Receita.model_validate(rec); P = montar(rec_ok); f = formato_de("em_pe")
    chaves = [kk for kk, _ in P.paginas]; secs = {s[0]: chaves.index(s[1]) for s in P.secoes}
    alvo = {"semana": secs["Semana"] + 1, "todo": secs["To-do"], "rotina": secs["Rotina"],
            "nicho": next(i for r, i in secs.items() if n["chave_nicho"] in r)}
    pdf, mapa = desenhar_e_mapear(rec)
    pngs_fig = figurinhas_do_nicho(nicho, rec_ok)
    fotos = sorted(glob.glob(os.path.join(FOTOS, f"{nicho}-*.jpg")))
    os.makedirs(os.path.join(saida, nicho), exist_ok=True)
    textos = {"semana": n["semana"] + n["lista"], "todo": n["lista"] + n["semana"], "rotina": n["semana"], "nicho": n.get("nicho") or n["lista"]}
    acento = tuple(int(n["tema"]["acentos"][0][i:i + 2], 16) for i in (1, 3, 5))
    cores = [acento, (255, 214, 165), (186, 222, 205)]                  # acento do tema + pêssego + menta
    for j, (nome, pag) in enumerate(alvo.items()):
        rnd = random.Random(semente + j)
        png = png_paginas(pdf, [pag], ESCALA)[0]
        qtd = 3 if nome in ("semana", "todo") else 2
        figs_pag = [pngs_fig[(j * 3 + q) % len(pngs_fig)] for q in range(qtd)] if pngs_fig else []
        fts = []
        if fotos and nome in ("semana", "nicho"):
            fx, fy, fw = n.get("foto_nicho", (f.w - 300, 420, 170)) if nome == "nicho" else (f.w - 300, 330, 170)
            fts = [(fotos[0], (fx, fy, fw, -5))]
        cheio, escritas = preencher(png, mapa.get(pag, {}), f, nome, textos[nome], rnd, figs_pag, fts, n["pilulas"], cores,
                                    tabela=n.get("tabela") if nome == "nicho" else None,
                                    quadros=n.get("quadros") if nome == "nicho" else None)
        with open(os.path.join(saida, nicho, f"{nome}.png"), "wb") as arq: arq.write(ipad(cheio, largura=1100))
        with open(os.path.join(saida, nicho, f"{nome}-zoom.png"), "wb") as arq: arq.write(zoom(cheio, f, nome, escritas))
    return [os.path.join(saida, nicho, f"{x}.png") for x in alvo]


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    saida = sys.argv[sys.argv.index("--saida") + 1] if "--saida" in sys.argv else SAIDA
    if "--saida" in sys.argv: args.remove(saida)
    for nicho in args or list(NICHOS):
        print(nicho, fazer(nicho, saida))
