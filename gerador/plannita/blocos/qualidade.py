"""Blocos da rodada de qualidade 3 (referências br-02 a br-18 em referencias-estilos/nivel-alvo).

Página limpa: papel claro, linhas finas, texto preto, uma cor de destaque. Aqui ficam:
- as peças comuns (minicalendário, prioridades, tarefas com bolinha, hábitos, post-it, faixa de frase, etiquetas);
- os desenhos novos de semana e mês (o bloco "semana" e o "mes" chamam estes);
- blocos novos: diaria, todo_blocos, rotina (refeita), reflexao_mensal, quadro_visao, conquistas, leitura_biblioteca,
  leitura_review, controle_ciclo;
- blocos compostos: `materias` (cada matéria vira uma seção com aba e cor) e `negocio` (seção completa do negócio);
- blocos internos (a IA não escolhe): divisoria, materia_pag, negocio_pag, sessao_livre.
"""
import calendar, datetime, math
from typing import List, Literal, Optional
from pydantic import Field

from . import bloco, Params, Curto, Medio
from ..base import txt, caber, cortar, quebrar, caixa, linhas, grade, check, link, estrela, MESES, MES_AB
from ..cores import misturar, contraste, luminancia, escurecer
from ..motor import DIAS, DIAS_CURTO, DIAS_AB, tique, icone
from reportlab.lib.colors import white


# ===================================================================== peças comuns
def _esp(c, x, y, s, f, tam, cor, esp=1.4, alinha="left"):
    from ..tema import espacado
    return espacado(c, x, y, s, f, tam, cor, esp, alinha=alinha)


def rotulo(x, cx, y, w, titulo, check_=False, centro=False):
    """rótulo em caixa alta com fio fino; devolve o y do fio"""
    return x.P.rotulo(x.c, cx, y, w, titulo, check_=check_, centro=centro)


def tarefas(x, cx, ytopo, w, ybase, gap=24, itens=(), cor=None):
    """lista de tarefas: bolinha vazia + linha fina, com itens já escritos se vierem"""
    c, t = x.c, x.t; y = ytopo - gap + 4; k = 0
    while y > ybase + 2:
        c.setStrokeColor(cor or t.linha_forte); c.setLineWidth(0.7); c.circle(cx + 6, y + 5, 4.3, fill=0, stroke=1)
        c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(cx + 16, y, cx + w, y)
        if k < len(itens): txt(c, cx + 18, y + 3, cortar(c, itens[k], t.f_texto, 10.5, w - 20), t.f_texto, 10.5, t.tinta)
        y -= gap; k += 1
    return y + gap


def prioridades(x, cx, ytopo, w, n=3, gap=28):
    """1, 2, 3 em bolinhas da cor de destaque + linha"""
    c, t = x.c, x.t; y = ytopo
    for k in range(n):
        y -= gap
        c.setFillColor(t.destaque); c.circle(cx + 8, y + 6, 8, fill=1, stroke=0)
        txt(c, cx + 8, y + 2.5, str(k + 1), t.f_negrito, 9.5, t.tinta, "center")
        c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(cx + 22, y, cx + w, y)
    return y


def habitos(x, cx, ytopo, w, ybase, nomes=(), dias=7, gap=22):
    """linhas de hábito: o nome numa linha e uma bolinha por dia"""
    c, t = x.c, x.t; letras = DIAS_AB[x.P.inicio_semana] if dias == 7 else [str(k + 1) for k in range(dias)]
    passo = min(18, (w * 0.56) / dias); x0 = cx + w - passo * dias + passo / 2
    for k, l in enumerate(letras): txt(c, x0 + k * passo, ytopo - 12, l, t.f_negrito, 9, t.tinta, "center")
    y = ytopo - 14; j = 0
    while y - gap > ybase - 2:
        y -= gap
        c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(cx, y, x0 - passo / 2 - 6, y)
        if j < len(nomes): txt(c, cx + 2, y + 3, cortar(c, nomes[j], t.f_texto, 10, x0 - cx - passo), t.f_texto, 10, t.tinta)
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.6)
        for k in range(dias): c.circle(x0 + k * passo, y + 5, min(5, passo * 0.3), fill=0, stroke=1)
        j += 1
    return y


def minical(x, cx, ytopo, w, ano, m, marcar_semana=None, links=True, titulo=True):
    """minicalendário do mês: nome, letras dos dias e números; cada linha leva à semana. Devolve o y de baixo."""
    c, t, P = x.c, x.t, x.P; cw = w / 7; rh = min(17, cw * 0.85); y = ytopo
    if titulo:
        y -= 12; _esp(c, cx + w / 2, y, f"{MESES[m - 1].upper()} {ano}", t.f_negrito, 9, t.tinta, 1.6, "center"); y -= 8
    y -= 12
    for k, l in enumerate(DIAS_AB[P.inicio_semana]): txt(c, cx + k * cw + cw / 2, y, l, t.f_negrito, 9, t.suave, "center")
    for sem in calendar.Calendar(P.inicio_semana).monthdatescalendar(ano, m):
        y -= rh
        if marcar_semana is not None and sem[0] == marcar_semana:
            caixa(c, cx, y - 4, w, rh - 1, (rh - 1) / 2, fill=t.destaque_claro)
        for k, dt in enumerate(sem):
            if dt.month == m: txt(c, cx + k * cw + cw / 2, y, str(dt.day), t.f_texto, 9, t.tinta if P.no_periodo(dt) else t.linha, "center")
        if links and P.tem_semanas and P.semana_do_periodo(sem[0]) is not None: link(c, P.chave_semana(sem[0]), cx, y - 4, w, rh)
    return y - 6


def postit(x, cx, yb, w, h, titulo, texto=None, pauta=True, k=0):
    """post-it: papel na cor de destaque bem clara, canto dobrado, rótulo e linhas (ou uma frase em letra cursiva)"""
    c, t = x.c, x.t; cor = misturar(t.papel, t.destaque, 0.42 if not t.escuro else 0.6); dobra = 16
    c.saveState(); c.setFillColor(cor)
    p = c.beginPath(); p.moveTo(cx, yb); p.lineTo(cx + w - dobra, yb); p.lineTo(cx + w, yb + dobra); p.lineTo(cx + w, yb + h)
    p.lineTo(cx, yb + h); p.close(); c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(escurecer(cor, 0.12)); p = c.beginPath(); p.moveTo(cx + w - dobra, yb); p.lineTo(cx + w - dobra, yb + dobra)
    p.lineTo(cx + w, yb + dobra); p.close(); c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(misturar(white, t.destaque, 0.25)); c.setFillAlpha(0.85)        # fitinha
    c.rect(cx + w / 2 - 28, yb + h - 8, 56, 16, fill=1, stroke=0); c.restoreState()
    ct = t.tinta
    if titulo: _esp(c, cx + 14, yb + h - 26, titulo.upper(), t.f_negrito, 9.5, ct, 1.4)
    if texto:
        fonte = t.f_script or t.f_titulo; tam = 20
        ls = quebrar(c, texto, fonte, tam, w - 34)
        while (len(ls) > 4 or any(c.stringWidth(l, fonte, tam) > w - 34 for l in ls)) and tam > 12:
            tam -= 1; ls = quebrar(c, texto, fonte, tam, w - 34)
        yc = yb + (h - (24 if titulo else 0)) / 2 + (len(ls) - 1) * tam * 0.6 - tam * 0.3
        for j, l in enumerate(ls[:4]): txt(c, cx + w / 2, yc - j * tam * 1.2, l, fonte, tam, ct, "center")
    elif pauta:
        linhas(c, cx + 14, yb + 8, yb + h - (34 if titulo else 10), w - 28 - (dobra if False else 0), 22, misturar(cor, ct, 0.35), 0.5)


def faixa_frase(x, cx, yb, w, h, frase):
    """faixa com contorno duplo fino e a frase em letra cursiva"""
    c, t = x.c, x.t
    caixa(c, cx, yb, w, h, 3, stroke=t.linha_forte, lw=0.8); caixa(c, cx + 5, yb + 5, w - 10, h - 10, 2, stroke=t.linha, lw=0.5)
    fonte = t.f_script or t.f_titulo; tam = min(24, h * 0.42)
    ls = quebrar(c, frase, fonte, tam, w - 40)
    while (len(ls) > 2 or any(c.stringWidth(l, fonte, tam) > w - 40 for l in ls)) and tam > 11:
        tam -= 1; ls = quebrar(c, frase, fonte, tam, w - 40)
    yc = yb + h / 2 + (len(ls) - 1) * tam * 0.6 - tam * 0.32
    for j, l in enumerate(ls[:2]): txt(c, cx + w / 2, yc - j * tam * 1.2, l, fonte, tam, t.tinta, "center")


def etiquetas(x, cx, y, xmax, titulo=None):
    """as etiquetas dela (matérias, negócio) em pílulas com a cor própria, com link para a seção; devolve o y de baixo"""
    P, c, t = x.P, x.c, x.t
    if not P.etiquetas: return y
    if titulo: _esp(c, cx, y - 10, titulo.upper(), t.f_negrito, 9, t.suave, 1.3); y -= 16
    xx = cx; y -= 22
    for nome, cor, chave in P.etiquetas:
        w = c.stringWidth(nome, t.f_negrito, 9) + 30
        if xx + w > xmax and xx > cx: xx = cx; y -= 24
        P.etiqueta(c, xx, y, nome, cor, 9, chave); xx += w + 6
    return y - 6


