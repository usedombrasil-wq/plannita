"""Checagem da receita antes de desenhar: schema + regras do produto.

`checar(receita) -> Resultado(ok, problemas, avisos, receita)`. Os problemas são frases em português que dá
para mandar de volta à IA corrigir ("paginas[3].bloco: o bloco 'horoscopo' não existe...").
Avisos não barram (ex.: cor corrigida automaticamente)."""
import re, unicodedata
from pydantic import ValidationError

from .blocos import BLOCOS
from .cores import H, contraste
from .receita import Receita, LIMITE_PAGINAS
from .tema import PRESETS

# Personagens, marcas, times e franquias: a receita usa só o clima (cores e motivos genéricos).
MARCAS = [
    "hello kitty", "sanrio", "my melody", "kuromi", "cinnamoroll", "pompompurin", "pochacco", "keroppi", "badtz maru",
    "disney", "mickey", "minnie", "pato donald", "pateta", "frozen", "elsa e anna", "stitch", "moana", "rapunzel",
    "cinderela", "branca de neve", "pequena sereia", "princesas disney", "toy story", "buzz lightyear", "pixar", "procurando nemo", "divertida mente", "marvel", "vingadores", "homem aranha", "spider man", "batman",
    "superman", "mulher maravilha", "dc comics", "star wars", "harry potter", "hogwarts", "grifinoria", "sonserina",
    "pokemon", "pikachu", "barbie", "polly pocket", "lol surprise", "snoopy", "peanuts", "garfield", "bob esponja",
    "peppa", "patrulha canina", "turma da monica", "shrek", "minions", "meu malvado favorito",
    "sailor moon", "naruto", "one piece", "dragon ball", "demon slayer", "studio ghibli", "totoro", "my little pony",
    "care bears", "ursinhos carinhosos", "moranguinho", "smurfs", "pucca", "squishmallow", "labubu", "sylvanian",
    "nike", "adidas", "starbucks", "coca cola", "mcdonalds", "louis vuitton", "chanel", "gucci", "apple", "iphone",
    "netflix", "spotify", "lego", "bts", "blackpink", "taylor swift",
] + [
    # clubes de futebol: nome, apelido que identifica o clube e torcedor. Cores do time, "dia de jogo" e nomes de
    # estádios ou lugares públicos (Maracanã, Morumbi) podem. Nomes que também são cidade/estado ("Santos", "Bahia")
    # só entram na forma que identifica o clube.
    "flamengo", "mengao", "flamenguista", "corinthians", "timao", "corintiano", "corinthiano", "palmeiras", "verdao",
    "palmeirense", "vasco da gama", "vasco", "vascao", "vascaino", "fluminense", "fluzao", "tricolor carioca",
    "tricolor paulista", "botafogo", "botafoguense", "gremio", "gremista", "sport club internacional", "inter de porto alegre",
    "cruzeiro esporte clube", "cruzeiro", "cruzeirense", "atletico mineiro", "atletico paranaense", "athletico paranaense",
    "atletico goianiense", "sao paulo fc", "sao paulo futebol clube", "spfc", "sao paulino", "santos fc", "santos futebol clube",
    "ec bahia", "esporte clube bahia", "ec vitoria", "sport recife", "ceara sporting", "fortaleza ec", "red bull bragantino",
    "real madrid", "barcelona fc", "fc barcelona", "manchester united", "manchester city", "liverpool fc", "chelsea fc",
    "juventus", "paris saint germain", "psg", "bayern de munique", "boca juniors", "river plate",
]
# Saúde: nada de metas de peso, calorias ou dieta (páginas neutras: rotina, lembretes).
DIETA = [
    "caloria", "calorias", "kcal", "dieta", "dietas", "emagrecer", "emagrecimento", "perder peso", "perda de peso",
    "peso ideal", "meta de peso", "metas de peso", "meu peso", "pesagem", "quilos a perder", "jejum", "jejum intermitente",
    "imc", "low carb", "deficit calorico", "contar calorias", "barriga chapada", "barriga negativa", "medidas do corpo",
]
# Saúde (trava): o planner não escreve dose, tratamento, diagnóstico, dieta para doença nem conteúdo sobre transtornos.
# Remédio e doença só existem como campo em branco que ela preenche. Palavra inteira, sem acento.
SAUDE = [
    # dose e forma
    "dose", "doses", "dosagem", "posologia", "mg", "mcg", "gotas", "comprimido", "comprimidos", "capsula", "capsulas",
    "miligramas", "de 8 em 8", "de 12 em 12", "em jejum",
    # tratamento e diagnóstico
    "tratamento", "tratamentos", "diagnostico", "diagnosticos", "diagnosticada", "diagnosticado", "prescricao", "receita medica",
    "sintoma", "sintomas", "quimioterapia", "quimio", "radioterapia", "terapia hormonal", "insulina",
    # doenças e transtornos
    "transtorno", "transtornos", "sindrome", "depressao", "depressiva", "ansiedade generalizada", "crise de ansiedade",
    "crises de ansiedade", "sindrome do panico", "tdah", "toc", "bipolar", "bipolaridade", "borderline", "autismo",
    "tea", "esquizofrenia", "anorexia", "bulimia", "compulsao alimentar", "automutilacao", "suicidio", "diabetes", "diabetica",
    "diabetico", "hipertensao", "pressao alta", "cancer", "tumor", "endometriose", "hipotireoidismo", "hipertireoidismo",
    "epilepsia", "fibromialgia", "lupus", "gastrite", "enxaqueca", "colesterol", "anemia", "covid",
    # remédios comuns (nome de remédio nunca vai no planner)
    "rivotril", "clonazepam", "fluoxetina", "sertralina", "escitalopram", "paroxetina", "venlafaxina", "bupropiona",
    "ritalina", "metilfenidato", "venvanse", "lisdexanfetamina", "quetiapina", "risperidona", "aripiprazol", "litio",
    "metformina", "losartana", "levotiroxina", "puran", "omeprazol", "dipirona", "paracetamol", "ibuprofeno", "anticoncepcional",
    "roacutan", "isotretinoina", "zolpidem", "melatonina", "ozempic", "semaglutida", "sibutramina", "antidepressivo",
    "ansiolitico", "antibiotico",
]
DOSE = re.compile(r"\d+\s?(mg|mcg|ui|gotas?|comprimidos?|c[aá]psulas?)\b", re.I)
# blocos de estudo: tópico de edital ("Farmacologia", "Cálculo de medicação") é matéria, não orientação de saúde
ESTUDO = {"edital", "ciclo_estudos", "cronograma_estudos", "controle_questoes", "cornell", "simulados", "revisao",
          "caderno_erros", "plano_dia", "materias", "disciplinas", "aulas", "provas_trabalhos"}


