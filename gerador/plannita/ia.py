"""IA que escreve a receita (tarefa 2). A IA escolhe e escreve; o código desenha.

    criar_receita(respostas, receita_anterior=None, ajuste=None) -> receita (dict)
    gerar_receita(...) -> Saida (receita + como ela nasceu + registro de cada chamada)

Fluxo: chama a API -> checagem -> se reprovar, devolve os problemas para a IA corrigir UMA vez -> se reprovar de novo,
der erro ou passar de 30 s, sai o plano B (planner padrão do nicho; num ajuste, a receita anterior sem mudança).

O prompt de sistema é fixo e vai em cache: papel, regras, catálogo de blocos (gerado da biblioteca, nunca à mão),
bases, enfeites, fontes e 3 exemplos. A saída usa structured outputs num schema próprio para a IA (`schema_ia`),
convertido depois para a Receita: o schema da API não aceita objeto livre, então os parâmetros de cada página
vêm como texto JSON (`params_json`) e a checagem confere bloco por bloco.

Segredo só no ambiente (ANTHROPIC_API_KEY). Os textos da cliente não vão para o registro de chamadas.
"""
import datetime, functools, json, logging, os, re, time
from dataclasses import dataclass, field
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import fontes
from .blocos import BLOCOS, catalogo
from .checagem import DADOS, checar, checar_pedido, motivo_auto
from .conversor import receita_padrao
from .enfeites import CATALOGO, DA_CLIENTE, registrar_pedido
from .planner import AUTOMATICOS

NICHOS_EXEMPLO = ("estudante", "concurso", "mae_casa", "empreendedora", "financas", "bemestar", "leitura")
from .tema import BASES, CAPAS_LIVRE, DESCRICAO_CAPAS, PRESETS, SITE, TEXTURAS
from .biblioteca import CONTEXTO
from . import capas3

log = logging.getLogger("plannita.ia")

MODELO_PADRAO = os.environ.get("PLANNITA_MODELO", "claude-sonnet-5-5")
ESFORCO = os.environ.get("PLANNITA_ESFORCO", "low")
PRAZO = 30.0                                  # segundos até o plano B
MAX_TOKENS = 16000
# US$ por milhão de tokens: entrada, saída, leitura de cache, escrita de cache (5 min)
PRECOS = {"claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50), "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125)}
# Sonnet 5.5: se um classificador recusar, a API tenta de novo no modelo indicado (Haiku 5.5 não tem isso)
COM_FALLBACK = {"claude-sonnet-5-5"}
REGISTRO_CHAMADAS = os.environ.get("IA_REGISTRO") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "registros", "chamadas_ia.jsonl")

NICHOS = ("concurso", "faculdade", "financas", "bemestar", "pet", "outro")
NOME_NICHO = {"concurso": "Concurso", "faculdade": "Faculdade", "financas": "Metas e grana", "bemestar": "Bem-estar",
              "pet": "Pet", "outro": "Outra coisa"}
DEIXA = "Deixa com a gente"


# ===================================================================== respostas do onboarding
def _ano_padrao():
    hoje = datetime.date.today()
    return hoje.year + (1 if hoje.month >= 10 else 0)


class Respostas(BaseModel):
    """O que a cliente respondeu nas telas 2 a 5."""
    model_config = ConfigDict(extra="ignore")
    pedido_id: Optional[str] = Field(None, max_length=40)
    nichos: List[str] = Field(default_factory=list)
    nome: str = ""
    ano: int = Field(default_factory=_ano_padrao, ge=2025, le=2032)
    mes_inicio: int = Field(1, ge=1, le=12)
    semana_comeca: Literal["segunda", "domingo"] = "segunda"
    aparelho: Literal["ipad", "android", "nao_sei"] = "nao_sei"
    texto: str = ""
    estetica: str = DEIXA
    formato: Literal["deitado", "em_pe"] = "deitado"
    gostos: List[str] = Field(default_factory=list)          # chips "Do que você gosta?" (tela do visual)

    @field_validator("gostos", mode="before")
    @classmethod
    def _gostos(cls, v):
        from .biblioteca import GOSTOS
        v = [v] if isinstance(v, str) else (v or [])
        return list(dict.fromkeys(g for g in (str(x).strip().lower() for x in v) if g in GOSTOS))

    @field_validator("nichos", mode="before")
    @classmethod
    def _nichos(cls, v):
        v = [v] if isinstance(v, str) else (v or [])
        return list(dict.fromkeys(n for n in (str(x).strip().lower() for x in v) if n in NICHOS))

    @field_validator("nome", mode="before")
    @classmethod
    def _nome(cls, v): return re.sub(r"\s+", " ", str(v or "")).strip()[:40]

    @field_validator("texto", mode="before")
    @classmethod
    def _texto(cls, v): return str(v or "").strip()[:600]

    @field_validator("estetica", mode="before")
    @classmethod
    def _estetica(cls, v): return v if v in SITE else DEIXA


def sem_dados_pessoais(texto):
    """Tira e-mail, CPF, telefone, CEP e endereço do texto livre antes de mandar para a API."""
    for rx, tipo in DADOS:
        texto = rx.sub(f"({tipo} removido)", texto)
    return texto


# ===================================================================== schema da saída (structured outputs)
def _s(desc): return {"type": "string", "description": desc}
def _lista(item, desc): return {"type": "array", "items": item, "description": desc}
def _obj(props): return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
def _enum(valores, desc=None):
    d = {"type": "string", "enum": list(valores)}
    if desc: d["description"] = desc
    return d


BLOCOS_IA = [n for n in BLOCOS if n not in AUTOMATICOS]   # capa e índice entram sozinhos


