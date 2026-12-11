"""Páginas específicas de cada nicho. Cada função `montar_<nicho>(L)` registra seções e páginas no Livro."""
import datetime, math
from .base import *
from .livro import X0, X1, Y0, Y1, DIAS


def _comuns_inicio(L, titulo, sub):
    L.add("capa", lambda c: L.pg_capa(c, titulo, sub))
    L.add("indice", L.pg_indice)
    L.add("ano", L.pg_ano)


def _comuns_fim(L, caixas_mes, caixas_semana):
    for i in range(12): L.add(f"m{i}", lambda c, i=i: L.pg_mes(c, i, caixas_mes))
    if L.d["incluir_semanas"]:
        for i in range(len(L.semanas)): L.add(f"sem{i}", lambda c, i=i: L.pg_semana(c, i, caixas_semana))
    n = L.d["paginas_anotacoes"]
    if n:
        L.secao("Notas", "notas0", "páginas pontilhadas livres")
        for k in range(n): L.add(f"notas{k}", lambda c, k=k: L.pg_notas(c, k, "notas0"))


def _data_br(s):
    try:
        d = datetime.date.fromisoformat(s); return d, f"{d.day:02d}/{d.month:02d}/{d.year}"
    except Exception:
        return None, s or ""


# ======================================================================= FACULDADE
def montar_faculdade(L):
    d, t = L.d, L.t
    mats = d["materias"]
    sub = " · ".join(x for x in [d.get("curso", ""), d.get("semestre", "")] if x) or "planner de estudos"
    _comuns_inicio(L, f"Planner de estudos {d['ano']}", sub)
    for s in [("Matérias", "materias", "suas matérias com professor e avaliações"), ("Horário", "horario", "grade de aulas da semana"),
              ("Provas", "provas", "provas e trabalhos com nota"), ("Revisão", "revisao", "revisão espaçada de 1, 7 e 30 dias"),
              ("Estudo", "estudo0", "sessão de estudo com pomodoro")]:
        L.secao(*s)

    def pg_materias(c):
        L.moldura(c, "materias"); y = L.titulo(c, "Minhas matérias", sub)
        n = len(mats); cols = 4 if n > 6 else 3; rows = (n + cols - 1) // cols
        gx, gy = 14, 14; bw = (X1 - X0 - gx * (cols - 1)) / cols; bh = (y - Y0 - gy * (rows - 1)) / rows
        campos = ["Professor(a)", "Sala / horário", "Avaliações", "Média alvo"]
        for i, m in enumerate(mats):
            r, cc = divmod(i, cols); x = X0 + cc * (bw + gx); yy = y - (r + 1) * bh - r * gy; cor = t.acentos[i % 6]
            caixa(c, x, yy, bw, bh, 14, fill=t.caixa, stroke=None if t.escuro else t.linha, lw=0.8)
            caixa(c, x, yy + bh - 38, bw, 38, 14, fill=cor); c.setFillColor(cor); c.rect(x, yy + bh - 38, bw, 16, fill=1, stroke=0)
            tam = caber(c, m["nome"], t.f_negrito, 14, bw - 24)
            txt(c, x + 12, yy + bh - 25, m["nome"], t.f_negrito, tam, t.txt_acento); link(c, f"mat{i}", x, yy + bh - 38, bw, 38)
            fy = yy + bh - 56; passo = min(34, (bh - 60) / len(campos))
            for k, f in enumerate(campos):
                txt(c, x + 12, fy, f, t.f_texto, 9, t.suave)
                if f == "Professor(a)" and m.get("professor"): txt(c, x + 90, fy, cortar(c, m["professor"], t.f_negrito, 10, bw - 100), t.f_negrito, 10, t.tinta)
                c.setStrokeColor(t.linha); c.setLineWidth(0.6); c.line(x + 12, fy - 10, x + bw - 12, fy - 10); fy -= passo
    L.add("materias", pg_materias)

    def pg_horario(c):
        L.moldura(c, "horario"); y = L.titulo(c, "Horário de aulas")
        dias = DIAS[0][:6]; turno = d.get("turno", "integral")
        horas = {"manha": range(7, 13), "tarde": range(12, 19), "noite": range(18, 23), "integral": range(7, 23)}[turno]
        tw = 64; cw = (X1 - X0 - tw) / len(dias); n = len(horas); rh = (y - 30 - Y0) / n
        for k, dn in enumerate(dias):
            caixa(c, X0 + tw + k * cw + 2, y - 26, cw - 4, 24, 8, fill=t.acentos[k % 6]); txt(c, X0 + tw + k * cw + cw / 2, y - 18, dn, t.f_negrito, 10, t.txt_acento, "center")
        for r, hr in enumerate(horas):
            yy = y - 30 - (r + 1) * rh
            caixa(c, X0, yy + 2, tw - 6, rh - 4, 6, fill=t.caixa); txt(c, X0 + 8, yy + rh / 2 - 4, f"{hr:02d}:00", t.f_negrito, 9.5, t.suave)
            for k in range(len(dias)): caixa(c, X0 + tw + k * cw + 2, yy + 2, cw - 4, rh - 4, 6, stroke=t.linha, lw=0.7)
    L.add("horario", pg_horario)

    def pg_provas(c):
        L.moldura(c, "provas"); y = L.titulo(c, "Provas e trabalhos")
        L.tabela(c, X0, y, X1 - X0, [("Data", .09), ("Matéria", .2), ("Tipo", .12), ("Conteúdo", .37), ("Peso", .07), ("Nota", .08), ("Feito", .07)], 16, checks=(6,), ybase=Y0)
    L.add("provas", pg_provas)

    pag = d["paginas_por_materia"]
    for i, m in enumerate(mats):
        cor = t.acentos[i % 6]

        def pg_mat(c, i=i, m=m, cor=cor):
            L.moldura(c, "materias"); y = L.titulo(c, m["nome"], m.get("professor") and f"prof. {m['professor']}" or None, i)
            caixa(c, X0, Y0, X1 - X0, y - Y0, 18, fill=cor)
            caixa(c, X0 + 10, Y0 + 10, X1 - X0 - 20, y - Y0 - 20, 14, fill=t.caixa)
            tam = caber(c, m["nome"], t.f_titulo, 64, X1 - X0 - 120)
            txt(c, (X0 + X1) / 2, y - 150, m["nome"], t.f_titulo, tam, t.tinta, "center")
            campos = ["Professor(a)", "Horário e sala", "Datas das provas", "Critério de avaliação", "Média alvo"]
            fy = y - 220
            for f in campos:
                txt(c, X0 + 80, fy, f, t.f_negrito, 11, t.suave); c.setStrokeColor(t.linha); c.line(X0 + 250, fy - 2, X1 - 80, fy - 2)
                if f == "Professor(a)" and m.get("professor"): txt(c, X0 + 256, fy + 2, m["professor"], t.f_negrito, 12, t.tinta)
                fy -= 40
            x = X0 + 80
            for k in range(pag):
                rot = f"Anotações {k + 1}"; w = c.stringWidth(rot, t.f_negrito, 12) + 30
                caixa(c, x, Y0 + 34, w, 34, 17, fill=t.botao); txt(c, x + w / 2, Y0 + 46, rot, t.f_negrito, 12, t.botao_txt, "center"); link(c, f"mat{i}n{k}", x, Y0 + 34, w, 34); x += w + 10
        L.add(f"mat{i}", pg_mat)
        for k in range(pag):
            def pg_cornell(c, i=i, m=m, cor=cor, k=k):
                L.moldura(c, "materias"); y = L.titulo(c, m["nome"], f"anotações · {k + 1}", i)
                txt(c, X0, y - 4, "Assunto", t.f_negrito, 10, t.suave); c.setStrokeColor(t.linha); c.line(X0 + 60, y - 6, X1 - 180, y - 6)
                txt(c, X1 - 170, y - 4, "Data", t.f_negrito, 10, t.suave); c.line(X1 - 130, y - 6, X1, y - 6)
                top = y - 18; sumh = 120; lw = 250
                L.bloco(c, X0, Y0 + sumh + 12, lw, top - Y0 - sumh - 12, "Palavras-chave e perguntas", cor)
                L.bloco(c, X0 + lw + 12, Y0 + sumh + 12, X1 - X0 - lw - 12, top - Y0 - sumh - 12, "Anotações da aula", clarear(cor, 0.35))
                L.bloco(c, X0, Y0, X1 - X0, sumh, "Resumo", t.acentos[(i + 3) % 6])
            L.add(f"mat{i}n{k}", pg_cornell)

    def pg_revisao(c):
        L.moldura(c, "revisao"); y = L.titulo(c, "Revisão espaçada", "estude, revise depois de 1, 7 e 30 dias")
        L.tabela(c, X0, y, X1 - X0, [("Data", .09), ("Matéria", .17), ("Conteúdo", .34), ("1 dia", .08), ("7 dias", .08), ("30 dias", .08), ("Domínio", .16)], 16, checks=(3, 4, 5), circulos=(6,), ybase=Y0)
    L.add("revisao", pg_revisao)
    for k in range(2):
        L.add(f"estudo{k}", lambda c, k=k: _pg_sessao(L, c, "estudo0", k))
    _comuns_fim(L, [("Provas e entregas", "checks"), ("Foco do mês", "linhas"), ("Notas", "linhas")], [("Entregas da semana", "checks"), ("Revisar", "checks"), ("Notas", "linhas")])


