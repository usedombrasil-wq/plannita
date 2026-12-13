"""Blocos de concurso (lista do Theo, 10/12/2026). Cada matéria tem uma cor fixa no planner inteiro
(`Planner.cor_materia`): a mesma no ciclo, no cronograma, no edital, no controle de questões e nas abas do caderno."""
import math
from typing import List, Optional
from pydantic import Field

from . import bloco, Params, Curto
from .paginas import _cartao, _campos, _checks
from ..base import txt, cortar, caixa, linhas, check, grade
from ..motor import DIAS_CURTO


def _legenda(x, mats, y, x0=None, x1=None):
    """chips com a cor de cada matéria; devolve o y de baixo"""
    c, t, f, P = x.c, x.t, x.f, x.P; x0 = f.x0 if x0 is None else x0; x1 = f.x1 if x1 is None else x1
    xx = x0
    for m in mats:
        w = c.stringWidth(m, t.f_texto, 10) + 34
        if xx + w > x1: xx = x0; y -= 22
        caixa(c, xx, y - 4, 16, 14, 4, fill=P.cor_materia(m)); txt(c, xx + 22, y, m, t.f_texto, 10, t.tinta); xx += w
    return y - 14


# ===================================================================== cronograma semanal
class PCronograma(Params):
    materias: List[Curto] = Field(default_factory=list, max_length=12, description="matérias da legenda de cores (as mesmas do edital/ciclo)")
    blocos_por_dia: int = Field(4, ge=2, le=8, description="quantos blocos de estudo por dia")


@bloco("cronograma_estudos", "Cronograma", "cronograma semanal de estudos: blocos por dia para escrever a matéria, "
       "com a legenda de cores das matérias (uma cor fixa por matéria)", PCronograma, titulo="Cronograma da semana",
       sub=lambda x: "semana de ___/___ a ___/___", max_qtd=53)
def cronograma_estudos(x):
    c, t, f, P = x.c, x.t, x.f, x.P; p = x.p; mats = list(p.materias)
    y = _legenda(x, mats, x.y - 12) if mats else x.y
    base = f.y0 + (130 if f.em_pe else 0)
    dias = DIAS_CURTO[P.inicio_semana]
    if f.em_pe:   # em pé: um dia por linha, blocos nas colunas
        lab = 56; bw = (f.largura - lab) / p.blocos_por_dia; rh = (y - 8 - 24 - base) / 7
        for j in range(p.blocos_por_dia):
            txt(c, f.x0 + lab + j * bw + bw / 2, y - 24, f"Bloco {j + 1}", t.f_negrito, 9.5, t.suave, "center")
        for d, nome in enumerate(dias):
            yy = y - 32 - (d + 1) * rh
            caixa(c, f.x0, yy + 3, lab - 6, rh - 6, 8, fill=t.acentos[d % 6])
            txt(c, f.x0 + (lab - 6) / 2, yy + rh / 2 - 4, nome, t.f_negrito, 10, t.txt_acento, "center")
            for j in range(p.blocos_por_dia):
                caixa(c, f.x0 + lab + j * bw + 2, yy + 3, bw - 4, rh - 6, 8, fill=t.caixa, stroke=t.linha, lw=0.6)
                check(c, f.x0 + lab + (j + 1) * bw - 16, yy + 8, 9, t.suave, 0.8, 2)
        topo = _cartao(x, f.x0, f.y0, f.largura, base - f.y0 - 12, "Meta da semana", 2)
        _checks(x, f.x0 + 14, topo, f.largura - 28, f.y0, (), 28)
    else:         # deitado: um dia por coluna
        lado = 220; gw = f.largura - lado - 16; dw = gw / 7; lab = 0
        rh = (y - 8 - 30 - f.y0) / p.blocos_por_dia
        for d, nome in enumerate(dias):
            caixa(c, f.x0 + d * dw + 2, y - 30, dw - 4, 24, 8, fill=t.acentos[d % 6])
            txt(c, f.x0 + d * dw + dw / 2, y - 22, nome, t.f_negrito, 10, t.txt_acento, "center")
            for j in range(p.blocos_por_dia):
                yy = y - 34 - (j + 1) * rh
                caixa(c, f.x0 + d * dw + 2, yy + 3, dw - 4, rh - 6, 8, fill=t.caixa, stroke=t.linha, lw=0.6)
                check(c, f.x0 + (d + 1) * dw - 16, yy + 8, 9, t.suave, 0.8, 2)
        sx = f.x0 + gw + 16; h2 = (y - f.y0 - 12) / 2
        P.bloco(c, sx, f.y0 + h2 + 12, lado, h2, "Meta da semana", t.acentos[2], "checks", 28)
        P.bloco(c, sx, f.y0, lado, h2, "Horas estudadas", t.acentos[3], "linhas", 28)