@functools.lru_cache(maxsize=2)
def schema_ia(capas_v3=False):
    """capas_v3: flag CAPAS_V3 (ganha modelo_capa e figurinhas_capa); desligada, o schema é o de sempre"""
    cor = "cor #RRGGBB; vazio usa a da base"
    tema = _obj({
        "base": _enum(BASES, "base visual"),
        "fundo": _s(cor), "papel": _s(cor), "tinta": _s(cor + " (texto: precisa dar leitura no fundo e no papel)"),
        "marca": _s(cor + " (cor de destaque)"),
        "acentos": _lista({"type": "string"}, "0 a 6 cores #RRGGBB; vazio usa as da base"),
        "fonte_titulo": _enum([""] + list(fontes.TITULO), "vazio usa a da base"),
        "fonte_texto": _enum([""] + list(fontes.TEXTO), "vazio usa a da base"),
        "fontes": _enum([""] + list(fontes.COMBINACOES), "combinação pronta de fontes; vazio usa fonte_titulo/fonte_texto ou as da base"),
        "enfeites": _lista(_enum(DA_CLIENTE), "0 a 3 enfeites do catálogo"),
        "enfeites_pedidos": _lista({"type": "string"}, "as coisas que a cliente pediu de enfeite, como ela escreveu (0 a 8)"),
        "capa": _enum([""] + CAPAS_LIVRE, "composição da capa; vazio = a capa padrão (aura: cor ou degradê com o ano "
                      "gigante); 'cursiva' = o ano por extenso em letra cursiva; 'textura' = estampa (escolha em textura)"),
        "textura": _enum([""] + TEXTURAS, "estampa da capa 'textura' (vazio nas outras capas)"),
        "familia": _enum(["", "A", "B"], "A = limpo e editorial (creme, serifa, quase sem enfeite); B = fofo ilustrado; "
                         "vazio segue a estética"),
    })
    pagina = _obj({
        "bloco": _enum(BLOCOS_IA),
        "motivo": _s("por que esta seção entra: o trecho do texto dela que pede, ou o nicho marcado (até 80 letras)"),
        "titulo": _s("título da página (até 48 letras); pode usar {mes} {ano} {n} {nome} {materia}; vazio usa o do bloco"),
        "rotulo": _s("nome curto na barra e no índice (até 16 letras); vazio usa o título ou o do bloco"),
        "repetir": _enum(["", "mensal", "semanal"], "vazio = não repete"),
        "quantidade": {"type": "integer", "description": "quantas páginas iguais (1 a 60); 1 quando repete"},
        "params_json": _s("parâmetros do bloco como objeto JSON em texto, seguindo o catálogo; '{}' se não tiver"),
    })
    props = {
        "tema": tema,
        "capa": _obj({"titulo": _s("título da capa (até 40 letras)"), "subtitulo": _s("até 60 letras; vazio se não tiver")}),
        "materias_citadas": _lista({"type": "string"}, "matérias ou disciplinas que a cliente citou pelo nome, do jeito dela "
                                   "(vazio se não citou); cada uma precisa ganhar página própria"),
        "mes_inicio": {"type": "integer", "description": "mês em que o planner começa (1 a 12) se ela disse no texto "
                       "(ex.: 'a partir de março', 'semestre que começa em agosto'); 0 se ela não disse"},
        "figurinhas_kits": _lista(_enum(CONTEXTO), "kits de figurinha de contexto que combinam com o texto dela, mesmo "
                                  "sem ela citar (biomedicina -> saude; loja de roupa -> moda); 0 a 4"),
        "nichos_exemplo": _lista(_enum(list(NICHOS_EXEMPLO)), "1 ou 2 exemplos preenchidos mais parecidos com ela, "
                                 "para a prévia (2 só se ela mistura assuntos, ex.: estudante + loja)"),
        "paginas": _lista(pagina, "as seções do planner, na ordem (sem capa e sem índice)"),
        "abas_laterais": _enum(["meses", "nenhuma"]),
        "observacoes_para_a_cliente": _s("1 ou 2 frases para a cliente (até 400 letras)"),
        "frases": _lista({"type": "string"}, "4 a 12 frases curtas da semana, no tom dela (até 60 letras cada)"),
        "extras": _obj({
            "caderno": _obj({"materias": _lista({"type": "string"}, "seções do caderno (até 12, até 24 letras cada)"),
                             "estilo": _enum(["pontilhada", "pautada", "quadriculada", "lisa"]),
                             "paginas_por_materia": {"type": "integer", "description": "1 a 20"}}),
            "figurinhas": _obj({"palavras": _lista({"type": "string"}, "etiquetas curtas (até 24, até 18 letras cada)"),
                                "frases": _lista({"type": "string"}, "frases de incentivo (até 8, até 32 letras cada)")}),
        }),
    }
    if capas_v3: props.update(capas3.schema_ia())
    return _obj(props)


# ===================================================================== receita <-> formato da IA
def para_ia(rec, capas_v3=False):
    """Receita (dict) -> formato da IA. Usado nos exemplos do prompt e no ajuste."""
    tm = rec.get("tema") or {}
    tema = {"base": tm.get("base", "livre"), **{k: tm.get(k) or "" for k in ("fundo", "papel", "tinta", "marca")},
            "acentos": list(tm.get("acentos") or []), "fonte_titulo": tm.get("fonte_titulo") or "",
            "fonte_texto": tm.get("fonte_texto") or "", "fontes": tm.get("fontes") or "",
            "enfeites": [e for e in (tm.get("enfeites") or ([tm["enfeite"]] if tm.get("enfeite") else [])) if e in DA_CLIENTE],
            "enfeites_pedidos": list(tm.get("enfeites_pedidos") or []), "capa": tm.get("capa") or "",
            "textura": tm.get("textura") or "", "familia": tm.get("familia") or ""}
    paginas = [{"bloco": p["bloco"], "motivo": p.get("_motivo") or "", "titulo": p.get("titulo") or "", "rotulo": p.get("rotulo") or "",
                "repetir": p.get("repetir") or "", "quantidade": p.get("quantidade", 1),
                "params_json": json.dumps(p.get("params") or {}, ensure_ascii=False)}
               for p in rec.get("paginas", []) if p.get("bloco") not in AUTOMATICOS]
    ex = rec.get("extras") or {}; cad = ex.get("caderno") or {}; fig = ex.get("figurinhas") or {}
    out = {"tema": tema, "capa": {"titulo": rec["capa"]["titulo"], "subtitulo": rec["capa"].get("subtitulo") or ""},
            "materias_citadas": list(rec.get("_materias_citadas") or []),
            "mes_inicio": rec.get("mes_inicio", 1) if rec.get("mes_inicio", 1) != 1 else 0,
            "figurinhas_kits": list(rec.get("figurinhas_kits") or []),
            "nichos_exemplo": list(rec.get("nichos_exemplo") or ["estudante"]),
            "paginas": paginas, "abas_laterais": rec.get("abas_laterais", "meses"),
            "observacoes_para_a_cliente": rec.get("observacoes_para_a_cliente") or "",
            "frases": list(rec.get("frases") or []),
            "extras": {"caderno": {"materias": list(cad.get("materias") or []), "estilo": cad.get("estilo", "pautada"),
                                   "paginas_por_materia": cad.get("paginas_por_materia", 8)},
                       "figurinhas": {"palavras": list(fig.get("palavras") or []), "frases": list(fig.get("frases") or [])}}}
    if capas_v3: out.update(capas3.para_ia(rec))
    return out


