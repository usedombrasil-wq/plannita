"""Pedido do formulário (v1, ver CAMPOS.md) -> receita v2. Serve ao plano B: se a IA falhar, demorar ou a receita
reprovar duas vezes, sai a receita padrão do nicho, montada daqui, sem a cliente perceber.

receita_do_pedido(dados, formato="deitado") -> dict
receita_padrao(nicho, estetica="Deixa com a gente", nome="", ano=None, formato="deitado") -> dict
Aceita os ids do site (concurso, faculdade, financas, bemestar, pet, outro) e os do v1."""
import datetime, math

from .pedido import validar
from .tema import BASES, SITE

NICHO_SITE = {"concurso": "concurso", "faculdade": "faculdade", "financas": "metas_financas", "bemestar": "bem_estar",
              "pet": "pet", "outro": "bem_estar", "outra": "bem_estar"}
ESTETICA_V1 = {"plannita": "plannita", "cachorrinhos": "cachorrinhos", "zen": "zen", "it_girl": "visao",
               "dark_pastel": "dark_pastel", "xadrez": "syllabus", "vida_dos_sonhos": "plannita_2027"}
TURNOS = {"manha": ("07:00", "13:00"), "tarde": ("13:00", "19:00"), "noite": ("18:00", "23:00"), "integral": ("07:00", "22:00")}


def base_da_estetica(e):
    e = (e or "").strip()
    if e in SITE: return SITE[e]
    if e in ESTETICA_V1: return ESTETICA_V1[e]
    if e in BASES: return e
    return "livre"


def _cut(s, n): return (s or "").strip()[:n].strip()


def _comuns(d, extras=None):
    fim = [{"bloco": "mes", "repetir": "mensal"}]
    if d["incluir_semanas"]: fim.append({"bloco": "semana", "repetir": "semanal"})
    if d["paginas_anotacoes"]: fim.append({"bloco": "notas", "quantidade": d["paginas_anotacoes"]})
    return fim


def _concurso(d):
    pags = [{"bloco": "indice"}, {"bloco": "calendario_ano"}]
    if d["data_prova"]:
        dp = datetime.date.fromisoformat(d["data_prova"]); falta = (dp - datetime.date.today()).days
        pags.append({"bloco": "contagem_regressiva", "titulo": "Dia da prova",
                     "params": {"evento": _cut(d["concurso"], 60) or "a prova", "data": d["data_prova"], "dias": max(7, min(100, falta))}})
    mats = []
    for m in d["materias"][:30]:
        tops = [_cut(tp, 60) for tp in m.get("topicos", []) if tp.strip()]
        partes = [tops[i:i + 25] for i in range(0, len(tops), 25)] or [[]]
        for k, parte in enumerate(partes):
            nome = _cut(m["nome"], 28 if k == 0 else 20) + ("" if k == 0 else f" ({k + 1})")
            mats.append({"nome": nome, "topicos": parte})
    pags.append({"bloco": "edital", "params": {"materias": mats[:30]}})
    semana = d["horas_por_dia"] * d["dias_estudo_semana"]; soma = sum(m.get("peso", 1) for m in d["materias"]) or 1
    ciclo = [{"nome": _cut(m["nome"], 28), "horas": max(0.5, min(12, round(semana * m.get("peso", 1) / soma * 2) / 2))} for m in d["materias"][:16]]
    nomes = [_cut(m["nome"], 28) for m in d["materias"][:12]]
    pags += [{"bloco": "ciclo_estudos", "params": {"materias": ciclo}},
             {"bloco": "cronograma_estudos", "quantidade": 4, "params": {"materias": nomes}},
             {"bloco": "plano_dia", "quantidade": 7},
             {"bloco": "controle_questoes", "quantidade": 2, "params": {"materias": nomes}},
             {"bloco": "caderno_erros", "quantidade": d["paginas_erros"]},
             {"bloco": "simulados"},
             {"bloco": "revisao_espacada", "quantidade": 2}]
    sub = " · ".join(x for x in (_cut(d["cargo"], 30), _cut(d["banca"], 20)) if x)
    capa = {"titulo": _cut(d["concurso"], 40) or "Rumo à aprovação", "subtitulo": sub or None}
    figs = {"palavras": ["Simulado", "Questões", "Revisão", "Lei seca"]}
    return capa, pags, [m["nome"][:24] for m in d["materias"][:12]], figs


