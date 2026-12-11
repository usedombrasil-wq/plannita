"""Blocos de finanças (lista do Theo, 10/12/2026). Estilo: "R$" no cabeçalho das colunas de dinheiro, valores à direita,
linhas finas e a linha de total em destaque (ver `Planner.tabela(moeda=..., total=...)`)."""
import calendar, datetime, math
from typing import List, Optional
from pydantic import Field

from . import bloco, Params, Curto
from .paginas import _cartao, _campos, _checks, _mes_de
from ..base import txt, cortar, caixa, linhas, check
from ..motor import DIAS_CURTO

FORMAS = ["Pix", "Débito", "Crédito", "Dinheiro"]


def _rotulo_mes(x):
    from ..base import MESES
    ano, m = _mes_de(x)
    return f"{MESES[m - 1]} {ano}" if x.mes is not None else "mês: ____________"


# ===================================================================== entradas e saídas
class PEntradasSaidas(Params):
    entradas: List[Curto] = Field(default_factory=lambda: ["Salário", "Extra"], max_length=8, description="fontes de renda já escritas")
    fixas: List[Curto] = Field(default_factory=lambda: ["Aluguel", "Luz", "Água", "Internet", "Celular"], max_length=12,
                               description="saídas fixas já escritas")
    variaveis: List[Curto] = Field(default_factory=lambda: ["Mercado", "Transporte", "Lazer", "Delivery"], max_length=12,
                                   description="saídas variáveis já escritas")


@bloco("entradas_saidas", "Entradas/saídas", "entradas e saídas do mês: renda, gastos fixos, gastos variáveis e o saldo",
       PEntradasSaidas, titulo="Entradas e saídas", sub=_rotulo_mes, repetir=("mensal", ""))
def entradas_saidas(x):
    c, t, f, P = x.c, x.t, x.f, x.P; p = x.p
    secoes = [("Entradas", list(p.entradas), 5), ("Saídas fixas", list(p.fixas), 7), ("Saídas variáveis", list(p.variaveis), 7)]
    alt_saldo = 74; base = f.y0 + alt_saldo + 14
    cols = [("Descrição", 0.62), ("Valor", 0.38)]
    if f.em_pe:
        h = (x.y - base - 12 * 2) / 3
        for k, (tit, itens, mn) in enumerate(secoes):
            topo = x.y - k * (h + 12)
            txt(c, f.x0, topo - 14, tit, t.f_negrito, 12.5, t.tinta)
            n = max(mn, len(itens), int((h - 20 - 30) / 26) - 1)
            P.tabela(c, f.x0, topo - 20, f.largura, cols, n, ybase=topo - h, valores={j: [v] for j, v in enumerate(itens)},
                     moeda=(1,), total="Total")
    else:
        gx = 14; w = (f.largura - 2 * gx) / 3
        for k, (tit, itens, mn) in enumerate(secoes):
            cx = f.x0 + k * (w + gx)
            txt(c, cx, x.y - 14, tit, t.f_negrito, 12.5, t.tinta)
            n = max(mn, len(itens), 10)
            P.tabela(c, cx, x.y - 20, w, cols, n, ybase=base, valores={j: [v] for j, v in enumerate(itens)}, moeda=(1,), total="Total")
    # saldo: entradas − saídas = saldo
    bw = (f.largura - 2 * 40) / 3
    for k, rot in enumerate(["Entradas", "Saídas", "Saldo do mês"]):
        cx = f.x0 + k * (bw + 40)
        caixa(c, cx, f.y0, bw, alt_saldo, 12, fill=t.acentos[k] if k < 2 else t.acentos[3])
        txt(c, cx + 14, f.y0 + alt_saldo - 22, rot, t.f_negrito, 11.5, t.txt_acento)
        txt(c, cx + bw - 14, f.y0 + 18, "R$", t.f_negrito, 14, t.txt_acento, "right")
        if k < 2: txt(c, cx + bw + 20, f.y0 + alt_saldo / 2 - 8, "−" if k == 0 else "=", t.f_titulo, 22, t.tinta, "center")