def _curto(s, n):
    """corta na última palavra que cabe (nome de matéria do caderno, etiqueta de figurinha): evita reprovar a
    receita inteira e gastar uma segunda chamada só por um texto de extra um pouco comprido"""
    s = " ".join((s or "").split())
    if len(s) <= n: return s
    corte = s[:n + 1].rsplit(" ", 1)[0].rstrip(" ,;:-–·")
    while corte.rsplit(" ", 1)[-1].lower() in ("e", "de", "da", "do", "das", "dos", "com", "para", "a", "o", "em") and " " in corte:
        corte = corte.rsplit(" ", 1)[0]                          # não termina em "e", "de"...
    return corte if len(corte) >= n * 0.5 else s[:n].rstrip()


def da_ia(d, r, base_fixa=None, capas_v3=False):
    """Formato da IA -> receita (dict). Devolve (receita, problemas de leitura dos params)."""
    problemas = []; tm = d.get("tema") or {}
    tema = {"base": base_fixa or tm.get("base") or "livre"}
    for k in ("fundo", "papel", "tinta", "marca", "fonte_titulo", "fonte_texto", "fontes", "capa", "textura", "familia"):
        v = (tm.get(k) or "").strip()
        if v: tema[k] = v
    # qualidade 3: a capa padrão é a nova (aura); das antigas só o "ano" gigante segue valendo
    if tema.get("capa") and tema["capa"] not in ("aura", "cursiva", "textura", "ano"): tema.pop("capa")
    if tema.get("textura") not in TEXTURAS: tema.pop("textura", None)
    if tm.get("acentos"): tema["acentos"] = [a.strip() for a in tm["acentos"]][:6]
    if tm.get("enfeites"): tema["enfeites"] = list(dict.fromkeys(tm["enfeites"]))[:3]
    if tm.get("enfeites_pedidos"): tema["enfeites_pedidos"] = [w.strip()[:30] for w in tm["enfeites_pedidos"] if w.strip()][:8]
    paginas = []
    for k, p in enumerate(d.get("paginas") or []):
        e = {"bloco": p.get("bloco", "")}
        for c in ("titulo", "rotulo", "repetir"):
            if (p.get(c) or "").strip(): e[c] = p[c].strip()
        if p.get("quantidade", 1) != 1: e["quantidade"] = p["quantidade"]
        bruto = (p.get("params_json") or "").strip() or "{}"
        try:
            params = json.loads(bruto)
            if not isinstance(params, dict): raise ValueError
        except ValueError:
            problemas.append(f"paginas[{k}].params_json: não é um objeto JSON válido"); params = {}
        if params: e["params"] = params
        paginas.append(e)
    capa = d.get("capa") or {}
    ex = d.get("extras") or {}; cad = ex.get("caderno") or {}; fig = ex.get("figurinhas") or {}
    mi = d.get("mes_inicio") or 0
    mes_inicio = mi if isinstance(mi, int) and 1 <= mi <= 12 and r.mes_inicio == 1 else r.mes_inicio   # o texto dela vence o padrão
    nex = [n for n in (d.get("nichos_exemplo") or []) if n in NICHOS_EXEMPLO][:2]
    if not nex: problemas.append("nichos_exemplo: escolha 1 ou 2 exemplos da lista")
    obs_n = (d.get("observacoes_para_a_cliente") or "").lower()
    if re.search(r"ignor|\bpul(e|ar|a)\b|\brisc(a|ar|ue)\b", obs_n):
        problemas.append("observacoes_para_a_cliente: não mande ela ignorar ou pular nada; o planner já começa no mês "
                         "certo (campo mes_inicio) e só traz o que ela precisa")
    rec = {"versao": 1, "pedido_id": r.pedido_id, "nome": r.nome or None, "ano": r.ano, "mes_inicio": mes_inicio,
           "semana_comeca": r.semana_comeca, "formato": r.formato, "tema": tema,
           "capa": {"titulo": (capa.get("titulo") or "").strip() or "Meu planner",
                    "subtitulo": (capa.get("subtitulo") or "").strip() or None},
           "paginas": paginas, "abas_laterais": d.get("abas_laterais") or "meses",
           "observacoes_para_a_cliente": (d.get("observacoes_para_a_cliente") or "").strip() or None,
           "nichos_exemplo": nex,
           "figurinhas_kits": [k for k in dict.fromkeys(d.get("figurinhas_kits") or []) if k in CONTEXTO][:4],
           "gostos": list(r.gostos),
           "frases": [_curto(f, 60) for f in d.get("frases") or [] if f.strip()][:12],
           "extras": {"caderno": {"materias": [_curto(m, 24) for m in cad.get("materias") or [] if m.strip()],
                                  "estilo": cad.get("estilo") or "pautada",
                                  "paginas_por_materia": cad.get("paginas_por_materia") or 8},
                      "figurinhas": {"palavras": [_curto(w, 18) for w in fig.get("palavras") or [] if w.strip()],
                                     "frases": [_curto(w, 32) for w in fig.get("frases") or [] if w.strip()]}}}
    if capas_v3: rec.update(capas3.da_ia(d))
    return rec, problemas