def _faculdade(d):
    ini, fim = TURNOS[d["turno"]]
    nomes = [_cut(m["nome"], 28) for m in d["materias"]]
    pags = [{"bloco": "indice"}, {"bloco": "calendario_ano"},
            {"bloco": "grade_horario", "titulo": "Horário das aulas", "params": {"inicio": ini, "fim": fim, "intervalo": 60}},
            {"bloco": "tabela", "titulo": "Minhas matérias", "rotulo": "Matérias",
             "params": {"colunas": ["Matéria", "Professor(a)", "Sala", "Média"], "linhas": max(8, len(nomes)),
                        "valores": [[n, _cut(m.get("professor", ""), 28)] for n, m in zip(nomes, d["materias"])]}},
            {"bloco": "tabela", "titulo": "Provas e trabalhos", "rotulo": "Provas",
             "params": {"colunas": ["O quê", "Matéria", "Data", "Nota", "Entreguei?"], "linhas": 16}},
            {"bloco": "cornell", "rotulo": "Aulas", "quantidade": min(40, len(nomes) * d["paginas_por_materia"])},
            {"bloco": "revisao_espacada", "quantidade": 2}]
    capa = {"titulo": _cut(d["curso"], 40) or "Meu semestre", "subtitulo": _cut(d["semestre"], 60) or None}
    return capa, pags, [n[:24] for n in nomes[:12]], {"palavras": ["Prova", "Trabalho", "Entrega", "Aula"]}


def _financas(d):
    pags = [{"bloco": "indice"}, {"bloco": "calendario_ano"}]
    if d["metas"]: pags.append({"bloco": "metas_dinheiro", "titulo": "Metas do ano", "quantidade": 2 if len(d["metas"]) > 4 else 1,
                                       "params": {"metas": [_cut(m, 28) for m in d["metas"][:6]]}})
    else: pags.append({"bloco": "metas_dinheiro", "titulo": "Metas do ano"})
    pags += [{"bloco": "roda_vida"}, {"bloco": "metas_trimestre"},
             {"bloco": "orcamento_mes", "repetir": "mensal", "params": {"categorias": [_cut(x, 28) for x in d["despesas_fixas"][:14]]}},
             {"bloco": "contas_pagar", "params": {"contas": [_cut(x, 28) for x in d["despesas_fixas"][:20]]}},
             {"bloco": "gastos_dia", "quantidade": 6},
             {"bloco": "resumo_mes", "quantidade": 2}]
    if d["controlar_dividas"]: pags.append({"bloco": "dividas"})
    me = d["meta_economia"]; meta = None
    if me.get("valor") or me.get("objetivo"):
        v = f"R$ {me['valor']:,.0f}".replace(",", ".") if me.get("valor") else ""
        meta = _cut(" para ".join(x for x in (v, me.get("objetivo") or "") if x), 28)
    pags += [{"bloco": "desafio_economia", "params": {"meta": meta, "casas": 100}},
             {"bloco": "tabela", "titulo": "Assinaturas", "params": {"colunas": ["Serviço", "Valor", "Dia", "Vale a pena?"], "linhas": 12}}]
    return {"titulo": "Metas & finanças", "subtitulo": None}, pags, [], {"palavras": ["Pago", "Guardei!", "Conta", "Salário"]}


def _bem_estar(d):
    ac = set(d["acompanhar"])
    pags = [{"bloco": "indice"}, {"bloco": "calendario_ano"},
            {"bloco": "rotina", "params": {"periodos": ["Manhã", "Noite", "Autocuidado"]}, "quantidade": 2},
            {"bloco": "rastreador_mensal", "repetir": "mensal", "params": {"itens": [_cut(h, 28) for h in d["habitos"][:12]]}}]
    extra = [r for k, r in (("humor", "Humor bom"), ("sono", "Dormi bem"), ("agua", "Água")) if k in ac]
    if extra: pags.append({"bloco": "rastreador_mensal", "titulo": "Humor, sono e água", "rotulo": "Bem-estar", "repetir": "mensal",
                           "params": {"itens": extra}})
    if "gratidao" in ac: pags.append({"bloco": "diario", "titulo": "Gratidão", "quantidade": 12,
                                      "params": {"perguntas": ["Hoje sou grata por", "Algo bom que aconteceu", "Um carinho comigo"]}})
    if "leitura" in ac: pags.append({"bloco": "leitura"})
    if "treino" in ac: pags.append({"bloco": "treino"})
    return {"titulo": "Meu ano leve", "subtitulo": None}, pags, [], {"palavras": ["Autocuidado", "Respira", "Água"]}