def frase_de(x, k=0):
    fr = list(getattr(x.receita, "frases", None) or [])
    return fr[k % len(fr)] if fr else ["um dia de cada vez", "devagar também é caminho", "feito é melhor que perfeito",
                                       "você está indo bem"][k % 4]


def moldura_foto(x, cx, yb, w, h, texto="cole aqui sua foto", r=4):
    c, t = x.c, x.t
    caixa(c, cx, yb, w, h, r, stroke=t.linha_forte, lw=0.6, dash=(3, 3))
    if h > 30: txt(c, cx + w / 2, yb + h / 2 - 3, cortar(c, texto, t.f_texto, 9, w - 8), t.f_texto, 9, t.suave, "center")


def coracao_vazio(c, cx, cy, s, cor, lw=0.8):
    from ..capas2 import coracao_linha
    coracao_linha(c, cx, cy, s, cor, lw)


def estrela_vazia(c, cx, cy, r, cor, lw=0.7):
    c.saveState(); c.setStrokeColor(cor); c.setLineWidth(lw); c.setLineJoin(1)
    p = c.beginPath()
    for i in range(10):
        a = math.radians(90 + i * 36); rr = r if i % 2 == 0 else r * 0.45
        (p.moveTo if i == 0 else p.lineTo)(cx + rr * math.cos(a), cy + rr * math.sin(a))
    p.close(); c.drawPath(p, fill=0, stroke=1); c.restoreState()


def _linhas(x, cx, yb, ytopo, w, gap=22):
    linhas(x.c, cx, yb, ytopo, w, gap, x.t.linha, 0.45)


# ===================================================================== semana (br-03, br-18)
def desenhar_semana(x):
    P, c, t, f = x.P, x.c, x.t, x.f; ini = P.semanas[x.i]; nomes = DIAS[P.inicio_semana]
    top = x.y - 2; base = f.y0
    wl = f.largura * (0.6 if not f.em_pe else 0.57); xr = f.x0 + wl + 22; wr = f.x1 - xr
    rh = (top - base) / 7; lab = 74 if not f.em_pe else 64
    c.setStrokeColor(t.linha_forte); c.setLineWidth(0.9); c.line(f.x0, top, f.x0 + wl, top)
    for k in range(7):
        dt = ini + datetime.timedelta(days=k); yy = top - (k + 1) * rh
        dentro = P.no_periodo(dt)          # bordas do ano: dia de outro ano fica apagado, sem linhas de escrever
        if not dentro:
            caixa(c, f.x0, yy + 1, wl, rh - 2, 6, fill=misturar(t.papel, t.linha, 0.16 if not t.escuro else 0.1))
        cor_d = t.tinta if dentro else t.linha
        _esp(c, f.x0, yy + rh - 15, nomes[k].upper(), t.f_negrito, 9, cor_d, 1.4)
        txt(c, f.x0, yy + rh - 40, f"{dt.day:02d}", t.f_titulo, 21, cor_d)
        txt(c, f.x0 + c.stringWidth(f"{dt.day:02d}", t.f_titulo, 21) + 4, yy + rh - 40, MES_AB[dt.month - 1].lower(), t.f_texto, 9,
            t.suave if dentro else t.linha)
        if dentro: _linhas(x, f.x0 + lab, yy + 2, yy + rh - 2, wl - lab, 22)
        c.setStrokeColor(t.linha_forte if k == 6 else t.linha); c.setLineWidth(0.8 if k == 6 else 0.5); c.line(f.x0, yy, f.x0 + wl, yy)
    y = etiquetas(x, xr, top + 4, f.x1, "minhas etiquetas") if P.etiquetas else top
    y = rotulo(x, xr, y, wr, "Prioridades da semana"); y = prioridades(x, xr, y, wr, 3, 26) - 14
    alt_hab = 150 if not f.em_pe else 170
    alt_cal = 150
    y_hab = base + alt_cal + alt_hab
    y = rotulo(x, xr, y, wr, "Tarefas", check_=True); tarefas(x, xr, y, wr, y_hab + 10, 23)
    yh = rotulo(x, xr, y_hab, wr, "Hábitos"); habitos(x, xr, yh, wr, base + alt_cal, (), 7, 22)
    ref = max(ini, P.periodo[0])           # 1ª semana do ano: o minicalendário é de janeiro, não de dezembro do ano anterior
    minical(x, xr + wr * 0.12, base + alt_cal - 6, wr * 0.76, ref.year, ref.month, marcar_semana=ini)


# ===================================================================== mês (br-17)
def desenhar_mes(x, caixas):
    P, c, t, f = x.P, x.c, x.t, x.f; i = x.mes; ano, m = P.meses[i]
    top = x.y - 2; alt_baixo = 170 if not f.em_pe else 300
    gbase = f.y0 + alt_baixo + 14; tw = 40; cw = (f.largura - tw) / 7
    nomes = DIAS[P.inicio_semana] if cw > 90 else DIAS_CURTO[P.inicio_semana]
    for k, dn in enumerate(nomes):
        _esp(c, f.x0 + tw + k * cw + cw / 2, top - 13, dn.upper(), t.f_negrito, 9, t.tinta, 1.3, "center")
    yh = top - 22
    c.setStrokeColor(t.linha_forte); c.setLineWidth(0.9); c.line(f.x0, yh, f.x1, yh)
    sems = calendar.Calendar(P.inicio_semana).monthdatescalendar(ano, m); rh = (yh - gbase) / len(sems)
    for ri, sem in enumerate(sems):
        yy = yh - (ri + 1) * rh
        try: n_sem = P.semanas.index(sem[0]) + 1
        except ValueError: n_sem = None
        if n_sem:
            caixa(c, f.x0 + 2, yy + rh - 26, tw - 10, 20, 10, fill=t.destaque)
            txt(c, f.x0 + 2 + (tw - 10) / 2, yy + rh - 19.5, f"S{n_sem}", t.f_negrito, 9, t.tinta, "center")
            link(c, P.chave_semana(sem[0]), f.x0, yy, tw - 6, rh)
        for k, dt in enumerate(sem):
            xx = f.x0 + tw + k * cw
            if dt.month == m:
                txt(c, xx + 7, yy + rh - 15, str(dt.day), t.f_negrito, 10.5, t.tinta)
                link(c, P.chave_semana(dt), xx, yy + rh - 22, 30, 22)
            else:
                txt(c, xx + 7, yy + rh - 15, str(dt.day), t.f_texto, 9.5, t.linha)
        c.setStrokeColor(t.linha_forte if ri == len(sems) - 1 else t.linha); c.setLineWidth(0.8 if ri == len(sems) - 1 else 0.5)
        c.line(f.x0 + tw, yy, f.x1, yy)
    c.setStrokeColor(t.linha); c.setLineWidth(0.5)
    for k in range(8): c.line(f.x0 + tw + k * cw, yh, f.x0 + tw + k * cw, gbase)
    # embaixo: to-do em post-it, a caixa do mês e a faixa com a frase
    caixas = list(caixas) or ["Metas do mês"]
    if f.em_pe:
        w1 = f.largura * 0.48
        postit(x, f.x0, f.y0 + 96, w1, alt_baixo - 100, "To-do do mês", k=i)
        yb = rotulo(x, f.x0 + w1 + 22, f.y0 + alt_baixo, f.largura - w1 - 22, caixas[0], check_=True)
        tarefas(x, f.x0 + w1 + 22, yb, f.largura - w1 - 22, f.y0 + 96, 24)
        faixa_frase(x, f.x0, f.y0, f.largura, 80, frase_de(x, i))
    else:
        w1 = f.largura * 0.36; w2 = f.largura * 0.31; w3 = f.largura - w1 - w2 - 44
        postit(x, f.x0, f.y0, w1, alt_baixo, "To-do do mês", k=i)
        yb = rotulo(x, f.x0 + w1 + 22, f.y0 + alt_baixo, w2, caixas[0], check_=True)
        tarefas(x, f.x0 + w1 + 22, yb, w2, f.y0, 24)
        faixa_frase(x, f.x0 + w1 + w2 + 44, f.y0 + alt_baixo - 92, w3, 92, frase_de(x, i))
        rb = rotulo(x, f.x0 + w1 + w2 + 44, f.y0 + alt_baixo - 104, w3, caixas[1] if len(caixas) > 1 else "Datas importantes")
        _linhas(x, f.x0 + w1 + w2 + 44, f.y0, rb, w3, 22)


# ===================================================================== diária (br-14)
class PDiaria(Params):
    inicio: int = Field(6, ge=4, le=10, description="hora em que a agenda começa")
    fim: int = Field(22, ge=18, le=24, description="hora em que a agenda termina")


@bloco("diaria", "Dia", "página diária sem data: agenda de 30 em 30 min, top 3 prioridades, tarefas, post-it com frase e "
       "calendário para circular o dia (use quantidade: 7 a 31 folhas)", PDiaria, titulo="Meu dia",
       sub=lambda x: "data: ____/____", max_qtd=60)