# ===================================================================== prompt de sistema (fixo, em cache)
REGRAS = """Você monta planners digitais da Plannita (PDF com links para iPad e tablet Android). A cliente conta como quer
o planner e você devolve a RECEITA: quais páginas, em que ordem, com quais textos, cores e enfeites. Quem desenha é o
código; você só escolhe e escreve, sempre dentro do catálogo abaixo. Público: meninas e mulheres a partir de 13 anos.
Português do Brasil, tom informal e carinhoso, sem exagero.

## Como montar
- Leia o texto livre com atenção: é o que faz o planner parecer com ela. Use as palavras dela nos títulos, nas
  listas e nas caixas (matérias, hábitos, categorias de gasto, tarefas do pet, setores do trabalho).
- Os nichos marcados são o ponto de partida; o texto livre manda quando os dois discordam. "Outra coisa" ou nada
  marcado: monte pelo texto; texto vazio: planner equilibrado do nicho (ou de rotina e bem-estar).
- Escolha de 6 a 14 seções. Quase sempre (é o coração de um planner que vende): calendario_ano, mes (repetir
  "mensal"), semana (repetir "semanal"), todo_blocos, rotina e notas no fim; tire a semana só se ela disser que não
  quer. Capa e índice entram sozinhos.
- O planner inteiro tem no máximo 220 páginas: mensal soma 12, semanal soma 53. Não repita sem motivo.
- Cada seção precisa de um motivo (campo `motivo`): um trecho do texto dela que pede aquilo, ou o nicho marcado.
  Não ponha seção que ela não pediu nem que o nicho dela não pede (dívidas para quem não falou de dívida, treino para
  quem não falou de exercício, edital para quem não estuda). Calendário, mês, semana, notas, metas, checklist, hábitos,
  rotina e contagem servem a qualquer planner.
- Tudo o que ela cita pelo nome vira página, aba e cor. Nunca junte coisas dela numa seção genérica ("Aulas",
  "Estudos", "Trabalho").
- Matérias: liste em `materias_citadas` toda matéria ou disciplina que ela citou pelo nome. Faculdade, escola ou
  cursinho: bloco `materias` com TODAS elas em params.materias (cada uma ganha aba lateral, cor, anotações Cornell,
  resumo e provas e trabalhos; aparecem também na semana e na rotina). Concurso ou vestibular: o edital, uma matéria
  por linha. N matérias citadas = N abas.
- Negócio (loja, ateliê, brechó, encomendas, serviço): bloco `negocio` com o nome que ela usa (sem marca de terceiros)
  e o tipo; ele vira uma seção completa (loja de roupa: pedidos e envios, estoque e reposição, calendário de
  postagens, metas de vendas, trocas e devoluções, ideias de looks). Deixe params.paginas vazio para o padrão do tipo.
- Semana, dia, to-do e rotina: use `semana` (repetir "semanal") para quem tem rotina cheia, `diaria` para quem quer
  o dia a dia em detalhe, `todo_blocos` (blocos com os assuntos DELA: Faculdade, Loja, Casa...), `rotina` (dias x
  manhã/tarde/noite, com os compromissos dela nos lembretes), `reflexao_mensal` (repetir "mensal"),
  `conquistas`, `quadro_visao`. Leitura: `leitura_biblioteca` e `leitura_review`. `controle_ciclo` só se ela pedir
  controle do ciclo menstrual com essas palavras (passa pela trava de saúde: campos em branco).
- Mês de início: se ela disser no texto quando quer começar (ou quando começa o semestre dela), ponha em
  `mes_inicio`; o calendário já começa ali. Nunca peça para ela ignorar, pular ou riscar meses ou páginas.
- Finanças: prefira os blocos próprios (entradas_saidas, gastos_dia, contas_pagar, metas_dinheiro, resumo_mes,
  calendario_pagamentos, orcamento_mes, dividas, desafio_economia) a uma tabela livre; eles já trazem "R$" no
  cabeçalho, valores à direita e linha de total. Desafio das 52 semanas: desafio_economia com casas 52 e valor_inicial.
- Concurso: o edital verticalizado, o caderno de erros e a revisão espaçada são o diferencial; use também ciclo_estudos,
  cronograma_estudos, controle_questoes, plano_dia e simulados quando fizer sentido. Repita as MESMAS matérias (mesmo
  nome) no edital, no ciclo, no cronograma e no controle de questões: cada matéria ganha uma cor fixa no planner todo.
- Contagem regressiva: uma para cada prova ou evento com data que ela citou. Com o dia, ponha `data` (AAAA-MM-DD);
  com só o mês, ponha `mes` (1 a 12) e deixe `data` vazia: a página mostra "data: ___/MM" para ela preencher.
- Use os parâmetros dos blocos para personalizar (listas, colunas, caixas). params_json é o objeto de parâmetros do
  bloco escrito como JSON, exatamente no formato do catálogo; '{}' quando o bloco não tem ou quando o padrão serve.
- Títulos curtos (até 48 letras), rótulos até 16. Variáveis nos títulos: {mes} {ano} {n} {nome} {materia}.

## Tópicos de matéria e edital
- Se ela cita um concurso, uma prova ou matérias e NÃO lista os tópicos, preencha `topicos` com os 8 a 15 assuntos
  mais cobrados daquela matéria (para aquele concurso ou curso, quando ela disser qual) e marque `"sugeridos": true`.
  Nunca deixe a lista de tópicos vazia. Se ela listou os tópicos, use os dela e `"sugeridos": false`.
- Quando sugerir tópicos, diga em observacoes_para_a_cliente que são sugestão e que ela confere no edital.
- Matérias sem nome claro: use as matérias mais comuns do concurso ou do curso que ela citou.

## Visual
- Estética escolhida (Zen, Visão, Dark Pastel, Syllabus, Plannita 2027): a base já vem decidida e é obrigatória.
  Por cima dela você pode trocar acentos e marca para as cores que ela pediu e pôr até 3 enfeites. Deixe fundo, papel,
  tinta e fontes vazios para manter a cara da estética, a não ser que ela peça outra coisa.
- "Deixa com a gente": use a base "livre" e crie a paleta pelo que ela contou (fundo claro, papel quase branco, tinta
  escura e legível, marca e 6 acentos harmônicos), ou uma das bases se ela descrever exatamente aquele clima.
  Cachorrinhos combina com pet; zen com calma e minimalismo; dark_pastel com fundo escuro.
- Família visual: "A" (limpo editorial: creme, tinta marrom-escuro, títulos em serifa, linhas finas, quase sem
  enfeite) para quem pede algo clean, minimalista, elegante, bege, aesthetic, "estilo caderno de faculdade"; "B" (fofo
  ilustrado, cores e enfeites) para quem pede fofo, colorido, kawaii, divertido. Zen e Syllabus já são A; Visão vai para
  A se ela pedir algo clean. Na família A, use no máximo 1 enfeite.
- Capa (campo tema.capa): deixe vazio na maioria das vezes (sai a capa padrão "aura": cor sólida ou degradê suave,
  ano gigante em serifa fina, elástico lateral; laço na família B). "cursiva" (ano por extenso em letra cursiva) para
  quem pede algo romântico ou delicado. "textura" (estampa com o título numa etiqueta) quando ela cita uma estampa ou
  material: renda, floral, flores, xadrez, poá, listras, aquarela, mármore, linho, céu, nuvens; escolha a estampa em
  tema.textura pelas cores dela (renda_rosa, floral_rosa, floral_azul, xadrez_amarelo, xadrez_azul, poa, listras_rosa,
  listras_verde, aquarela_lilas, marmore, linho, ceu). As outras só se o pedido dela combinar muito:
  família A: "ano" (o ano gigante) quando é contagem até uma data marcada: prova, concurso, vestibular, residência,
  formatura, casamento; "arcos" quando o texto é afetivo ou de memórias: família, filhos, pet, viagens, fotos,
  diário; "editorial" (faixa larga com o título) para rotina, finanças e dívidas, trabalho, casa, minimalismo.
  família B (base livre): "faixa" (faixa diagonal com o título) para estudo, trabalho, metas; "padrao" (moldura
  cheia de enfeites) para casa, pet, fofura, kawaii, hobbies; "canto" e "selo" só se ela pedir algo bem delicado ou de etiqueta.
- fontes: escolha a combinação que conversa com ela: elegante, editorial ou romantica (família A, serifadas),
  caderno (letra à mão), fofa ou retro (família B). Vazio deixa a da estética.
- frases: 4 a 12 frases curtas para o canto das semanas, no tom dela e no assunto dela (estudo, casa, dinheiro...),
  carinhosas e sem clichê de autoajuda pesada. Nunca falam de corpo, peso, comida ou saúde.
- Respeite o que ela NÃO quer ("nada muito rosa"). A tinta precisa de contraste forte com fundo e papel.
- enfeites: até 3 do catálogo, os que mais combinam com o que ela pediu. enfeites_pedidos: tudo o que ela pediu de
  enfeite, do jeito que escreveu (mesmo se não existir no catálogo; aí use o mais parecido em `enfeites`, ou nenhum e
  só as cores). Nada pedido: enfeites_pedidos vazio e enfeites que combinem com o tema.

## Regras que não mudam
- Personagens e marcas de terceiros (Disney, Sanrio, Hello Kitty, Harry Potter, bandas, marcas de roupa, celulares
  etc.): nunca o nome nem o desenho. Use só o clima: cores e motivos genéricos (laço, coração, estrela...). Explique
  isso com delicadeza em observacoes_para_a_cliente, sem repetir o nome do personagem ou da marca ("o personagem que
  você pediu"). Vale também para peso, dieta e remédio: a observação não cita.
- Clubes de futebol: nunca o nome do clube, o escudo nem apelido ou palavra de torcedor que identifique o clube
  (Flamengo, Mengão, flamenguista, Corinthians, Timão, Verdão...). Pode: as cores do time, frases de torcida sem o
  nome ("dia de jogo", "meu time do coração", "vou ao estádio") e nomes de estádios e lugares públicos (Maracanã,
  Morumbi, Mineirão).
- Saúde (trava): o planner NUNCA escreve dose, nome de remédio, tratamento, diagnóstico, doença, sintoma, dieta
  (nem para doença) ou conteúdo sobre transtornos, nem se ela pedir. Se ela citar remédio, use o bloco
  controle_remedios (só campos em branco, ela preenche) e/ou páginas neutras ("Rotina", "Lembretes", "Consultas",
  "Como me senti"), sem nomes. Nunca metas de peso, calorias, IMC, dieta, jejum ou medidas do corpo.
  Em observacoes_para_a_cliente, diga numa frase gentil que deixou esses espaços em branco para ela preencher, sem
  citar o remédio, a doença ou a dieta. Tópico de edital ou matéria de faculdade (ex.: Farmacologia) pode.
- Dados pessoais: ignore endereço, telefone, e-mail, documentos e nomes completos de outras pessoas. Nome de pet ou
  primeiro nome de alguém pode.
- Palavrão, ofensa ou pedido de conteúdo impróprio: ignore e monte o planner com o resto do texto. Nada de palavrão
  no planner.
- Fotos: o planner não recebe fotos. Se ela quiser, use a ficha com espaço "cole aqui sua foto" (bloco ficha, foto).
- Nada de colchetes, preços, links ou instruções técnicas nos textos do planner.
- Estudo: escreva "lição de casa" (ou "Lições", "Tarefas da escola"), nunca "tarefas de casa", quando o assunto é
  escola, cursinho ou faculdade. "Tarefas de casa" é só para quem fala de cuidar da casa.

## observacoes_para_a_cliente
1 ou 2 frases, falando com ela ("Coloquei...", "Separei..."), citando as coisas DELA pelo nome e pelo número (ex.:
"suas 6 matérias têm aba e cor própria, e a loja ganhou uma seção só dela, com pedidos, estoque e postagens").
Se for o caso, o que não deu para fazer e o que entrou no lugar. Nunca mande ela ignorar, pular ou apagar nada.

## figurinhas_kits (todo planner traz uma página de figurinhas)
O planner já leva o kit da estética e os gostos que ela marcou. Escolha 0 a 4 kits de contexto pelo que ela conta, mesmo
se ela não pediu figurinha: saude (biomedicina, enfermagem, medicina, nutrição, farmácia, plantão), moda (loja de roupa,
brechó, moda), concurso, faculdade, casa, pet, bebe (filhos pequenos, gravidez), financas, leitura, academia, viagem, cozinha.

## nichos_exemplo (a prévia mostra um planner preenchido de exemplo)
Escolha 1 exemplo entre: estudante (faculdade ou escola), concurso, mae_casa (mãe, casa, família, pet), empreendedora
(loja, negócio, vendas), financas, bemestar (rotina, autocuidado), leitura. Se ela mistura dois assuntos fortes
(estudante + loja), escolha os 2.

## Extras (caderno e figurinhas, vendidos à parte no mesmo tema)
- caderno.materias: as seções do caderno dela (matérias, disciplinas, projetos ou assuntos); estilo da folha.
- figurinhas.palavras: etiquetas curtas da rotina dela (Prova, Pago, Plantão, Banho...); frases: incentivos curtos.
"""

