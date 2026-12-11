"""Lê e valida o arquivo de respostas (o pedido), preenchendo os valores padrão."""
import datetime
from .temas import ESTETICAS

NICHOS = ["concurso", "faculdade", "metas_financas", "bem_estar", "pet"]
HABITOS_PADRAO = ["Beber 2 L de água", "Movimentar o corpo", "Dormir antes das 23h", "Ler 10 páginas", "Meditar 5 min", "Sem celular ao acordar"]
ACOMPANHAR = ["humor", "sono", "agua", "gratidao", "leitura", "treino"]
CONTROLAR_PET = ["vacinas", "vermifugo", "consultas", "banho", "peso", "gastos", "rotina"]


class ErroPedido(ValueError):
    pass


def _txt(v, campo, maximo=60):
    if v is None: return ""
    if not isinstance(v, (str, int, float)): raise ErroPedido(f"'{campo}' precisa ser texto")
    return str(v).strip()[:maximo]


def _lista_txt(v, campo, maximo, tam=60):
    if v in (None, ""): return []
    if isinstance(v, str): v = [p for p in v.replace(";", "\n").split("\n")]
    if not isinstance(v, list): raise ErroPedido(f"'{campo}' precisa ser uma lista")
    out = [_txt(x, campo, tam) for x in v if _txt(x, campo, tam)]
    if len(out) > maximo: raise ErroPedido(f"'{campo}' aceita no máximo {maximo} itens (recebeu {len(out)})")
    return out


def _escolha(v, campo, opcoes, padrao):
    if v in (None, ""): return padrao
    if v not in opcoes: raise ErroPedido(f"'{campo}' deve ser um destes: {', '.join(opcoes)} (recebeu '{v}')")
    return v


def _int(v, campo, mn, mx, padrao):
    if v in (None, ""): return padrao
    try: v = int(v)
    except Exception: raise ErroPedido(f"'{campo}' precisa ser um número inteiro")
    if not mn <= v <= mx: raise ErroPedido(f"'{campo}' deve estar entre {mn} e {mx}")
    return v


def _num(v, campo, mn, mx, padrao=None):
    if v in (None, ""): return padrao
    try: v = float(str(v).replace(",", "."))
    except Exception: raise ErroPedido(f"'{campo}' precisa ser um número")
    if not mn <= v <= mx: raise ErroPedido(f"'{campo}' deve estar entre {mn:g} e {mx:g}")
    return v


def _bool(v, padrao):
    if v in (None, ""): return padrao
    if isinstance(v, bool): return v
    return str(v).strip().lower() in ("1", "true", "sim", "s", "yes")


def _materias(v, campo, maximo, com_peso=False):
    if v in (None, ""): v = []
    if isinstance(v, str): v = [p for p in v.replace(";", "\n").split("\n")]
    out = []
    for x in v:
        if isinstance(x, str):
            if x.strip(): out.append({"nome": x.strip()[:40]})
        elif isinstance(x, dict) and _txt(x.get("nome"), campo):
            m = {"nome": _txt(x.get("nome"), campo, 40)}
            if x.get("professor"): m["professor"] = _txt(x["professor"], "professor", 40)
            if com_peso:
                m["peso"] = _num(x.get("peso"), f"peso de {m['nome']}", 0.1, 100, 1)
                m["topicos"] = _lista_txt(x.get("topicos"), f"tópicos de {m['nome']}", 60, 90)
            out.append(m)
    if len(out) > maximo: raise ErroPedido(f"'{campo}' aceita no máximo {maximo} matérias (recebeu {len(out)})")
    return out


