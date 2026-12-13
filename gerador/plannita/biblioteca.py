"""Biblioteca fixa de figurinhas e capas feitas por IA uma vez (ferramentas/biblioteca_ia.py) e reaproveitadas.

Regra (rodada final): todo planner recebe o kit da estética + os kits de contexto (a IA deduz do texto, e o código
garante pelo que está na receita: matérias de saúde -> saude, loja de roupa -> moda, pet -> pet...) + os gostos que
ela marcou na tela do visual. Nunca sai um planner sem figurinha: no mínimo o kit da estética.
"""
import functools, json, os, re, unicodedata

PASTA = os.path.join(os.path.dirname(__file__), "biblioteca")

ESTETICA_KIT = {"livre": "universal", "plannita": "plannita", "plannita_2027": "plannita", "cachorrinhos": "pet", "zen": "zen",
                "visao": "visao", "dark_pastel": "dark_pastel", "syllabus": "syllabus"}
CONTEXTO = ["saude", "moda", "concurso", "faculdade", "casa", "pet", "bebe", "financas", "leitura", "academia", "viagem", "cozinha"]
GOSTOS = ["minimalista", "plantas", "cafe", "flores", "viagem", "livros", "musica", "academia", "moda", "estrelas_lua", "praia", "cozinha",
          "arte", "bichinhos", "lacos", "doces", "frutas"]
ROTULO_GOSTO = {"minimalista": "Minimalista", "plantas": "Natureza e plantas", "cafe": "Café", "flores": "Flores", "viagem": "Viagem",
                "livros": "Livros", "musica": "Música", "academia": "Esportes e academia", "moda": "Moda", "estrelas_lua": "Céu e estrelas",
                "praia": "Praia", "cozinha": "Cozinha", "arte": "Arte", "bichinhos": "Bichinhos", "lacos": "Laços", "doces": "Doces",
                "frutas": "Frutas"}
# gostos sem kit próprio na biblioteca: não viram figurinha (só cores e enfeites pela IA); minimalista pede menos enfeite
SEM_KIT = {"minimalista", "musica", "arte"}

# dedução pelo que já está na receita (vale também no plano B, sem IA)
_SAUDE = r"anatom|bioqu|biomed|farmac|patolog|parasit|microbio|histolog|fisiolog|morfolog|imunolog|biotec|genet|enferm|medic|nutri|fisio|odonto|reprodu|embriolog|citolog"
_BLOCO_KIT = {**{b: "concurso" for b in ("edital", "ciclo_estudos", "controle_questoes", "simulados", "caderno_erros")},
              **{b: "financas" for b in ("orcamento_mes", "dividas", "metas_dinheiro", "desafio_economia", "entradas_saidas",
                                         "gastos_dia", "contas_pagar", "resumo_mes", "calendario_pagamentos")},
              **{b: "leitura" for b in ("leitura", "leitura_biblioteca", "leitura_review")},
              "ficha": "pet", "treino": "academia", "escala_plantoes": "saude"}
_NEGOCIO_KIT = {"loja_roupas": "moda"}


def _sem_acento(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


@functools.lru_cache(maxsize=1)
def catalogo():
    try:
        with open(os.path.join(PASTA, "catalogo.json"), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError):
        return {"figurinhas": {}, "capas": []}


def deduzir_contexto(rec):
    """kits de contexto pelo conteúdo da receita (matérias, negócio, blocos)"""
    kits = []
    def por(k):
        if k and k not in kits: kits.append(k)
    for pg in rec.paginas:
        p = pg.params or {}
        por(_BLOCO_KIT.get(pg.bloco))
        if pg.bloco == "negocio": por(_NEGOCIO_KIT.get(p.get("tipo"), "moda" if re.search(r"roupa|moda|look|brech", _sem_acento(str(p))) else None))
        if pg.bloco in ("materias", "cornell", "cronograma_estudos", "edital", "ciclo_estudos"):
            nomes = " ".join(m if isinstance(m, str) else (m.get("nome", "") if isinstance(m, dict) else "") for m in p.get("materias") or [])
            if re.search(_SAUDE, _sem_acento(nomes)): por("saude")
            if pg.bloco == "materias": por("faculdade")
    return kits


def kits_do_planner(rec):
    """ordem: estética, contexto (IA + dedução), gostos. Só kits que existem na biblioteca."""
    base = getattr(rec.tema, "base", "livre") or "livre"
    kits = [ESTETICA_KIT.get(base, "universal")]
    for k in list(getattr(rec, "figurinhas_kits", None) or []) + deduzir_contexto(rec) + list(getattr(rec, "gostos", None) or []):
        if k not in kits: kits.append(k)
    existentes = catalogo()["figurinhas"]
    kits = [k for k in kits if k in existentes]
    if not kits and existentes: kits = [next(iter(existentes))]
    return kits[:7]


def figurinhas(kits):
    """[(kit, rótulo do kit, nome da figurinha, caminho do PNG)]"""
    cat = catalogo()["figurinhas"]; saida = []
    for k in kits:
        for it in cat.get(k, {}).get("itens", []):
            arq = os.path.join(PASTA, "figurinhas", k, it["arquivo"])
            if os.path.exists(arq): saida.append((k, cat[k]["rotulo"], it["nome"], arq))
    return saida


def capas():
    return list(catalogo().get("capas", []))
