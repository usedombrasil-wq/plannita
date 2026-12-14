"""Os blocos de página. Cada função recebe `x` (Ctx) com: P (Planner), c (canvas), t (tema), f (formato),
p (parâmetros validados), i (posição na série), n (tamanho da série), mes (índice do mês ou None), y (topo útil)."""
import calendar, datetime, math, re
from typing import List, Literal, Optional
from typing import Annotated
from pydantic import Field, StringConstraints, field_validator, model_validator

Celula = Annotated[str, StringConstraints(strip_whitespace=True, max_length=28)]
Resposta = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]

from . import bloco, Params, Vazio, Curto, Medio
from ..base import txt, caber, cortar, quebrar, caixa, linhas, grade, check, link, estrela, MESES, MES_AB
from ..cores import clarear, misturar, ajustar
from ..motor import pagina_mes, DIAS, DIAS_CURTO, DIAS_AB
from ..tema import desenhar_capa
from ..adorno import selo


# ===================================================================== peças comuns
def _cols(x, deitado, em_pe): return em_pe if x.f.em_pe else deitado


def _cartao(x, cx, cy, w, h, titulo, k=0, tipo=None, gap=26):
    """cartão com faixa colorida de título; devolve o topo do miolo"""
    return x.P.bloco(x.c, cx, cy, w, h, titulo, x.t.acentos[k % len(x.t.acentos)], tipo or "nada", gap)


def _campos(x, cx, ytopo, w, rotulos, gap=34, tam=10.5, valores=()):
    """'Rótulo: ________' em linhas (com o valor já escrito, se vier); devolve o y final"""
    t, c = x.t, x.c; y = ytopo
    for k, r in enumerate(rotulos):
        y -= gap
        txt(c, cx, y + 4, r + ":", t.f_negrito, tam, t.suave)
        wl = c.stringWidth(r + ":", t.f_negrito, tam) + 8
        c.setStrokeColor(t.linha); c.setLineWidth(0.8); c.line(cx + wl, y + 2, cx + w, y + 2)
        if k < len(valores) and valores[k]: txt(c, cx + wl + 4, y + 5, cortar(c, valores[k], t.f_texto, tam + 1, w - wl - 8), t.f_texto, tam + 1, t.tinta)
    return y


def _checks(x, cx, ytopo, w, ybase, itens=(), gap=30, tam=11):
    """lista de checagem: itens pré-escritos e, depois, linhas vazias até o fim"""
    t, c = x.t, x.c; y = ytopo - gap + 8; k = 0
    while y > ybase + 6:
        check(c, cx, y - 2, 11, t.suave, 0.9, 3)
        c.setStrokeColor(t.linha); c.setLineWidth(0.7); c.line(cx + 20, y - 3, cx + w, y - 3)
        if k < len(itens): txt(c, cx + 22, y + 1, cortar(c, itens[k], t.f_texto, tam, w - 24), t.f_texto, tam, t.tinta)
        y -= gap; k += 1


def _bolinhas(x, cx, cy, n, r=5.5, passo=18, cor=None):
    c = x.c; c.saveState(); c.setStrokeColor(cor or x.t.suave); c.setLineWidth(1.1 if cor else 0.8)
    for j in range(n): c.circle(cx + j * passo, cy, r, fill=0, stroke=1)
    c.restoreState()


def _mes_de(x):
    """(ano, mês) da página: o mês da série mensal, ou o primeiro mês do planner"""
    return x.P.meses[x.mes if x.mes is not None else 0]


# ===================================================================== estrutura
@bloco("capa", "Capa", "capa com o título, o subtítulo e o nome; toque leva ao índice", cru=True, max_qtd=1)
def capa(x):
    r = x.receita
    sub = r.capa.subtitulo or ""
    nome = r.nome if r.nome and r.nome.split(" ")[0].lower() not in (sub + " " + r.capa.titulo).lower() else None
    if r.modelo_capa:   # capas v3: só chega aqui com a flag CAPAS_V3 ligada (planner.gerar_planner)
        from ..capas3 import desenhar
        desenhar(x.c, x.t, x.f, r)
    else:
        desenhar_capa(x.c, x.t, x.f, r.capa.titulo, sub, nome, ano=r.ano)
    link(x.c, "indice", 0, 0, x.f.w, x.f.h)


class PIndice(Params):
    saudacao: Optional[Medio] = None


@bloco("indice", "Início", "índice com um cartão para cada seção do planner (sempre vem logo depois da capa)", PIndice,
       titulo="Índice", sub=lambda x: "toque em um cartão para ir até a página", max_qtd=1)
def indice(x):
    P, c, t, f = x.P, x.c, x.t, x.f
    itens = [(r, k, d) for r, k, d, _ in P.secoes]
    cols = _cols(x, 4, 3); rows = max(1, math.ceil(len(itens) / cols)); gx, gy = 18, 16
    disp = x.y - f.y0 - 10
    bw = (f.largura - gx * (cols - 1)) / cols; bh = min(200, (disp - gy * (rows - 1)) / rows)
    for i, (rot, chave, dsc) in enumerate(itens):
        r, cc = divmod(i, cols); cx = f.x0 + cc * (bw + gx); yy = x.y - 10 - (r + 1) * bh - r * gy
        cor = t.acentos[i % len(t.acentos)]
        caixa(c, cx, yy, bw, bh, 18, fill=t.tinto(cor, 0.34), stroke=cor, lw=2)
        caixa(c, cx, yy + bh - 12, bw, 12, 0, fill=None)
        c.setFillColor(cor); c.circle(cx + bw - 34, yy + bh - 32, 20, fill=1, stroke=0)
        t.ornar(c, cx + bw - 34, yy + bh - 32, 12, i)
        tam = caber(c, rot, t.f_titulo, 24, bw - 90, 13)
        txt(c, cx + 20, yy + bh - 44, cortar(c, rot, t.f_titulo, tam, bw - 80), t.f_titulo, tam, t.tinta)
        if bh > 90:
            for k, ln in enumerate(quebrar(c, dsc, t.f_texto, 10.5, bw - 40)[:2]): txt(c, cx + 20, yy + bh - 68 - k * 14, ln, t.f_texto, 10.5, t.suave)
        if bh > 120: txt(c, cx + 20, yy + 16, "abrir ›", t.f_negrito, 10.5, ajustar(t.forte, t.tinto(cor, 0.34), 4.5))
        link(c, chave, cx, yy, bw, bh)
    if itens and bh > 90: P.fita(c, f.x0, x.y - 10, bw, forcar=True)
    livres = rows * cols - len(itens); frase = False
    if itens and livres and bh > 90:   # a última linha incompleta ganha o cartão "meu ano em uma frase"
        r = rows - 1; cx = f.x0 + (cols - livres) * (bw + gx); yy = x.y - 10 - (r + 1) * bh - r * gy
        P.bloco(c, cx, yy, livres * bw + (livres - 1) * gx, bh, "Meu ano em uma frase", t.acentos[(len(itens) + 1) % 6], "linhas", 28, fita=False)
        frase = True
    fim = x.y - 10 - rows * bh - (rows - 1) * gy - 16
    if fim - f.y0 > 110:   # poucas seções: a página se completa
        w2 = (f.largura - 16) / 2
        P.bloco(c, f.x0, f.y0, w2, fim - f.y0, "Datas importantes" if frase else "Meu ano em uma frase", t.acentos[(len(itens) + 2) % 6], "linhas", 28)
        P.bloco(c, f.x0 + w2 + 16, f.y0, w2, fim - f.y0, "Metas do ano", t.acentos[(len(itens) + 3) % 6], "checks", 30)


@bloco("calendario_ano", "Ano", "os 12 meses num relance; toque no mês ou na semana", titulo="Calendário {ano}",
       sub=lambda x: "toque no mês ou numa semana", max_qtd=1)