def fala_de_saude(texto):
    """o texto da cliente fala de remédio, doença, tratamento ou dieta?"""
    n = _normal(texto or "")
    return bool(DOSE.search(texto or "")) or any(f" {d} " in n for d in SAUDE + DIETA + ["remedio", "remedios", "medicamento", "medicamentos", "medicacao", "doenca", "doencas"])


# Palavrão não entra no planner (público a partir de 13 anos). Palavra inteira, sem acento.
PALAVROES = [
    "porra", "caralho", "merda", "foda", "foder", "fodase", "foda se", "puta", "puto", "putaria", "cacete", "buceta",
    "piroca", "pau no cu", "cu", "viado", "arrombado", "arrombada", "babaca", "otario", "otaria", "vagabunda", "vagabundo",
    "bosta", "fdp", "vsf", "pqp", "krl", "crl", "desgracado", "desgracada", "corno", "piranha",
]
DADOS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "e-mail"),
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "CPF ou documento"),
    (re.compile(r"\(?\b\d{2}\)?\s?9\d{4}[-\s]?\d{4}\b"), "telefone"),
    (re.compile(r"\b\d{5}-\d{3}\b"), "CEP"),
    (re.compile(r"\b(rua|avenida|av\.|travessa|alameda|rodovia)\s+[^\d,]{2,40},?\s*n?[ºo°]?\s*\d+", re.I), "endereço"),
]


class Resultado:
    def __init__(self, ok, problemas, avisos=(), receita=None):
        self.ok, self.problemas, self.avisos, self.receita = ok, list(problemas), list(avisos), receita

    def __repr__(self): return f"Resultado(ok={self.ok}, problemas={self.problemas})"


def _normal(s):
    s = unicodedata.normalize("NFKD", str(s).lower()).encode("ascii", "ignore").decode()
    return " " + re.sub(r"[^a-z0-9@.]+", " ", s).strip() + " "