def validar(bruto):
    if not isinstance(bruto, dict): raise ErroPedido("o pedido precisa ser um objeto JSON")
    d = {}
    d["nicho"] = _escolha(bruto.get("nicho"), "nicho", NICHOS, None)
    if not d["nicho"]: raise ErroPedido(f"'nicho' é obrigatório: {', '.join(NICHOS)}")
    d["pedido_id"] = _txt(bruto.get("pedido_id"), "pedido_id", 40)
    d["nome"] = _txt(bruto.get("nome"), "nome", 40)
    d["estetica"] = _escolha(bruto.get("estetica"), "estetica", ESTETICAS, "plannita")
    d["ano"] = _int(bruto.get("ano"), "ano", 2025, 2035, datetime.date.today().year + (1 if datetime.date.today().month >= 11 else 0))
    d["mes_inicio"] = _int(bruto.get("mes_inicio"), "mes_inicio", 1, 12, 1)
    d["semana_comeca"] = _escolha(bruto.get("semana_comeca"), "semana_comeca", ["segunda", "domingo"], "segunda")
    d["incluir_semanas"] = _bool(bruto.get("incluir_semanas"), True)
    d["paginas_anotacoes"] = _int(bruto.get("paginas_anotacoes"), "paginas_anotacoes", 0, 20, 6)
    n = d["nicho"]
    if n == "faculdade":
        d["curso"] = _txt(bruto.get("curso"), "curso", 50); d["semestre"] = _txt(bruto.get("semestre"), "semestre", 30)
        d["materias"] = _materias(bruto.get("materias"), "materias", 12) or [{"nome": f"Matéria {i}"} for i in range(1, 7)]
        d["paginas_por_materia"] = _int(bruto.get("paginas_por_materia"), "paginas_por_materia", 1, 6, 2)
        d["turno"] = _escolha(bruto.get("turno"), "turno", ["manha", "tarde", "noite", "integral"], "integral")
    elif n == "concurso":
        d["concurso"] = _txt(bruto.get("concurso"), "concurso", 50); d["cargo"] = _txt(bruto.get("cargo"), "cargo", 50); d["banca"] = _txt(bruto.get("banca"), "banca", 30)
        dp = _txt(bruto.get("data_prova"), "data_prova", 10)
        if dp:
            try: datetime.date.fromisoformat(dp)
            except Exception: raise ErroPedido("'data_prova' precisa estar no formato AAAA-MM-DD")
        d["data_prova"] = dp
        d["materias"] = _materias(bruto.get("materias"), "materias", 15, com_peso=True) or [{"nome": f"Matéria {i}", "peso": 1, "topicos": []} for i in range(1, 7)]
        d["horas_por_dia"] = _num(bruto.get("horas_por_dia"), "horas_por_dia", 0.5, 14, 3)
        d["dias_estudo_semana"] = _int(bruto.get("dias_estudo_semana"), "dias_estudo_semana", 1, 7, 6)
        d["paginas_erros"] = _int(bruto.get("paginas_erros"), "paginas_erros", 1, 12, 4)
    elif n == "metas_financas":
        d["metas"] = _lista_txt(bruto.get("metas"), "metas", 12, 70)
        d["fontes_renda"] = _lista_txt(bruto.get("fontes_renda"), "fontes_renda", 6, 40) or ["Salário"]
        d["despesas_fixas"] = _lista_txt(bruto.get("despesas_fixas"), "despesas_fixas", 12, 40)
        if not d["despesas_fixas"]:
            from .nichos import DESPESAS_PADRAO
            d["despesas_fixas"] = list(DESPESAS_PADRAO)
        d["controlar_dividas"] = _bool(bruto.get("controlar_dividas"), False)
        me = bruto.get("meta_economia") or {}
        if not isinstance(me, dict): raise ErroPedido("'meta_economia' precisa ser um objeto com 'valor' e 'objetivo'")
        d["meta_economia"] = {"valor": _num(me.get("valor"), "meta_economia.valor", 1, 100000000), "objetivo": _txt(me.get("objetivo"), "meta_economia.objetivo", 40)}
    elif n == "bem_estar":
        d["habitos"] = _lista_txt(bruto.get("habitos"), "habitos", 10, 40) or list(HABITOS_PADRAO)
        ac = bruto.get("acompanhar")
        d["acompanhar"] = ["humor", "sono", "agua", "gratidao"] if ac in (None, "") else [_escolha(x, "acompanhar", ACOMPANHAR, None) for x in _lista_txt(ac, "acompanhar", 6)]
    elif n == "pet":
        d["pet_nome"] = _txt(bruto.get("pet_nome"), "pet_nome", 25)
        d["genero_pet"] = _escolha(bruto.get("genero_pet"), "genero_pet", ["o", "a"], "o")
        d["especie"] = _escolha(bruto.get("especie"), "especie", ["cachorro", "gato", "outro"], "cachorro")
        for k in ("raca", "nascimento", "veterinario", "telefone_vet"): d[k] = _txt(bruto.get(k), k, 40)
        d["peso_kg"] = _num(bruto.get("peso_kg"), "peso_kg", 0.05, 200)
        ct = bruto.get("controlar")
        d["controlar"] = list(CONTROLAR_PET) if ct in (None, "") else [_escolha(x, "controlar", CONTROLAR_PET, None) for x in _lista_txt(ct, "controlar", 7)]
    return d