def calendario_ano(x):
    from .qualidade import desenhar_ano
    return desenhar_ano(x)
    P, c, t, f = x.P, x.c, x.t, x.f
    a0, a1 = P.meses[0][0], P.meses[-1][0]
    cols, rows = _cols(x, (6, 2), (3, 4)); gx, gy = 12, 14
    bw = (f.largura - gx * (cols - 1)) / cols; bh = (x.y - f.y0 - gy * (rows - 1)) / rows
    cal = calendar.Calendar(P.inicio_semana)
    for i, (ano, m) in enumerate(P.meses):
        r, cc = divmod(i, cols); cx = f.x0 + cc * (bw + gx); yy = x.y - (r + 1) * bh - r * gy
        cor = t.acentos[i % len(t.acentos)]
        caixa(c, cx, yy, bw, bh, 12, fill=t.caixa, stroke=None if t.escuro else t.linha, lw=0.8)
        caixa(c, cx, yy + bh - 26, bw, 26, 12, fill=cor); c.setFillColor(cor); c.rect(cx, yy + bh - 26, bw, 12, fill=1, stroke=0)
        txt(c, cx + bw / 2, yy + bh - 18, MESES[m - 1] + ("" if a0 == a1 else f" {ano}"), t.f_negrito, 11, t.txt_acento, "center")
        link(c, f"m{i}", cx, yy + bh - 26, bw, 26)
        cw = (bw - 12) / 7
        for k, dl in enumerate(DIAS_AB[P.inicio_semana]): txt(c, cx + 6 + cw * (k + .5), yy + bh - 42, dl, t.f_negrito, 9, t.suave, "center")
        semanas = cal.monthdatescalendar(ano, m); rh = (bh - 52) / 6
        for ri, sem in enumerate(semanas):
            y2 = yy + bh - 48 - (ri + 1) * rh
            for k, dt in enumerate(sem):
                if dt.month == m: txt(c, cx + 6 + cw * (k + .5), y2 + rh * .3, str(dt.day), t.f_texto, 9, t.tinta, "center")
            link(c, P.chave_semana(sem[0]), cx + 4, y2, bw - 8, rh)


class PCaixas(Params):
    caixas: List[Curto] = Field(default_factory=lambda: ["Metas do mês", "Notas"], max_length=4)


@bloco("mes", "Mês", "calendário do mês com caixas de anotação; liga as abas laterais dos meses", PCaixas,
       titulo="{mes}", repetir=("mensal",), sub=lambda x: str(_mes_de(x)[0]))
def mes(x):
    from .qualidade import desenhar_mes
    desenhar_mes(x, list(x.p.caixas))


class PSemana(Params):
    caixas: List[Curto] = Field(default_factory=lambda: ["Prioridades", "Notas"], max_length=3)


def _sub_semana(x):
    ini = x.P.semanas[x.i]; fim = ini + datetime.timedelta(days=6)
    return f"{ini.day:02d}/{ini.month:02d} a {fim.day:02d}/{fim.month:02d}"


@bloco("semana", "Semana", "uma página por semana, com os 7 dias e caixas", PSemana, titulo="Semana {n}",
       repetir=("semanal",), sub=_sub_semana)
def semana(x):
    from .qualidade import desenhar_semana
    return desenhar_semana(x)
    P, c, t, f = x.P, x.c, x.t, x.f; ini = P.semanas[x.i]; caixas = list(x.p.caixas)
    nomes = DIAS[P.inicio_semana]; gx = gy = 12
    if f.em_pe:
        base = f.y0 + (230 if caixas else 0); cols, rows = 2, 4; gw = f.largura
    else:
        base = f.y0; cols, rows = 4, 2; gw = f.largura - (266 if caixas else 0)
    bw = (gw - gx * (cols - 1)) / cols; bh = (x.y - base - gy * (rows - 1)) / rows
    for k in range(8):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (bw + gx); yy = x.y - (r + 1) * bh - r * gy
        if k == 7:
            frase_semana(x, cx, yy, bw, bh); continue
        dt = ini + datetime.timedelta(days=k)
        P.bloco(c, cx, yy, bw, bh, nomes[k], t.acentos[k % 6], "checks", 28)
        txt(c, cx + bw - 12, yy + bh - 21, f"{dt.day:02d}/{dt.month:02d}", t.f_negrito, 10.5, t.txt_acento, "right")
    if caixas:
        if f.em_pe: P.caixas_lado(c, f.x0, f.y0 + 216, f.largura, f.y0, caixas, x.i + 2)
        else: P.caixas_lado(c, f.x0 + gw + 16, x.y, 250, f.y0, caixas, x.i + 2)


def frase_da_semana(x):
    fr = list(getattr(x.receita, "frases", None) or [])
    return fr[x.i % len(fr)] if fr else "um dia de cada vez"


def frase_semana(x, cx, yy, bw, bh):
    """oitava caixa da semana: a frase da semana, escrita pela IA no tom dela (em rodízio)"""
    c, t = x.c, x.t; fr = frase_da_semana(x)
    if t.familia == "A":
        caixa(c, cx, yy, bw, bh, 4, fill=t.tinto(t.acentos[x.i % 6], 0.3))
        from ..tema import espacado
        espacado(c, cx + bw / 2, yy + bh - 26, "frase da semana", t.f_negrito, 9, t.suave, 1.8)
        fonte = t.f_script or t.f_titulo; tam = 20
        ls = quebrar(c, fr, fonte, tam, bw - 30)
        while (len(ls) > 4 or any(c.stringWidth(l, fonte, tam) > bw - 30 for l in ls)) and tam > 12:
            tam -= 1; ls = quebrar(c, fr, fonte, tam, bw - 30)
        y0 = yy + bh / 2 + (len(ls) - 1) * tam * 0.6 - tam * 0.3
        for k, l in enumerate(ls[:4]): txt(c, cx + bw / 2, y0 - k * tam * 1.2, l, fonte, tam, t.tinta, "center")
        return
    caixa(c, cx, yy, bw, bh, 14, fill=t.tinto(t.acentos[x.i % 6], 0.35))
    selo(c, cx + bw / 2, yy + bh / 2, min(bw, bh) * 0.38, t, fr, i=x.i, ang=(-8 if x.i % 2 else 7))


class PHome(Params):
    lembretes: List[Curto] = Field(default_factory=list, max_length=8)


@bloco("home", "Home", "página inicial tipo painel (família A): molduras em arco para fotos, a semana em linha, "
       "lembretes e a frase do momento", PHome, titulo="Home", max_qtd=1)
def home(x):
    from ..tema import arco_foto, espacado
    P, c, t, f = x.P, x.c, x.t, x.f; topo = x.y - 6
    if f.em_pe:
        aw = (f.largura - 2 * 16) / 3; ah = min(aw * 1.35, 260); ya = topo - ah
        for k in range(3): arco_foto(c, t, f.x0 + k * (aw + 16), ya, aw, ah, "cole aqui sua foto", fill=t.tinto(t.acentos[k], 0.22))
        y_sem = ya - 24; x_sem, w_sem = f.x0, f.largura; y_base = f.y0
        h_sem = (y_sem - y_base) * 0.5; xl, wl, yl_topo = f.x0, f.largura * 0.55, y_sem - h_sem - 18
        xf, wf = f.x0 + f.largura * 0.55 + 16, f.largura * 0.45 - 16
    else:
        aw = 150; ah = (topo - f.y0) * 0.56
        for k in range(2): arco_foto(c, t, f.x0 + k * (aw + 14), topo - ah, aw, ah, "cole aqui sua foto" if k == 0 else "",
                                     fill=t.tinto(t.acentos[k], 0.22))
        x_sem = f.x0 + 2 * aw + 40; w_sem = f.largura - (x_sem - f.x0); y_sem = topo; h_sem = (topo - f.y0) * 0.56
        xl, wl, yl_topo = f.x0, 2 * aw + 14, topo - ah - 18
        xf, wf = x_sem, w_sem
    # a semana em linha: 7 colunas com o dia numa etiqueta e espaço para 2 ou 3 coisas
    nomes = DIAS_CURTO[P.inicio_semana]; cw = (w_sem - 6 * 8) / 7
    for k, dn in enumerate(nomes):
        xx = x_sem + k * (cw + 8)
        caixa(c, xx, y_sem - h_sem, cw, h_sem, 4, fill=t.papel, stroke=misturar(t.papel, t.tinta, 0.3), lw=0.6)
        caixa(c, xx, y_sem - 6, cw, 6, 0, fill=t.tinto(t.acentos[k % 6], 0.7))
        espacado(c, xx + cw / 2, y_sem - 24, dn, t.f_negrito, 9.5, t.tinta, 1.5)
        yy = y_sem - 46
        while yy > y_sem - h_sem + 12:
            c.setStrokeColor(P.pauta(t.papel)); c.setLineWidth(0.5); c.line(xx + 8, yy, xx + cw - 8, yy); yy -= 22
    if P.tem_semanas: link(c, P.chave_semana(P.semanas[0]), x_sem, y_sem - h_sem, w_sem, h_sem)
    # lembretes
    tl = P.bloco(c, xl, f.y0, wl, yl_topo - f.y0, "lembretes", t.acentos[2], "checks", 24)
    for k, item in enumerate(x.p.lembretes[:int((tl - f.y0 - 10) / 24)]):
        txt(c, xl + 34, tl - 24 * (k + 1) + 4, cortar(c, item, t.f_texto, 11, wl - 50), t.f_texto, 11, t.tinta)
    # frase do momento
    yf_topo = (y_sem - h_sem - 18) if not f.em_pe else yl_topo
    caixa(c, xf, f.y0, wf, yf_topo - f.y0, 4, fill=t.tinto(t.acentos[4], 0.3))
    espacado(c, xf + wf / 2, yf_topo - 26, "frase do momento", t.f_negrito, 9, t.suave, 1.8)
    fr = frase_da_semana(x); fonte = t.f_script or t.f_titulo; tam = 24
    ls = quebrar(c, fr, fonte, tam, wf - 40)
    while len(ls) > 3 and tam > 13: tam -= 1; ls = quebrar(c, fr, fonte, tam, wf - 40)
    ym = f.y0 + (yf_topo - f.y0) / 2 + (len(ls) - 1) * tam * 0.6 - tam * 0.5
    for k, l in enumerate(ls[:3]): txt(c, xf + wf / 2, ym - k * tam * 1.2, l, fonte, tam, t.tinta, "center")