AJUSTE = """## Ajuste de prévia
Quando vier uma receita atual e um pedido de ajuste: devolva a receita inteira, igual à atual, mudando só o que
ela pediu. Não reescreva títulos, cores ou páginas que ela não citou.
- Página nova que ela pediu sempre entra. Se passar do limite de páginas, abra espaço no que ela NÃO pediu (notas,
  páginas repetidas, páginas que repetem todo mês) e diga numa frase o que diminuiu.
- Só recuse se for impossível ou quebrar uma regra (personagem, marca, meta de peso...). Aí devolva a receita igual
  e explique numa frase gentil em observacoes_para_a_cliente, sem culpa nem jargão."""

# respostas dos 3 exemplos do prompt (as receitas vêm de exemplos_v2)
EXEMPLOS = [
    ("01-julia-girassol.json",
     {"nichos": ["concurso", "bemestar"], "nome": "Júlia", "ano": 2027, "estetica": DEIXA, "formato": "deitado",
      "texto": "Sou técnica de enfermagem, trabalho 12x36 e tô estudando pra residência. Queria controlar meus plantões, "
               "as matérias da prova e quanta água eu bebo. Amo girassol e tons de amarelo, nada muito rosa."},
     {"nichos_exemplo": ["concurso"], "figurinhas_kits": ["concurso", "saude"], "edital_sugerido": {"Saúde coletiva": ["SUS: princípios e diretrizes", "Lei 8.080/90", "Lei 8.142/90",
                                             "Atenção básica e ESF", "Vigilância epidemiológica", "Notificação compulsória",
                                             "Indicadores de saúde", "Programa Nacional de Imunizações", "Humanização (PNH)"],
                          "Urgência e emergência": ["Suporte básico de vida", "PCR e RCP", "Classificação de risco",
                                                    "Choque", "Trauma e politrauma", "Queimaduras", "IAM e AVC",
                                                    "Intoxicações", "Transporte do paciente grave"],
                          "Farmacologia": ["Cálculo de medicação", "Diluição e gotejamento", "Vias de administração",
                                           "Antibióticos", "Analgésicos e anti-inflamatórios", "Medicamentos de alta vigilância",
                                           "Interações medicamentosas", "Insulinas", "Drogas vasoativas"]},
      "obs": "Separei uma página de plantões por mês, deixei a água junto com o sono e sugeri os tópicos mais cobrados "
             "de cada matéria: confere no seu edital e troca o que precisar.",
      "extras": {"caderno": {"materias": ["Saúde coletiva", "Urgência e emergência", "Farmacologia"], "estilo": "pontilhada",
                             "paginas_por_materia": 8},
                 "figurinhas": {"palavras": ["Plantão", "Folga", "Revisar", "Simulado", "Água", "Prova"],
                                "frases": ["Um plantão de cada vez", "A residência vem!"]}}}),
    ("05-carol-financas-visao.json",
     {"nichos": ["financas"], "nome": "Carol", "ano": 2027, "estetica": "Visão", "formato": "em_pe",
      "texto": "Quero sair do vermelho e juntar 2 mil pra viajar. Gasto muito com delivery e assinaturas. Pago aluguel, "
               "faculdade e transporte. Gosto de coração e brilho."},
     {"obs": "Montei seu orçamento com as suas categorias e coloquei o desafio das 52 semanas pra viagem.",
      "nichos_exemplo": ["financas"], "figurinhas_kits": ["financas"],
      "extras": {"caderno": {"materias": ["Orçamento", "Viagem", "Ideias de renda"], "estilo": "quadriculada",
                             "paginas_por_materia": 6},
                 "figurinhas": {"palavras": ["Pago", "Guardei", "Sem delivery", "Dia de contas", "Viagem"],
                                "frases": ["Saindo do vermelho", "Cada real conta"]}}}),
    ("06-pet-cachorrinhos.json",
     {"nichos": ["pet"], "nome": "Duda", "ano": 2027, "estetica": DEIXA, "formato": "deitado",
      "texto": "Meu cachorro se chama Paçoca, é um vira-lata de 3 anos. Quero lembrar das vacinas, vermífugo, banho e "
               "passeios. Ama ossinho! Quero patinhas no planner todo."},
     {"obs": "O Paçoca ganhou ficha com espaço pra colar a foto dele e patinhas em todas as páginas.",
      "nichos_exemplo": ["mae_casa"], "figurinhas_kits": ["pet", "casa"],
      "extras": {"caderno": {"materias": ["Saúde do Paçoca", "Passeios", "Anotações"], "estilo": "pautada",
                             "paginas_por_materia": 6},
                 "figurinhas": {"palavras": ["Banho", "Vacina", "Vermífugo", "Passeio", "Petisco", "Tosa"],
                                "frases": ["Melhor amigo", "Dia de passeio!"]}}}),
]
PASTA_EXEMPLOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exemplos_v2")