def _pg_sessao(L, c, chave, k):
    t = L.t; L.moldura(c, chave); y = L.titulo(c, "Sessão de estudo", f"página {k + 1}", k)
    cw = (X1 - X0 - 32) / 3
    top = L.bloco(c, X0, y - 160, cw, 160, "Planejamento", t.acentos[0], "vazio")
    for j, f in enumerate(["Data", "Matéria", "Assunto", "Objetivo"]):
        yy = top - 26 - j * 30; txt(c, X0 + 12, yy, f, t.f_negrito, 10, t.suave); c.setStrokeColor(t.linha); c.line(X0 + 80, yy - 2, X0 + cw - 12, yy - 2)
    L.bloco(c, X0, Y0, cw, y - 176 - Y0, "Pomodoros (25 + 5)", t.acentos[1], "vazio")
    bh = y - 176 - Y0
    for j in range(8):
        r, cc = divmod(j, 2); cx = X0 + cw / 4 + cc * cw / 2; cy = Y0 + bh - 70 - r * ((bh - 60) / 4)
        c.saveState(); c.setStrokeColor(t.suave); c.setLineWidth(1.2); c.circle(cx, cy, 22, fill=0, stroke=1); c.restoreState()
        txt(c, cx, cy - 4, f"{j + 1}º", t.f_negrito, 11, t.suave, "center")
    L.bloco(c, X0 + cw + 16, Y0, cw, y - Y0, "O que eu estudei", t.acentos[2])
    h2 = (y - Y0 - 16) / 2
    L.bloco(c, X0 + 2 * (cw + 16), y - h2, cw, h2, "Dúvidas", t.acentos[3])
    L.bloco(c, X0 + 2 * (cw + 16), Y0, cw, h2, "Resumo em 3 frases", t.acentos[4])