class PNotas(Params):
    estilo: Literal["pontilhada", "pautada", "quadriculada", "lisa"] = "pautada"


@bloco("notas", "Notas", "páginas livres para anotar (pontilhada, pautada, quadriculada ou lisa)", PNotas,
       titulo="Anotações", sub=lambda x: f"página {x.i + 1}" if x.n > 1 else None, max_qtd=40)
def notas(x):
    _folha(x, x.p.estilo, x.f.y0, x.y)


def cor_pauta(t, fundo, alvo):
    """cor das linhas/pontos de escrever: parte da linha do tema e escurece (ou clareia, no escuro) até ter contraste
    `alvo` com o fundo. Sem isso, temas claros (girassol, nuvens) ficavam com a pauta quase invisível."""
    from ..cores import contraste
    if t.familia == "A": alvo = max(alvo, 4.5)          # família A: pauta legível no creme (4,5:1)
    cor = t.linha; k = 0.0
    while contraste(cor, fundo) < alvo and k < 1: k += 0.05; cor = misturar(t.linha, t.tinta, k)
    return cor


def _folha(x, estilo, y0, y1, x0=None, x1=None):
    """folha de escrever num cartão de papel; o padrão sempre aparece, em qualquer tema"""
    t, c, f = x.t, x.c, x.f; x0 = f.x0 if x0 is None else x0; x1 = f.x1 if x1 is None else x1
    caixa(c, x0, y0, x1 - x0, y1 - y0, 14, fill=t.papel, stroke=t.linha, lw=0.8)
    m = 14; ax0, ay0, ax1, ay1 = x0 + m, y0 + m, x1 - m, y1 - m
    if estilo == "pontilhada": grade(c, ax0 - 4, ay0 - 4, ax1 - ax0 + 8, ay1 - ay0 + 8, 18, cor_pauta(t, t.papel, 2.2), pontos=True, r=1.25)
    elif estilo == "pautada": linhas(c, ax0, ay0, ay1, ax1 - ax0, 28, cor_pauta(t, t.papel, 1.5), 0.8)
    elif estilo == "quadriculada": grade(c, ax0, ay0, ax1 - ax0, ay1 - ay0, 18, cor_pauta(t, t.papel, 1.45), 0.45)


# ===================================================================== listas e tabelas
class PTabela(Params):
    colunas: List[Curto] = Field(min_length=1, max_length=8)
    linhas: int = Field(15, ge=4, le=30)
    valores: List[List[Celula]] = Field(default_factory=list, max_length=30, description="linhas já preenchidas (opcional)")


@bloco("tabela", "Tabela", "tabela livre com as colunas que a cliente precisa", PTabela, titulo="Minha tabela")
def tabela(x):
    cols = list(x.p.colunas); fr = 1 / len(cols)
    marc = [k for k, nome in enumerate(cols) if _e_check(nome)]
    x.P.tabela(x.c, x.f.x0, x.y, x.f.largura, [(n, fr) for n in cols], max(x.p.linhas, len(x.p.valores)), checks=marc,
               valores={k: v for k, v in enumerate(x.p.valores)}, ybase=x.f.y0)


def _e_check(nome):
    n = nome.strip().lower()
    return n.endswith("?") or n in ("feito", "ok", "pago", "pronto", "fiz", "concluído", "concluido", "lido", "✓")


class PChecklist(Params):
    itens: List[Medio] = Field(default_factory=list, max_length=40)
    colunas: Optional[Literal[1, 2]] = None


@bloco("checklist", "Lista", "lista de tarefas com quadradinhos para marcar (pode vir com itens já escritos)", PChecklist,
       titulo="Checklist")
def checklist(x):
    f = x.f; nc = x.p.colunas or (1 if f.em_pe else 2); gx = 18
    w = (f.largura - gx * (nc - 1)) / nc; itens = list(x.p.itens)
    por_col = max(1, math.floor((x.y - f.y0 - 40) / 32))
    for k in range(nc):
        cx = f.x0 + k * (w + gx)
        topo = _cartao(x, cx, f.y0, w, x.y - f.y0, "Para fazer" if nc == 1 else ("Para fazer" if k == 0 else "E também"), k)
        _checks(x, cx + 14, topo - 4, w - 28, f.y0, itens[k * por_col:(k + 1) * por_col], 32)


class PRastreador(Params):
    itens: List[Curto] = Field(default_factory=lambda: ["Água", "Sono", "Leitura", "Exercício"], min_length=1, max_length=12)


@bloco("rastreador_mensal", "Hábitos", "rastreador de hábitos do mês: um item por linha (água, sono, leitura...), um dia por coluna",
       PRastreador, titulo="Hábitos de {mes}", repetir=("mensal", ""))
def rastreador_mensal(x):
    P, c, t, f = x.P, x.c, x.t, x.f; ano, m = _mes_de(x)
    dias = calendar.monthrange(ano, m)[1] if x.mes is not None else 31
    lab = 150 if f.em_pe else 190; cw = (f.largura - lab) / dias
    itens = list(x.p.itens); rh = min(48, (x.y - f.y0 - 60) / len(itens))
    for d in range(dias):
        cx = f.x0 + lab + d * cw
        if x.mes is not None:
            wd = (datetime.date(ano, m, d + 1).weekday() - (0 if P.inicio_semana == 0 else 6)) % 7
            txt(c, cx + cw / 2, x.y - 14, DIAS_AB[P.inicio_semana][wd], t.f_texto, 9, t.suave, "center")
        caixa(c, cx + 1, x.y - 40, cw - 2, 20, 5, fill=t.acentos[d % 6] if not t.escuro else t.caixa)
        txt(c, cx + cw / 2, x.y - 34, str(d + 1), t.f_negrito, 9, t.txt_acento if not t.escuro else t.tinta, "center")
    r = max(2.5, min(cw, rh) * 0.3)
    for k, item in enumerate(itens):
        yy = x.y - 48 - (k + 1) * rh
        if k % 2 == 0: caixa(c, f.x0, yy, f.largura, rh, 6, fill=t.caixa)
        txt(c, f.x0 + 10, yy + rh / 2 - 4, cortar(c, item, t.f_negrito, 11, lab - 16), t.f_negrito, 11, t.tinta)
        c.saveState(); c.setStrokeColor(t.suave); c.setLineWidth(0.7)
        for d in range(dias): c.circle(f.x0 + lab + d * cw + cw / 2, yy + rh / 2, r, fill=0, stroke=1)
        c.restoreState()
    resto = x.y - 48 - len(itens) * rh - 16
    if resto - f.y0 > 110:
        w2 = (f.largura - 16) / 2
        P.bloco(c, f.x0, f.y0, w2, resto - f.y0, "Como foi o mês", t.acentos[1], "linhas", 26)
        P.bloco(c, f.x0 + w2 + 16, f.y0, w2, resto - f.y0, "Para o próximo mês", t.acentos[2], "checks", 26)


def _hora(s):
    h, m = s.split(":"); return int(h) * 60 + int(m)