def diaria(x):
    P, c, t, f = x.P, x.c, x.t, x.f; p = x.p; top = x.y - 2
    n = (p.fim - p.inicio) * 2
    wa = f.largura * (0.32 if not f.em_pe else 0.44)
    ya = rotulo(x, f.x0, top, wa, "Agenda"); rh = (ya - f.y0) / n
    for k in range(n):
        y = ya - (k + 1) * rh; h = p.inicio + k // 2
        if k % 2 == 0: txt(c, f.x0, y + rh / 2 - 3.5, f"{h:02d}:00", t.f_negrito, 9, t.tinta)
        else: txt(c, f.x0 + 8, y + rh / 2 - 3.5, ":30", t.f_texto, 9, t.suave)
        c.setStrokeColor(t.linha if k % 2 == 0 else misturar(t.papel, t.linha, 0.55)); c.setLineWidth(0.45)
        c.line(f.x0 + 40, y, f.x0 + wa, y)
    c.setStrokeColor(t.linha); c.line(f.x0 + 38, ya, f.x0 + 38, f.y0)
    if f.em_pe:
        xr = f.x0 + wa + 22; wr = f.x1 - xr
        y = rotulo(x, xr, top, wr, "Top 3 do dia"); y = prioridades(x, xr, y, wr, 3, 26) - 14
        y = rotulo(x, xr, y, wr, "Tarefas", check_=True); tarefas(x, xr, y, wr, f.y0 + 430, 23)
        postit(x, xr, f.y0 + 230, wr, 180, "", frase_de(x, x.i))
        _dias_para_circular(x, xr, f.y0 + 206, wr)
    else:
        xm = f.x0 + wa + 24; wm = f.largura * 0.33; xr = xm + wm + 24; wr = f.x1 - xr
        y = rotulo(x, xm, top, wm, "Top 3 do dia"); y = prioridades(x, xm, y, wm, 3, 28) - 16
        y = rotulo(x, xm, y, wm, "Tarefas", check_=True); tarefas(x, xm, y, wm, f.y0, 24)
        postit(x, xr, top - 210, wr, 200, "", frase_de(x, x.i))
        yb = _dias_para_circular(x, xr, top - 230, wr)
        yb = rotulo(x, xr, yb - 6, wr, "Notas"); _linhas(x, xr, f.y0, yb, wr)


def _dias_para_circular(x, cx, ytopo, w):
    """calendário sem data (1 a 31) e os dias da semana: ela circula o dia"""
    c, t, P = x.c, x.t, x.P
    _esp(c, cx, ytopo - 10, "CIRCULE O DIA", t.f_negrito, 9, t.suave, 1.3)
    cw = w / 7; y = ytopo - 30
    for k, l in enumerate(DIAS_CURTO[P.inicio_semana]): txt(c, cx + k * cw + cw / 2, y, l, t.f_negrito, 9, t.tinta, "center")
    for d in range(31):
        r, k = divmod(d, 7)
        txt(c, cx + k * cw + cw / 2, y - 20 - r * 17, str(d + 1), t.f_texto, 9.5, t.tinta, "center")
    return y - 20 - 4 * 17 - 14


# ===================================================================== to-do por blocos (br-04)
class PTodo(Params):
    blocos: List[Curto] = Field(default_factory=lambda: ["Urgente", "Importante", "Pode esperar", "Pessoal", "Profissional", "Estudos"],
                                min_length=2, max_length=8, description="os blocos da lista, adaptados ao que ela contou")


@bloco("todo_blocos", "To-do", "to-do dividido em blocos (Urgente / Importante / Pode esperar + Pessoal / Profissional / "
       "Estudos); troque os blocos pelo que ela contou (ex.: Faculdade, Loja)", PTodo, titulo="To-do", max_qtd=30)
def todo_blocos(x):
    P, c, t, f = x.P, x.c, x.t, x.f; bl = list(x.p.blocos); n = len(bl)
    cols = (3 if n > 4 else 2) if not f.em_pe else 2; rows = math.ceil(n / cols); gx, gy = 18, 18
    top = x.y - 2; bw = (f.largura - gx * (cols - 1)) / cols; bh = (top - f.y0 - gy * (rows - 1)) / rows
    for k, nome in enumerate(bl):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (bw + gx); yb = top - (r + 1) * bh - r * gy
        caixa(c, cx, yb, bw, bh, 8, stroke=t.linha_forte, lw=0.6)
        cor = next((cr for nm, cr, _ in P.etiquetas if nm.lower() == nome.lower()), None)
        wl = c.stringWidth(nome.upper(), t.f_negrito, 9) + 1.3 * len(nome) + 26
        caixa(c, cx + 12, yb + bh - 30, wl, 20, 10, fill=misturar(t.papel, cor, 0.35) if cor else t.destaque_claro,
              stroke=cor or t.destaque, lw=0.6)
        _esp(c, cx + 12 + wl / 2, yb + bh - 23.5, nome.upper(), t.f_negrito, 9, t.tinta, 1.3, "center")
        tarefas(x, cx + 14, yb + bh - 38, bw - 28, yb + 6, 23)


# ===================================================================== rotina (br-07)
class PRotina(Params):
    periodos: List[Curto] = Field(default_factory=lambda: ["Manhã", "Tarde", "Noite"], min_length=1, max_length=4)
    lembretes: List[Medio] = Field(default_factory=list, max_length=10)
    habitos: List[Curto] = Field(default_factory=list, max_length=8, description="hábitos que ela quer incluir")
    inegociaveis: List[Medio] = Field(default_factory=list, max_length=6, description="o que não pode faltar na semana dela")


def desenhar_rotina(x):
    P, c, t, f = x.P, x.c, x.t, x.f; per = list(x.p.periodos); top = x.y - 2
    nomes = DIAS[P.inicio_semana]
    if f.em_pe:
        wt = f.largura; base_t = f.y0 + 330
    else:
        wt = f.largura * 0.64; base_t = f.y0
    y = etiquetas(x, f.x0, top + 4, f.x0 + wt, "minhas cores (pinte a rotina com elas)") if P.etiquetas else top
    lab = 82; cw = (wt - lab) / len(per)
    for k, pr in enumerate(per): _esp(c, f.x0 + lab + k * cw + cw / 2, y - 13, pr.upper(), t.f_negrito, 9.5, t.tinta, 1.4, "center")
    yh = y - 22; c.setStrokeColor(t.linha_forte); c.setLineWidth(0.9); c.line(f.x0, yh, f.x0 + wt, yh)
    rh = (yh - base_t) / 7
    for k in range(7):
        yy = yh - (k + 1) * rh
        _esp(c, f.x0, yy + rh / 2 - 3, nomes[k].upper(), t.f_negrito, 9, t.tinta, 1.3)
        for j in range(len(per)):
            linhas(c, f.x0 + lab + j * cw + 8, yy + 2, yy + rh - 2, cw - 16, 20, misturar(t.papel, t.linha, 0.6), 0.4)
        c.setStrokeColor(t.linha_forte if k == 6 else t.linha); c.setLineWidth(0.8 if k == 6 else 0.5); c.line(f.x0, yy, f.x0 + wt, yy)
    c.setStrokeColor(t.linha); c.setLineWidth(0.5)
    for j in range(len(per)): c.line(f.x0 + lab + j * cw, yh, f.x0 + lab + j * cw, base_t)
    caixas = [("Hábitos que quero incluir", "checks", list(x.p.habitos)), ("O que é inegociável", "linhas", list(x.p.inegociaveis)),
              ("Anotações", "linhas", list(x.p.lembretes))]
    if f.em_pe:
        w2 = (f.largura - 20) / 2
        yb = rotulo(x, f.x0, base_t - 24, w2, caixas[0][0], check_=True); tarefas(x, f.x0, yb, w2, f.y0, 23, caixas[0][2])
        yb = rotulo(x, f.x0 + w2 + 20, base_t - 24, w2, caixas[1][0]); _itens(x, f.x0 + w2 + 20, yb, w2, f.y0 + 140, caixas[1][2])
        yb = rotulo(x, f.x0 + w2 + 20, f.y0 + 128, w2, caixas[2][0]); _itens(x, f.x0 + w2 + 20, yb, w2, f.y0, caixas[2][2])
    else:
        xr = f.x0 + wt + 24; wr = f.x1 - xr; h3 = (top - f.y0) / 3
        yb = rotulo(x, xr, top, wr, caixas[0][0], check_=True); tarefas(x, xr, yb, wr, top - h3 + 10, 23, caixas[0][2])
        yb = rotulo(x, xr, top - h3, wr, caixas[1][0]); _itens(x, xr, yb, wr, top - 2 * h3 + 10, caixas[1][2])
        yb = rotulo(x, xr, top - 2 * h3, wr, caixas[2][0]); _itens(x, xr, yb, wr, f.y0, caixas[2][2])