# ===================================================================== controle de questões
class PQuestoes(Params):
    materias: List[Curto] = Field(default_factory=list, max_length=12, description="matérias do resumo (uma linha por matéria, na cor dela)")


def _sub_questoes(x):
    mats = list(x.p.materias)
    if not mats: return f"página {x.i + 1}" if x.n > 1 else "a meta é o %, não a quantidade"
    return "resumo geral · some aqui o total de cada matéria" if x.i == 0 else mats[x.i - 1]


# uma estrutura só: resumo geral (1ª página) + uma página por matéria; sem matérias, a tabela única
@bloco("controle_questoes", "Questões", "controle de questões: uma página por matéria (dia, assunto, feitas, acertos e %) e um "
       "resumo geral que soma tudo (total, acertos e % por matéria). Use UMA vez, com todas as matérias",
       PQuestoes, titulo="Controle de questões", sub=_sub_questoes, max_qtd=30,
       paginas=lambda p: 1 + len(p.materias) if p.materias else 0)
def controle_questoes(x):
    c, t, f, P = x.c, x.t, x.f, x.P; mats = list(x.p.materias)
    rcols = [("Matéria", 0.4), ("Feitas", 0.2), ("Acertos", 0.2), ("%", 0.2)]
    if not mats:
        cols = [("Dia", 0.1), ("Matéria", 0.22), ("Assunto", 0.3), ("Feitas", 0.12), ("Acertos", 0.12), ("%", 0.14)]
        P.tabela(c, f.x0, x.y, f.largura, cols, 24 if f.em_pe else 15, ybase=f.y0, total="Total")
        return
    cores = {k: P.cor_materia(m) for k, m in enumerate(mats)}
    if x.i == 0:      # resumo geral
        tw = f.largura if f.em_pe else f.largura * 0.62
        rh = max(26, min(40, (x.y - f.y0 - 30 - (190 if f.em_pe else 0)) / (len(mats) + 1)))
        fim = P.tabela(c, f.x0, x.y, tw, rcols, len(mats), rh=rh, valores={k: [m] for k, m in enumerate(mats)},
                       cores_linhas=cores, total="Geral")
        if f.em_pe:
            w2 = (f.largura - 16) / 2; h = fim - 16 - f.y0
            if h > 90:
                P.bloco(c, f.x0, f.y0, w2, h, "Minha meta de acerto: ___%", t.acentos[3], "linhas", 26)
                P.bloco(c, f.x0 + w2 + 16, f.y0, w2, h, "Onde preciso melhorar", t.acentos[4], "checks", 28)
        else:
            if fim - 16 - f.y0 > 90:     # poucas matérias: o espaço embaixo vira a lista de assuntos pra revisar
                P.bloco(c, f.x0, f.y0, tw, fim - 16 - f.y0, "Assuntos pra revisar", t.acentos[2], "checks", 28)
            sx = f.x0 + tw + 18; sw = f.x1 - sx; h2 = (x.y - f.y0 - 16) / 2
            P.bloco(c, sx, f.y0 + h2 + 16, sw, h2, "Minha meta de acerto: ___%", t.acentos[3], "linhas", 26)
            P.bloco(c, sx, f.y0, sw, h2, "Onde preciso melhorar", t.acentos[4], "checks", 28)
        return
    m = mats[x.i - 1]; cor = P.cor_materia(m)
    cols = [("Dia", 0.12), ("Assunto", 0.46), ("Feitas", 0.14), ("Acertos", 0.14), ("%", 0.14)]
    P.tabela(c, f.x0, x.y, f.largura, cols, 24 if f.em_pe else 15, ybase=f.y0, total="Total", cor_cab=cor)


# ===================================================================== plano do dia
class PPlanoDia(Params):
    blocos: int = Field(5, ge=2, le=8, description="blocos de estudo do dia")


@bloco("plano_dia", "Dia", "plano do dia de estudo: prioridades, blocos de estudo, questões do dia, revisões e como foi",
       PPlanoDia, titulo="Plano do dia", sub=lambda x: "data: ____/____", max_qtd=60)