class PHorario(Params):
    dias: List[Curto] = Field(default_factory=lambda: ["Segunda", "Terça", "Quarta", "Quinta", "Sexta"], min_length=1, max_length=7)
    inicio: str = Field("07:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    fim: str = Field("22:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    intervalo: Literal[30, 45, 50, 60, 90, 120] = 60

    @model_validator(mode="after")
    def _faixa(self):
        a, b = _hora(self.inicio), _hora(self.fim)
        if b <= a: raise ValueError("o horário de fim tem que ser depois do início")
        if (b - a) / self.intervalo > 30: raise ValueError("horários demais: aumente o intervalo ou encurte o dia (máximo 30 linhas)")
        return self


@bloco("grade_horario", "Horário", "grade de horários da semana (aulas, trabalho, estudos)", PHorario, titulo="Meu horário")
def grade_horario(x):
    c, t, f = x.c, x.t, x.f; p = x.p
    a, b = _hora(p.inicio), _hora(p.fim); n = math.ceil((b - a) / p.intervalo)
    tw = 66; dw = (f.largura - tw) / len(p.dias); rh = (x.y - 34 - f.y0) / n
    for k, d in enumerate(p.dias):
        caixa(c, f.x0 + tw + k * dw + 2, x.y - 28, dw - 4, 26, 8, fill=t.acentos[k % 6])
        txt(c, f.x0 + tw + k * dw + dw / 2, x.y - 19, cortar(c, d, t.f_negrito, 10.5, dw - 10), t.f_negrito, 10.5, t.txt_acento, "center")
    for r in range(n):
        yy = x.y - 34 - (r + 1) * rh; mm = a + r * p.intervalo
        txt(c, f.x0 + tw - 10, yy + rh - 14, f"{mm // 60:02d}:{mm % 60:02d}", t.f_negrito, 9.5, t.suave, "right")
        for k in range(len(p.dias)):
            caixa(c, f.x0 + tw + k * dw + 2, yy + 2, dw - 4, rh - 4, 6, fill=t.caixa, stroke=t.linha, lw=0.6)


class PCornell(Params):
    materias: List[Curto] = Field(default_factory=list, max_length=12,
                                  description="uma série de folhas para cada matéria (o nome já vem escrito); vazio = folhas soltas (use quantidade)")
    folhas_por_materia: int = Field(3, ge=1, le=10)


def _cornell_mat(x):
    return x.p.materias[x.i // x.p.folhas_por_materia] if x.p.materias else ""


def _sub_cornell(x):
    if x.p.materias:
        k = x.i % x.p.folhas_por_materia; m = _cornell_mat(x)
        nome = "" if m in (getattr(x, "titulo", "") or "") else f"{m} · "
        return f"{nome}folha {k + 1} de {x.p.folhas_por_materia}"
    return f"folha {x.i + 1}" if x.n > 1 else None


@bloco("cornell", "Cornell", "folhas de anotação no método Cornell (palavras-chave, anotações e resumo); com `materias`, "
       "uma série de folhas por matéria", PCornell, titulo="Anotações Cornell", sub=_sub_cornell, max_qtd=40,
       paginas=lambda p: len(p.materias) * p.folhas_por_materia)
def cornell(x):
    c, t, f, P = x.c, x.t, x.f, x.P
    _campos(x, f.x0, x.y + 8, f.largura * 0.55 - 20, ["Matéria"], 28, valores=[_cornell_mat(x)])
    _campos(x, f.x0 + f.largura * 0.6, x.y + 8, f.largura * 0.4, ["Data"], 28)
    topo = x.y - 34; resumo = (topo - f.y0) * (0.22 if not f.em_pe else 0.2)
    lw = f.largura * 0.3
    P.bloco(c, f.x0, f.y0 + resumo + 12, lw, topo - f.y0 - resumo - 12, "Palavras-chave e perguntas", t.acentos[0], "linhas", 28)
    P.bloco(c, f.x0 + lw + 12, f.y0 + resumo + 12, f.largura - lw - 12, topo - f.y0 - resumo - 12, "Anotações", t.acentos[1], "linhas", 28)
    P.bloco(c, f.x0, f.y0, f.largura, resumo, "Resumo com as minhas palavras", t.acentos[2], "linhas", 26)


class PDiario(Params):
    perguntas: List[Medio] = Field(default_factory=lambda: ["Como foi o meu dia?", "Sou grata por", "Amanhã eu quero"], min_length=1, max_length=6)
    humor: bool = True


@bloco("diario", "Diário", "página de diário com perguntas e o humor do dia", PDiario, titulo="Diário",
       sub=lambda x: "data: ____/____", max_qtd=60)
def diario(x):
    c, t, f, P = x.c, x.t, x.f, x.P; topo = x.y
    if x.p.humor:
        txt(c, f.x0, topo - 18, "Como estou:", t.f_negrito, 11.5, t.suave)
        for k, rot in enumerate(["ótima", "bem", "ok", "cansada", "triste"]):
            cx = f.x0 + 110 + k * 92
            c.saveState(); c.setStrokeColor(t.acentos[k % 6]); c.setLineWidth(1.4); c.circle(cx, topo - 14, 9, fill=0, stroke=1); c.restoreState()
            txt(c, cx + 15, topo - 18, rot, t.f_texto, 10.5, t.tinta)
        topo -= 42
    pergs = list(x.p.perguntas); n = len(pergs)
    if f.em_pe or n <= 2:
        h = (topo - f.y0 - 12 * (n - 1)) / n
        for k, q in enumerate(pergs): P.bloco(c, f.x0, topo - (k + 1) * h - k * 12, f.largura, h, q, t.acentos[k % 6], "linhas", 28)
    else:
        rows = math.ceil(n / 2); w = (f.largura - 16) / 2; h = (topo - f.y0 - 12 * (rows - 1)) / rows
        for k, q in enumerate(pergs):
            r, cc = divmod(k, 2); hh = h if not (k == n - 1 and n % 2) else h
            ww = f.largura if (k == n - 1 and n % 2) else w
            P.bloco(c, f.x0 + cc * (w + 16), topo - (r + 1) * h - r * 12, ww, hh, q, t.acentos[k % 6], "linhas", 28)


# ===================================================================== vida e metas
class PRoda(Params):
    areas: List[Curto] = Field(default_factory=lambda: ["Saúde", "Estudos", "Trabalho", "Dinheiro", "Família", "Amizades", "Lazer", "Eu comigo"],
                               min_length=4, max_length=12)


@bloco("roda_vida", "Roda da vida", "roda da vida: dê uma nota de 1 a 10 para cada área", PRoda, titulo="Roda da vida",
       sub=lambda x: "pinte de 1 a 10 o quanto cada área está boa hoje")
def roda_vida(x):
    c, t, f, P = x.c, x.t, x.f, x.P; areas = list(x.p.areas); n = len(areas)
    if f.em_pe:
        R = min(f.largura, (x.y - f.y0) * 0.6) / 2 - 60; cx, cy = f.x0 + f.largura / 2, x.y - R - 50
        caixa_ = (f.x0, f.y0, f.largura, cy - R - 60 - f.y0)
    else:
        R = min((x.y - f.y0) / 2 - 50, f.largura * 0.28); cx, cy = f.x0 + R + 80, x.y - (x.y - f.y0) / 2
        caixa_ = (cx + R + 90, f.y0, f.x1 - (cx + R + 90), x.y - f.y0)
    if f.em_pe: caixa(c, f.x0, cy - R - 48, f.largura, 2 * R + 96, 18, fill=x.t.tinto(t.acentos[0], 0.14))
    else: caixa(c, f.x0, f.y0, cx + R + 70 - f.x0, x.y - f.y0, 18, fill=x.t.tinto(t.acentos[0], 0.14))
    for k in range(n):
        a0 = 90 - k * 360 / n; ext = -360 / n
        c.saveState(); c.setFillColor(clarear(t.acentos[k % 6], 0.35) if not t.escuro else t.acentos[k % 6]); c.setFillAlpha(0.55)
        p = c.beginPath(); p.moveTo(cx, cy); p.arcTo(cx - R, cy - R, cx + R, cy + R, a0, ext); p.close(); c.drawPath(p, fill=1, stroke=0); c.restoreState()
        am = math.radians(a0 + ext / 2); lx, ly = cx + (R + 26) * math.cos(am), cy + (R + 26) * math.sin(am)
        al = "center" if abs(math.cos(am)) < 0.3 else ("left" if math.cos(am) > 0 else "right")
        txt(c, lx, ly - 4, areas[k], t.f_negrito, 11.5, t.tinta, al)
    c.saveState(); c.setStrokeColor(t.suave); c.setLineWidth(0.5)
    for r in range(1, 11): c.circle(cx, cy, R * r / 10, fill=0, stroke=1)
    for k in range(n):
        a = math.radians(90 - k * 360 / n); c.line(cx, cy, cx + R * math.cos(a), cy + R * math.sin(a))
    c.restoreState()
    for r in (5, 10): txt(c, cx + 3, cy + R * r / 10 - 11, str(r), t.f_texto, 9, t.suave)
    bx, by, bw, bh = caixa_
    if bh > 120: P.bloco(c, bx, by, bw, bh, "O que eu quero melhorar", t.acentos[1], "checks", 30)


class PMetas(Params):
    metas_por_pagina: int = Field(4, ge=1, le=6)


@bloco("metas", "Metas", "cartões de metas com motivo, prazo e passos", PMetas, titulo="Minhas metas",
       sub=lambda x: "uma meta por cartão, passo a passo")
def metas(x):
    c, t, f, P = x.c, x.t, x.f, x.P; n = x.p.metas_por_pagina
    cols = 1 if n == 1 else 2; rows = math.ceil(n / cols); gx = gy = 16
    w = (f.largura - gx * (cols - 1)) / cols; h = (x.y - f.y0 - gy * (rows - 1)) / rows
    for k in range(n):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (w + gx); yy = x.y - (r + 1) * h - r * gy
        topo = _cartao(x, cx, yy, w, h, f"Meta {x.i * n + k + 1}", k)
        y2 = _campos(x, cx + 14, topo + 4, w - 28, ["Meta", "Por quê", "Prazo"], 32)
        txt(c, cx + 14, y2 - 22, "Passos", t.f_negrito, 10.5, t.suave)
        _checks(x, cx + 14, y2 - 26, w - 28, yy + 4, (), 28)


@bloco("metas_trimestre", "Trimestres", "metas divididas pelos 4 trimestres do ano", titulo="Metas por trimestre")
def metas_trimestre(x):
    c, t, f, P = x.c, x.t, x.f, x.P; cols, rows = _cols(x, (4, 1), (2, 2)); gx = gy = 14
    w = (f.largura - gx * (cols - 1)) / cols; h = (x.y - f.y0 - gy * (rows - 1)) / rows
    for q in range(4):
        r, cc = divmod(q, cols); cx = f.x0 + cc * (w + gx); yy = x.y - (r + 1) * h - r * gy
        m1, m3 = P.meses[q * 3][1], P.meses[q * 3 + 2][1]
        topo = _cartao(x, cx, yy, w, h, f"{q + 1}º trimestre · {MES_AB[m1 - 1].title()}–{MES_AB[m3 - 1].title()}", q)
        meio = yy + h * 0.36
        _checks(x, cx + 14, topo - 2, w - 28, meio, (), 28)
        txt(c, cx + 14, meio - 16, "Como foi", t.f_negrito, 10.5, t.suave)
        linhas(c, cx + 14, yy + 4, meio - 20, w - 28, 26, t.linha)


# ===================================================================== finanças
class POrcamento(Params):
    categorias: List[Curto] = Field(default_factory=lambda: ["Casa", "Mercado", "Transporte", "Contas", "Estudos", "Lazer", "Saúde", "Outros"],
                                    min_length=1, max_length=14)


@bloco("orcamento_mes", "Orçamento", "orçamento do mês: entradas, saídas por categoria e contas a pagar", POrcamento,
       titulo="Orçamento de {mes}", repetir=("mensal", ""))
def orcamento_mes(x):
    c, t, f, P = x.c, x.t, x.f, x.P; cats = list(x.p.categorias)
    bw = (f.largura - 24) / 3
    for k, rot in enumerate(["Entradas", "Saídas", "Sobrou"]):
        cx = f.x0 + k * (bw + 12)
        caixa(c, cx, x.y - 64, bw, 64, 14, fill=t.acentos[k], stroke=None)
        txt(c, cx + 16, x.y - 24, rot, t.f_negrito, 12, t.txt_acento); txt(c, cx + 16, x.y - 50, "R$", t.f_negrito, 14, t.txt_acento)
    topo = x.y - 80
    cols = [("Categoria", 0.34), ("Previsto", 0.22), ("Gasto", 0.22), ("Diferença", 0.22)]
    if f.em_pe:
        base = f.y0 + 250; tw = f.largura
    else:
        base = f.y0; tw = f.largura - 266
    n = max(len(cats), 10)
    P.tabela(c, f.x0, topo, tw, cols, n, valores={k: [v] for k, v in enumerate(cats)}, ybase=base, moeda=(1, 2, 3), total="Total")
    if f.em_pe:
        w2 = (f.largura - 16) / 2
        P.bloco(c, f.x0, f.y0, w2, 236, "Contas a pagar", t.acentos[3], "checks", 28)
        P.bloco(c, f.x0 + w2 + 16, f.y0, w2, 236, "Anotações", t.acentos[4], "linhas", 26)
    else:
        h2 = (topo - f.y0 - 12) / 2
        P.bloco(c, f.x0 + tw + 16, f.y0 + h2 + 12, 250, h2, "Contas a pagar", t.acentos[3], "checks", 28)
        P.bloco(c, f.x0 + tw + 16, f.y0, 250, h2, "Anotações", t.acentos[4], "linhas", 26)


class PDividas(Params):
    linhas: int = Field(12, ge=4, le=24)


@bloco("dividas", "Dívidas", "controle de dívidas: quanto falta, parcelas e quitadas", PDividas, titulo="Minhas dívidas",
       sub=lambda x: "uma por linha, da menor para a maior")
def dividas(x):
    c, t, f, P = x.c, x.t, x.f, x.P
    cols = [("Dívida", 0.3), ("Total", 0.16), ("Parcelas", 0.24), ("Já paguei", 0.16), ("Quitada", 0.14)]
    tw = f.largura if f.em_pe else f.largura - 266; base = f.y0 + 220 if f.em_pe else f.y0
    P.tabela(c, f.x0, x.y, tw, cols, x.p.linhas, checks=[4], circulos=[2], ybase=base, moeda=(1, 3), total="Total")
    if f.em_pe: P.bloco(c, f.x0, f.y0, f.largura, 206, "Meu plano para quitar", t.acentos[2], "linhas", 26)
    else: P.bloco(c, f.x0 + tw + 16, f.y0, 250, x.y - f.y0, "Meu plano para quitar", t.acentos[2], "linhas", 26)


class PDesafio(Params):
    meta: Optional[Curto] = None
    casas: Literal[30, 52, 100, 150, 200] = 100
    valor_inicial: Optional[int] = Field(None, ge=1, le=500, description="desafio das 52 semanas: valor da 1ª semana em reais; "
                                         "a semana n guarda n × esse valor (cada casinha mostra quanto guardar)")


@bloco("desafio_economia", "Desafio", "desafio de economia: pinte uma casinha a cada valor guardado", PDesafio,
       titulo="Desafio de economia", sub=lambda x: f"meta: {x.p.meta}" if x.p.meta else "pinte cada casinha quando guardar")
def desafio_economia(x):
    c, t, f = x.c, x.t, x.f; n = x.p.casas
    cols = {30: 6, 52: 13 if not f.em_pe else 8, 100: 10, 150: 15 if not f.em_pe else 10, 200: 20 if not f.em_pe else 10}[n]
    rows = math.ceil(n / cols); topo = x.y - 50
    if x.p.valor_inicial:
        tot = sum(range(1, n + 1)) * x.p.valor_inicial
        txt(c, f.x0, x.y - 40, f"no fim: R$ {tot:,}".replace(",", "."), t.f_negrito, 11, t.suave)
    txt(c, f.x0, x.y - 22, "Guardei até agora: R$", t.f_negrito, 12, t.suave)
    c.setStrokeColor(t.linha); c.line(f.x0 + 150, x.y - 24, f.x0 + 330, x.y - 24)
    for k in range(10):
        caixa(c, f.x1 - 300 + k * 30, x.y - 32, 26, 16, 5, stroke=t.acentos[k % 6], lw=1.2)
    s = min(f.largura / cols, (topo - f.y0) / rows); r = s * 0.38
    ox = f.x0 + (f.largura - s * cols) / 2
    caixa(c, f.x0, topo - rows * s - 8, f.largura, rows * s + 16, 18, fill=t.tinto(t.acentos[1], 0.14))
    for k in range(n):
        rr, cc = divmod(k, cols); cx = ox + cc * s + s / 2; cy = topo - rr * s - s / 2
        c.saveState(); c.setStrokeColor(t.acentos[k % 6] if not t.escuro else t.suave); c.setLineWidth(1.3)
        c.circle(cx, cy, r, fill=0, stroke=1); c.restoreState()
        if x.p.valor_inicial:
            v = (k + 1) * x.p.valor_inicial; rot = f"{v:,}".replace(",", ".")
            tam = max(9, min(12, r * 0.55)); tam = min(tam, (r * 1.7) / max(1, c.stringWidth(rot, t.f_negrito, 1)))
            txt(c, cx, cy + 1, rot, t.f_negrito, max(9, tam), t.tinta, "center")
            txt(c, cx, cy - r * 0.55, f"sem {k + 1}" if n == 52 else str(k + 1), t.f_texto, 9, t.suave, "center")
        else:
            txt(c, cx, cy - 4, str(k + 1), t.f_negrito, max(9, min(13, r * 0.6)), t.suave, "center")
    sobra = topo - rows * s - 16
    if sobra - f.y0 > 120:
        x.P.bloco(c, f.x0, f.y0, f.largura, sobra - f.y0, "Para que estou guardando", t.acentos[2], "linhas", 28)


# ===================================================================== estudos
class PContagem(Params):
    evento: Medio = "o grande dia"
    data: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    dias: int = Field(30, ge=7, le=100)
    mes: Optional[int] = Field(None, ge=1, le=12, description="mês do evento quando a cliente disse só o mês (sem o dia)")

    @field_validator("data")
    @classmethod
    def _data(cls, v):
        if v: datetime.date.fromisoformat(v)
        return v


def _sem_acento(s):
    import unicodedata
    return unicodedata.normalize("NFKD", str(s).lower()).encode("ascii", "ignore").decode()


PROVAS = ("prova", "concurso", "vestibular", "enem", "oab", "exame", "simulado", "residencia", "teste")


def _sub_contagem(x):
    if x.p.data:
        d = datetime.date.fromisoformat(x.p.data); return f"{x.p.evento} · {d.day:02d}/{d.month:02d}/{d.year}"
    # sem data: campo para ela preencher, nunca vazio sem explicação (com o mês, se ela disse)
    rotulo = "data da prova" if any(w in _sem_acento(x.p.evento) for w in PROVAS) else "data"
    if x.p.mes:
        ano = next((a for a, m in x.P.meses if m == x.p.mes), x.P.meses[0][0])
        return f"{x.p.evento} · {rotulo}: ____/{x.p.mes:02d}/{ano}"
    return f"{x.p.evento} · {rotulo}: ____/____/______"


@bloco("contagem_regressiva", "Contagem", "contagem regressiva para uma data (prova, viagem, formatura)", PContagem,
       titulo="Contagem regressiva", sub=_sub_contagem)
def contagem_regressiva(x):
    c, t, f, P = x.c, x.t, x.f, x.P; n = x.p.dias
    cols = 10 if (n > 40 or f.em_pe) else 8; rows = math.ceil(n / cols)
    larg = f.largura - (0 if f.em_pe else 266)
    sw = larg / cols; sh = min(sw * 1.1, (x.y - f.y0 - (220 if f.em_pe else 0)) / rows)
    for k in range(n):
        rr, cc = divmod(k, cols); cx = f.x0 + cc * sw; cy = x.y - (rr + 1) * sh
        cor = t.acentos[k % 6]
        caixa(c, cx + 3, cy + 3, sw - 6, sh - 6, 10, fill=t.tinto(cor, 0.3), stroke=cor, lw=1.2)
        txt(c, cx + sw / 2, cy + sh / 2 - 6, str(n - k), t.f_titulo, max(10, min(22, sh * 0.32)), t.tinta, "center")
    if f.em_pe:
        fundo = x.y - rows * sh - 16
        P.bloco(c, f.x0, f.y0, f.largura - 190, fundo - f.y0, "O que preparar", t.acentos[1], "checks", 28)
        selo(c, f.x1 - 88, f.y0 + (fundo - f.y0) / 2, min(80, (fundo - f.y0) / 2 - 8), t, "você consegue", i=x.i)
    else:
        P.bloco(c, f.x0 + larg + 16, f.y0 + 196, 250, x.y - f.y0 - 196, "O que preparar", t.acentos[1], "checks", 28)
        selo(c, f.x0 + larg + 141, f.y0 + 92, 80, t, "você consegue", i=x.i)


class Materia(Params):
    nome: Curto
    topicos: List[Medio] = Field(default_factory=list, max_length=25)
    sugeridos: bool = Field(False, description="true quando a cliente não informou os tópicos e eles foram sugeridos "
                            "(os mais cobrados da matéria): a página marca como sugestão e deixa linhas livres")


class PEdital(Params):
    materias: List[Materia] = Field(min_length=1, max_length=30)


def _sub_edital(x):
    """o nome da matéria sempre aparece: no título ({materia}) ou, se o título for outro, no subtítulo"""
    m = x.p.materias[x.i // 2]
    nome = "" if m.nome in (getattr(x, "titulo", "") or "") else f"{m.nome} · "
    if x.i % 2: return f"{nome}mais tópicos"
    return f"{nome}{'' if nome else 'matéria '}{x.i // 2 + 1} de {x.n // 2}" + (" · tópicos sugeridos" if m.sugeridos and m.topicos else "")


# cada matéria: a página dos tópicos e, logo depois, uma página de tópicos em branco (no GoodNotes dá pra duplicar)
@bloco("edital", "Edital", "edital verticalizado: uma página por matéria, com os tópicos para marcar teoria, questões e revisão "
       "(cada matéria ganha também uma página de tópicos em branco)",
       PEdital, titulo="{materia}", paginas=lambda p: 2 * len(p.materias),
       sub=lambda x: _sub_edital(x))
def edital(x):
    mat = x.p.materias[x.i // 2]; f = x.f; t = x.t
    cols = [("Tópico", 0.44), ("Teoria", 0.14), ("Questões", 0.14), ("Revisão 1", 0.14), ("Revisão 2", 0.14)]
    if x.i % 2:   # página extra: a mesma tabela, só com linhas
        x.P.tabela(x.c, f.x0, x.y, f.largura, cols, 14 if not f.em_pe else 22, checks=[1, 2, 3, 4], ybase=f.y0,
                   cor_cab=x.P.cor_materia(mat.nome))
        return
    sug = mat.sugeridos and mat.topicos
    n = max(len(mat.topicos) + (4 if sug else 0), 14 if not f.em_pe else 22)
    x.P.tabela(x.c, f.x0, x.y, f.largura, cols, n, checks=[1, 2, 3, 4], valores={k: [v] for k, v in enumerate(mat.topicos)},
               ybase=f.y0 + (22 if sug else 0), cor_valores=t.suave if sug else None, cor_cab=x.P.cor_materia(mat.nome))
    if sug:  # deixa claro que é sugestão: a cliente confere no edital dela e risca ou troca
        txt(x.c, f.x0 + 4, f.y0 + 4, cortar(x.c, "Sugestão da Plannita com os tópicos mais cobrados. Confira no seu edital: risque, troque "
            "ou escreva os seus nas linhas livres.", t.f_texto, 9.5, f.largura - 8), t.f_texto, 9.5, t.suave)


def _horas(v): return f"{v:g}".replace(".", ",")   # 1,5 e não 1.5


class MateriaCiclo(Params):
    nome: Curto
    horas: float = Field(1, ge=0.5, le=12)


class PCiclo(Params):
    materias: List[MateriaCiclo] = Field(min_length=1, max_length=16)


@bloco("ciclo_estudos", "Ciclo", "ciclo de estudos: cada matéria com suas horas; pinte uma bolinha por hora estudada", PCiclo,
       titulo="Ciclo de estudos", sub=lambda x: f"{_horas(sum(m.horas for m in x.p.materias))} horas por volta")
def ciclo_estudos(x):
    c, t, f, P = x.c, x.t, x.f, x.P; mats = x.p.materias; n = len(mats)
    tw = f.largura if f.em_pe else f.largura - 266; base = f.y0 + 226 if f.em_pe else f.y0
    rh = max(36, min(62, (x.y - 30 - base) / n))           # poucas matérias: linhas mais altas
    fim = x.y - 30 - n * rh
    if fim - base < 130: rh = (x.y - 30 - base) / n; fim = base   # sobra pouco: a tabela desce até o fim
    P.tabela(c, f.x0, x.y, tw, [("Matéria", 0.34), ("Horas", 0.12), ("Uma bolinha por hora", 0.54)], n, rh=rh,
             valores={k: [m.nome, f"{_horas(m.horas)} h"] for k, m in enumerate(mats)},
             cores_linhas={k: P.cor_materia(m.nome) for k, m in enumerate(mats)})
    for k, m in enumerate(mats):
        yy = x.y - 30 - (k + 1) * rh + rh / 2; nb = math.ceil(m.horas)   # uma por hora; meia hora arredonda para cima
        r = min(8, rh * 0.2); _bolinhas(x, f.x0 + tw * 0.46 + 16, yy, nb, r, min(r * 3.2, tw * 0.5 / max(nb, 1)), P.cor_materia(m.nome))
    if fim > base:   # sobrou espaço: dois cartões que completam o ciclo
        w2 = (tw - 14) / 2; h2 = fim - 16 - base
        P.bloco(c, f.x0, base, w2, h2, "Metas desta volta", t.acentos[3], "checks", 30)
        P.bloco(c, f.x0 + w2 + 14, base, w2, h2, "Como foi a volta", t.acentos[4], "linhas", 28)
    if f.em_pe:
        cw = f.largura - (0 if t.limpo else 190)
        topo = _cartao(x, f.x0, f.y0, cw, 212, "Voltas completas", 2)
        for k in range(20):
            rr, cc = divmod(k, 5); cx = f.x0 + 18 + cc * (cw - 30) / 5
            check(c, cx, topo - 34 - rr * 42, 14, t.suave, 1, 4); txt(c, cx + 20, topo - 31 - rr * 42, f"volta {k + 1}", t.f_negrito, 10, t.tinta)
        selo(c, f.x1 - 88, f.y0 + 106, 80, t, "foco no ciclo", i=x.i)
    else:
        sx = f.x0 + tw + 16
        topo = _cartao(x, sx, f.y0, 250, x.y - f.y0, "Voltas completas", 2)
        linhas_ = int((topo - f.y0 - 20) / 30) if t.limpo else min(10, int((topo - f.y0 - 190) / 30))
        for k in range(linhas_ * 2):
            rr, cc = divmod(k, 2); cx = sx + 20 + cc * 115
            check(c, cx, topo - 30 - rr * 30, 14, t.suave, 1, 4); txt(c, cx + 22, topo - 27 - rr * 30, f"volta {k + 1}", t.f_negrito, 10.5, t.tinta)
        selo(c, sx + 125, f.y0 + 92, 76, t, "foco no ciclo", i=x.i)


@bloco("caderno_erros", "Erros", "caderno de erros (sóbrio, preto e branco): a questão, onde errei, o jeito certo, por que errei e as revisões",
       titulo="Caderno de erros",
       sub=lambda x: f"página {x.i + 1}" if x.n > 1 else "errar faz parte; revisar é o segredo", max_qtd=30)
def caderno_erros(x):
    """sóbrio de propósito: preto e branco, com um único destaque de cor (a faixa do número do erro)"""
    c, t, f, P = x.c, x.t, x.f, x.P
    destaque = t.acentos[0]; fundo = t.papel if not t.escuro else t.caixa; risco = P.pauta(fundo)
    cols, rows = (2, 2) if not f.em_pe else (1, 3); gx = gy = 16
    w = (f.largura - gx * (cols - 1)) / cols; h = (x.y - f.y0 - gy * (rows - 1)) / rows
    for k in range(cols * rows):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (w + gx); yy = x.y - (r + 1) * h - r * gy
        n = x.i * cols * rows + k + 1
        caixa(c, cx, yy, w, h, 10, fill=fundo, stroke=t.tinta if not t.escuro else t.suave, lw=0.9)
        caixa(c, cx + 12, yy + h - 30, 66, 20, 6, fill=destaque)
        txt(c, cx + 45, yy + h - 24, f"Erro {n}", t.f_negrito, 10.5, t.txt_acento, "center")
        txt(c, cx + w - 12, yy + h - 24, "data ___/___", t.f_texto, 9.5, t.suave, "right")
        topo = yy + h - 34
        y2 = _campos(x, cx + 14, topo + 2, w - 28, ["Matéria e assunto", "Onde errei", "O certo é"], min(34, (h - 130) / 4.2), 10.5)
        txt(c, cx + 14, y2 - 24, "Por que errei:", t.f_negrito, 10, t.suave)
        ox = cx + 14 + c.stringWidth("Por que errei:", t.f_negrito, 10) + 12
        for j, mot in enumerate(["distração", "não sabia", "interpretei mal", "faltou tempo"]):
            if ox + 24 + c.stringWidth(mot, t.f_texto, 10) > cx + w - 10: break
            check(c, ox, y2 - 26, 11, t.suave, 0.9, 3); txt(c, ox + 15, y2 - 24, mot, t.f_texto, 10, t.tinta)
            ox += 30 + c.stringWidth(mot, t.f_texto, 10)
        ry = yy + 16
        txt(c, cx + 14, ry, "Revisei:", t.f_negrito, 10, t.suave)
        for j, rv in enumerate(["1ª vez", "2ª vez", "3ª vez"]):
            bx = cx + 80 + j * 78; check(c, bx, ry - 2, 11, t.suave, 0.9, 3); txt(c, bx + 15, ry, rv, t.f_texto, 10, t.tinta)
        if y2 - 40 - (ry + 18) > 30:
            txt(c, cx + 14, y2 - 52, "Anotação", t.f_negrito, 10, t.suave)
            linhas(c, cx + 14, ry + 14, y2 - 56, w - 28, 24, risco)


class PRevisao(Params):
    intervalos: List[Curto] = Field(default_factory=lambda: ["1 dia", "7 dias", "30 dias"], min_length=1, max_length=5)


@bloco("revisao_espacada", "Revisão", "revisão espaçada: o conteúdo, quando estudou e as revisões para marcar", PRevisao,
       titulo="Revisão espaçada", sub=lambda x: f"página {x.i + 1}" if x.n > 1 else None, max_qtd=30)
def revisao_espacada(x):
    f = x.f; iv = list(x.p.intervalos); resto = 0.6 / len(iv)
    cols = [("Conteúdo", 0.28), ("Estudei em", 0.12)] + [(f"Revisão {r}", resto) for r in iv]
    x.P.tabela(x.c, f.x0, x.y, f.largura, cols, 16 if not f.em_pe else 26, checks=list(range(2, 2 + len(iv))), ybase=f.y0)


class PLeitura(Params):
    livros: int = Field(12, ge=4, le=24)


@bloco("leitura", "Leitura", "estante de leitura: título, autora, nota e data em que terminou", PLeitura, titulo="Minhas leituras")
def leitura(x):
    c, t, f = x.c, x.t, x.f; n = x.p.livros
    cols = _cols(x, 4, 3) if n > 6 else (min(n, 4) if not x.f.em_pe else 3); rows = math.ceil(n / cols); gx = gy = 14
    w = (f.largura - gx * (cols - 1)) / cols; h = (x.y - f.y0 - gy * (rows - 1)) / rows
    for k in range(n):
        r, cc = divmod(k, cols); cx = f.x0 + cc * (w + gx); yy = x.y - (r + 1) * h - r * gy
        caixa(c, cx, yy, w, h, 12, fill=t.caixa, stroke=t.linha, lw=0.8)
        caixa(c, cx, yy, 12, h, 6, fill=t.acentos[k % 6])
        gap = min(30, (h - 30) / 4)
        y2 = _campos(x, cx + 24, yy + h - 6, w - 36, ["Livro", "Autor(a)"], gap, 10)
        for j in range(5): estrela(c, cx + 34 + j * 20, y2 - gap * 0.7, 7, t.linha if not t.escuro else t.suave)
        if y2 - gap * 1.6 - (yy + 30) > 50:
            txt(c, cx + 24, y2 - gap * 1.6, "O que achei", t.f_negrito, 9.5, t.suave)
            linhas(c, cx + 24, yy + 30, y2 - gap * 1.6 - 6, w - 36, 22, t.linha)
        txt(c, cx + 24, yy + 10, "terminei em ___/___", t.f_texto, 9.5, t.suave)


# ===================================================================== pessoas, pets, rotina, saúde neutra
CAMPOS_FICHA = {
    "pet": ["Nome", "Espécie e raça", "Aniversário", "Cor e jeitinho", "Comida favorita", "Vacinas", "Veterinário(a)", "Cuidados"],
    "pessoa": ["Nome", "Aniversário", "Cor favorita", "Comida favorita", "Música do momento", "Um sonho", "Frase que me define"],
    "livre": ["Nome", "Data", "Detalhes", "Observações"],
}


class PFicha(Params):
    tipo: Literal["pet", "pessoa", "livre"] = "pessoa"
    campos: List[Curto] = Field(default_factory=list, max_length=12)
    valores: List[Resposta] = Field(default_factory=list, max_length=12, description="respostas já escritas, na ordem dos campos")
    foto: bool = True


@bloco("ficha", "Ficha", "ficha com campos (do pet, sobre mim ou livre) e um espaço 'cole aqui sua foto'", PFicha,
       titulo="Sobre mim", max_qtd=10)
def ficha(x):
    c, t, f, P = x.c, x.t, x.f, x.P
    campos = list(x.p.campos) or CAMPOS_FICHA[x.p.tipo]
    if x.p.foto:
        if f.em_pe: fx, fy, fw, fh = f.x0, x.y - 300, 270, 290
        else: fx, fy, fw, fh = f.x0, x.y - 330, 300, 320
        caixa(c, fx, fy, fw, fh, 18, fill=t.caixa, stroke=t.suave, lw=1.2, dash=(6, 5))
        t.ornar(c, fx + fw / 2, fy + fh / 2 + 22, 22, x.i)
        txt(c, fx + fw / 2, fy + fh / 2 - 22, "cole aqui sua foto", t.f_negrito, 12, t.suave, "center")
    topo = x.y; cx = f.x0 + ((290 if f.em_pe else 320) if x.p.foto else 0); w = f.x1 - cx
    gap = min(40 if not f.em_pe else 36, (topo - f.y0 - 140) / max(1, len(campos)))
    y2 = _campos(x, cx, topo + 6, w, campos, gap, 11.5, list(x.p.valores))
    if x.p.foto: y2 = min(y2, x.y - (316 if f.em_pe else 346))
    if y2 - f.y0 > 90: P.bloco(c, f.x0, f.y0, f.largura, y2 - 16 - f.y0, "Anotações", t.acentos[2], "linhas", 26)


class PEscala(Params):
    regime: Literal["12x36", "24x48", "12x60", "6x1", "livre"] = "12x36"
    colunas: List[Curto] = Field(default_factory=lambda: ["Data", "Local", "Horário", "Feito"], min_length=2, max_length=6)


@bloco("escala_plantoes", "Plantões", "escala de plantões do mês (12x36, 24x48...), com horas e trocas", PEscala,
       titulo="Plantões de {mes}", repetir=("mensal", ""), sub=lambda x: f"escala {x.p.regime}" if x.p.regime != "livre" else None)
def escala_plantoes(x):
    c, t, f, P = x.c, x.t, x.f, x.P; cols = list(x.p.colunas)
    n = {"12x36": 16, "24x48": 11, "12x60": 11, "6x1": 26, "livre": 16}[x.p.regime]
    fr = [0.2] + [0.8 / (len(cols) - 1)] * (len(cols) - 1)
    tw = f.largura if f.em_pe else f.largura - 266; base = f.y0 + 220 if f.em_pe else f.y0
    P.tabela(c, f.x0, x.y, tw, list(zip(cols, fr)), n, checks=[k for k, nm in enumerate(cols) if _e_check(nm)], ybase=base)
    if f.em_pe:
        w2 = (f.largura - 16) / 2
        topo = _cartao(x, f.x0, f.y0, w2, 206, "Horas no mês", 3); _campos(x, f.x0 + 14, topo, w2 - 28, ["Plantões", "Horas", "Extras"], 40)
        P.bloco(c, f.x0 + w2 + 16, f.y0, w2, 206, "Trocas e folgas", t.acentos[4], "linhas", 26)
    else:
        h2 = (x.y - f.y0 - 12) / 2
        topo = _cartao(x, f.x0 + tw + 16, f.y0 + h2 + 12, 250, h2, "Horas no mês", 3)
        _campos(x, f.x0 + tw + 30, topo, 222, ["Plantões", "Horas", "Extras"], 40)
        P.bloco(c, f.x0 + tw + 16, f.y0, 250, h2, "Trocas e folgas", t.acentos[4], "linhas", 26)


class PTreino(Params):
    treinos: List[Curto] = Field(default_factory=lambda: ["Treino A", "Treino B"], min_length=1, max_length=4)
    colunas: List[Curto] = Field(default_factory=lambda: ["Exercício", "Séries", "Repetições", "Carga", "Feito"], min_length=2, max_length=6)


@bloco("treino", "Treino", "fichas de treino: exercícios, séries, repetições e carga (nada de peso do corpo ou calorias)",
       PTreino, titulo="Meus treinos", max_qtd=12)
def treino(x):
    c, t, f, P = x.c, x.t, x.f, x.P; trs = list(x.p.treinos); cols = list(x.p.colunas)
    fr = [0.34] + [0.66 / (len(cols) - 1)] * (len(cols) - 1)
    h = (x.y - f.y0 - 16 * (len(trs) - 1)) / len(trs)
    for k, tr in enumerate(trs):
        topo = x.y - k * (h + 16)
        txt(c, f.x0, topo - 16, tr, t.f_negrito, 13, t.tinta)
        n = max(3, int((h - 30 - 30) / 26))
        P.tabela(c, f.x0, topo - 26, f.largura, list(zip(cols, fr)), n, rh=26, checks=[j for j, nm in enumerate(cols) if _e_check(nm)])


class PRemedios(Params):
    linhas: int = Field(8, ge=3, le=12, description="quantas linhas em branco")


@bloco("controle_remedios", "Remédios", "controle de remédios SÓ com campos em branco (nome, horário, check da semana) "
       "que ela preenche à mão; nunca escreva nome de remédio, dose, doença ou orientação", PRemedios,
       titulo="Controle de remédios", sub=lambda x: "semana ____/____", max_qtd=12)
def controle_remedios(x):
    # tudo em branco de propósito: o planner não traz remédio, dose nem orientação de saúde
    c, t, f, P = x.c, x.t, x.f, x.P
    dias = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
    cols = [("Nome", 0.27), ("Horário", 0.15)] + [(d, 0.58 / 7) for d in dias]
    base = f.y0 + (200 if f.em_pe else 150)
    P.tabela(c, f.x0, x.y, f.largura, cols, x.p.linhas, checks=list(range(2, 9)), ybase=base)
    P.bloco(c, f.x0, f.y0, f.largura, base - f.y0 - 16, "Anotações e consultas", t.acentos[3], "linhas", 26)


class PRotina(Params):
    periodos: List[Curto] = Field(default_factory=lambda: ["Manhã", "Tarde", "Noite"], min_length=1, max_length=4)
    lembretes: List[Medio] = Field(default_factory=list, max_length=10)


@bloco("rotina", "Rotina", "rotina do dia por período e lembretes (página neutra, boa para quem cita saúde)", PRotina,
       titulo="Minha rotina", sub=lambda x: "data: ____/____", max_qtd=60)
def rotina(x):
    c, t, f, P = x.c, x.t, x.f, x.P; per = list(x.p.periodos); lem = list(x.p.lembretes)
    base = f.y0 + (240 if f.em_pe else 210)
    if f.em_pe:
        h = (x.y - base - 12 * (len(per) - 1)) / len(per)
        for k, pr in enumerate(per): P.bloco(c, f.x0, x.y - (k + 1) * h - k * 12, f.largura, h, pr, t.acentos[k % 6], "checks", 28)
    else:
        w = (f.largura - 14 * (len(per) - 1)) / len(per)
        for k, pr in enumerate(per): P.bloco(c, f.x0 + k * (w + 14), base + 14, w, x.y - base - 14, pr, t.acentos[k % 6], "checks", 28)
    topo = _cartao(x, f.x0, f.y0, f.largura, base - f.y0 - (14 if f.em_pe else 0), "Lembretes", 4)
    _checks(x, f.x0 + 14, topo, f.largura - 28, f.y0, lem, 30)