def _itens(x, cx, ytopo, w, ybase, itens, gap=22):
    c, t = x.c, x.t; y = ytopo - gap; k = 0
    while y > ybase:
        c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(cx, y, cx + w, y)
        if k < len(itens):
            c.setFillColor(t.destaque); c.circle(cx + 4, y + 6, 2.6, fill=1, stroke=0)
            txt(c, cx + 12, y + 3, cortar(c, itens[k], t.f_texto, 10.5, w - 14), t.f_texto, 10.5, t.tinta)
        y -= gap; k += 1


# ===================================================================== reflexão mensal (br-06)
class PReflexao(Params):
    areas: List[Curto] = Field(default_factory=lambda: ["Estudos", "Trabalho", "Bem-estar", "Relações", "Lazer", "Dinheiro"],
                               min_length=3, max_length=8, description="áreas da vida que ela avalia com estrelas")


@bloco("reflexao_mensal", "Reflexão", "reflexão do mês: nota de 0 a 10, o que deu certo, o que não deu, lições e estrelas "
       "por área da vida (use repetir: mensal)", PReflexao, titulo="Reflexão de {mes}", repetir=("mensal", ""), max_qtd=12)
def reflexao_mensal(x):
    P, c, t, f = x.P, x.c, x.t, x.f; top = x.y - 2
    wl = f.largura * (0.6 if not f.em_pe else 1.0); xr = f.x0 + wl + 24; wr = f.x1 - xr
    y = rotulo(x, f.x0, top, wl, "Nota do mês")
    passo = min(44, wl / 11)
    for k in range(11):
        cx = f.x0 + passo / 2 + k * passo
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.7); c.circle(cx, y - 22, 13, fill=0, stroke=1)
        txt(c, cx, y - 26, str(k), t.f_negrito, 10.5, t.tinta, "center")
    y -= 52
    perg = ["O que deu certo", "O que não deu", "Lições que eu levo"]
    if f.em_pe:
        alt_dir = 330; h = (y - f.y0 - alt_dir) / 3
    else:
        h = (y - f.y0) / 3
    for k, pg in enumerate(perg):
        yb = rotulo(x, f.x0, y - k * h, wl, pg); _linhas(x, f.x0, y - (k + 1) * h + 10, yb, wl)
    if f.em_pe:
        xr, wr, ytop = f.x0, f.largura * 0.5 - 12, f.y0 + alt_dir - 10
        x2 = f.x0 + f.largura * 0.5 + 12; w2 = f.largura * 0.5 - 12
        yb = rotulo(x, x2, ytop, w2, "Meu mês em uma palavra"); _linhas(x, x2, ytop - 90, yb, w2, 26)
        yb = rotulo(x, x2, ytop - 104, w2, "Para o próximo mês", check_=True); tarefas(x, x2, yb, w2, f.y0, 23)
    else:
        ytop = top
    yb = rotulo(x, xr, ytop, wr, "Áreas da vida")
    areas = list(x.p.areas); gap = 32
    for k, a in enumerate(areas):
        yy = yb - (k + 1) * gap
        txt(c, xr, yy + 2, cortar(c, a, t.f_texto, 11, wr * 0.45), t.f_texto, 11, t.tinta)
        for j in range(5): estrela_vazia(c, xr + wr - 10 - (4 - j) * 22, yy + 6, 8, t.linha_forte)
    if not f.em_pe:
        y2 = yb - (len(areas) + 1) * gap
        yb2 = rotulo(x, xr, y2, wr, "Meu mês em uma palavra"); _linhas(x, xr, y2 - 70, yb2, wr, 26)
        yb3 = rotulo(x, xr, y2 - 84, wr, "Para o próximo mês", check_=True); tarefas(x, xr, yb3, wr, f.y0, 23)


# ===================================================================== quadro de visão, conquistas
@bloco("quadro_visao", "Visão", "quadro de visão: molduras 'cole aqui sua foto' com legenda e a palavra do ano",
       titulo="Quadro de visão", sub=lambda x: str(x.P.ano), max_qtd=2)
def quadro_visao(x):
    P, c, t, f = x.P, x.c, x.t, x.f; top = x.y - 6
    cols, rows = (3, 2) if not f.em_pe else (2, 3); gx, gy = 22, 20; base = f.y0 + 80
    bw = (f.largura - gx * (cols - 1)) / cols; bh = (top - base - gy * (rows - 1)) / rows
    for k in range(cols * rows):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (bw + gx); yb = top - (r + 1) * bh - r * gy
        moldura_foto(x, cx, yb + 30, bw, bh - 30)
        c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(cx, yb + 10, cx + bw, yb + 10)
    faixa_frase(x, f.x0, f.y0, f.largura, 60, "minha palavra para este ano: ______________")


@bloco("conquistas", "Conquistas", "minhas conquistas: os 12 meses com espaço 'cole aqui sua foto' e legenda",
       titulo="Minhas conquistas", sub=lambda x: str(x.P.ano), max_qtd=1)
def conquistas(x):
    P, c, t, f = x.P, x.c, x.t, x.f; top = x.y - 4
    cols, rows = (6, 2) if not f.em_pe else (3, 4); gx, gy = 16, 18
    bw = (f.largura - gx * (cols - 1)) / cols; bh = (top - f.y0 - gy * (rows - 1)) / rows
    for k in range(12):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (bw + gx); yb = top - (r + 1) * bh - r * gy
        ano, m = P.meses[k]
        _esp(c, cx, yb + bh - 12, MESES[m - 1].upper(), t.f_negrito, 9.5, t.tinta, 1.4)
        c.setStrokeColor(t.destaque); c.setLineWidth(2); c.line(cx, yb + bh - 18, cx + 26, yb + bh - 18)
        moldura_foto(x, cx, yb + 52, bw, bh - 78)
        c.setStrokeColor(t.linha); c.setLineWidth(0.45)
        for j in range(2): c.line(cx, yb + 36 - j * 20, cx + bw, yb + 36 - j * 20)


# ===================================================================== leitura (br-08 a br-10)
@bloco("leitura_biblioteca", "Biblioteca", "biblioteca de leitura: capas para desenhar ou colar, título, autora e estrelas",
       titulo="Minha biblioteca", max_qtd=6)
def leitura_biblioteca(x):
    P, c, t, f = x.P, x.c, x.t, x.f; top = x.y - 4
    cols, rows = (6, 2) if not f.em_pe else (4, 3); gx, gy = 18, 22
    bw = (f.largura - gx * (cols - 1)) / cols; bh = (top - f.y0 - gy * (rows - 1)) / rows
    for k in range(cols * rows):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (bw + gx); yb = top - (r + 1) * bh - r * gy
        ch = min(bh - 74, bw * 1.5); cw = ch / 1.5
        moldura_foto(x, cx + (bw - cw) / 2, yb + bh - ch, cw, ch, "capa")
        c.setStrokeColor(t.linha); c.setLineWidth(0.45)
        c.line(cx, yb + 44, cx + bw, yb + 44); c.line(cx, yb + 26, cx + bw, yb + 26)
        txt(c, cx, yb + 47, "título", t.f_texto, 9, t.suave); txt(c, cx, yb + 29, "autora", t.f_texto, 9, t.suave)
        for j in range(5): estrela_vazia(c, cx + bw / 2 - 36 + j * 18, yb + 8, 6, t.linha_forte)


@bloco("leitura_review", "Review", "review de livro: título, autora, gênero, páginas, datas, progresso de 10 a 100%, formato, "
       "corações por critério, emoções, dias lidos, se recomenda e anotações (uma página por livro)",
       titulo="Review de leitura", max_qtd=30)