def _pet(d):
    nome = _cut(d["pet_nome"], 20) or "meu pet"; g = d["genero_pet"]; ct = set(d["controlar"])
    de = f"d{g} {nome}" if d["pet_nome"] else "do meu pet"
    raca = " · ".join(x for x in ({"cachorro": "Cachorro", "gato": "Gato"}.get(d["especie"], ""), d["raca"]) if x)
    campos = ["Nome", "Espécie e raça", "Nascimento", "Cor e jeitinho", "Comida favorita", "Veterinário(a)", "Cuidados"]
    valores = [nome if d["pet_nome"] else "", _cut(raca, 60), _cut(d["nascimento"], 60), "", "", _cut(d["veterinario"], 60), ""]
    pags = [{"bloco": "indice"}, {"bloco": "ficha", "titulo": f"Ficha {de}"[:48], "params": {"tipo": "pet", "campos": campos, "valores": valores}}]
    tab = lambda tit, rot, cols, n=14: {"bloco": "tabela", "titulo": tit, "rotulo": rot, "params": {"colunas": cols, "linhas": n}}
    if "vacinas" in ct: pags.append(tab("Vacinas", "Vacinas", ["Vacina", "Data", "Próxima dose", "Feito"]))
    if "vermifugo" in ct: pags.append(tab("Vermífugo e antipulgas", "Vermífugo", ["Remédio", "Data", "Próxima dose", "Feito"]))
    if "consultas" in ct: pags.append(tab("Consultas", "Consultas", ["Data", "Motivo", "O que o vet disse", "Retorno"]))
    if "banho" in ct: pags.append(tab("Banho e tosa", "Banho", ["Data", "Onde", "Valor", "Feito"]))
    if "peso" in ct: pags.append(tab(f"Peso {de}"[:48], "Peso", ["Data", "Peso (kg)", "Observação"]))
    if "gastos" in ct: pags.append(tab("Gastos", "Gastos", ["Data", "Com o quê", "Valor", "Pago"], 18))
    if "rotina" in ct:
        lem = ["Caixa de areia", "Água fresca", "Ração", "Brincar"] if d["especie"] == "gato" else ["Passeio", "Água fresca", "Ração", "Brincar"]
        pags.append({"bloco": "rotina", "titulo": f"Rotina {de}"[:48], "params": {"lembretes": lem}})
    pags.insert(1, {"bloco": "calendario_ano"})
    return {"titulo": f"Agenda {de}"[:40], "subtitulo": None}, pags, [], {"palavras": ["Vacina", "Banho", "Passeio", "Vet"]}


FEITOS = {"concurso": _concurso, "faculdade": _faculdade, "metas_financas": _financas, "bem_estar": _bem_estar, "pet": _pet}


def receita_do_pedido(bruto, formato="deitado"):
    bruto = dict(bruto); nicho = bruto.get("nicho"); bruto["nicho"] = NICHO_SITE.get(nicho, nicho)
    base = base_da_estetica(bruto.pop("estetica", None)); bruto["estetica"] = "plannita"
    d = validar(bruto)
    capa, pags, materias, figs = FEITOS[d["nicho"]](d)
    pags += _comuns(d)
    enf = {"pet": ["patinha", "osso", "coracao"]}.get(d["nicho"], [])
    rec = {"versao": 1, "pedido_id": d["pedido_id"] or None, "nome": d["nome"] or None, "ano": d["ano"], "mes_inicio": d["mes_inicio"],
           "semana_comeca": d["semana_comeca"], "formato": formato, "tema": {"base": base, **({"enfeites": enf} if enf and base == "livre" else {})},
           "capa": capa, "paginas": pags, "abas_laterais": "meses",
           "extras": {"caderno": {"materias": materias}, "figurinhas": figs}}
    if d["nome"] and capa["subtitulo"] is None: capa["subtitulo"] = f"{d['nome'].split(' ')[0]} · {d['ano']}"
    return rec


def receita_padrao(nicho, estetica="Deixa com a gente", nome="", ano=None, formato="deitado"):
    """planner padrão do nicho (plano B)"""
    dados = {"nicho": nicho if nicho in NICHO_SITE or nicho in FEITOS else "bemestar", "estetica": estetica, "nome": nome}
    if ano: dados["ano"] = ano
    return receita_do_pedido(dados, formato)