# ======================================================================= CONCURSO
def montar_concurso(L):
    d, t = L.d, L.t
    mats = d["materias"]
    nome_conc = d.get("concurso") or "Meu concurso"
    _comuns_inicio(L, f"Rumo à aprovação {d['ano']}", nome_conc + (f" · {d['cargo']}" if d.get("cargo") else ""))
    for s in [("Painel", "painel", "concurso, banca, data da prova e contagem"), ("Edital", "edital0", "edital verticalizado com teoria, questões e revisão"),
              ("Ciclo", "ciclo", "ciclo de estudos com horas por matéria"), ("Questões", "q0", "acertos e erros por matéria, mês a mês"),
              ("Erros", "erros0", "caderno de erros com o motivo de cada erro"), ("Simulados", "simulados", "notas dos simulados"), ("Revisão", "revisao", "revisão espaçada")]:
        L.secao(*s)

    def pg_painel(c):
        L.moldura(c, "painel"); y = L.titulo(c, nome_conc, d.get("cargo"))
        data, data_txt = _data_br(d.get("data_prova", ""))
        infos = [("Concurso", nome_conc), ("Cargo", d.get("cargo", "")), ("Banca", d.get("banca", "")), ("Data da prova", data_txt)]
        cw = (X1 - X0 - 3 * 14) / 4
        for k, (rot, val) in enumerate(infos):
            x = X0 + k * (cw + 14)
            caixa(c, x, y - 90, cw, 90, 16, fill=t.acentos[k % 6])
            txt(c, x + 16, y - 30, rot.upper(), t.f_negrito, 10, t.txt_acento)
            tam = caber(c, val or "—", t.f_titulo, 24, cw - 32); txt(c, x + 16, y - 66, val or "—", t.f_titulo, tam, t.txt_acento)
        yy = y - 120
        if data:
            ini = datetime.date(*L.meses[0], 1); semanas = max(0, (data - ini).days // 7)
            txt(c, X0, yy, f"{semanas} semanas entre o início do planner e a prova: risque uma por semana", t.f_negrito, 12, t.tinta); yy -= 24
            n = min(semanas, 60); por_linha = 30; s = (X1 - X0) / por_linha
            for k in range(n):
                r, cc = divmod(k, por_linha)
                check(c, X0 + cc * s, yy - 18 - r * (s + 6), s - 8, t.suave, 1, 4)
                txt(c, X0 + cc * s + (s - 8) / 2, yy - 13 - r * (s + 6), str(k + 1), t.f_texto, 7.5, t.suave, "center")
            yy -= 30 + ((n - 1) // por_linha + 1) * (s + 6)
        hw = (X1 - X0 - 16) / 2; h = yy - Y0
        L.bloco(c, X0, Y0, hw, h, "Por que eu quero passar", t.acentos[4])
        L.bloco(c, X0 + hw + 16, Y0, hw, h, "Minha estratégia até a prova", t.acentos[5])
    L.add("painel", pg_painel)

    # edital verticalizado, paginado
    linhas_ed = []
    for i, m in enumerate(mats):
        linhas_ed.append(("M", i, m))
        tops = m.get("topicos") or [""] * 8
        for tp in tops: linhas_ed.append(("T", i, tp))
    POR = 17; paginas = [linhas_ed[k:k + POR] for k in range(0, len(linhas_ed), POR)] or [[]]
    for p, bloco_ in enumerate(paginas):
        def pg_edital(c, p=p, bloco_=bloco_):
            L.moldura(c, "edital0"); y = L.titulo(c, "Edital verticalizado", f"página {p + 1} de {len(paginas)}")
            cols = [("Tópico", .58), ("Teoria", .1), ("Questões", .1), ("Revisão", .1), ("Domínio", .12)]
            xx = X0; w = X1 - X0
            for k, (tit, fr) in enumerate(cols):
                caixa(c, xx + 1, y - 26, w * fr - 2, 26, 8, fill=t.botao if k == 0 else t.caixa); txt(c, xx + 10, y - 17, tit, t.f_negrito, 10, t.botao_txt if k == 0 else t.tinta); xx += w * fr
            rh = (y - 30 - Y0) / POR; yy = y - 30
            for tipo, i, val in bloco_:
                yy -= rh
                if tipo == "M":
                    m = val; caixa(c, X0, yy + 2, w, rh - 4, 8, fill=t.acentos[i % 6])
                    peso = f"  ·  peso {m['peso']:g}" if m.get("peso") else ""
                    txt(c, X0 + 12, yy + rh / 2 - 4, cortar(c, m["nome"].upper() + peso, t.f_negrito, 11, w - 24), t.f_negrito, 11, t.txt_acento)
                else:
                    if val: txt(c, X0 + 12, yy + rh / 2 - 4, cortar(c, val, t.f_texto, 11, w * .58 - 20), t.f_texto, 11, t.tinta)
                    x2 = X0 + w * .58
                    for k in range(3): check(c, x2 + w * .1 * k + w * .05 - 6, yy + rh / 2 - 6, 12, t.suave, 0.9, 3)
                    for j in range(5):
                        c.saveState(); c.setStrokeColor(t.suave); c.setLineWidth(0.8); c.circle(x2 + w * .3 + 12 + j * 16, yy + rh / 2, 5, fill=0, stroke=1); c.restoreState()
                    c.setStrokeColor(t.linha); c.setLineWidth(0.6); c.line(X0, yy, X1, yy)
        L.add(f"edital{p}", pg_edital)

    def pg_ciclo(c):
        L.moldura(c, "ciclo"); y = L.titulo(c, "Ciclo de estudos")
        horas = float(d["horas_por_dia"]) * int(d["dias_estudo_semana"]); pesos = [float(m.get("peso") or 1) for m in mats]; tot = sum(pesos) or 1
        dist = [round(horas * p / tot * 2) / 2 for p in pesos]
        txt(c, X0, y - 2, f"{horas:g} h por semana ({float(d['horas_por_dia']):g} h × {int(d['dias_estudo_semana'])} dias), divididas pelo peso de cada matéria. Pinte um círculo a cada 30 min estudados.", t.f_texto, 11.5, t.suave)
        y -= 20
        vals = {r: [m["nome"], f"{pesos[r]:g}", f"{dist[r]:g} h"] for r, m in enumerate(mats)}
        n = max(len(mats), 8); rh = min(46, (y - 30 - Y0) / n)
        L.tabela(c, X0, y, X1 - X0, [("Matéria", .3), ("Peso", .08), ("Horas/semana", .12), ("Blocos de 30 min", .5)], n, rh, valores=vals)
        for r in range(len(mats)):
            yy = y - 30 - (r + 1) * rh; blocos = int(dist[r] * 2); xb = X0 + (X1 - X0) * .5 + 12
            esp = min(18, ((X1 - X0) * .5 - 24) / max(1, blocos))
            for b in range(blocos):
                c.saveState(); c.setStrokeColor(t.acentos[r % 6] if not t.escuro else t.suave); c.setLineWidth(1.4); c.circle(xb + b * esp + 6, yy + rh / 2, min(6, esp / 2 - 1), fill=0, stroke=1); c.restoreState()
    L.add("ciclo", pg_ciclo)

    for i, (ano, mes) in enumerate(L.meses):
        def pg_q(c, i=i, mes=mes, ano=ano):
            L.moldura(c, "q0", i); y = L.titulo(c, f"Questões de {MESES[mes - 1].lower()}", "acertos / feitas por semana", i)
            cols = [("Matéria", .25)] + [(f"Semana {k}", .12) for k in range(1, 6)] + [("% do mês", .15)]
            vals = {r: [m["nome"]] for r, m in enumerate(mats)}
            n = max(len(mats), 10)
            L.tabela(c, X0, y, X1 - X0, cols, n, valores=vals, ybase=Y0 + 10)
        L.add(f"q{i}", pg_q)

    for k in range(d["paginas_erros"]):
        L.add(f"erros{k}", lambda c, k=k: _pg_erros(L, c, k))

    def pg_sim(c):
        L.moldura(c, "simulados"); y = L.titulo(c, "Simulados")
        L.tabela(c, X0, y, X1 - X0, [("Data", .1), ("Simulado / banca", .28), ("Acertos", .1), ("Total", .1), ("%", .08), ("Matéria mais fraca", .22), ("Revisado", .12)], 16, checks=(6,), ybase=Y0)
    L.add("simulados", pg_sim)

    def pg_rev(c):
        L.moldura(c, "revisao"); y = L.titulo(c, "Revisão espaçada", "24 horas, 7 dias e 30 dias")
        L.tabela(c, X0, y, X1 - X0, [("Data", .09), ("Matéria", .18), ("Assunto", .33), ("24 h", .08), ("7 dias", .08), ("30 dias", .08), ("Domínio", .16)], 16, checks=(3, 4, 5), circulos=(6,), ybase=Y0)
    L.add("revisao", pg_rev)
    _comuns_fim(L, [("Meta de questões do mês", "linhas"), ("Matérias do ciclo", "checks"), ("Notas", "linhas")], [("Metas da semana", "checks"), ("Revisões", "checks"), ("Questões feitas", "linhas")])


MOTIVOS = ["não sabia", "confundi", "pegadinha", "li errado", "chutei"]


def _pg_erros(L, c, k):
    t = L.t; L.moldura(c, "erros0"); y = L.titulo(c, "Caderno de erros", f"página {k + 1}", k)
    cw = (X1 - X0 - 16) / 2; bh = (y - Y0 - 2 * 12) / 3
    for b in range(6):
        cc, r = divmod(b, 3); x = X0 + cc * (cw + 16); top = y - r * (bh + 12); n = k * 6 + b + 1
        caixa(c, x, top - bh, cw, bh, 12, fill=t.caixa, stroke=None if t.escuro else t.linha, lw=0.8)
        txt(c, x + 12, top - 20, f"#{n:02d}", t.f_negrito, 11, t.marca)
        for rot, fx in [("Data", .12), ("Matéria / assunto", .3), ("Banca · questão", .66)]: txt(c, x + cw * fx, top - 20, rot, t.f_texto, 8.5, t.suave)
        c.setStrokeColor(t.linha); c.line(x + 12, top - 28, x + cw - 12, top - 28)
        txt(c, x + 12, top - 46, "O que a banca cobrou", t.f_negrito, 9, t.tinta)
        txt(c, x + cw * .64, top - 46, "Marquei → gabarito", t.f_negrito, 9, t.tinta)
        c.line(x + 12, top - 66, x + cw * .6, top - 66); c.line(x + 12, top - 86, x + cw * .6, top - 86)
        txt(c, x + cw * .64, top - 72, "____  →  ____", t.f_negrito, 12, t.suave)
        mx = x + 12; my = top - bh + 30
        for m in MOTIVOS:
            check(c, mx, my - 3, 10, t.suave, 0.9); txt(c, mx + 14, my - 1, m, t.f_texto, 9, t.tinta); mx += c.stringWidth(m, t.f_texto, 9) + 26
        rx = x + cw - 120; ry = top - bh + 10
        for rr in ["R1", "R2", "R3"]:
            check(c, rx, ry, 10, t.suave, 0.9); txt(c, rx + 14, ry + 2, rr, t.f_negrito, 8.5, t.suave); rx += 38


# ======================================================================= METAS E FINANÇAS
DESPESAS_PADRAO = ["Aluguel / moradia", "Contas da casa", "Internet e celular", "Mercado", "Transporte", "Saúde", "Educação", "Assinaturas"]


def montar_metas_financas(L):
    d, t = L.d, L.t
    _comuns_inicio(L, f"Metas & finanças {d['ano']}", "meu ano em ordem")
    secs = [("Metas", "metas", "metas do ano e roda da vida"), ("Trimestres", "trimestres", "metas divididas em 4 trimestres"), ("Orçamento", "orc0", "entradas, contas fixas e gastos de cada mês")]
    if d["controlar_dividas"]: secs.append(("Dívidas", "dividas", "controle de dívidas e parcelas"))
    secs += [("Economia", "economia", "desafio da meta de economia"), ("Assinaturas", "assinaturas", "assinaturas e contas recorrentes")]
    for s in secs: L.secao(*s)
    metas = d["metas"]

    def pg_metas(c):
        L.moldura(c, "metas"); y = L.titulo(c, f"Metas de {d['ano']}")
        cx, cy, R = X0 + 220, (y + Y0) / 2 - 10, min(190, (y - Y0) / 2 - 30)
        areas = ["Carreira", "Dinheiro", "Saúde", "Amigos", "Amor", "Crescimento", "Lazer", "Casa"]
        c.saveState(); c.setStrokeColor(t.linha); c.setLineWidth(0.7)
        for k in range(1, 11): c.circle(cx, cy, R * k / 10, fill=0, stroke=1)
        c.setStrokeColor(t.suave); c.setLineWidth(1)
        for k in range(8):
            a = math.radians(90 - k * 45); c.line(cx, cy, cx + R * math.cos(a), cy + R * math.sin(a))
        c.restoreState()
        for k, ar in enumerate(areas):
            a = math.radians(90 - k * 45 - 22.5); txt(c, cx + (R + 26) * math.cos(a), cy + (R + 26) * math.sin(a) - 4, ar, t.f_negrito, 10, t.tinta, "center")
        txt(c, cx, y - 4, "Roda da vida: pinte de 1 a 10", t.f_negrito, 11, t.suave, "center")
        x = X0 + 480; w = X1 - x
        top = L.bloco(c, x, Y0, w, y - Y0, "Minhas metas para o ano", t.acentos[0], "vazio")
        n = max(len(metas), 10); passo = min(44, (top - Y0 - 20) / n)
        for k in range(n):
            yy = top - 30 - k * passo
            check(c, x + 14, yy - 2, 13, t.suave, 1, 3)
            if k < len(metas): txt(c, x + 36, yy, cortar(c, metas[k], t.f_negrito, 13, w - 60), t.f_negrito, 13, t.tinta)
            c.setStrokeColor(t.linha); c.line(x + 36, yy - 6, x + w - 14, yy - 6)
    L.add("metas", pg_metas)

    def pg_tri(c):
        L.moldura(c, "trimestres"); y = L.titulo(c, "Metas por trimestre")
        cw = (X1 - X0 - 3 * 14) / 4
        for k in range(4):
            ms = [MESES[L.meses[k * 3 + j][1] - 1][:3].lower() for j in range(3)]
            L.bloco(c, X0 + k * (cw + 14), Y0, cw, y - Y0, f"{k + 1}º trimestre · {'/'.join(ms)}", t.acentos[k], "checks", 30)
    L.add("trimestres", pg_tri)

    fontes = d["fontes_renda"]; despesas = d["despesas_fixas"]
    for i, (ano, mes) in enumerate(L.meses):
        def pg_orc(c, i=i, mes=mes, ano=ano):
            L.moldura(c, "orc0", i); y = L.titulo(c, f"Orçamento de {MESES[mes - 1].lower()}", str(ano), i)
            lw = (X1 - X0) * 0.58; rx = X0 + lw + 16; rw = X1 - rx
            n_e = max(len(fontes), 3)
            yb = L.tabela(c, X0, y, lw, [("Entradas", .5), ("Previsto", .25), ("Recebido", .25)], n_e, 26, valores={r: [f] for r, f in enumerate(fontes)})
            n_d = max(len(despesas), 6); rh = min(28, (yb - 20 - Y0 - 30) / n_d)
            L.tabela(c, X0, yb - 16, lw, [("Contas fixas", .46), ("Valor", .22), ("Vence dia", .18), ("Pago", .14)], n_d, rh, checks=(3,), valores={r: [f] for r, f in enumerate(despesas)})
            hres = 170
            top = L.bloco(c, rx, Y0, rw, hres, "Resumo do mês", t.acentos[(i + 2) % 6], "vazio")
            for k, rot in enumerate(["Entrou", "Saiu", "Guardei", "Sobrou"]):
                yy = top - 28 - k * 30; txt(c, rx + 14, yy, rot, t.f_negrito, 11, t.tinta); txt(c, rx + 90, yy, "R$", t.f_texto, 11, t.suave)
                c.setStrokeColor(t.linha); c.line(rx + 112, yy - 3, rx + rw - 14, yy - 3)
            L.bloco(c, rx, Y0 + hres + 14, rw, y - Y0 - hres - 14, "Gastos variáveis", t.acentos[(i + 4) % 6], "linhas", 26)
        L.add(f"orc{i}", pg_orc)

    if d["controlar_dividas"]:
        def pg_div(c):
            L.moldura(c, "dividas"); y = L.titulo(c, "Controle de dívidas", "da menor para a maior, uma de cada vez")
            yb = L.tabela(c, X0, y, X1 - X0, [("Credor", .2), ("Valor total", .13), ("Parcela", .11), ("Juros", .09), ("Vence dia", .1), ("Parcelas pagas", .27), ("Quitada", .1)], 8, 40, checks=(6,))
            for r in range(8):
                yy = y - 30 - (r + 1) * 40; xb = X0 + (X1 - X0) * .63 + 10
                for b in range(12): check(c, xb + b * 23, yy + 14, 12, t.suave, 0.8, 2)
            L.bloco(c, X0, Y0, X1 - X0, yb - 16 - Y0, "Meu plano para sair das dívidas", t.acentos[3])
        L.add("dividas", pg_div)

    eco = d.get("meta_economia") or {}
    def pg_eco(c):
        L.moldura(c, "economia"); y = L.titulo(c, "Desafio da economia")
        valor = eco.get("valor"); obj = eco.get("objetivo", "")
        txt(c, X0, y - 4, "Meta:", t.f_negrito, 13, t.suave)
        txt(c, X0 + 50, y - 4, f"R$ {valor:,.0f}".replace(",", ".") if valor else "R$ ________", t.f_titulo, 18, t.tinta)
        txt(c, X0 + 280, y - 4, "Pra quê:", t.f_negrito, 13, t.suave); txt(c, X0 + 350, y - 4, obj or "______________________", t.f_negrito, 13, t.tinta)
        y -= 30; cols = 20; rows = 5; cw = (X1 - X0) / cols; ch = min(cw, (y - Y0 - 40) / rows)
        parte = (valor / 100) if valor else None
        for k in range(100):
            r, cc = divmod(k, cols); cx = X0 + cc * cw + cw / 2; cy = y - r * ch - ch / 2
            c.saveState(); c.setStrokeColor(t.acentos[k % 6] if not t.escuro else t.suave); c.setLineWidth(1.4); c.circle(cx, cy, min(cw, ch) * 0.4, fill=0, stroke=1); c.restoreState()
            lab = (f"{parte:,.0f}".replace(",", ".") if parte >= 1 else f"{parte:.2f}") if parte else str(k + 1)
            txt(c, cx, cy - 3.5, lab, t.f_texto, 8, t.suave, "center")
        txt(c, X0, Y0 + 6, "Pinte um círculo a cada valor guardado." + (" Cada círculo vale 1% da meta." if parte else ""), t.f_texto, 11, t.suave)
    L.add("economia", pg_eco)

    def pg_ass(c):
        L.moldura(c, "assinaturas"); y = L.titulo(c, "Assinaturas e contas recorrentes")
        L.tabela(c, X0, y, X1 - X0, [("Serviço", .3), ("Valor", .14), ("Dia da cobrança", .16), ("Cartão / conta", .2), ("Ainda uso?", .1), ("Cancelar", .1)], 15, checks=(4, 5), ybase=Y0)
    L.add("assinaturas", pg_ass)
    _comuns_fim(L, [("Contas a pagar", "checks"), ("Meta do mês", "linhas"), ("Notas", "linhas")], [("Prioridades", "checks"), ("Gastos da semana", "linhas"), ("Notas", "linhas")])


# ======================================================================= BEM-ESTAR
def montar_bem_estar(L):
    d, t = L.d, L.t
    hab = d["habitos"]; ac = set(d["acompanhar"])
    _comuns_inicio(L, f"Meu bem-estar {d['ano']}", "um dia de cada vez")
    secs = [("Rotina", "rotina", "rotina da manhã e da noite"), ("Hábitos", "hab0", "hábitos do mês, dia a dia")]
    if ac & {"humor", "sono", "agua"}: secs.append(("Humor", "hum0", "humor, sono e água do mês"))
    if "gratidao" in ac: secs.append(("Gratidão", "grat0", "diário de gratidão"))
    if "leitura" in ac: secs.append(("Leitura", "leitura", "livros que li e quero ler"))
    if "treino" in ac: secs.append(("Treino", "treino", "treinos da semana"))
    for s in secs: L.secao(*s)

    def pg_rotina(c):
        L.moldura(c, "rotina"); y = L.titulo(c, "Minha rotina")
        cw = (X1 - X0 - 32) / 3
        for k, (tit, cor) in enumerate([("Rotina da manhã", 0), ("Rotina da noite", 3), ("Ideias de autocuidado", 1)]):
            L.bloco(c, X0 + k * (cw + 16), Y0, cw, y - Y0, tit, t.acentos[cor], "checks" if k < 2 else "linhas", 32)
    L.add("rotina", pg_rotina)

    for i, (ano, mes) in enumerate(L.meses):
        import calendar as _cal
        nd = _cal.monthrange(ano, mes)[1]

        def pg_hab(c, i=i, mes=mes, nd=nd):
            L.moldura(c, "hab0", i); y = L.titulo(c, f"Hábitos de {MESES[mes - 1].lower()}", "pinte o dia em que cumpriu", i)
            lw = 200; cw = (X1 - X0 - lw) / nd; n = max(len(hab), 8); rh = min(44, (y - 24 - Y0 - 30) / n)
            for dd in range(nd): txt(c, X0 + lw + cw * (dd + .5), y - 12, str(dd + 1), t.f_negrito, 8.5, t.suave, "center")
            for r in range(n):
                yy = y - 24 - (r + 1) * rh; cor = t.acentos[r % 6]
                caixa(c, X0, yy + 3, lw - 10, rh - 6, 8, fill=cor)
                if r < len(hab): txt(c, X0 + 10, yy + rh / 2 - 4, cortar(c, hab[r], t.f_negrito, 11, lw - 30), t.f_negrito, 11, t.txt_acento)
                for dd in range(nd):
                    c.saveState(); c.setStrokeColor(t.linha if not t.escuro else t.suave); c.setLineWidth(0.8); c.circle(X0 + lw + cw * (dd + .5), yy + rh / 2, min(cw, rh) * 0.36, fill=0, stroke=1); c.restoreState()
        L.add(f"hab{i}", pg_hab)

    if ac & {"humor", "sono", "agua"}:
        for i, (ano, mes) in enumerate(L.meses):
            import calendar as _cal
            nd = _cal.monthrange(ano, mes)[1]

            def pg_hum(c, i=i, mes=mes, nd=nd):
                L.moldura(c, "hum0", i); y = L.titulo(c, f"Humor, sono e água · {MESES[mes - 1].lower()}", None, i)
                partes = [p for p in ("humor", "sono", "agua") if p in ac]; ph = (y - Y0 - 14 * (len(partes) - 1)) / len(partes)
                for k, p in enumerate(partes):
                    top = y - k * (ph + 14); cw = (X1 - X0 - 120) / nd
                    tit = {"humor": "Humor", "sono": "Horas de sono", "agua": "Copos de água"}[p]
                    caixa(c, X0, top - ph, X1 - X0, ph, 14, fill=t.caixa, stroke=None if t.escuro else t.linha, lw=0.8)
                    txt(c, X0 + 14, top - 22, tit, t.f_negrito, 12, t.tinta)
                    for dd in range(nd): txt(c, X0 + 110 + cw * (dd + .5), top - ph + 10, str(dd + 1), t.f_texto, 7.5, t.suave, "center")
                    if p == "humor":
                        leg = ["ótimo", "bem", "ok", "cansada", "difícil"]
                        for j, lg in enumerate(leg):
                            caixa(c, X0 + 14, top - 44 - j * 18, 12, 12, 3, fill=t.acentos[j]); txt(c, X0 + 30, top - 42 - j * 18, lg, t.f_texto, 9, t.suave)
                        for dd in range(nd): caixa(c, X0 + 110 + cw * dd + 2, top - ph + 26, cw - 4, ph - 60, 4, stroke=t.linha, lw=0.8)
                    else:
                        niveis = list(range(4, 11)) if p == "sono" else list(range(1, 9))
                        lh = (ph - 60) / len(niveis)
                        for j, nv in enumerate(niveis):
                            yy = top - ph + 26 + j * lh; txt(c, X0 + 90, yy + lh / 2 - 3, str(nv), t.f_texto, 8, t.suave, "right")
                            for dd in range(nd):
                                c.saveState(); c.setStrokeColor(t.linha if not t.escuro else t.suave); c.setLineWidth(0.6); c.circle(X0 + 110 + cw * (dd + .5), yy + lh / 2, min(cw, lh) * 0.3, fill=0, stroke=1); c.restoreState()
            L.add(f"hum{i}", pg_hum)

    if "gratidao" in ac:
        for k in range(4):
            def pg_grat(c, k=k):
                L.moldura(c, "grat0"); y = L.titulo(c, "Diário de gratidão", "3 coisas boas de hoje", k)
                cols, rows = 4, 2; gw = (X1 - X0 - 3 * 12) / cols; gh = (y - Y0 - 12) / rows
                for j in range(8):
                    r, cc = divmod(j, cols); x = X0 + cc * (gw + 12); yy = y - (r + 1) * gh - r * 12
                    top = L.bloco(c, x, yy, gw, gh, "Data ____/____", t.acentos[j % 6], "vazio")
                    for n in range(3):
                        ly = top - 40 - n * ((gh - 50) / 3); txt(c, x + 12, ly, f"{n + 1}.", t.f_negrito, 11, t.suave)
                        c.setStrokeColor(t.linha); c.line(x + 28, ly - 3, x + gw - 12, ly - 3)
            L.add(f"grat{k}", pg_grat)
    if "leitura" in ac:
        L.add("leitura", lambda c: (L.moldura(c, "leitura"), L.tabela(c, X0, L.titulo(c, "Leitura"), X1 - X0, [("Livro", .32), ("Autor(a)", .2), ("Comecei", .1), ("Terminei", .1), ("Nota", .16), ("Favorito", .12)], 15, checks=(5,), circulos=(4,), ybase=Y0)))
    if "treino" in ac:
        def pg_treino(c):
            L.moldura(c, "treino"); y = L.titulo(c, "Treinos", "uma linha por semana")
            L.tabela(c, X0, y, X1 - X0, [("Semana", .16)] + [(dn[:3], .1) for dn in DIAS[L.inicio_semana]] + [("Total", .14)], 14, checks=tuple(range(1, 8)), ybase=Y0)
        L.add("treino", pg_treino)
    _comuns_fim(L, [("Intenção do mês", "linhas"), ("Autocuidado", "checks"), ("Notas", "linhas")], [("Hábitos da semana", "checks"), ("Gratidão", "linhas"), ("Notas", "linhas")])


# ======================================================================= PET
def montar_pet(L):
    d, t = L.d, L.t
    nome = d.get("pet_nome") or "meu pet"
    if d.get("especie") == "gato" and t.nome == "cachorrinhos":
        t.enfeite = lambda c, x, y, s, i=0: gatinho(c, x, y, s * 0.85, [H("#C9C4C2"), H("#E7A15E"), H("#4A3426"), H("#F2E6D8")][i % 4])
    ctrl = set(d["controlar"])
    _comuns_inicio(L, f"Planner do {nome}" if d.get("genero_pet", "o") == "o" else f"Planner da {nome}", f"{d['ano']} · saúde, rotina e mimos")
    secs = [("Ficha", "ficha", f"dados e contatos do {nome}")]
    opc = [("vacinas", "Vacinas", "vacinas", "vacinas e próximas doses"), ("vermifugo", "Vermífugo", "vermifugo", "vermífugo e antipulgas"),
           ("consultas", "Consultas", "consultas", "consultas ao veterinário"), ("banho", "Banho", "banho", "banho e tosa"),
           ("peso", "Peso", "peso", "peso mês a mês"), ("gastos", "Gastos", "gastos", "gastos com o pet por mês"), ("rotina", "Rotina", "rotina", "passeios e alimentação da semana")]
    for k, rot, ch, dsc in opc:
        if k in ctrl: secs.append((rot, ch, dsc))
    for s in secs: L.secao(*s)

    def pg_ficha(c):
        L.moldura(c, "ficha"); y = L.titulo(c, f"Ficha do {nome}" if d.get("genero_pet", "o") == "o" else f"Ficha da {nome}")
        fw = 330
        caixa(c, X0, y - 330, fw, 330, 22, fill=t.caixa, stroke=t.linha, lw=1.2, dash=(5, 4))
        txt(c, X0 + fw / 2, y - 170, f"cole aqui uma foto do {nome}" if d.get("genero_pet", "o") == "o" else f"cole aqui uma foto da {nome}", t.f_texto, 11, t.suave, "center")
        esp = {"cachorro": "Cachorro", "gato": "Gato"}.get(d.get("especie"), d.get("especie", "").capitalize())
        campos = [("Nome", nome), ("Espécie", esp), ("Raça", d.get("raca", "")), ("Nascimento", d.get("nascimento", "")), ("Peso", f"{d['peso_kg']:g} kg" if d.get("peso_kg") else ""),
                  ("Microchip", ""), ("Veterinário(a)", d.get("veterinario", "")), ("Telefone do vet", d.get("telefone_vet", ""))]
        x = X0 + fw + 30; w = X1 - x; yy = y - 20
        for rot, val in campos:
            txt(c, x, yy, rot, t.f_negrito, 11, t.suave)
            if val: txt(c, x + 150, yy, cortar(c, str(val), t.f_negrito, 13, w - 160), t.f_negrito, 13, t.tinta)
            c.setStrokeColor(t.linha); c.line(x + 150, yy - 5, X1, yy - 5); yy -= 42
        hw = (X1 - X0 - 16) / 2; h = y - 350 - Y0
        L.bloco(c, X0, Y0, hw, h, "Alergias, remédios e cuidados", t.acentos[0])
        L.bloco(c, X0 + hw + 16, Y0, hw, h, "Contatos de emergência", t.acentos[2])
    L.add("ficha", pg_ficha)

    tabelas = {
        "vacinas": ("Vacinas", [("Vacina", .26), ("Data", .13), ("Próxima dose", .15), ("Lote", .12), ("Veterinário(a)", .22), ("Feito", .12)], (5,)),
        "vermifugo": ("Vermífugo e antipulgas", [("Produto", .26), ("Tipo", .16), ("Data", .13), ("Próxima", .13), ("Peso no dia", .16), ("Feito", .16)], (5,)),
        "consultas": ("Consultas ao veterinário", [("Data", .1), ("Motivo", .24), ("Veterinário(a)", .18), ("O que foi dito", .32), ("Retorno", .16)], ()),
        "banho": ("Banho e tosa", [("Data", .12), ("Banho / tosa", .18), ("Onde", .24), ("Valor", .12), ("Observações", .34)], ()),
    }
    for k, (tit, cols, chk) in tabelas.items():
        if k in ctrl:
            L.add(k, lambda c, k=k, tit=tit, cols=cols, chk=chk: (L.moldura(c, k), L.tabela(c, X0, L.titulo(c, tit), X1 - X0, cols, 15, checks=chk, ybase=Y0)))
    if "peso" in ctrl:
        def pg_peso(c):
            L.moldura(c, "peso"); y = L.titulo(c, f"Peso do {nome}" if d.get("genero_pet", "o") == "o" else f"Peso da {nome}", "um registro por mês")
            meses = [MESES[m - 1] + (f" {a}" if a != L.meses[0][0] else "") for a, m in L.meses]
            L.tabela(c, X0, y, (X1 - X0) * .4, [("Mês", .5), ("Peso (kg)", .5)], 12, valores={r: [meses[r]] for r in range(12)}, ybase=Y0)
            gx = X0 + (X1 - X0) * .4 + 30; gw = X1 - gx; gh = y - Y0
            caixa(c, gx, Y0, gw, gh, 14, fill=t.caixa, stroke=None if t.escuro else t.linha); grade(c, gx + 40, Y0 + 30, gw - 60, gh - 60, (gw - 60) / 12, t.linha, 0.5)
            for j in range(12): txt(c, gx + 40 + (gw - 60) / 12 * (j + .5), Y0 + 14, MES_AB[L.meses[j][1] - 1], t.f_texto, 8, t.suave, "center")
            txt(c, gx + 12, Y0 + gh - 22, "Desenhe a curva de peso", t.f_negrito, 11, t.tinta)
        L.add("peso", pg_peso)
    if "gastos" in ctrl:
        def pg_gastos(c):
            L.moldura(c, "gastos"); y = L.titulo(c, "Gastos com o pet")
            meses = [MESES[m - 1] for a, m in L.meses]
            L.tabela(c, X0, y, X1 - X0, [("Mês", .14), ("Ração", .12), ("Petiscos", .12), ("Veterinário", .13), ("Banho e tosa", .13), ("Remédios", .12), ("Outros", .11), ("Total", .13)], 12, valores={r: [meses[r]] for r in range(12)}, ybase=Y0)
        L.add("gastos", pg_gastos)
    if "rotina" in ctrl:
        def pg_rot(c):
            L.moldura(c, "rotina"); y = L.titulo(c, "Rotina da semana", "marque o que já foi feito")
            itens = ["Passeio da manhã", "Ração da manhã", "Água fresca", "Ração da noite", "Passeio da noite", "Brincadeira", "Remédio"]
            if d.get("especie") == "gato": itens = ["Ração da manhã", "Água fresca", "Ração da noite", "Limpar a caixinha", "Brincadeira", "Escovar o pelo", "Remédio"]
            L.tabela(c, X0, y, X1 - X0, [("Cuidado", .23)] + [(dn, .11) for dn in DIAS[L.inicio_semana]], len(itens), checks=tuple(range(1, 8)), valores={r: [it] for r, it in enumerate(itens)}, ybase=Y0)
        L.add("rotina", pg_rot)
    _comuns_fim(L, [("Vacinas e consultas", "checks"), ("Lembretes do pet", "linhas"), ("Notas", "linhas")], [("Rotina do pet", "checks"), ("Compras do pet", "checks"), ("Notas", "linhas")])


MONTADORES = {"concurso": montar_concurso, "faculdade": montar_faculdade, "metas_financas": montar_metas_financas, "bem_estar": montar_bem_estar, "pet": montar_pet}