def leitura_review(x):
    P, c, t, f = x.P, x.c, x.t, x.f; top = x.y - 4
    wl = f.largura * (0.3 if not f.em_pe else 0.38); xr = f.x0 + wl + 26; wr = f.x1 - xr
    ch = min(wl * 1.45, 300 if not f.em_pe else 360)
    moldura_foto(x, f.x0, top - ch, wl, ch, "cole aqui a capa")
    y = top - ch - 14
    y = rotulo(x, f.x0, y, wl, "Formato")
    for k, fm in enumerate(["Físico", "E-book", "Audiobook"]):
        check(c, f.x0 + k * (wl / 3), y - 20, 10, t.linha_forte, 0.6, 2); txt(c, f.x0 + k * (wl / 3) + 15, y - 19, fm, t.f_texto, 10, t.tinta)
    y -= 36
    y = rotulo(x, f.x0, y, wl, "Dias lidos"); cw = wl / 8
    for d in range(31):
        r, k = divmod(d, 8); cx = f.x0 + k * cw + cw / 2; cy = y - 14 - r * 22
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.5); c.circle(cx, cy, 8.5, fill=0, stroke=1)
        txt(c, cx, cy - 3, str(d + 1), t.f_texto, 9, t.suave, "center")
    y = y - 14 - 4 * 22 - 6
    if y - f.y0 > 50:
        y = rotulo(x, f.x0, y, wl, "Recomendaria?")
        for k, op in enumerate(["Sim", "Não"]):
            c.setStrokeColor(t.linha_forte); c.circle(f.x0 + 8 + k * 80, y - 14, 6, fill=0, stroke=1)
            txt(c, f.x0 + 20 + k * 80, y - 18, op, t.f_texto, 10.5, t.tinta)
    # direita: campos, progresso, critérios, emoções, anotações
    campos = [("Título", 1.0), ("Autora / autor", 1.0), ("Gênero", 0.5), ("Páginas", 0.5), ("Comecei em", 0.5), ("Terminei em", 0.5)]
    y = top; xx = xr
    for nome, fr in campos:
        w = wr * fr - (12 if fr < 1 else 0)
        if xx + w > xr + wr + 1: xx = xr; y -= 30
        txt(c, xx, y - 18, nome + ":", t.f_negrito, 9.5, t.tinta)
        wn = c.stringWidth(nome + ":", t.f_negrito, 9.5) + 6
        c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(xx + wn, y - 20, xx + w, y - 20)
        xx += w + 12
        if fr == 1.0: xx = xr; y -= 30
    y -= 30
    y = rotulo(x, xr, y, wr, "Progresso"); sw = wr / 10
    for k in range(10):
        caixa(c, xr + k * sw + 1, y - 26, sw - 2, 14, 3, stroke=t.linha_forte, lw=0.6)
        txt(c, xr + k * sw + sw / 2, y - 38, f"{(k + 1) * 10}%", t.f_texto, 9, t.suave, "center")
    y -= 52
    y = rotulo(x, xr, y, wr * 0.48, "Minhas notas"); y_crit = y
    for k, cr in enumerate(["Enredo", "Personagens", "Escrita", "Final"]):
        yy = y - (k + 1) * 26
        txt(c, xr, yy + 2, cr, t.f_texto, 10.5, t.tinta)
        for j in range(5): coracao_vazio(c, xr + wr * 0.48 - 8 - (4 - j) * 20, yy + 6, 7, t.linha_forte)
    xe = xr + wr * 0.52; we = wr * 0.48
    ye = rotulo(x, xe, y_crit + 18, we, "Como me senti")
    emo = ["chorei", "ri alto", "me apaixonei", "fiquei com raiva", "surpresa", "saudade", "coração quentinho", "não larguei"]
    xx, yy = xe, ye - 24
    for e in emo:
        w = c.stringWidth(e, t.f_texto, 9.5) + 18
        if xx + w > xe + we: xx = xe; yy -= 24
        caixa(c, xx, yy, w, 18, 9, stroke=t.linha_forte, lw=0.5); txt(c, xx + w / 2, yy + 5.5, e, t.f_texto, 9.5, t.tinta, "center")
        xx += w + 6
    y = min(y - 4 * 26, yy) - 18
    yb = rotulo(x, xr, y, wr, "Anotações"); _linhas(x, xr, f.y0, yb, wr)


# ===================================================================== controle de ciclo (br-05) — só se ela pedir
@bloco("controle_ciclo", "Meu ciclo", "controle de ciclo SÓ se ela pedir: os 12 meses x 31 dias em bolinhas, legenda em branco "
       "para ela definir as cores e notas (nada de texto de saúde)", titulo="Meu ciclo", sub=lambda x: str(x.P.ano), max_qtd=1)
def controle_ciclo(x):
    P, c, t, f = x.P, x.c, x.t, x.f; top = x.y - 4
    alt_leg = 120 if not f.em_pe else 200
    lab = 44; cw = (f.largura - lab) / 31; rh = (top - 18 - f.y0 - alt_leg) / 12
    for d in range(31): txt(c, f.x0 + lab + d * cw + cw / 2, top - 10, str(d + 1), t.f_texto, 9, t.suave, "center")
    for k in range(12):
        ano, m = P.meses[k]; yy = top - 18 - (k + 1) * rh
        _esp(c, f.x0, yy + rh / 2 - 3, MES_AB[m - 1], t.f_negrito, 9, t.tinta, 1.2)
        dias = calendar.monthrange(ano, m)[1]
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.5)
        for d in range(dias): c.circle(f.x0 + lab + d * cw + cw / 2, yy + rh / 2, min(cw, rh) * 0.32, fill=0, stroke=1)
    yb = rotulo(x, f.x0, f.y0 + alt_leg - 10, f.largura * 0.45, "Legenda (marque do seu jeito)")
    for k in range(4):
        r, cc = divmod(k, 2) if not f.em_pe else (k, 0)
        lx = f.x0 + cc * (f.largura * 0.23); ly = yb - 22 - r * 26
        c.setStrokeColor(t.linha_forte); c.circle(lx + 7, ly + 4, 6, fill=0, stroke=1)
        c.setStrokeColor(t.linha); c.line(lx + 20, ly, lx + f.largura * 0.2, ly)
    xn = f.x0 + f.largura * 0.5; wn = f.largura * 0.5
    yb = rotulo(x, xn, f.y0 + alt_leg - 10, wn, "Notas"); _linhas(x, xn, f.y0, yb, wn)


# ===================================================================== divisória (br-15), interna
class PDivisoria(Params):
    grupo: Curto = "Seção"
    frase: Optional[Medio] = None
    cor: Optional[str] = None


@bloco("divisoria", "Divisória", "(automática) página inteira na cor da seção", PDivisoria, cru=True, max_qtd=1)
def divisoria(x):
    from .. import fontes
    P, c, t, f = x.P, x.c, x.t, x.f; W, A = f.w, f.h
    base = H_(x.p.cor) if x.p.cor else t.destaque
    fundo = misturar(t.papel, base, 0.78) if not t.escuro else misturar(t.fundo, base, 0.6)
    c.setFillColor(fundo); c.rect(0, 0, W, A, fill=1, stroke=0)
    tinta = white if luminancia(fundo) < 0.45 else t.tinta
    fs = fontes.registrar("Playfair-Regular"); nome = x.p.grupo
    tam = min(A * 0.62 / max(1, c.stringWidth(nome, fs, 100) / 100), W * 0.3)
    c.saveState(); c.translate(W * 0.28, A * 0.1); c.rotate(90)
    txt(c, 0, 0, nome, fs, tam, tinta); c.restoreState()
    fi = fontes.registrar("Playfair-Italic")
    fr = x.p.frase or frase_de(x, len(P.divisorias))
    ls = quebrar(c, fr, fi, 22, W * 0.36)
    for k, l in enumerate(ls[:3]): txt(c, W * 0.88, A * 0.2 - k * 28 + (len(ls) - 1) * 14, l, fi, 22, tinta, "right")
    _esp(c, W * 0.88, A - 70, f"PLANNER {P.ano}", t.f_negrito, 10, tinta, 2.4, "right")
    icone(c, "casa", W - 60, A - 48, 18, tinta); link(c, "indice", W - 66, A - 54, 30, 30)


def H_(s):
    from ..cores import H
    return H(s)


# ===================================================================== matérias (cada uma vira uma seção com aba e cor)
class PMaterias(Params):
    materias: List[Curto] = Field(min_length=1, max_length=12, description="TODAS as matérias que ela citou, pelo nome")
    grupo: Curto = Field("Faculdade", description="nome da categoria no índice (Faculdade, Escola, Cursinho...)")
    folhas_cornell: int = Field(2, ge=1, le=6, description="folhas de anotação Cornell por matéria")
    resumo: bool = True
    provas: bool = True


@bloco("materias", "Matérias", "cada matéria que ela citou vira uma seção própria, com aba lateral e cor: anotações Cornell, "
       "resumo e provas e trabalhos; aparece também na semana e na rotina. Use SEMPRE que ela citar matérias da faculdade, "
       "escola ou curso", PMaterias, titulo="Matérias", paginas=lambda p: len(p.materias) * (p.folhas_cornell + p.resumo + p.provas))
def materias(x):     # nunca desenhada: `planner._entradas` abre em uma seção por matéria
    pass


class PMateriaPag(Params):
    materia: Curto
    folhas: int = 2
    resumo: bool = True
    provas: bool = True


def _tipos_materia(p):
    return ["cornell"] * p.folhas + (["resumo"] if p.resumo else []) + (["provas"] if p.provas else [])


SUB_MATERIA = {"cornell": "anotações", "resumo": "resumo", "provas": "provas e trabalhos"}


@bloco("materia_pag", "Matéria", "(interna) páginas de uma matéria", PMateriaPag, titulo="{materia}",
       paginas=lambda p: len(_tipos_materia(p)), sub=lambda x: SUB_MATERIA[_tipos_materia(x.p)[x.i]], max_qtd=1)
