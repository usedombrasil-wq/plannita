"""Receita -> PDF. `gerar_planner(receita) -> (pdf_bytes, info)`.

Regras de montagem:
- a capa e o índice são automáticos (capa primeiro, índice depois), mesmo que a receita não peça;
- se há abas de meses, calendário do ano ou semanas, o bloco "mes" (12 páginas) entra sozinho se faltar;
- cada item de `paginas` vira uma seção (barra do topo e cartão no índice);
- séries (mensal, semanal, quantidade > 1, uma página por matéria) ganham botões de anterior/próxima;
- páginas mensais de outros blocos (plantões, hábitos...) ganham atalho na página do mês."""
import io, re, time, unicodedata

from .base import MESES
from .blocos import BLOCOS, Ctx
from .formato import de as formato_de
from .motor import Planner
from .receita import Receita, Pagina, LIMITE_PAGINAS
from .tema import tema_da_receita

AUTOMATICOS = ("capa", "indice")


class ErroReceita(ValueError):
    def __init__(self, problemas):
        self.problemas = list(problemas); super().__init__("; ".join(self.problemas))


GRUPO_PADRAO = {}
for _g, _bs in {
    "Planejamento": ("calendario_ano", "mes", "semana", "diaria", "todo_blocos", "checklist", "grade_horario", "plano_dia", "home"),
    "Rotina e hábitos": ("rotina", "rastreador_mensal", "treino", "controle_remedios", "controle_ciclo", "diario"),
    "Metas e reflexão": ("metas", "metas_trimestre", "roda_vida", "reflexao_mensal", "quadro_visao", "conquistas", "contagem_regressiva"),
    "Estudos": ("edital", "ciclo_estudos", "cornell", "caderno_erros", "revisao_espacada", "cronograma_estudos",
                "controle_questoes", "simulados"),
    "Finanças": ("orcamento_mes", "dividas", "desafio_economia", "entradas_saidas", "gastos_dia", "contas_pagar",
                 "metas_dinheiro", "resumo_mes", "calendario_pagamentos"),
    "Leitura": ("leitura", "leitura_biblioteca", "leitura_review"),
}.items():
    for _b in _bs: GRUPO_PADRAO[_b] = _g


def grupo_de(e):
    return e.grupo or GRUPO_PADRAO.get(e.bloco, "Para mim")