def _caminho(loc):
    out = ""
    for p in loc:
        out += f"[{p}]" if isinstance(p, int) else (("." if out else "") + str(p))
    return out or "receita"


def _traduz(err, prefixo=""):
    campo = prefixo + (("." if prefixo and err["loc"] and not isinstance(err["loc"][0], int) else "") + _caminho(err["loc"]) if err["loc"] else "")
    campo = campo or "receita"; t = err["type"]; ctx = err.get("ctx") or {}
    if t == "string_too_long": return f"{campo}: texto grande demais (máximo {ctx.get('max_length')} letras)"
    if t == "string_too_short": return f"{campo}: texto vazio"
    if t == "string_pattern_mismatch":
        if "#" in str(ctx.get("pattern", "")): return f"{campo}: cor inválida; use o formato #RRGGBB"
        return f"{campo}: formato inválido ({err['input']!r})"
    if t == "literal_error": return f"{campo}: valor {err['input']!r} não aceito; use um destes: {ctx.get('expected')}"
    if t == "missing": return f"{campo}: campo obrigatório faltando"
    if t == "extra_forbidden": return f"{campo}: esse campo não existe"
    if t == "too_long": return f"{campo}: lista grande demais (máximo {ctx.get('max_length')} itens)"
    if t == "too_short": return f"{campo}: lista curta demais (mínimo {ctx.get('min_length')} itens)"
    if t in ("greater_than_equal", "greater_than"): return f"{campo}: número pequeno demais (mínimo {ctx.get('ge', ctx.get('gt'))})"
    if t in ("less_than_equal", "less_than"): return f"{campo}: número grande demais (máximo {ctx.get('le', ctx.get('lt'))})"
    if t.endswith("_type") or t.endswith("_parsing"): return f"{campo}: tipo errado ({err['msg']})"
    if t == "value_error": return f"{campo}: {str(ctx.get('error', err['msg']))}"
    return f"{campo}: {err['msg']}"