def materia_pag(x):
    P, c, t, f = x.P, x.c, x.t, x.f; tipo = _tipos_materia(x.p)[x.i]; top = x.y - 2
    if tipo == "cornell":
        y = top
        for k, (nome, fr) in enumerate([("Aula / tema", 0.66), ("Data", 0.34)]):
            xx = f.x0 + (0 if k == 0 else f.largura * 0.66 + 14); w = f.largura * fr - 14
            txt(c, xx, y - 16, nome + ":", t.f_negrito, 9.5, t.tinta); wn = c.stringWidth(nome + ":", t.f_negrito, 9.5) + 6
            c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(xx + wn, y - 18, xx + w, y - 18)
        y -= 34; alt_res = 130 if not f.em_pe else 180
        wc = f.largura * 0.3
        yb = rotulo(x, f.x0, y, wc, "Palavras-chave e perguntas"); _linhas(x, f.x0, f.y0 + alt_res + 14, yb, wc)
        yb = rotulo(x, f.x0 + wc + 18, y, f.largura - wc - 18, "Anotações"); _linhas(x, f.x0 + wc + 18, f.y0 + alt_res + 14, yb, f.largura - wc - 18)
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.6); c.line(f.x0 + wc + 9, y, f.x0 + wc + 9, f.y0 + alt_res + 14)
        yb = rotulo(x, f.x0, f.y0 + alt_res, f.largura, "Resumo com as minhas palavras"); _linhas(x, f.x0, f.y0, yb, f.largura)
    elif tipo == "resumo":
        w2 = (f.largura - 22) / 2
        yb = rotulo(x, f.x0, top, w2, "Tópicos principais", check_=True); tarefas(x, f.x0, yb, w2, f.y0 + 170, 24)
        yb = rotulo(x, f.x0 + w2 + 22, top, w2, "Resumo"); _linhas(x, f.x0 + w2 + 22, f.y0 + 170, yb, w2)
        yb = rotulo(x, f.x0, f.y0 + 156, w2, "Dúvidas para levar à aula"); _linhas(x, f.x0, f.y0, yb, w2)
        yb = rotulo(x, f.x0 + w2 + 22, f.y0 + 156, w2, "Mapa mental"); grade(c, f.x0 + w2 + 22, f.y0, w2, yb - f.y0 - 6, 16, t.linha, pontos=True, r=0.7)
    else:
        cor = P.cor_materia(x.p.materia)
        alt = 150 if not f.em_pe else 220
        P.tabela(c, f.x0, top, f.largura, [("Avaliação", 0.26), ("Data", 0.12), ("Conteúdo", 0.32), ("Peso", 0.09),
                                           ("Nota", 0.11), ("Feito", 0.10)], 10, checks=(5,), ybase=f.y0 + alt, cor_cab=cor)
        w3 = (f.largura - 40) / 3
        yb = rotulo(x, f.x0, f.y0 + alt - 22, w3, "Faltas")
        for k in range(20):
            r, cc = divmod(k, 10); c.setStrokeColor(t.linha_forte); c.setLineWidth(0.5)
            c.circle(f.x0 + 8 + cc * (w3 / 10), yb - 16 - r * 22, 6, fill=0, stroke=1)
        yb = rotulo(x, f.x0 + w3 + 20, f.y0 + alt - 22, w3, "Média que preciso"); _linhas(x, f.x0 + w3 + 20, f.y0, yb, w3, 26)
        yb = rotulo(x, f.x0 + 2 * w3 + 40, f.y0 + alt - 22, w3, "Lembretes"); _linhas(x, f.x0 + 2 * w3 + 40, f.y0, yb, w3, 26)


# ===================================================================== negócio (seção completa)
NEGOCIO_PAGINAS = {
    "pedidos": ("Pedidos e envios", "Pedidos"), "estoque": ("Estoque e reposição", "Estoque"),
    "postagens": ("Calendário de postagens", "Postagens"), "metas_vendas": ("Metas de vendas", "Metas"),
    "trocas": ("Trocas e devoluções", "Trocas"), "ideias_looks": ("Ideias de looks", "Looks"),
    "clientes": ("Minhas clientes", "Clientes"), "financeiro": ("Entradas e saídas", "Caixa"),
    "fornecedores": ("Fornecedores", "Fornecedores"), "ideias_conteudo": ("Ideias de conteúdo", "Ideias"),
    "encomendas": ("Encomendas", "Encomendas"), "agenda_atendimentos": ("Agenda de atendimentos", "Agenda"),
}
NEGOCIO_PADRAO = {
    "loja_roupas": ["pedidos", "estoque", "postagens", "metas_vendas", "trocas", "ideias_looks"],
    "loja_online": ["pedidos", "estoque", "postagens", "metas_vendas", "trocas", "clientes"],
    "artesanato": ["encomendas", "estoque", "postagens", "metas_vendas", "fornecedores", "financeiro"],
    "servicos": ["agenda_atendimentos", "clientes", "postagens", "metas_vendas", "financeiro", "ideias_conteudo"],
    "outro": ["pedidos", "clientes", "postagens", "metas_vendas", "financeiro", "ideias_conteudo"],
}
TipoNegocio = Literal[tuple(NEGOCIO_PADRAO)]
PaginaNegocio = Literal[tuple(NEGOCIO_PAGINAS)]


class PNegocio(Params):
    nome: Curto = Field("Minha loja", description="como ela chama o negócio (ex.: Loja, Ateliê); sem marca de terceiros")
    tipo: TipoNegocio = "loja_online"
    paginas: List[PaginaNegocio] = Field(default_factory=list, max_length=10,
                                         description="vazio = as páginas certas para o tipo; postagens vem uma por mês")


def paginas_negocio(p):
    return list(p.paginas) or NEGOCIO_PADRAO[p.tipo]


@bloco("negocio", "Negócio", "um negócio que ela citou vira uma seção completa e específica com aba e cor própria "
       "(ex. loja de roupa online: pedidos e envios, estoque e reposição, calendário de postagens, metas de vendas, "
       "trocas e devoluções, ideias de looks)", PNegocio, titulo="{nome}",
       paginas=lambda p: sum(12 if k == "postagens" else (2 if k == "pedidos" else 1) for k in paginas_negocio(p)), max_qtd=1)
def negocio(x):     # nunca desenhada: `planner._entradas` abre em páginas próprias
    pass


class PNegocioPag(Params):
    negocio: Curto
    tipo: PaginaNegocio


@bloco("negocio_pag", "Negócio", "(interna) uma página do negócio", PNegocioPag, titulo="{titulo}",
       repetir=("", "mensal"), sub=lambda x: x.p.negocio, max_qtd=12)