def _entradas(rec):
    """lista final de (id, Pagina, Bloco, params, tipo) — sem capa/índice, com o mês garantido.
    `materias` abre em uma seção por matéria e `negocio` nas páginas do negócio; cada categoria grande ganha uma
    divisória antes; as sessões livres do índice vêm no fim."""
    from .blocos.qualidade import NEGOCIO_PAGINAS, paginas_negocio
    corpo = [(k, e) for k, e in enumerate(rec.paginas) if e.bloco not in AUTOMATICOS]
    # controle de questões: uma estrutura só (resumo geral + uma página por matéria), com as matérias do planner
    qs = [j for j, (_, e) in enumerate(corpo) if e.bloco == "controle_questoes"]
    if qs:
        mats = []
        for j in qs:
            for m in (corpo[j][1].params or {}).get("materias") or []:
                if isinstance(m, str) and m.strip().lower() not in {x.strip().lower() for x in mats}: mats.append(m)
        mats = (mats or materias_da_receita(rec))[:12]
        k0, e0 = corpo[qs[0]]
        corpo[qs[0]] = (k0, e0.model_copy(update={"params": {**(e0.params or {}), "materias": mats}, "quantidade": 1, "repetir": None}))
        for j in reversed(qs[1:]): del corpo[j]
    # anotações: sempre pautadas (linhas retas); as "sessões livres" do índice viram as páginas de Anotações
    corpo = [(k, e.model_copy(update={"params": {**(e.params or {}), "estilo": "pautada"}}))
             if e.bloco == "notas" and (e.params or {}).get("estilo", "pontilhada") == "pontilhada" else (k, e) for k, e in corpo]
    precisa_mes = rec.abas_laterais == "meses" or any(e.bloco in ("calendario_ano", "semana") for _, e in corpo)
    if precisa_mes and not any(e.bloco == "mes" for _, e in corpo):
        pos = next((j + 1 for j, (_, e) in enumerate(corpo) if e.bloco == "calendario_ano"), 0)
        corpo.insert(pos, (len(rec.paginas), Pagina(bloco="mes", repetir="mensal")))
    exp = []
    for k, e in corpo:
        b = BLOCOS[e.bloco]; params = b.Params.model_validate(e.params or {})
        if e.bloco == "materias":
            g = e.grupo or params.grupo
            for s_, m in enumerate(params.materias):
                pg = Pagina(bloco="materia_pag", titulo=m, rotulo=m[:16], grupo=g,
                            params={"materia": m, "folhas": params.folhas_cornell, "resumo": params.resumo, "provas": params.provas})
                bm = BLOCOS["materia_pag"]; exp.append((f"{k}x{s_}", pg, bm, bm.Params.model_validate(pg.params), "materia"))
        elif e.bloco == "negocio":
            g = (e.grupo or params.nome)[:28]
            for s_, tipo in enumerate(paginas_negocio(params)):
                tit, rot = NEGOCIO_PAGINAS[tipo]
                pg = Pagina(bloco="negocio_pag", titulo=("Postagens de {mes}" if tipo == "postagens" else tit), rotulo=rot, grupo=g,
                            repetir="mensal" if tipo == "postagens" else None, quantidade=2 if tipo == "pedidos" else 1,
                            params={"negocio": params.nome, "tipo": tipo})
                bn = BLOCOS["negocio_pag"]; exp.append((f"{k}x{s_}", pg, bn, bn.Params.model_validate(pg.params), "negocio"))
        else:
            exp.append((str(k), e, b, params, None))
    ind = next((e for e in rec.paginas if e.bloco == "indice"), None)
    n_sess = BLOCOS["indice"].Params.model_validate((ind.params if ind else None) or {}).sessoes_livres
    if n_sess and not any(it[1].bloco == "notas" for it in exp):
        bn = BLOCOS["notas"]; pn = Pagina(bloco="notas", quantidade=n_sess, params={"estilo": "pautada"})
        exp.append(("s", pn, bn, bn.Params.model_validate(pn.params), None))
    # figurinhas: nunca sai um planner sem (kit da estética + contexto + gostos), no fim, em "Para mim"
    from .biblioteca import kits_do_planner
    kits = kits_do_planner(rec)
    if kits:
        bf = BLOCOS["figurinhas_kit"]; pf = Pagina(bloco="figurinhas_kit", rotulo="Figurinhas", grupo="Para mim", params={"kits": kits, "por_pagina": 2 if rec.formato == "em_pe" else 4})
        exp.append(("fig", pf, bf, bf.Params.model_validate(pf.params), None))
    tem_mes = any(it[1].bloco == "mes" for it in exp)
    saida, vistos = [], set()
    for it in exp:
        g = grupo_de(it[1])
        if g not in vistos:
            vistos.add(g)
            if it[4] in ("materia", "negocio") or (g == "Planejamento" and tem_mes):
                bd = BLOCOS["divisoria"]; pd = Pagina(bloco="divisoria", grupo=g, params={"grupo": g})
                saida.append((f"d{len(vistos)}", pd, bd, bd.Params.model_validate(pd.params), "div:" + (it[4] or "")))
        saida.append(it)
    return saida


def materias_da_receita(rec):
    """matérias citadas nas páginas, na ordem em que aparecem: cada uma ganha uma cor fixa no planner e no caderno"""
    nomes = []
    for pg in rec.paginas:
        p = pg.params or {}
        if pg.bloco in ("edital", "ciclo_estudos"): nomes += [m.get("nome", "") for m in p.get("materias", []) if isinstance(m, dict)]
        elif pg.bloco in ("cornell", "cronograma_estudos", "controle_questoes", "materias"): nomes += [m for m in p.get("materias") or [] if isinstance(m, str)]
    vistos, saida = set(), []
    for n in nomes:
        k = n.strip().lower()
        if k and k not in vistos: vistos.add(k); saida.append(n.strip()[:24])
    return saida[:12]