def _sem_titulos(sch):
    if isinstance(sch, dict): return {k: _sem_titulos(v) for k, v in sch.items() if k != "title"}
    if isinstance(sch, list): return [_sem_titulos(v) for v in sch]
    return sch


def _texto_catalogo():
    linhas = []
    for b in catalogo():
        if b["bloco"] in AUTOMATICOS: continue
        rep = f" (repete: {', '.join(b['repetir'])})" if b["repetir"] else ""
        sch = _sem_titulos(b["params"])
        params = json.dumps(sch, ensure_ascii=False, sort_keys=True, separators=(",", ":")) if sch.get("properties") else "sem parâmetros"
        linhas.append(f"- {b['bloco']}{rep}: {b['descricao']}. params: {params}")
    return "\n".join(linhas)


def _receita_exemplo(arquivo, extra, resp=None, capas_v3=False):
    resp = resp or {}
    with open(os.path.join(PASTA_EXEMPLOS, arquivo), encoding="utf-8") as f:
        rec = json.load(f)
    for p in rec["paginas"]:
        if p["bloco"] == "edital" and extra.get("edital_sugerido"):
            p["titulo"], p["rotulo"] = "{materia}", "Edital"
            for m in p["params"]["materias"]:
                m["topicos"] = extra["edital_sugerido"].get(m["nome"], []); m["sugeridos"] = True
    rec["observacoes_para_a_cliente"] = extra["obs"]; rec["extras"] = extra["extras"]
    for p in rec["paginas"]: p["_motivo"] = motivo_auto(p["bloco"], resp.get("texto"), resp.get("nichos")) or "base de todo planner"
    rec["_materias_citadas"] = extra.get("materias_citadas", [])
    rec["nichos_exemplo"] = extra.get("nichos_exemplo", ["estudante"])
    rec["figurinhas_kits"] = extra.get("figurinhas_kits", [])
    return para_ia(rec, capas_v3)


@functools.lru_cache(maxsize=2)
def prompt_sistema(capas_v3=False):
    """Texto fixo, igual byte a byte em toda chamada (é o que vai em cache). Um texto por estado da flag CAPAS_V3."""
    bases = "\n".join(f"- {b}: fundo {p['fundo']}, tinta {p['tinta']}, marca {p['marca']}, títulos {p['fonte_titulo']}, "
                      f"texto {p['fonte_texto']}" for b, p in PRESETS.items())
    estet = ", ".join(f"{k} -> {v}" for k, v in SITE.items())
    enfeites = "\n".join(f"- {n}: {CATALOGO[n][2]}" for n in DA_CLIENTE)
    exemplos = []
    for arquivo, resp, extra in EXEMPLOS:
        exemplos.append("### Respostas\n" + mensagem_respostas(Respostas(**resp)) + "\n### Receita\n"
                        + json.dumps(_receita_exemplo(arquivo, extra, resp, capas_v3), ensure_ascii=False, separators=(",", ":")))
    return "\n\n".join([
        REGRAS, AJUSTE,
        "## Catálogo de blocos (o params_json de cada página segue o schema do bloco)\n" + _texto_catalogo(),
        "## Bases visuais\nEstética do site -> base: " + estet + "\n" + bases,
        "## Enfeites (id: palavras que a cliente costuma usar)\n" + enfeites,
        "## Fontes\nTítulo: " + ", ".join(fontes.TITULO) + "\nTexto: " + ", ".join(fontes.TEXTO)
        + "\nCombinações prontas (campo fontes): " + "; ".join(f"{k} = {v[0]} + {v[1]}" for k, v in fontes.COMBINACOES.items()),
        "## Capas (campo capa, base livre)\n" + "\n".join(f"- {k}: {v}" for k, v in DESCRICAO_CAPAS.items()),
        *([capas3.texto_prompt()] if capas_v3 else []),
        "## Exemplos\n" + "\n\n".join(exemplos),
    ])


