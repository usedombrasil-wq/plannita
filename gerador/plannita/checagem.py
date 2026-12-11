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
    for caminho, s in textos:
        n = _normal(s)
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