def _serie(e, b, params, n_semanas):
    """quantas páginas o item gera e como ele se repete"""
    if e.bloco == "mes": return 12, "mensal"
    if e.bloco == "semana": return n_semanas, "semanal"
    if b.paginas and b.paginas(params): return b.paginas(params), ""
    if e.repetir == "mensal": return 12, "mensal"
    return min(e.quantidade, b.max_qtd), ""


def contar_paginas(rec, n_semanas=53):
    return 2 + sum(_serie(e, b, p, n_semanas)[0] for _, e, b, p, _ in _entradas(rec))


def _molde(s, vars_):
    for k, v in vars_.items(): s = s.replace("{" + k + "}", str(v))
    return re.sub(r"\{[^}]*\}", "", s).strip(" ·-") or "Página"


def montar(rec):
    """Receita validada -> Planner com todas as páginas registradas."""
    t = tema_da_receita(rec.tema.model_dump(exclude_none=True)); f = formato_de(rec.formato)
    P = Planner(t, f, rec.ano, rec.mes_inicio, rec.semana_comeca, rec.nome or "")
    if rec.abas_laterais == "nenhuma": P.abas = None
    entradas = _entradas(rec)
    P.tem_semanas = any(e.bloco == "semana" for _, e, _, _, _ in entradas)
    P.tem_meses = any(e.bloco == "mes" for _, e, _, _, _ in entradas)
    nome1 = (rec.nome or "").split(" ")[0]
    for m in materias_da_receita(rec): P.cor_materia(m)   # cores das matérias fixadas antes de desenhar

    # capa e índice
    P.add("capa", lambda c: _desenhar(P, BLOCOS["capa"], Ctx(P=P, t=t, f=f, receita=rec, i=0, n=1, mes=None), c))
    ind = next((e for e in rec.paginas if e.bloco == "indice"), None)
    pind = BLOCOS["indice"].Params.model_validate((ind.params if ind else None) or {})
    tit_ind = (ind.titulo if ind and ind.titulo else None) or pind.saudacao or (f"Oi, {nome1}!" if nome1 else "Índice")
    ctx_ind = Ctx(P=P, t=t, f=f, receita=rec, p=pind, i=0, n=1, mes=None, titulo=_molde(tit_ind, {"nome": nome1}), secao="indice")
    P.add("indice", lambda c: _desenhar(P, BLOCOS["indice"], ctx_ind, c))

    abas_grupo = {}                    # categoria (matérias, negócio) -> abas laterais [(rótulo, chave, cor)]
    for k, e, b, params, tipo in entradas:
        n, rep = _serie(e, b, params, len(P.semanas))
        if e.bloco == "mes": chaves = [f"m{j}" for j in range(12)]
        elif e.bloco == "semana": chaves = [f"sem{j}" for j in range(n)]
        else: chaves = [f"p{k}_{j}" for j in range(n)]
        g = grupo_de(e)
        rot = e.rotulo or (e.titulo if e.titulo and len(e.titulo) <= 14 and "{" not in e.titulo else None) or b.rotulo
        desc = " · ".join(x for x in ((e.titulo if e.titulo and e.titulo != rot and "{" not in e.titulo else ""),
                                      f"{n} página{'s' if n > 1 else ''}") if x)
        cor, abas, aba_i = None, None, None
        if tipo == "materia": cor = P.cor_materia(params.materia); rot = params.materia
        elif tipo == "negocio": cor = P.cor_materia(params.negocio)
        if tipo in ("materia", "negocio"):
            abas = abas_grupo.setdefault(g, []); aba_i = len(abas)
            abas.append(((params.materia if tipo == "materia" else rot), chaves[0], cor))
            if tipo == "materia" or not any(et[0] == params.negocio for et in P.etiquetas):
                P.etiquetas.append((params.materia if tipo == "materia" else params.negocio, cor, chaves[0]))
        if e.bloco == "divisoria":
            P.divisorias[g] = chaves[0]
            if tipo == "div:negocio":
                nxt = next(it for it in entradas if it[4] == "negocio" and grupo_de(it[1]) == g)
                params = params.model_copy(update={"cor": "#%02X%02X%02X" % tuple(int(v * 255) for v in
                                                   P.cor_materia(nxt[3].negocio).rgb())})
        else: P.secao(rot, chaves[0], desc, n, grupo=g, cor=cor)
        if e.bloco == "notas" and not P.sessoes: P.sessoes = list(chaves)[:12]   # coluna "Anotações" do índice
        if e.bloco in ("todo_blocos", "checklist") and "todo" not in P.nav_chaves: P.nav_chaves["todo"] = chaves[0]
        if e.bloco in ("sessao_livre", "notas") and "notas" not in P.nav_chaves: P.nav_chaves["notas"] = chaves[0]
        for j in range(n):
            mes = j if rep == "mensal" else (_mes_da_semana(P, j) if rep == "semanal" else None)
            ano, m = P.meses[mes if mes is not None else 0]
            vars_ = {"mes": MESES[m - 1], "ano": ano if rep else rec.ano, "n": j + 1, "n2": f"{j + 1:02d}", "nome": nome1,
                     "materia": (params.materias[j // 2].nome if e.bloco == "edital" else
                                 params.materias[j // params.folhas_por_materia] if e.bloco == "cornell" and params.materias else
                                 params.materia if e.bloco == "materia_pag" else "")}
            ctx = Ctx(P=P, t=t, f=f, receita=rec, p=params, i=j, n=n, mes=mes, secao=chaves[0], chave=chaves[j], rep=rep,
                      titulo=_molde(e.titulo or b.titulo, vars_), abas=abas, aba_ativa=aba_i,
                      ant=chaves[j - 1] if j > 0 and e.bloco != "mes" else None,
                      prox=chaves[j + 1] if j < n - 1 and e.bloco != "mes" else None)
            if rep == "mensal" and e.bloco != "mes": P.atalhos.setdefault(j, []).append((rot, chaves[j]))
            P.add(chaves[j], lambda c, ctx=ctx, b=b: _desenhar(P, b, ctx, c))
    if len(P.paginas) > LIMITE_PAGINAS:
        raise ErroReceita([f"o planner ficou com {len(P.paginas)} páginas; o máximo é {LIMITE_PAGINAS}"])
    return P


def _mes_da_semana(P, j):
    ini = P.semanas[j]
    for k, (a, m) in enumerate(P.meses):
        if (a, m) == (ini.year, ini.month): return k
    return 0 if ini < __import__("datetime").date(*P.meses[0], 1) else 11


def _desenhar(P, b, ctx, c):
    ctx.c = c; P.t.ornados = 0            # família A: conta os enfeites desta página (máx. 1)
    if not b.cru:
        P.moldura(c, ctx.secao, ctx.mes, abas=getattr(ctx, "abas", None), aba_ativa=getattr(ctx, "aba_ativa", None))
        sub = b.sub(ctx) if b.sub else None
        ctx.y = P.titulo(c, ctx.titulo, sub, ctx.i)
        if ctx.ant or ctx.prox: P.navegar(c, ctx.ant, ctx.prox)
        # subabas do mês: Mês · Reflexão · Postagens... (as páginas mensais daquele mês)
        if ctx.mes is not None and (b.nome == "mes" or getattr(ctx, "rep", "") == "mensal") and P.atalhos.get(ctx.mes):
            itens = ([("Mês", f"m{ctx.mes}")] if P.tem_meses else []) + P.atalhos[ctx.mes]
            ctx.y = P.subabas(c, itens, getattr(ctx, "chave", None))
    b.fn(ctx)


def nome_arquivo(rec, sufixo=""):
    base = f"Plannita {rec.capa.titulo} {rec.ano}{sufixo}"
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 _.-]", "", base)).strip() + ".pdf"


CAMPOS_CAPAS_V3 = ("modelo_capa", "figurinhas_capa")


def sem_capas_v3(receita):
    """flag CAPAS_V3 desligada: a receita volta a ser a de antes (a capa sai exatamente como hoje)"""
    if isinstance(receita, Receita): return receita.model_copy(update={"modelo_capa": None, "figurinhas_capa": []})
    if isinstance(receita, dict): return {k: v for k, v in receita.items() if k not in CAMPOS_CAPAS_V3}
    return receita


def gerar_planner(receita, paginas_dela=False, capas_v3=False):
    """receita: dict ou Receita. Confere (checagem completa) e devolve (bytes do PDF, info).
    paginas_dela: info["candidatas"] diz de onde podem sair as páginas de dentro da prévia (plannita/paginas_dela.py).
    capas_v3: a flag CAPAS_V3 (o Express manda); desligada, modelo_capa e figurinhas_capa são ignorados."""
    from .checagem import checar
    inicio = time.time()
    if not capas_v3: receita = sem_capas_v3(receita)
    res = checar(receita)
    if not res.ok: raise ErroReceita(res.problemas)
    rec = res.receita
    P = montar(rec)
    buf = io.BytesIO(); paginas = P.montar(buf, f"{rec.capa.titulo} · Plannita")
    extra = {}
    if paginas_dela:
        try:
            from .paginas_dela import candidatas
            extra["candidatas"] = candidatas(P, rec)
        except Exception as e:   # o planner dela sai do mesmo jeito; a prévia fica como é hoje
            print("paginas_dela:", type(e).__name__)
    return buf.getvalue(), {
        **extra, "paginas": paginas, "arquivo": nome_arquivo(rec), "segundos": round(time.time() - inicio, 2),
        "formato": rec.formato, "tema": P.t.resumo(), "modelo_capa": rec.modelo_capa, "ajustes": P.t.ajustes, "pedido_id": rec.pedido_id or "",
        "secoes": [s[0] for s in P.secoes], "avisos": res.avisos, "previa": paginas_previa(P),
        "secoes_detalhe": [{"rotulo": s[0], "descricao": s[2] if len(s) > 2 else "", "paginas": s[3] if len(s) > 3 else 1}
                           for s in P.secoes]}


def capas_v3_previa(receita, escala=1.0):
    """capas v3 da prévia: {modelo: PNG} dos três modelos, para a cliente trocar com um toque sem chamar a IA.
    Cada uma sai do mesmo caminho do PDF (bloco "capa" num Planner do mesmo tema e formato, mesmo rasterizador):
    a do modelo escolhido é idêntica, pixel a pixel, à página 1 do PDF (testes/test_capas_v3.py)."""
    from .capas3 import MODELOS
    from .checagem import checar
    from .verificar import png_paginas
    res = checar(receita)
    if not res.ok: raise ErroReceita(res.problemas)
    saida = {}
    for m in MODELOS:
        rec = res.receita.model_copy(update={"modelo_capa": m})
        t = tema_da_receita(rec.tema.model_dump(exclude_none=True)); f = formato_de(rec.formato)
        P = Planner(t, f, rec.ano, rec.mes_inicio, rec.semana_comeca, rec.nome or "")
        P.add("capa", lambda c, P=P, t=t, f=f, rec=rec: _desenhar(P, BLOCOS["capa"], Ctx(P=P, t=t, f=f, receita=rec, i=0, n=1, mes=None), c))
        P.add("indice", lambda c: None)   # só para o toque da capa ter destino; não muda a página 1
        buf = io.BytesIO(); P.montar(buf, f"{rec.capa.titulo} · Plannita")
        saida[m] = png_paginas(buf.getvalue(), [0], escala)[0]
    return saida


COMUNS = {"Ano", "Mês", "Semana", "Notas"}


def paginas_previa(P, n=4):
    """índices das páginas da prévia: capa, índice e as primeiras páginas das seções mais "dela" """
    chaves = [k for k, _ in P.paginas]
    secs = [(s[0], chaves.index(s[1])) for s in P.secoes]
    prop = [i for r, i in secs if r not in COMUNS] + [i for r, i in secs if r in COMUNS]
    return ([0, 1] + prop)[:n]