# ===================================================================== gastos do dia
class PGastos(Params):
    categorias: List[Curto] = Field(default_factory=lambda: ["Casa", "Mercado", "Transporte", "Lazer", "Saúde", "Outros"],
                                    max_length=10, description="categorias que aparecem como legenda no topo")
    formas: List[Curto] = Field(default_factory=lambda: list(FORMAS), min_length=1, max_length=5, description="formas de pagamento")


@bloco("gastos_dia", "Gastos", "gastos do dia a dia: data, o que foi, categoria, forma de pagamento e valor, com total",
       PGastos, titulo="Gastos do dia", sub=_rotulo_mes, repetir=("mensal", ""), max_qtd=30)
def gastos_dia(x):
    c, t, f, P = x.c, x.t, x.f, x.P; p = x.p
    # legenda: formas de pagamento para marcar com a letra
    xx = f.x0; y = x.y - 14
    txt(c, xx, y, "Pagamento:", t.f_negrito, 10, t.suave); xx += c.stringWidth("Pagamento:", t.f_negrito, 10) + 10
    for k, fm in enumerate(p.formas):
        w = c.stringWidth(fm, t.f_texto, 10) + 30
        if xx + w > f.x1: break
        caixa(c, xx, y - 5, 18, 16, 5, fill=t.acentos[k % 6]); txt(c, xx + 9, y - 1, fm[0].upper(), t.f_negrito, 9.5, t.txt_acento, "center")
        txt(c, xx + 22, y, fm, t.f_texto, 10, t.tinta); xx += w
    if p.categorias:
        y2 = y - 22; xx = f.x0
        txt(c, xx, y2, "Categorias:", t.f_negrito, 10, t.suave); xx += c.stringWidth("Categorias:", t.f_negrito, 10) + 10
        for ct in p.categorias:
            w = c.stringWidth(ct, t.f_texto, 10) + 16
            if xx + w > f.x1: break
            txt(c, xx, y2, ct, t.f_texto, 10, t.tinta); xx += w
        topo = y2 - 14
    else:
        topo = y - 14
    cols = [("Dia", 0.09), ("O que foi", 0.37), ("Categoria", 0.2), ("Pagto.", 0.12), ("Valor", 0.22)]
    n = 22 if f.em_pe else 13
    P.tabela(c, f.x0, topo, f.largura, cols, n, ybase=f.y0, moeda=(4,), total="Total da página")


# ===================================================================== contas a pagar
class PContas(Params):
    contas: List[Curto] = Field(default_factory=lambda: ["Aluguel", "Luz", "Água", "Internet", "Celular", "Cartão de crédito"],
                                max_length=20, description="contas já escritas")


@bloco("contas_pagar", "Contas", "contas a pagar do mês: conta, vencimento, valor e um quadradinho de pago, com total",
       PContas, titulo="Contas a pagar", sub=_rotulo_mes, repetir=("mensal", ""))
def contas_pagar(x):
    c, t, f, P = x.c, x.t, x.f, x.P; contas = list(x.p.contas)
    cols = [("Conta", 0.4), ("Vence dia", 0.16), ("Valor", 0.28), ("Pago", 0.16)]
    tw = f.largura if f.em_pe else f.largura - 266
    base = f.y0 + 170 if f.em_pe else f.y0
    n = max(len(contas), 18 if f.em_pe else 12)
    P.tabela(c, f.x0, x.y, tw, cols, n, ybase=base, valores={k: [v] for k, v in enumerate(contas)}, checks=[3], moeda=(2,),
             total="Total do mês")
    if f.em_pe:
        w2 = (f.largura - 16) / 2
        P.bloco(c, f.x0, f.y0, w2, 156, "Já paguei: R$", t.acentos[2], "linhas", 26)
        P.bloco(c, f.x0 + w2 + 16, f.y0, w2, 156, "Ainda falta: R$", t.acentos[4], "linhas", 26)
    else:
        h2 = (x.y - f.y0 - 12) / 2
        P.bloco(c, f.x0 + tw + 16, f.y0 + h2 + 12, 250, h2, "Já paguei: R$", t.acentos[2], "linhas", 26)
        P.bloco(c, f.x0 + tw + 16, f.y0, 250, h2, "Ainda falta: R$", t.acentos[4], "linhas", 26)