def negocio_pag(x):
    P, c, t, f = x.P, x.c, x.t, x.f; k = x.p.tipo; top = x.y - 2; cor = P.cor_materia(x.p.negocio)
    tab = lambda cols, n=None, **kw: P.tabela(c, f.x0, top, f.largura, cols, n or 14, ybase=f.y0, cor_cab=cor, **kw)
    if k == "pedidos":
        tab([("Data", 0.09), ("Cliente", 0.19), ("Peça / pedido", 0.22), ("Valor", 0.11), ("Pago", 0.07), ("Enviado", 0.09),
             ("Rastreio", 0.23)], checks=(4, 5), moeda=(3,))
    elif k == "encomendas":
        tab([("Pedido em", 0.11), ("Cliente", 0.19), ("O que é", 0.26), ("Entrega", 0.11), ("Valor", 0.12), ("Sinal", 0.08),
             ("Pronto", 0.13)], checks=(5, 6), moeda=(4,))
    elif k == "estoque":
        tab([("Peça", 0.3), ("Tamanho / cor", 0.17), ("Qtd", 0.08), ("Mínimo", 0.09), ("Repor", 0.08), ("Fornecedor", 0.28)], checks=(4,))
    elif k == "trocas":
        tab([("Data", 0.1), ("Cliente", 0.2), ("Peça", 0.2), ("Motivo", 0.26), ("Troca / devolução", 0.14), ("Resolvido", 0.1)], checks=(5,))
    elif k == "clientes":
        tab([("Nome", 0.24), ("Tamanho / preferência", 0.26), ("Última compra", 0.14), ("O que ela gosta", 0.26), ("VIP", 0.1)], checks=(4,))
    elif k == "fornecedores":
        tab([("Fornecedor", 0.25), ("O que vende", 0.27), ("Prazo", 0.12), ("Pedido mínimo", 0.16), ("Observações", 0.2)])
    elif k == "agenda_atendimentos":
        tab([("Data", 0.1), ("Hora", 0.08), ("Cliente", 0.24), ("Serviço", 0.26), ("Valor", 0.12), ("Pago", 0.08), ("Feito", 0.12)],
            checks=(5, 6), moeda=(4,))
    elif k == "financeiro":
        w2 = (f.largura - 24) / 2
        P.tabela(c, f.x0, top, w2, [("Data", 0.2), ("Entrada", 0.5), ("Valor", 0.3)], 14, ybase=f.y0, moeda=(2,), total="Total", cor_cab=cor)
        P.tabela(c, f.x0 + w2 + 24, top, w2, [("Data", 0.2), ("Saída", 0.5), ("Valor", 0.3)], 14, ybase=f.y0, moeda=(2,), total="Total", cor_cab=cor)
    elif k == "metas_vendas":
        valores = {j: [MESES[P.meses[j][1] - 1]] for j in range(12)}
        fim = P.tabela(c, f.x0, top, f.largura * (0.64 if not f.em_pe else 1), [("Mês", 0.2), ("Meta", 0.2), ("Vendi", 0.2),
                       ("Pedidos", 0.16), ("Bati?", 0.12), ("%", 0.12)], 12, ybase=f.y0 + (0 if not f.em_pe else 230),
                       checks=(4,), moeda=(1, 2), valores=valores, cor_cab=cor)
        xr = f.x0 + f.largura * 0.64 + 24 if not f.em_pe else f.x0; wr = f.x1 - xr if not f.em_pe else f.largura
        yt = top if not f.em_pe else f.y0 + 200
        yb = rotulo(x, xr, yt, wr, "Meta do ano")
        txt(c, xr, yb - 26, "R$", t.f_negrito, 12, t.tinta); c.setStrokeColor(t.linha); c.line(xr + 24, yb - 28, xr + wr, yb - 28)
        sw = wr / 10
        for j in range(10):
            caixa(c, xr + j * sw + 1, yb - 66, sw - 2, 18, 3, stroke=t.linha_forte, lw=0.6)
            txt(c, xr + j * sw + sw / 2, yb - 80, f"{(j + 1) * 10}%", t.f_texto, 9, t.suave, "center")
        yb = rotulo(x, xr, yb - 100, wr, "O que vou fazer para vender mais", check_=True); tarefas(x, xr, yb, wr, f.y0, 24)
    elif k == "postagens":
        ano, m = P.meses[x.mes if x.mes is not None else 0]
        wg = f.largura * (0.68 if not f.em_pe else 1); alt = 0 if not f.em_pe else 260
        cw = wg / 7; sems = calendar.Calendar(P.inicio_semana).monthdatescalendar(ano, m)
        for j, dn in enumerate(DIAS_CURTO[P.inicio_semana]): _esp(c, f.x0 + j * cw + cw / 2, top - 12, dn.upper(), t.f_negrito, 9, t.tinta, 1.2, "center")
        yh = top - 20; rh = (yh - f.y0 - alt) / len(sems)
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.9); c.line(f.x0, yh, f.x0 + wg, yh)
        for r, sem in enumerate(sems):
            yy = yh - (r + 1) * rh
            for j, dt in enumerate(sem):
                xx = f.x0 + j * cw
                if dt.month == m:
                    txt(c, xx + 6, yy + rh - 14, str(dt.day), t.f_negrito, 10, t.tinta)
                    for q, fm in enumerate(["foto", "vídeo", "story"]):
                        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.5); c.circle(xx + 10, yy + 12 + q * 13, 3.5, fill=0, stroke=1)
                        txt(c, xx + 17, yy + 9 + q * 13, fm, t.f_texto, 9, t.suave)
            c.setStrokeColor(t.linha); c.setLineWidth(0.5); c.line(f.x0, yy, f.x0 + wg, yy)
        for j in range(8): c.line(f.x0 + j * cw, yh, f.x0 + j * cw, f.y0 + alt)
        xr = f.x0 + wg + 22 if not f.em_pe else f.x0; wr = f.x1 - xr if not f.em_pe else (f.largura - 22) / 2
        yt = top if not f.em_pe else f.y0 + alt - 14
        yb = rotulo(x, xr, yt, wr, "Ideias de conteúdo", check_=True)
        if f.em_pe:
            tarefas(x, xr, yb, wr, f.y0, 23)
            x2 = xr + wr + 22; yb = rotulo(x, x2, yt, wr, "Lançamentos e datas"); _linhas(x, x2, f.y0, yb, wr)
        else:
            tarefas(x, xr, yb, wr, f.y0 + 240, 23)
            yb = rotulo(x, xr, f.y0 + 226, wr, "Lançamentos e datas"); _linhas(x, xr, f.y0, yb, wr)
    elif k == "ideias_looks":
        cols, rows = (3, 2) if not f.em_pe else (2, 3); gx, gy = 22, 22
        bw = (f.largura - gx * (cols - 1)) / cols; bh = (top - f.y0 - gy * (rows - 1)) / rows
        for j in range(cols * rows):
            r, cc = divmod(j, cols); cx = f.x0 + cc * (bw + gx); yb = top - (r + 1) * bh - r * gy
            fw = bw * 0.45
            moldura_foto(x, cx, yb, fw, bh, "cole aqui o look")
            yl = rotulo(x, cx + fw + 14, yb + bh, bw - fw - 14, "Peças"); _linhas(x, cx + fw + 14, yb + 44, yl, bw - fw - 14)
            txt(c, cx + fw + 14, yb + 22, "Ocasião:", t.f_negrito, 9.5, t.tinta)
            c.setStrokeColor(t.linha); c.line(cx + fw + 62, yb + 20, cx + bw, yb + 20)
    elif k == "ideias_conteudo":
        w2 = (f.largura - 22) / 2
        yb = rotulo(x, f.x0, top, w2, "Ideias", check_=True); tarefas(x, f.x0, yb, w2, f.y0, 24)
        yb = rotulo(x, f.x0 + w2 + 22, top, w2, "Roteiros e legendas"); _linhas(x, f.x0 + w2 + 22, f.y0, yb, w2)


# ===================================================================== sessões livres (interna; coluna do índice)
@bloco("sessao_livre", "Sessão", "(automática) página livre numerada", titulo="Sessão {n2}", max_qtd=12)
def sessao_livre(x):
    _linhas(x, x.f.x0, x.f.y0, x.y - 6, x.f.largura, 26)


@bloco("rotina", "Rotina", "rotina da semana: dias x manhã/tarde/noite, hábitos que ela quer incluir, o que é inegociável "
       "e anotações (página neutra, boa para quem cita saúde)", PRotina, titulo="Minha rotina", max_qtd=60)
def rotina(x):
    desenhar_rotina(x)


# ===================================================================== índice (br-13)
class PIndice(Params):
    saudacao: Optional[Medio] = None
    sessoes_livres: int = Field(6, ge=0, le=12, description="páginas de Anotações (pautadas) se o planner não tiver notas; aparecem numa coluna do índice")


@bloco("indice", "Início", "índice por categoria (as dela: Faculdade com uma linha por matéria, a loja com as páginas dela...) "
       "e a coluna de Anotações (sempre vem logo depois da capa)", PIndice, titulo="Índice", cru=True, max_qtd=1)
def indice(x):
    from .. import fontes
    P, c, t, f = x.P, x.c, x.t, x.f
    P.moldura(c, "indice", None)
    fi = fontes.registrar("Playfair-Italic"); base = f.h - 66
    txt(c, f.x0, base, "Índice", fi, 40, t.tinta)
    wi = c.stringWidth("Índice", fi, 40)
    txt(c, f.x0 + wi + 12, base, str(P.ano), fontes.registrar("Cormorant-Light"), 40, t.tinta)
    if x.titulo and x.titulo != "Índice":
        fs = t.f_script or t.f_titulo
        txt(c, f.x0 + wi + 12 + c.stringWidth(str(P.ano), fontes.registrar("Cormorant-Light"), 40) + 22, base + 4,
            cortar(c, x.titulo, fs, 22, 260), fs, 22, t.suave)
    t.ornar(c, f.x1 - 150, base + 14, 12, 0)
    top = base - 30
    pagina_de = {k: n + 1 for n, (k, _) in enumerate(P.paginas)}
    grupos = [(g, itens) for g, itens in P.grupos.items() if itens]
    # coluna das sessões livres
    if f.em_pe:
        wsess = f.largura; alt_sess = 46 + 26 * math.ceil(len(P.sessoes) / 2) if P.sessoes else 0
        area = (f.x0, f.y0 + alt_sess + (20 if alt_sess else 0), f.largura)
    else:
        wsess = 250 if P.sessoes else 0
        area = (f.x0, f.y0, f.largura - (wsess + 30 if wsess else 0))
    ax, ay, aw = area
    cols = 2 if aw > 520 else 1; cwid = (aw - 30 * (cols - 1)) / cols
    # quantas linhas cabem: ajusta a altura da linha
    linhas_g = [1 + len(its) + (1 if g == "Planejamento" and P.tem_meses else 0) + 0.8 for g, its in grupos]
    total = sum(linhas_g)
    if cols > 1 and len(grupos) > 1:      # equilibra as colunas: quebra no grupo que deixa a primeira mais perto da metade
        acum, corte = 0, len(grupos)
        for j, n in enumerate(linhas_g):
            if acum + n / 2 > total / 2: corte = j; break
            acum += n
        corte = max(1, corte); por_col = max(sum(linhas_g[:corte]), total - sum(linhas_g[:corte]))
    else:
        corte, por_col = len(grupos), total
    rh = max(15, min(38, (top - ay) / max(1, por_col)))
    tam = max(10, min(15, rh * 0.46))
    col, y = 0, top; fim_col = {0: top, 1: top}
    for gi, (g, itens) in enumerate(grupos):
        if gi == corte and cols > 1: col, y = 1, top
        cx = ax + col * (cwid + 30)
        _esp(c, cx, y - rh + 6, g.upper(), t.f_negrito, 10, t.tinta, 1.8)
        c.setStrokeColor(t.destaque); c.setLineWidth(2.2); c.line(cx, y - rh + 1, cx + 30, y - rh + 1)
        c.setStrokeColor(t.linha); c.setLineWidth(0.5); c.line(cx + 34, y - rh + 1, cx + cwid, y - rh + 1)
        if g in P.divisorias: link(c, P.divisorias[g], cx, y - rh, cwid, rh)
        y -= rh
        if g == "Planejamento" and P.tem_meses:
            y -= rh; xx = cx + 10; passo = (cwid - 10) / 12
            for j, (a, m) in enumerate(P.meses):
                txt(c, xx + j * passo, y + rh * 0.3, MES_AB[m - 1].lower(), t.f_texto, max(9, tam - 2), t.tinta)
                link(c, f"m{j}", xx + j * passo - 2, y, passo, rh)
        for rot, chave, cor in itens:
            y -= rh
            if y < ay - 2: break
            xx = cx + 10
            if cor is not None: c.setFillColor(cor); c.circle(xx + 3, y + rh * 0.3 + 3.5, 4, fill=1, stroke=0); xx += 12
            else: c.setFillColor(t.tinta); c.circle(xx + 2, y + rh * 0.3 + 3.5, 1.4, fill=1, stroke=0); xx += 9
            s = cortar(c, rot, t.f_texto, tam, cwid - (xx - cx) - 40)
            txt(c, xx, y + rh * 0.3, s, t.f_texto, tam, t.tinta)
            num = str(pagina_de.get(chave, ""))
            txt(c, cx + cwid, y + rh * 0.3, num, t.f_texto, max(9, tam - 1.5), t.suave, "right")
            ws = c.stringWidth(s, t.f_texto, tam); wn = c.stringWidth(num, t.f_texto, max(9, tam - 1.5))
            c.saveState(); c.setStrokeColor(t.linha); c.setLineWidth(0.5); c.setDash(1, 3)
            c.line(xx + ws + 6, y + rh * 0.3 + 1, cx + cwid - wn - 6, y + rh * 0.3 + 1); c.restoreState()
            link(c, chave, cx, y, cwid, rh)
        y -= rh * 0.6; fim_col[col] = y
    # sobrou espaço embaixo de uma coluna: a página se completa (datas importantes, metas do ano)
    for k, nome in enumerate(["Datas importantes", "Metas do ano"][:cols]):
        livre = fim_col[k] - ay
        if livre > 110:
            cx = ax + k * (cwid + 30); yb = rotulo(x, cx, fim_col[k] - 6, cwid, nome, check_=k == 1)
            (tarefas(x, cx, yb, cwid, ay, 24) if k == 1 else _linhas(x, cx, ay, yb, cwid, 24))
    if P.sessoes:
        if f.em_pe:
            sx, sy, sw = f.x0, f.y0 + alt_sess, f.largura
        else:
            sx, sy, sw = f.x1 - wsess, top, wsess
            c.setStrokeColor(t.linha); c.setLineWidth(0.5); c.line(sx - 16, top, sx - 16, f.y0)
        _esp(c, sx, sy - 14, "ANOTAÇÕES", t.f_negrito, 10, t.tinta, 1.8)
        c.setStrokeColor(t.destaque); c.setLineWidth(2.2); c.line(sx, sy - 20, sx + 30, sy - 20)
        cols_s = 2 if f.em_pe else 1; ws = (sw - 24 * (cols_s - 1)) / cols_s
        for j, chave in enumerate(P.sessoes):
            r, cc = (divmod(j, cols_s) if cols_s > 1 else (j, 0))
            xx = sx + cc * (ws + 24); yy = sy - 50 - r * 30
            txt(c, xx, yy + 4, f"{j + 1:02d}", fontes.registrar("Playfair-Regular"), 15, t.tinta)
            c.setStrokeColor(t.linha); c.setLineWidth(0.5); c.line(xx + 30, yy + 2, xx + ws, yy + 2)
            link(c, chave, xx, yy - 4, ws, 26)
        if not f.em_pe:
            yb = sy - 50 - len(P.sessoes) * 30 - 10
            if yb - f.y0 > 120:
                yb = rotulo(x, sx, yb, sw, "Meu ano em uma frase"); _linhas(x, sx, f.y0, yb, sw, 26)