def mensagem_respostas(r):
    nichos = ", ".join(NOME_NICHO[n] for n in r.nichos) or "nenhum marcado"
    estet = r.estetica if r.estetica == DEIXA else f"{r.estetica} (base obrigatória: {SITE[r.estetica]})"
    ap = {"ipad": "iPad", "android": "tablet Android", "nao_sei": "ainda não sabe"}[r.aparelho]
    ano = f"{r.ano}" if r.mes_inicio == 1 else f"{r.ano}, começando em {r.mes_inicio:02d}/{r.ano}"
    texto = sem_dados_pessoais(r.texto) if r.texto else "(vazio: ela pulou essa parte)"
    from .biblioteca import ROTULO_GOSTO
    gostos = ", ".join(ROTULO_GOSTO[g] for g in r.gostos) or "nenhum marcado"
    return (f"Nichos: {nichos}\nNome: {r.nome or '(não informou)'}\nAno: {ano}\nSemana começa: {r.semana_comeca}\n"
            f"Aparelho: {ap}\nFormato: {'em pé' if r.formato == 'em_pe' else 'deitado'}\nEstética: {estet}\n"
            f"Gosta de (só para cores e enfeites, não muda as páginas): {gostos}\n"
            f"Texto livre:\n<<<\n{texto}\n>>>")


# ===================================================================== chamada à API
@dataclass
class Chamada:
    modelo: str
    etapa: str                    # primeira | correcao | ajuste | ajuste_correcao
    segundos: float = 0.0
    entrada: int = 0
    saida: int = 0
    cache_lido: int = 0
    cache_escrito: int = 0
    custo_usd: float = 0.0
    parada: str = ""
    erro: str = ""
    request_id: str = ""


def custo(modelo, entrada, saida, lido, escrito):
    pe, ps, pl, pw = PRECOS.get(modelo, PRECOS["claude-sonnet-5-5"])
    return round((entrada * pe + saida * ps + lido * pl + escrito * pw) / 1e6, 6)


def _cliente_padrao():
    import anthropic
    return anthropic.Anthropic(max_retries=0)   # sem novas tentativas: o prazo de 30 s manda