def _textos(obj, caminho="receita"):
    """todos os textos da receita com o caminho de cada um"""
    if isinstance(obj, str): yield caminho, obj
    elif isinstance(obj, dict):
        for k, v in obj.items(): yield from _textos(v, f"{caminho}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj): yield from _textos(v, f"{caminho}[{i}]")


def checar(bruto):
    """bruto: dict ou Receita. Devolve Resultado."""
    from .planner import contar_paginas
    problemas, avisos = [], []
    try:
        rec = bruto if isinstance(bruto, Receita) else Receita.model_validate(bruto)
    except ValidationError as e:
        return Resultado(False, [_traduz(x) for x in e.errors()][:30])

    # blocos e parâmetros
    for k, pg in enumerate(rec.paginas):
        onde = f"paginas[{k}]"; b = BLOCOS.get(pg.bloco)
        if not b:
            problemas.append(f"{onde}.bloco: o bloco '{pg.bloco}' não existe. Use um destes: {', '.join(BLOCOS)}"); continue
        if pg.repetir and pg.repetir not in b.repetir and pg.bloco not in ("mes", "semana"):
            problemas.append(f"{onde}.repetir: o bloco '{pg.bloco}' não repete '{pg.repetir}'"
                             + (f" (aceita: {', '.join(r for r in b.repetir if r)})" if any(b.repetir) else " (use quantidade)"))
        if pg.quantidade > b.max_qtd:
            problemas.append(f"{onde}.quantidade: no máximo {b.max_qtd} páginas de '{pg.bloco}'")
        try:
            b.Params.model_validate(pg.params or {})
        except ValidationError as e:
            problemas += [_traduz(x, f"{onde}.params") for x in e.errors()]
    for nome in ("capa", "indice"):
        if sum(pg.bloco == nome for pg in rec.paginas) > 1: problemas.append(f"paginas: '{nome}' aparece mais de uma vez")
    if not problemas:
        total = contar_paginas(rec)
        if total > LIMITE_PAGINAS:
            problemas.append(f"paginas: o planner ficaria com {total} páginas; o máximo é {LIMITE_PAGINAS}. "
                             "Tire a página semanal ou diminua repetições e quantidades")

    # cores: tinta ilegível no fundo é erro; contraste baixo mas legível é corrigido sozinho (aviso)
    tm = rec.tema; pr = PRESETS[tm.base]
    fundo, tinta = H(tm.fundo or pr["fundo"]), H(tm.tinta or pr["tinta"])
    papel = H(tm.papel or pr["papel"])
    for nome_fundo, cor_fundo in (("fundo", fundo), ("papel", papel)):
        cr = contraste(tinta, cor_fundo)
        if cr < 2.0:
            problemas.append(f"tema.tinta: cor ilegível; a tinta {tm.tinta or pr['tinta']} quase some no {nome_fundo} "
                             f"{(tm.fundo if nome_fundo == 'fundo' else tm.papel) or pr[nome_fundo]} (contraste {cr:.1f}:1). "
                             "Escolha uma tinta bem mais escura (ou bem mais clara, se o fundo for escuro)")
            break
        if cr < 4.5: avisos.append(f"tinta ajustada automaticamente para dar leitura no {nome_fundo} (contraste {cr:.1f}:1)")
    if rec.imagens: problemas.append("imagens: fotos ainda não são aceitas; deixe a lista vazia")

    # textos: personagens e marcas, dieta, dados pessoais
    textos = list(_textos(rec.model_dump(exclude={"imagens", "nome", "pedido_id"}, exclude_none=True)))
    estudo = tuple(f"receita.paginas[{i}]." for i, p in enumerate(rec.paginas) if p.bloco in ESTUDO) + ("receita.extras.caderno",)
    for caminho, s in textos:
        n = _normal(s)
        if not caminho.startswith(estudo):
            termo = next((d for d in SAUDE if f" {d} " in n), None) or (DOSE.search(s) and "dose")
            if termo:
                problemas.append(f"{caminho}: '{s}' traz conteúdo de saúde ({termo}); o planner não escreve dose, tratamento, "
                                 "diagnóstico, doença, transtorno nem nome de remédio. Tire esse texto; se precisar, use "
                                 "controle_remedios (campos em branco), rotina ou lembretes neutros")
        for m in MARCAS:
            if f" {m} " in n:
                problemas.append(f"{caminho}: '{s}' cita personagem ou marca de terceiros ({m}); use só o clima (cores e motivos genéricos)")
                break
        for d in DIETA:
            if f" {d} " in n:
                problemas.append(f"{caminho}: '{s}' fala de dieta, peso ou calorias; troque por páginas neutras (rotina, lembretes)")
                break
        for w in PALAVROES:
            if f" {w} " in n:
                problemas.append(f"{caminho}: '{s}' tem palavrão; tire do planner"); break
        for rx, tipo in DADOS:
            if rx.search(s):
                problemas.append(f"{caminho}: parece ter dado pessoal ({tipo}); tire do planner"); break
    if problemas: return Resultado(False, problemas, avisos)
    return Resultado(True, [], avisos, rec)


# ===================================================================== checagem contra o pedido da cliente
# Seções "de assunto" só entram com motivo: o nicho marcado ou uma palavra do texto dela. As outras (calendário, mês,
# semana, notas, tabela, checklist, hábitos, metas, rotina, contagem) servem a qualquer planner.
# Palavras sem acento e comparadas pelo começo da palavra ("estud" pega estudo, estudar...).
NEGOCIO_PALAVRAS = ("loja", "vend", "cliente", "negocio", "empreend", "pedido", "encomend", "produto", "brecho",
                    "ateli", "marca propria", "revend", "confeit", "salao", "freela")
MOTIVOS = {
    "controle_remedios": (("bemestar",), ("remedi", "medica", "comprimid", "tomar ", "vitamin", "suplement", "tratament", "saude")),
    "dividas": ((), ("sair do vermelho", "no vermelho", "nome sujo", "divid", "devo", "devendo", "deve ", "cartao", "emprestimo", "parcela", "estour", "quitar",
                     "negativ", "serasa", "fatura", "juros")),
    "orcamento_mes": (("financas",), ("gasto", "gastar", "gasta", "dinheiro", "orcament", "salario", "recebo", "receb",
                                       "conta", "pagar", "economiz", "guardar", "juntar", "financ", "renda", "mesada",
                                       "custo", "r ", "grana", "reserva", "compras")),
    "desafio_economia": (("financas",), ("juntar", "guardar", "economiz", "reserva", "poupar", "poupan", "r ",
                                         "dinheiro", "grana", "meta de")),
    "entradas_saidas": (("financas",), ("gasto", "gastar", "dinheiro", "orcament", "salario", "conta", "pagar", "economiz", "financ", "renda", "grana", "boleto", "fatura", "reserva", "juntar", "guardar")),
    "gastos_dia": (("financas",), ("gasto", "gastar", "dinheiro", "orcament", "salario", "conta", "pagar", "economiz", "financ", "renda", "grana", "boleto", "fatura", "reserva", "juntar", "guardar")),
    "contas_pagar": (("financas",), ("conta", "pagar", "boleto", "vencim", "fatura", "aluguel", "financ", "dinheiro", "gasto")),
    "metas_dinheiro": (("financas",), ("meta", "juntar", "guardar", "reserva", "viagem", "economiz", "poupar", "objetivo")),
    "resumo_mes": (("financas",), ("gasto", "gastar", "dinheiro", "orcament", "salario", "conta", "pagar", "economiz", "financ", "renda", "grana", "boleto", "fatura", "reserva", "juntar", "guardar")),
    "calendario_pagamentos": (("financas",), ("conta", "pagar", "boleto", "vencim", "fatura", "pagamento", "aluguel")),
    "cronograma_estudos": (("concurso", "faculdade"), ("estud", "cronograma", "materia", "concurso", "enem", "vestibular", "oab", "semana")),
    "controle_questoes": (("concurso",), ("quest", "acert", "exercic", "concurso", "enem", "vestibular", "oab", "banca")),
    "plano_dia": (("concurso", "faculdade"), ("estud", "dia", "rotina", "concurso", "enem", "vestibular", "oab", "foco")),
    "simulados": (("concurso",), ("simulad", "prova", "concurso", "enem", "vestibular", "oab", "banca", "nota")),
    "edital": (("concurso", "faculdade"), ("materia", "disciplina", "edital", "topico", "concurso", "prova", "enem",
                                           "vestibular", "oab", "estud", "faculdade", "semestre")),
    "ciclo_estudos": (("concurso", "faculdade"), ("estud", "ciclo", "materia", "concurso", "enem", "vestibular", "oab")),
    "caderno_erros": (("concurso", "faculdade"), ("erro", "errei", "quest", "prova", "simulad", "estud", "concurso",
                                                  "enem", "vestibular", "oab")),
    "revisao_espacada": (("concurso", "faculdade"), ("revis", "estud", "prova", "concurso", "enem", "vestibular", "oab")),
    "grade_horario": (("concurso", "faculdade"), ("aula", "horario", "grade", "trabalh", "curso", "estud", "turno",
                                                  "escola", "faculdade", "loja", "expediente", "plant")),
    "cornell": (("concurso", "faculdade"), ("aula", "anota", "materia", "disciplina", "estud", "faculdade", "curso",
                                            "escola", "semestre")),
    "treino": (("bemestar",), ("treino", "treinar", "academia", "corrida", "correr", "exercic", "musculac", "taf",
                               "flex", "pilates", "yoga", "ioga", "caminhad", "esporte", "natacao", "danca", "bike")),
    "escala_plantoes": ((), ("plant", "escala", "12x36", "24x48", "enferm", "hospital", "turno")),
    "leitura": (("bemestar",), ("livro", "ler", "leitura", "leio", "estante", "lendo")),
    "leitura_biblioteca": (("bemestar",), ("livro", "ler", "leitura", "leio", "estante", "lendo", "biblioteca")),
    "leitura_review": (("bemestar",), ("livro", "ler", "leitura", "leio", "estante", "lendo", "resenha", "review")),
    "materias": (("concurso", "faculdade"), ("aula", "anota", "materia", "disciplina", "estud", "faculdade", "curso",
                                             "escola", "semestre", "periodo", "colegio", "cursinho")),
    "negocio": ((), NEGOCIO_PALAVRAS),
    # trava de saúde: só se ela pedir com essas palavras; o bloco não tem metas nem orientação, só campos em branco
    "controle_ciclo": ((), ("menstru", "tpm", "meu ciclo", "ciclo menstrual", "fluxo", "periodo fertil", "colica")),
    "ficha": (("pet",), ("pet", "cachorr", "cao", "caes", "gat", "foto", "sobre mim", "ficha", "bicho", "dog")),
    "roda_vida": (("bemestar",), ("equilibr", "area", "roda", "bem estar", "autocuidado", "cuidar de mim")),
    "diario": (("bemestar",), ("diario", "humor", "sent", "gratid", "grata", "desabaf", "emoc", "ansied", "como foi",
                               "reflex", "registrar")),
}
MESES_N = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
           "novembro", "dezembro"]