def plano_dia(x):
    c, t, f, P = x.c, x.t, x.f, x.P; nb = x.p.blocos
    cols = [("Horário", 0.18), ("Matéria", 0.3), ("O que estudar", 0.4), ("Feito", 0.12)]
    if f.em_pe:
        top3 = 120
        topo = _cartao(x, f.x0, x.y - top3, f.largura, top3, "3 prioridades de hoje", 0)
        _checks(x, f.x0 + 14, topo, f.largura - 28, x.y - top3 + 4, (), 28)
        disp = x.y - top3 - 14 - f.y0
        fim_tab = P.tabela(c, f.x0, x.y - top3 - 14, f.largura, cols, nb, rh=min(64, (disp * 0.6 - 30) / nb), checks=[3])
        w3 = (f.largura - 24) / 3; h3 = fim_tab - 14 - f.y0
        _questoes_dia(x, f.x0, f.y0, w3, h3)
        P.bloco(c, f.x0 + w3 + 12, f.y0, w3, h3, "Revisões de hoje", t.acentos[3], "checks", 28)
        P.bloco(c, f.x0 + 2 * (w3 + 12), f.y0, w3, h3, "Como foi o dia", t.acentos[4], "linhas", 26)
    else:
        lado = 260; tw = f.largura - lado - 16
        P.tabela(c, f.x0, x.y, tw, cols, nb, ybase=f.y0 + 150, checks=[3])
        w2 = (tw - 12) / 2
        _questoes_dia(x, f.x0, f.y0, w2, 136)
        P.bloco(c, f.x0 + w2 + 12, f.y0, w2, 136, "Como foi o dia", t.acentos[4], "linhas", 26)
        sx = f.x0 + tw + 16; h2 = (x.y - f.y0 - 12) / 2
        topo = _cartao(x, sx, f.y0 + h2 + 12, lado, h2, "3 prioridades de hoje", 0)
        _checks(x, sx + 14, topo, lado - 28, f.y0 + h2 + 16, (), 30)
        P.bloco(c, sx, f.y0, lado, h2, "Revisões de hoje", t.acentos[3], "checks", 28)


def _questoes_dia(x, cx, cy, w, h):
    topo = _cartao(x, cx, cy, w, h, "Questões de hoje", 2)
    _campos(x, cx + 14, topo + 4, w - 28, ["Feitas", "Acertos", "Acertei %"], min(32, (h - 40) / 3.4))


# ===================================================================== simulados
class PSimulados(Params):
    linhas: int = Field(10, ge=4, le=20)


@bloco("simulados", "Simulados", "simulados: data, banca, acertos, total e %, com um gráfico de evolução para marcar",
       PSimulados, titulo="Meus simulados", sub=lambda x: "marque o % de cada simulado no gráfico", max_qtd=10)
def simulados(x):
    c, t, f, P = x.c, x.t, x.f, x.P; n = x.p.linhas
    cols = [("Nº", 0.07), ("Data", 0.13), ("Simulado / banca", 0.32), ("Acertos", 0.14), ("Total", 0.14), ("%", 0.2)]
    valores = {k: [str(x.i * n + k + 1)] for k in range(n)}
    if f.em_pe:
        alt = 250
        P.tabela(c, f.x0, x.y, f.largura, cols, n, ybase=f.y0 + alt + 14, valores=valores, cor_valores=t.suave)
        _evolucao(x, f.x0, f.y0, f.largura, alt, n)
    else:
        tw = f.largura * 0.56
        P.tabela(c, f.x0, x.y, tw, cols, n, ybase=f.y0, valores=valores, cor_valores=t.suave)
        h2 = (x.y - f.y0) * 0.58
        _evolucao(x, f.x0 + tw + 16, f.y0 + (x.y - f.y0) - h2, f.largura - tw - 16, h2, n)
        P.bloco(c, f.x0 + tw + 16, f.y0, f.largura - tw - 16, (x.y - f.y0) - h2 - 14, "Pontos a melhorar", t.acentos[4], "checks", 28)


def _evolucao(x, cx, cy, w, h, n):
    """gráfico vazio: simulado (1..n) x acerto (0 a 100%) para ela marcar um ponto por simulado"""
    c, t = x.c, x.t
    topo = _cartao(x, cx, cy, w, h, "Minha evolução", 1); risco = x.P.pauta(t.tinto(t.acentos[1], 0.16))
    gx0, gy0 = cx + 44, cy + 26; gw, gh = w - 60, topo - 12 - gy0
    for k in range(0, 101, 20):
        yy = gy0 + gh * k / 100
        c.setStrokeColor(risco if k else t.suave); c.setLineWidth(0.6 if k else 0.9); c.line(gx0, yy, gx0 + gw, yy)
        txt(c, gx0 - 6, yy - 3, f"{k}%", t.f_texto, 9, t.suave, "right")
    pw = gw / n
    for j in range(n):
        xx = gx0 + pw * (j + 0.5)
        c.setStrokeColor(risco); c.setLineWidth(0.5); c.setDash(2, 3); c.line(xx, gy0, xx, gy0 + gh); c.setDash()
        txt(c, xx, gy0 - 14, str(x.i * n + j + 1), t.f_negrito, 9, t.suave, "center")
