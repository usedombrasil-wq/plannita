"""Abrir espaço num ajuste: quando o que a cliente pediu não cabe no limite de páginas, o código tira ou reduz
o que ela NÃO pediu (notas, repetições, páginas mensais, a semanal) até caber. A IA não precisa acertar a conta.

abrir_espaco(receita, anterior) -> (receita_que_cabe, frase_para_a_cliente) ou (None, None) se for impossível.
"""
import copy

from .blocos import BLOCOS
from .receita import LIMITE_PAGINAS, Receita

FIXOS = {"capa", "indice", "mes", "calendario_ano"}   # estrutura do planner: nunca sai para abrir espaço


def _paginas_de(rec):
    """lista com quantas páginas cada item de rec['paginas'] gera (mesma conta do gerador)"""
    from .planner import _serie
    r = Receita.model_validate(rec)
    out = []
    for e in r.paginas:
        b = BLOCOS.get(e.bloco)
        if not b: out.append(0); continue
        params = b.Params.model_validate(e.params or {})
        out.append(_serie(e, b, params, 53)[0])
    return out


def total(rec):
    from .planner import contar_paginas
    return contar_paginas(Receita.model_validate(rec))


def _protegidos(rec, anterior):
    """índices das páginas que o ajuste trouxe ou aumentou: essas ficam como ela pediu"""
    antes = {}
    for pg, n in zip(anterior.get("paginas") or [], _paginas_de(anterior)):
        antes.setdefault(pg.get("bloco"), []).append(n)
    prot = set()
    for k, (pg, n) in enumerate(zip(rec.get("paginas") or [], _paginas_de(rec))):
        lista = antes.get(pg.get("bloco"))
        if not lista: prot.add(k); continue
        if n > lista.pop(0): prot.add(k)
    return prot


def abrir_espaco(rec, anterior, limite=LIMITE_PAGINAS):
    rec = copy.deepcopy(rec)
    if total(rec) <= limite: return rec, None
    prot = _protegidos(rec, anterior)
    feitos = []

    def livres():
        return [(k, pg) for k, pg in enumerate(rec["paginas"]) if k not in prot and pg.get("bloco") not in FIXOS]

    def passo():
        # 0. as sessões livres do índice (bônus automático) saem antes de tudo, sem aviso
        ind = next((pg for pg in rec["paginas"] if pg.get("bloco") == "indice"), None)
        if ind is None: ind = {"bloco": "indice", "params": {}}; rec["paginas"].insert(0, ind); prot_novo = {i + 1 for i in prot}; prot.clear(); prot.update(prot_novo)
        ps = ind.setdefault("params", {}) or {}
        if ps.get("sessoes_livres", 6) > 0:
            ind["params"] = ps; ps["sessoes_livres"] = ps.get("sessoes_livres", 6) - 1; return True
        # 1. notas repetidas, uma a uma
        for k, pg in livres():
            if pg["bloco"] == "notas" and (pg.get("quantidade") or 1) > 1 and not pg.get("repetir"):
                pg["quantidade"] -= 1; feitos.append("notas"); return True
        # 2. qualquer página repetida que ela não pediu, a maior primeiro
        cands = [(pg.get("quantidade") or 1, k, pg) for k, pg in livres() if (pg.get("quantidade") or 1) > 1 and not pg.get("repetir")]
        if cands:
            _, k, pg = max(cands, key=lambda c: (c[0], -c[1]))
            pg["quantidade"] -= 1; feitos.append(pg["bloco"]); return True
        # 3. página que repetia todo mês vira uma só
        for k, pg in livres():
            if pg.get("repetir") == "mensal":
                pg["repetir"] = None; pg["quantidade"] = 1; feitos.append(pg["bloco"]); return True
        # 4. notas saem; 5. a semanal sai (53 páginas)
        for alvo in ("notas", "semana"):
            for k, pg in livres():
                if pg["bloco"] == alvo:
                    del rec["paginas"][k]
                    prot_novo = {i - (1 if i > k else 0) for i in prot if i != k}
                    prot.clear(); prot.update(prot_novo)
                    feitos.append(alvo); return True
        return False

    while total(rec) > limite:
        if not passo(): return None, None
    return rec, _frase(feitos)


NOMES = {"notas": "as notas", "semana": "as semanas", "rastreador_mensal": "os rastreadores", "cornell": "as páginas de aula",
         "caderno_erros": "o caderno de erros", "diario": "o diário", "treino": "o treino", "leitura": "as leituras"}


def _frase(feitos):
    nomes = []
    for b in feitos:
        n = NOMES.get(b, "algumas páginas repetidas")
        if n not in nomes: nomes.append(n)
    if not nomes: return None
    lista = nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]
    return f"Pra caber o que você pediu, diminuí {lista}."