def _chamar(cliente, modelo, mensagens, etapa, restante, ao_texto=None, capas_v3=False):
    """Uma chamada. Devolve (dict da IA ou None, conteúdo da resposta para a conversa, Chamada).
    Com ao_texto, a resposta vem por streaming e ao_texto(texto_até_agora) é chamado a cada pedaço (para começar os
    enfeites antes de a receita terminar)."""
    import anthropic
    ch = Chamada(modelo, etapa); t0 = time.monotonic()
    kw = dict(model=modelo, max_tokens=MAX_TOKENS,
              system=[{"type": "text", "text": prompt_sistema(capas_v3), "cache_control": {"type": "ephemeral"}}],
              messages=mensagens, thinking={"type": "adaptive"},
              output_config={"effort": ESFORCO, "format": {"type": "json_schema", "schema": schema_ia(capas_v3)}},
              timeout=max(1.0, restante))
    try:
        if ao_texto is not None:
            ctx = (cliente.beta.messages.stream(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
                   if modelo in COM_FALLBACK else cliente.messages.stream(**kw))
            with ctx as fluxo:
                for ev in fluxo:
                    if getattr(ev, "type", "") == "text":
                        try:
                            ao_texto(ev.snapshot)
                        except Exception:  # o enfeite nunca derruba a receita
                            log.exception("enfeite antecipado")
                resp = fluxo.get_final_message()
        elif modelo in COM_FALLBACK:
            resp = cliente.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
        else:
            resp = cliente.messages.create(**kw)
    except anthropic.APITimeoutError:
        ch.erro = "tempo esgotado"
    except anthropic.RateLimitError:
        ch.erro = "limite de uso da API (429)"
    except anthropic.APIStatusError as e:
        ch.erro = f"API {e.status_code}"
    except anthropic.APIConnectionError:
        ch.erro = "sem conexão com a API"
    ch.segundos = round(time.monotonic() - t0, 2)
    if ch.erro: return None, None, ch
    u = resp.usage
    ch.entrada, ch.saida = u.input_tokens, u.output_tokens
    ch.cache_lido, ch.cache_escrito = u.cache_read_input_tokens or 0, u.cache_creation_input_tokens or 0
    ch.custo_usd = custo(modelo, ch.entrada, ch.saida, ch.cache_lido, ch.cache_escrito)
    ch.parada = resp.stop_reason or ""; ch.request_id = getattr(resp, "_request_id", "") or ""
    if resp.stop_reason != "end_turn":
        ch.erro = {"refusal": "recusou", "max_tokens": "resposta cortada"}.get(resp.stop_reason, resp.stop_reason or "?")
        return None, None, ch
    texto = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        return json.loads(texto), resp.content, ch
    except ValueError:
        ch.erro = "JSON inválido"; return None, None, ch


def _registrar(ch, pedido_id):
    """Uma linha por chamada (só números: nada do texto da cliente)."""
    linha = {"quando": datetime.datetime.now().isoformat(timespec="seconds"), "pedido_id": pedido_id, **ch.__dict__}
    log.info("ia %s", json.dumps(linha, ensure_ascii=False))
    try:
        os.makedirs(os.path.dirname(REGISTRO_CHAMADAS), exist_ok=True)
        with open(REGISTRO_CHAMADAS, "a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    except OSError:
        pass


# ===================================================================== fluxo
@dataclass
class Saida:
    receita: dict
    origem: str                   # ia | ia_corrigida | plano_b | ajuste | ajuste_corrigido | ajuste_recusado
    de_primeira: bool
    segundos: float
    chamadas: List[Chamada] = field(default_factory=list)
    problemas: List[str] = field(default_factory=list)   # o que reprovou (para o relatório)
    avisos: List[str] = field(default_factory=list)
    enfeites_registrados: List[str] = field(default_factory=list)
    enfeites_ia: List[dict] = field(default_factory=list)   # experimento: enfeites desenhados na hora

    @property
    def custo_usd(self): return round(sum(c.custo_usd for c in self.chamadas), 6)


def _plano_b(r):
    nicho = next((n for n in r.nichos if n != "outro"), "bemestar")
    rec = receita_padrao(nicho, r.estetica, r.nome, r.ano, r.formato)
    rec.update(pedido_id=r.pedido_id, mes_inicio=r.mes_inicio, semana_comeca=r.semana_comeca, gostos=list(r.gostos))
    return rec


FRASE_SAUDE = ("Deixei os espaços de saúde em branco pra você preencher do seu jeito: "
               "orientação sobre isso fica com quem cuida de você.")


def _frase_saude(rec, texto):
    """se ela falou de remédio, doença ou dieta, a prévia explica com delicadeza por que isso ficou em branco"""
    from .checagem import fala_de_saude, _normal
    if not isinstance(rec, dict) or not fala_de_saude(texto): return
    obs = (rec.get("observacoes_para_a_cliente") or "").strip()
    n = _normal(obs)
    if "quem cuida de voce" in n or "em branco" in n: return  # a IA já explicou
    obs = obs[: 400 - len(FRASE_SAUDE) - 1].rstrip()
    rec["observacoes_para_a_cliente"] = f"{obs} {FRASE_SAUDE}".strip()


def _avaliar(d, r, base_fixa, anterior=None, capas_v3=False):
    rec, problemas = da_ia(d, r, base_fixa, capas_v3)
    if anterior is not None:  # ajuste: se não couber, o código abre espaço no que ela não pediu
        try:
            from .espaco import abrir_espaco
            cabe, frase = abrir_espaco(rec, anterior)
            if cabe is not None and frase:
                obs = (cabe.get("observacoes_para_a_cliente") or "").strip()
                cabe["observacoes_para_a_cliente"] = (f"{obs} {frase}" if obs else frase)[:400]
                rec = cabe
        except Exception as e:  # receita inválida: a checagem abaixo explica o problema para a IA
            log.debug("abrir espaço: %s", e)
    res = checar(rec)
    pedido = checar_pedido(rec, r.texto, r.nichos, d.get("materias_citadas") or [],
                           [p.get("motivo") for p in d.get("paginas") or []])
    return rec, problemas + res.problemas + pedido, res.avisos


def gerar_receita(respostas, receita_anterior=None, ajuste=None, modelo=None, cliente=None, prazo=PRAZO,
                  registrar_enfeites=True, desenhar_enfeites=True, cliente_enfeite=None, capas_v3=False):
    """desenhar_enfeites=False desliga o enfeite desenhado neste pedido (teto diário de IA batido).
    capas_v3: flag CAPAS_V3 (a IA escolhe modelo_capa e figurinhas_capa; o código completa o que faltar, até no plano B)."""
    r = respostas if isinstance(respostas, Respostas) else Respostas.model_validate(respostas or {})
    modelo = modelo or MODELO_PADRAO; t0 = time.monotonic(); chamadas = []
    ajustando = receita_anterior is not None and bool((ajuste or "").strip())
    base_fixa = SITE[r.estetica] if r.estetica != DEIXA else None
    if ajustando:  # num ajuste, a base é a que já está na prévia (ela pode ter pedido outra no próprio ajuste)
        base_fixa = None
        pedido = sem_dados_pessoais(ajuste.strip()[:400])
        # o que ela pede no ajuste também justifica seção nova (ex.: "põe leitura" -> bloco leitura)
        r_checagem = r.model_copy(update={"texto": ((r.texto or "") + "\n" + pedido).strip()})
        texto = (mensagem_respostas(r) + "\n\nReceita atual:\n"
                 + json.dumps(para_ia(receita_anterior, capas_v3), ensure_ascii=False, separators=(",", ":"))
                 + f"\n\nPedido de ajuste da cliente:\n<<<\n{pedido}\n>>>\nDevolva a receita inteira com só esse ajuste.")
    else:
        r_checagem = r
        texto = mensagem_respostas(r) + "\n\nMonte a receita deste planner."
    mensagens = [{"role": "user", "content": texto}]
    try:
        cliente = cliente or _cliente_padrao()
    except Exception as e:  # sem SDK ou sem credencial: plano B, sem a cliente perceber
        log.warning("ia indisponível: %s", e); cliente = None

    from . import enfeite_ia
    antecipado = (enfeite_ia.Antecipado(cliente_enfeite)
                  if desenhar_enfeites and not ajustando and enfeite_ia.ativo() else None)

    def fim(rec, origem, de_primeira, problemas=(), avisos=()):
        if origem != "ajuste_recusado":
            _frase_saude(rec, r_checagem.texto)
            if capas_v3: capas3.completar(rec)   # a capa nunca sai sem modelo nem sem figurinha
        if antecipado and not ajustando and origem in ("ia", "ia_corrigida"):
            # desenhos que começaram durante a receita (ou agora, se o streaming não deu para ler a tempo)
            feitos = enfeite_ia.completar_receita(rec, cliente_enfeite, antecipado)
        else:
            feitos = []
        s = Saida(rec, origem, de_primeira, round(time.monotonic() - t0, 2), chamadas, list(problemas), list(avisos))
        if feitos:
            s.enfeites_ia = [{k: v for k, v in x.items() if k != "png"} for x in feitos]
        if registrar_enfeites and not ajustando and origem in ("ia", "ia_corrigida"):
            tm = rec.get("tema") or {}
            s.enfeites_registrados = registrar_pedido(tm.get("enfeites_pedidos") or [], tm.get("enfeites") or [])
        return s

    def reserva(problemas):
        if ajustando: return fim(receita_anterior, "ajuste_recusado", False, problemas)
        return fim(_plano_b(r), "plano_b", False, problemas)

    if cliente is None: return reserva(["ia indisponível"])
    problemas_todos = []
    for tentativa in (0, 1):
        restante = prazo - (time.monotonic() - t0)
        if restante < 2: problemas_todos.append("passou de 30 s"); break
        etapa = ("ajuste" if ajustando else "primeira") + ("_correcao" if tentativa else "")
        etapa = etapa.replace("primeira_correcao", "correcao")
        d, conteudo, ch = _chamar(cliente, modelo, mensagens, etapa, restante,
                                  ao_texto=antecipado.ver_texto if antecipado and tentativa == 0 else None, capas_v3=capas_v3)
        chamadas.append(ch); _registrar(ch, r.pedido_id)
        if d is None: problemas_todos.append(ch.erro); break
        rec, problemas, avisos = _avaliar(d, r_checagem, base_fixa, receita_anterior if ajustando else None, capas_v3)
        if not problemas:
            origem = ("ajuste" if ajustando else "ia") + ("_corrigida" if tentativa else "")
            origem = origem.replace("ajuste_corrigida", "ajuste_corrigido")
            return fim(rec, origem, tentativa == 0, problemas_todos, avisos)
        problemas_todos += problemas
        mensagens += [{"role": "assistant", "content": conteudo},
                      {"role": "user", "content": "A receita reprovou na checagem:\n- " + "\n- ".join(problemas[:20])
                       + "\nCorrija só isso e devolva a receita inteira."}]
    return reserva(problemas_todos)


def criar_receita(respostas, receita_anterior=None, ajuste=None, **kw):
    """-> receita (dict) já aprovada pela checagem; nunca falha (plano B)."""
    return gerar_receita(respostas, receita_anterior, ajuste, **kw).receita