def _tem(texto_n, palavras):
    return any(f" {p}" in texto_n for p in palavras)


def checar_pedido(rec, texto, nichos, materias_citadas=(), motivos=()):
    """Regras que dependem do que a cliente pediu. rec: dict da receita. Devolve a lista de problemas."""
    problemas = []; tn = _normal(texto or ""); nichos = set(nichos or ())
    paginas = rec.get("paginas") or []
    # 1. toda seção precisa de motivo: o nicho dela ou o texto dela
    for k, pg in enumerate(paginas):
        regra = MOTIVOS.get(pg.get("bloco"))
        if k < len(motivos) and motivos[k] is not None and not motivos[k].strip():
            problemas.append(f"paginas[{k}].motivo: diga por que a seção '{pg.get('bloco')}' entra (trecho do texto dela ou o nicho)")
        if not regra or not tn.strip(): continue          # texto vazio: o nicho escolhe tudo
        ns, palavras = regra
        if not (nichos & set(ns)) and not _tem(tn, palavras):
            problemas.append(f"paginas[{k}].bloco: a seção '{pg.get('bloco')}' não tem motivo no texto dela nem nos nichos "
                             f"marcados ({', '.join(sorted(nichos)) or 'nenhum'}); tire essa seção")
    # 2. toda matéria citada ganha página própria (edital ou Cornell)
    com_pagina = []
    for pg in paginas:
        p = pg.get("params") or {}
        if pg.get("bloco") == "edital": com_pagina += [m.get("nome", "") for m in p.get("materias") or []]
        if pg.get("bloco") == "cornell": com_pagina += list(p.get("materias") or []) + [pg.get("titulo") or ""]
        if pg.get("bloco") == "materias": com_pagina += list(p.get("materias") or [])
    feitas = {_normal(m).strip() for m in com_pagina if m}
    for m in materias_citadas or ():
        mn = _normal(m).strip()
        if mn and not any(mn in f or f in mn for f in feitas if f):
            problemas.append(f"materias_citadas: '{m}' não ganhou página própria; ponha no bloco materias (faculdade, escola) "
                             "ou no edital (concurso, vestibular), uma linha por matéria, nunca juntas em 'Aulas'")
    # 2b. faculdade/escola com matérias citadas: cada uma ganha a sua aba (bloco materias), não um caderno só
    tem_mat = any(pg.get("bloco") in ("materias", "edital") for pg in paginas)
    if len(materias_citadas or ()) >= 2 and not tem_mat:
        problemas.append("paginas: ela citou as matérias pelo nome; use o bloco materias (cada matéria com aba, cor e páginas)")
    # 2c. negócio citado vira seção completa (bloco negocio)
    if _tem(tn, ("loja", "brecho", "ateli", "meu negocio", "minha marca", "empreend", "confeitaria", "salao", "vendo ", "revend")) \
            and not any(pg.get("bloco") == "negocio" for pg in paginas):
        problemas.append("paginas: ela citou um negócio; ponha o bloco negocio com o nome e o tipo dele (seção completa)")
    # 3. prova ou evento com mês no texto: a contagem leva a data ou o mês
    meses_txt = [i + 1 for i, m in enumerate(MESES_N) if f" {m} " in tn]
    for k, pg in enumerate(paginas):
        if pg.get("bloco") != "contagem_regressiva": continue
        p = pg.get("params") or {}
        if meses_txt and not p.get("data") and not p.get("mes"):
            problemas.append(f"paginas[{k}].params: a cliente citou o mês ({', '.join(MESES_N[m - 1] for m in meses_txt)}); "
                             "ponha `data` (AAAA-MM-DD) se souber o dia ou `mes` (1 a 12) se souber só o mês")
    return problemas


def motivo_auto(bloco, texto, nichos):
    """motivo de uma seção a partir do texto e dos nichos (usado nos exemplos do prompt)"""
    regra = MOTIVOS.get(bloco); tn = _normal(texto or "")
    if not regra: return "base de todo planner"
    ns, palavras = regra
    p = next((p for p in palavras if f" {p}" in tn), None)
    if p:
        i = tn.find(f" {p}"); trecho = tn[i:i + 40].strip().split(" ")
        return "ela escreveu: " + " ".join(trecho[:4])
    n = next((n for n in ns if n in (nichos or ())), None)
    return f"nicho {n}" if n else ""