# ===================================================================== metas com barra de progresso
class PMetasDinheiro(Params):
    metas: List[Curto] = Field(default_factory=list, max_length=6, description="metas já escritas (reserva, viagem...)")
    metas_por_pagina: int = Field(4, ge=1, le=6)


def _barra(x, cx, cy, w, h=18, partes=10):
    """barra de progresso para pintar: 10 partes de 10%"""
    c, t = x.c, x.t; pw = w / partes
    for j in range(partes):
        caixa(c, cx + j * pw + 1, cy, pw - 2, h, 4, fill=t.tinto(t.acentos[j % 6], 0.12) if not t.escuro else t.caixa,
              stroke=t.suave, lw=0.7)
        if j % 2 == 1 or partes <= 5:
            txt(c, cx + (j + 1) * pw - 2, cy - 12, f"{(j + 1) * 100 // partes}%", t.f_texto, 9, t.suave, "right")


@bloco("metas_dinheiro", "Metas", "metas de dinheiro com valor, prazo, depósitos e uma barra de progresso para pintar",
       PMetasDinheiro, titulo="Minhas metas", sub=lambda x: "pinte a barra a cada 10% guardado", max_qtd=10)
def metas_dinheiro(x):
    c, t, f, P = x.c, x.t, x.f, x.P; n = x.p.metas_por_pagina; metas = list(x.p.metas)
    cols = 1 if (n == 1 or f.em_pe and n <= 3) else 2; rows = math.ceil(n / cols); gx = gy = 16
    w = (f.largura - gx * (cols - 1)) / cols; h = (x.y - f.y0 - gy * (rows - 1)) / rows
    for k in range(n):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (w + gx); yy = x.y - (r + 1) * h - r * gy
        idx = x.i * n + k
        topo = _cartao(x, cx, yy, w, h, metas[idx] if idx < len(metas) else f"Meta {idx + 1}", k)
        gap = min(30, (h - 110) / 4)
        y2 = _campos(x, cx + 14, topo + 4, w - 28, ["Quero juntar R$", "Até quando"], gap)
        _barra(x, cx + 14, y2 - 40, w - 28)
        resto = y2 - 62 - (yy + 8)
        if resto > 40:
            txt(c, cx + 14, y2 - 70, "Depósitos (R$)", t.f_negrito, 10, t.suave)
            nb = max(4, int((w - 28) / 64)); bw = (w - 28) / nb; linhas_ = max(1, int((resto - 18) / 28))
            for rr in range(linhas_ if t.limpo else min(linhas_, 8)):
                for j in range(nb):
                    caixa(c, cx + 14 + j * bw + 2, y2 - 102 - rr * 28, bw - 4, 22, 5, stroke=t.linha, lw=0.8)


# ===================================================================== resumo do mês com rosca
class PResumo(Params):
    categorias: List[Curto] = Field(default_factory=lambda: ["Casa", "Mercado", "Transporte", "Contas", "Lazer", "Guardei"],
                                    min_length=2, max_length=8)