# ===================================================================== calendário do ano (limpo)
def desenhar_ano(x):
    from .. import fontes
    P, c, t, f = x.P, x.c, x.t, x.f; top = x.y - 4
    a0, a1 = P.meses[0][0], P.meses[-1][0]
    if f.em_pe:
        cols, rows = 3, 4; wg = f.largura; base = f.y0 + 150
    else:
        cols, rows = 4, 3; wg = f.largura * 0.74; base = f.y0
    gx, gy = 22, 16; bw = (wg - gx * (cols - 1)) / cols; bh = (top - base - gy * (rows - 1)) / rows
    fs = fontes.registrar("Playfair-Regular")
    for i, (ano, m) in enumerate(P.meses):
        r, cc = divmod(i, cols); cx = f.x0 + cc * (bw + gx); yy = top - (r + 1) * bh - r * gy
        nome = MESES[m - 1] + ("" if a0 == a1 else f" {ano}")
        txt(c, cx, yy + bh - 16, nome, fs, 15, t.tinta)
        c.setStrokeColor(t.destaque); c.setLineWidth(2); c.line(cx, yy + bh - 23, cx + 26, yy + bh - 23)
        link(c, f"m{i}" if P.tem_meses else "indice", cx, yy + bh - 26, bw, 26)
        cw = bw / 7
        for k, dl in enumerate(DIAS_AB[P.inicio_semana]): txt(c, cx + cw * (k + .5), yy + bh - 40, dl, t.f_negrito, 9, t.suave, "center")
        sems = calendar.Calendar(P.inicio_semana).monthdatescalendar(ano, m); rh = (bh - 48) / 6
        for ri, sem in enumerate(sems):
            y2 = yy + bh - 46 - (ri + 1) * rh
            for k, dt in enumerate(sem):
                if dt.month == m: txt(c, cx + cw * (k + .5), y2 + rh * .32, str(dt.day), t.f_texto, 10, t.tinta, "center")
            c.setStrokeColor(t.linha); c.setLineWidth(0.4); c.line(cx, y2, cx + bw, y2)
            link(c, P.chave_semana(sem[0]), cx, y2, bw, rh)
    if f.em_pe:
        w2 = (f.largura - 22) / 2
        yb = rotulo(x, f.x0, f.y0 + 132, w2, "Datas importantes"); _linhas(x, f.x0, f.y0, yb, w2, 24)
        yb = rotulo(x, f.x0 + w2 + 22, f.y0 + 132, w2, "Aniversários"); _linhas(x, f.x0 + w2 + 22, f.y0, yb, w2, 24)
    else:
        xr = f.x0 + wg + 26; wr = f.x1 - xr; h2 = (top - f.y0) / 2
        yb = rotulo(x, xr, top, wr, "Datas importantes"); _linhas(x, xr, top - h2 + 12, yb, wr, 24)
        yb = rotulo(x, xr, top - h2, wr, "Aniversários"); _linhas(x, xr, f.y0, yb, wr, 24)


# ===================================================================== figurinhas (interna; rodada final)
# todo planner traz as figurinhas da biblioteca fixa: kit da estética + contexto + gostos (plannita/biblioteca.py)
class PFigurinhasKit(Params):
    kits: List[str] = Field(default_factory=list)
    por_pagina: int = Field(4, ge=1, le=6)          # em pé: 3 kits (3 x 2 grandes); deitado: 4 kits (6 numa linha)


def _kits_por_pagina(p):
    return p.por_pagina


def _paginas_figurinhas(p):
    n = max(1, math.ceil(len(p.kits) / p.por_pagina))
    if n > 1 and p.por_pagina > 1 and len(p.kits) - (n - 1) * p.por_pagina == 1: n -= 1   # nunca 1 kit sozinho
    return n


@bloco("figurinhas_kit", "Figurinhas", "(automática) folhas de figurinhas pra copiar com o laço", PFigurinhasKit,
       titulo="Minhas figurinhas", paginas=_paginas_figurinhas, max_qtd=3)
def figurinhas_kit(x):
    from reportlab.lib.utils import ImageReader
    from ..biblioteca import figurinhas, catalogo
    c, t, f = x.c, x.t, x.f
    por = _kits_por_pagina(x.p)
    n = _paginas_figurinhas(x.p); base, resto = divmod(len(x.p.kits), n)     # reparte igual: 7 kits em pé = 3, 2, 2
    ini = x.i * base + min(x.i, resto); kits = x.p.kits[ini:ini + base + (1 if x.i < resto else 0)]
    cat = catalogo()["figurinhas"]
    y = x.y - 8
    txt(c, f.x0, y, "Toque e segure com o laço do seu app pra copiar e colar onde quiser.", t.f_texto, 10.5, t.suave)
    y -= 22
    altura = (y - f.y0) / max(1, len(kits))
    # 6 por linha ou 3 em 2 linhas: o que deixar a figurinha maior (página em pé com poucos kits fica cheia)
    lado, cols = max((min(f.largura / k - 14, (altura - 34) / math.ceil(6 / k) - 8), k) for k in (6, 3, 2))
    for k in kits:
        rotulo(x, f.x0, y, f.largura, cat.get(k, {}).get("rotulo", k))
        itens = figurinhas([k]); passo = f.largura / cols
        for j, (_, _, nome, arq) in enumerate(itens):
            img = ImageReader(arq); iw, ih = img.getSize(); e = min(lado / iw, lado / ih)
            linhas_ = math.ceil(len(itens) / cols); faixa = (altura - 30) / linhas_       # espalha as linhas na altura toda
            cx = f.x0 + passo * (j % cols + 0.5); cy = y - 24 - faixa * (j // cols + 0.5)
            c.drawImage(img, cx - iw * e / 2, cy - ih * e / 2, iw * e, ih * e, mask="auto")
        y -= altura