def _rosca(x, cx, cy, r, partes=20):
    """rosca dividida em 20 fatias de 5% para colorir com as cores da legenda"""
    c, t = x.c, x.t; r2 = r * 0.56
    c.saveState(); c.setStrokeColor(t.suave); c.setLineWidth(0.8)
    c.circle(cx, cy, r, fill=0, stroke=1); c.circle(cx, cy, r2, fill=0, stroke=1)
    for j in range(partes):
        a = math.pi / 2 - 2 * math.pi * j / partes
        c.line(cx + r2 * math.cos(a), cy + r2 * math.sin(a), cx + r * math.cos(a), cy + r * math.sin(a))
    c.restoreState()
    for j in range(0, partes, 5):
        a = math.pi / 2 - 2 * math.pi * j / partes
        txt(c, cx + (r + 14) * math.cos(a), cy + (r + 14) * math.sin(a) - 4, f"{j * 100 // partes}%", t.f_texto, 9, t.suave, "center")
    txt(c, cx, cy + 4, "cada fatia", t.f_texto, 9.5, t.suave, "center"); txt(c, cx, cy - 9, "= 5%", t.f_negrito, 11, t.tinta, "center")


@bloco("resumo_mes", "Resumo", "resumo do mês: gráfico de rosca para colorir por categoria, entradas, saídas, saldo e reflexão",
       PResumo, titulo="Resumo do mês", sub=_rotulo_mes, repetir=("mensal", ""))
def resumo_mes(x):
    c, t, f, P = x.c, x.t, x.f, x.P; cats = list(x.p.categorias)
    if f.em_pe:
        r = min(150, (f.largura - 300) / 2); cx = f.x0 + r + 30; cy = x.y - r - 34
        lx, ly, lw = f.x0 + 2 * r + 80, x.y - 10, f.x1 - (f.x0 + 2 * r + 80); fundo = cy - r - 40
    else:
        r = min(150, (x.y - f.y0 - 140) / 2); cx = f.x0 + r + 30; cy = x.y - r - 34
        lx, ly, lw = f.x0 + 2 * r + 90, x.y - 10, 300; fundo = None
    _rosca(x, cx, cy, r)
    # legenda: cor, categoria, R$ e %
    txt(c, lx, ly - 6, "Categoria", t.f_negrito, 10, t.suave); txt(c, lx + lw - 60, ly - 6, "R$", t.f_negrito, 10, t.suave, "right")
    txt(c, lx + lw, ly - 6, "%", t.f_negrito, 10, t.suave, "right")
    gap = min(34, (2 * r) / max(len(cats), 1))
    for k, ct in enumerate(cats):
        yy = ly - 30 - k * gap
        caixa(c, lx, yy - 3, 16, 14, 4, fill=t.acentos[k % 6] if k < 6 else t.tinto(t.acentos[k % 6], 0.5))
        txt(c, lx + 24, yy, cortar(c, ct, t.f_texto, 11, lw - 150), t.f_texto, 11, t.tinta)
        c.setStrokeColor(t.linha); c.setLineWidth(0.6); c.line(lx + lw - 120, yy - 3, lx + lw - 58, yy - 3); c.line(lx + lw - 36, yy - 3, lx + lw, yy - 3)
    # entradas, saídas, saldo
    if fundo is None:
        bx = lx + lw + 30; bw = f.x1 - bx; bh = (x.y - f.y0 - 24) / 4
        for k, rot in enumerate(["Entradas", "Saídas", "Saldo"]):
            yy = x.y - (k + 1) * bh - k * 8
            caixa(c, bx, yy, bw, bh, 12, fill=t.acentos[k + 1]); txt(c, bx + 14, yy + bh - 22, rot, t.f_negrito, 11.5, t.txt_acento)
            txt(c, bx + bw - 14, yy + 14, "R$", t.f_negrito, 14, t.txt_acento, "right")
        P.bloco(c, bx, f.y0, bw, bh - 4, "O que aprendi", t.acentos[4], "linhas", 24)
        topo_prox = max(80, cy - r - 30 - f.y0) + f.y0
        fim_leg = ly - 30 - (len(cats) - 1) * gap - 22
        if fim_leg - topo_prox > 70:   # o que sobra embaixo da legenda vira um cartão de anotações
            P.bloco(c, lx, topo_prox + 12, lw, fim_leg - topo_prox - 12, "Anotações do mês", t.acentos[2], "linhas", 24)
        P.bloco(c, f.x0, f.y0, lx + lw - f.x0, topo_prox - f.y0, "Para o próximo mês", t.acentos[5], "checks", 26)
    else:
        fim_leg = ly - 30 - (len(cats) - 1) * gap - 22
        if fim_leg - (cy - r - 20) > 70:
            P.bloco(c, lx, cy - r - 20, lw, fim_leg - (cy - r - 20), "Anotações do mês", t.acentos[2], "linhas", 24)
        bw = (f.largura - 24) / 3
        for k, rot in enumerate(["Entradas", "Saídas", "Saldo"]):
            bxk = f.x0 + k * (bw + 12)
            caixa(c, bxk, fundo - 64, bw, 64, 12, fill=t.acentos[k + 1]); txt(c, bxk + 14, fundo - 22, rot, t.f_negrito, 11.5, t.txt_acento)
            txt(c, bxk + bw - 14, fundo - 52, "R$", t.f_negrito, 14, t.txt_acento, "right")
        w2 = (f.largura - 16) / 2; h2 = fundo - 80 - f.y0
        P.bloco(c, f.x0, f.y0, w2, h2, "O que aprendi", t.acentos[4], "linhas", 26)
        P.bloco(c, f.x0 + w2 + 16, f.y0, w2, h2, "Para o próximo mês", t.acentos[5], "checks", 26)


# ===================================================================== calendário de pagamentos
@bloco("calendario_pagamentos", "Pagamentos", "calendário de pagamentos do mês: o que vence em cada dia, com lista de contas e pago",
       titulo="Calendário de pagamentos", sub=_rotulo_mes, repetir=("mensal", ""))
def calendario_pagamentos(x):
    c, t, f, P = x.c, x.t, x.f, x.P; ano, m = _mes_de(x); ini = P.inicio_semana
    gw = f.largura if f.em_pe else f.largura - 280
    gtopo = x.y; gbase = f.y0 + 300 if f.em_pe else f.y0
    primeiro = datetime.date(ano, m, 1); desloc = (primeiro.weekday() - (0 if ini == 0 else 6)) % 7
    dias = calendar.monthrange(ano, m)[1] if x.mes is not None else 31
    semanas = math.ceil((desloc + dias) / 7) if x.mes is not None else 5
    cw = gw / 7; ch = (gtopo - 26 - gbase) / semanas
    for d, nome in enumerate(DIAS_CURTO[ini]):
        caixa(c, f.x0 + d * cw + 2, gtopo - 22, cw - 4, 20, 6, fill=t.acentos[d % 6])
        txt(c, f.x0 + d * cw + cw / 2, gtopo - 16, nome, t.f_negrito, 9.5, t.txt_acento, "center")
    for k in range(semanas * 7):
        dia = k - desloc + 1 if x.mes is not None else None
        r, d = divmod(k, 7); cx = f.x0 + d * cw; cy = gtopo - 26 - (r + 1) * ch
        vazio = x.mes is not None and not (1 <= dia <= dias)
        caixa(c, cx + 2, cy + 2, cw - 4, ch - 4, 6, fill=t.caixa if not vazio else None, stroke=t.linha, lw=0.6)
        if not vazio:
            if dia: txt(c, cx + 8, cy + ch - 16, str(dia), t.f_negrito, 10, t.tinta)
            if ch > 50:
                txt(c, cx + cw - 8, cy + 9, "R$", t.f_texto, 9, t.suave, "right")
    cols = [("Conta", 0.38), ("Dia", 0.15), ("Valor", 0.31), ("Pago", 0.16)]
    if f.em_pe:
        P.tabela(c, f.x0, gbase - 14, f.largura, cols, 8, ybase=f.y0, checks=[3], moeda=(2,), total="Total")
    else:
        P.tabela(c, f.x0 + gw + 16, gtopo, 264, cols, 14, ybase=f.y0, checks=[3], moeda=(2,), total="Total")
