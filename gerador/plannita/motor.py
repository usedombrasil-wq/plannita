"""Motor v2: o "livro" do planner. Guarda páginas e seções, desenha a moldura (abas dos meses, barra de seções,
enfeites) e oferece peças de desenho que os blocos usam. Funciona nos dois formatos (deitado e em pé)."""
import calendar, datetime
from reportlab.pdfgen import canvas
from .base import txt, caber, cortar, quebrar, caixa, linhas, grade, check, link, MESES, MES_AB
from .cores import clarear, H
from .enfeites import desenhar
from .tema import xadrez

DIAS = {0: ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"], 6: ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"]}
DIAS_CURTO = {0: ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"], 6: ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"]}
DIAS_AB = {0: ["S", "T", "Q", "Q", "S", "S", "D"], 6: ["D", "S", "T", "Q", "Q", "S", "S"]}


class Planner:
    def __init__(self, tema, formato, ano, mes_inicio=1, semana_comeca="segunda", nome=""):
        self.t, self.f = tema, formato
        self.ano, self.nome = ano, nome
        self.paginas = []          # (chave, função de desenho)
        self.secoes = []           # (rótulo curto, chave, descrição, nº de páginas)
        self.inicio_semana = 6 if semana_comeca == "domingo" else 0
        self.meses = [((ano + (mes_inicio - 1 + i) // 12), (mes_inicio - 1 + i) % 12 + 1) for i in range(12)]
        primeiro = datetime.date(*self.meses[0], 1)
        ua, um = self.meses[-1]
        ultimo = datetime.date(ua, um, calendar.monthrange(ua, um)[1])
        d = primeiro - datetime.timedelta(days=(primeiro.weekday() - (0 if self.inicio_semana == 0 else 6)) % 7)
        self.semanas = []
        while d <= ultimo: self.semanas.append(d); d += datetime.timedelta(days=7)
        self.tem_semanas = False   # o bloco "semana" liga; sem ele, os links de semana vão para o mês
        self.abas = [(MES_AB[m - 1], f"m{i}") for i, (a, m) in enumerate(self.meses)]  # abas laterais; None = sem abas
        self.abas_min = 12        # altura das abas = espaço / max(abas_min, nº de abas)
        self.atalhos = {}          # mês -> [(rótulo, chave)] das outras páginas mensais (plantões, água...)

    # ------------------------------------------------------------ registro
    def add(self, chave, fn): self.paginas.append((chave, fn))

    def secao(self, rotulo, chave, descricao="", paginas=1): self.secoes.append([rotulo, chave, descricao, paginas])

    def chave_semana(self, data):
        if not self.tem_semanas:
            i = next((k for k, (a, m) in enumerate(self.meses) if (a, m) == (data.year, data.month)), 0)
            return f"m{i}"
        i = (data - self.semanas[0]).days // 7
        return f"sem{max(0, min(i, len(self.semanas) - 1))}"

    # ------------------------------------------------------------ moldura
    def moldura(self, c, ativa=None, mes=None):
        t, f = self.t, self.f; W, A = f.w, f.h
        c.setFillColor(t.fundo); c.rect(0, 0, W, A, fill=1, stroke=0)
        if t.estilo == "syllabus":
            xadrez(c, 0, A - 16, W, 16, t.padrao["risco"], 16, t.papel); xadrez(c, 0, 0, W, 10, t.padrao["risco"], 16, t.papel)
        if t.estilo == "dark_pastel":
            grade(c, f.x0 - 10, f.y0 - 10, f.largura + 20, f.altura + 18, 22, t.padrao.get("risco", t.linha), 0.5)
        # abas laterais (meses no planner, matérias no caderno)
        abas = self.abas or []
        ah = (A - 40) / max(self.abas_min, len(abas)) if abas else 0
        for i, (rot, chave) in enumerate(abas):
            y = A - 20 - (i + 1) * ah; atv = mes == i
            cor = t.acentos[i % len(t.acentos)]
            x = W - f.aba + (0 if atv else 8)
            caixa(c, x, y + 2, f.aba + 12, ah - 4, 10, fill=cor if (atv or not t.escuro) else t.caixa)
            enf = t.enfeites and ah > 50
            meio = y + ah / 2 - (6 if enf else 0)
            tam = caber(c, rot, t.f_negrito, 10.5, ah - (26 if enf else 12), 7)
            c.saveState(); c.translate(x + (f.aba - 4) / 2 + 2, meio); c.rotate(-90)
            txt(c, 0, -4, cortar(c, rot, t.f_negrito, tam, ah - (24 if enf else 10)), t.f_negrito, tam, t.txt_acento if (atv or not t.escuro) else cor, "center"); c.restoreState()
            if enf:
                desenhar(c, t.enfeites[i % len(t.enfeites)], x + (f.aba - 4) / 2 + 2, y + ah - 15, 7.5, t, i + 1)
            link(c, chave, W - f.aba, y + 2, f.aba, ah - 4)
        # barra de seções (topo); a ponta direita fica para os enfeites
        x = f.x0; limite = f.x1 - (90 if t.enfeites else 0)
        for rot, chave, *_ in [("Início", "indice")] + self.secoes:
            tam = 10.5; w = c.stringWidth(rot, t.f_negrito, tam) + 22
            if x + w > limite: break
            atv = ativa == chave
            caixa(c, x, f.nav_y, w, 28, 14, fill=t.botao if atv else t.caixa, stroke=None if atv or t.escuro else t.linha, lw=0.8)
            txt(c, x + w / 2, f.nav_y + 10, rot, t.f_negrito, tam, t.botao_txt if atv else t.tinta, "center")
            link(c, chave, x, f.nav_y, w, 28); x += w + 6
        if t.enfeites:  # cantinho com enfeites
            e = t.enfeites
            desenhar(c, e[0], f.x1 - 34, A - 26, 15, t, 0, ang=-12)
            desenhar(c, e[1 % len(e)], f.x1 - 66, A - 38, 8, t, 2, ang=10)
            desenhar(c, e[2 % len(e)], f.x1 - 8, A - 46, 6, t, 3)

    def titulo(self, c, s, sub=None, i=0, nav=True):
        """título da página; `nav` reserva o canto direito para os botões anterior/próxima"""
        t, f = self.t, self.f; reserva = 200 if nav else 24
        t.ornar(c, f.x0 + 16, f.y1 - 22, 14, i)
        tam = caber(c, s, t.f_titulo, t.tam_titulo, f.largura - reserva - 60)
        txt(c, f.x0 + 44, f.y1 - 34, s, t.f_titulo, tam, t.tinta)
        if sub:
            w = c.stringWidth(s, t.f_titulo, tam)
            txt(c, f.x0 + 58 + w, f.y1 - 32, cortar(c, sub, t.f_texto, 12, max(40, f.largura - w - 70 - reserva)), t.f_texto, 12, t.suave)
        return f.y1 - 64

    def navegar(self, c, ant=None, prox=None, rot=("‹ anterior", "próxima ›")):
        """botões de página anterior/próxima no canto do título (séries: semanas, meses, cópias)"""
        t, f = self.t, self.f; bx = f.x1 - 186
        for k, (chave, r) in enumerate(((ant, rot[0]), (prox, rot[1]))):
            if not chave: continue
            x = bx + k * 96
            caixa(c, x, f.y1 - 46, 88, 26, 13, fill=t.caixa, stroke=t.linha)
            txt(c, x + 44, f.y1 - 37, r, t.f_negrito, 10, t.tinta, "center"); link(c, chave, x, f.y1 - 46, 88, 26)

    def pilulas(self, c, itens, x, y, xmax, tam=10):
        """botões pequenos (atalhos); devolve até onde foi"""
        t = self.t
        for k, (rot, chave) in enumerate(itens):
            w = c.stringWidth(rot, t.f_negrito, tam) + 20
            if x + w > xmax: break
            caixa(c, x, y, w, 24, 12, fill=t.acentos[(k + 2) % len(t.acentos)])
            txt(c, x + w / 2, y + 8, rot, t.f_negrito, tam, t.txt_acento, "center"); link(c, chave, x, y, w, 24); x += w + 6
        return x

    # ------------------------------------------------------------ peças
    def bloco(self, c, x, y, w, h, titulo, cor=None, tipo="linhas", gap=26):
        t = self.t; cor = cor or t.acentos[0]
        caixa(c, x, y, w, h, 14, fill=t.caixa, stroke=None if t.escuro else t.linha, lw=0.8)
        caixa(c, x, y + h - 30, w, 30, 14, fill=cor); c.setFillColor(cor); c.rect(x, y + h - 30, w, 14, fill=1, stroke=0)
        txt(c, x + 14, y + h - 21, cortar(c, titulo, t.f_negrito, 11.5, w - 28), t.f_negrito, 11.5, t.txt_acento)
        topo = y + h - 30
        if tipo == "linhas": linhas(c, x + 12, y + 4, topo, w - 24, gap, t.linha)
        elif tipo == "checks":
            yy = topo - gap + 6
            while yy > y + 10:
                check(c, x + 12, yy - 2, 10, t.suave, 0.8); c.setStrokeColor(t.linha); c.setLineWidth(0.7); c.line(x + 30, yy - 3, x + w - 12, yy - 3); yy -= gap
        elif tipo == "pontos": grade(c, x + 8, y + 8, w - 16, h - 46, 16, t.linha, pontos=True, r=1)
        return topo

    def caixas_lado(self, c, x, ytopo, w, ybase, caixas, i0=0, tipo="linhas"):
        """caixas empilhadas (deitado: coluna lateral) ou lado a lado (em pé: faixa embaixo)"""
        n = len(caixas)
        if not n: return
        if w >= 400 and self.f.em_pe:
            gx = 12; bw = (w - gx * (n - 1)) / n
            for k, tit in enumerate(caixas): self.bloco(c, x + k * (bw + gx), ybase, bw, ytopo - ybase, tit, self.t.acentos[(i0 + k + 1) % 6], tipo, 24)
        else:
            h = (ytopo - ybase - 12 * (n - 1)) / n
            for k, tit in enumerate(caixas): self.bloco(c, x, ytopo - (k + 1) * h - k * 12, w, h, tit, self.t.acentos[(i0 + k + 1) % 6], tipo, 24)

    def tabela(self, c, x, ytopo, w, colunas, n, rh=28, checks=(), circulos=(), valores=None, ybase=None, cor_valores=None):
        """colunas: [(título, fração)]; checks/circulos: índices de colunas; valores: {linha: [textos]}"""
        t = self.t; xx = x
        for k, (tit, fr) in enumerate(colunas):
            cw = w * fr
            caixa(c, xx + 1, ytopo - 26, cw - 2, 26, 8, fill=t.acentos[k % len(t.acentos)])
            txt(c, xx + 10, ytopo - 17, cortar(c, tit, t.f_negrito, 10, cw - 16), t.f_negrito, 10, t.txt_acento); xx += cw
        if ybase is not None: rh = (ytopo - 30 - ybase) / n
        for r in range(n):
            y = ytopo - 30 - (r + 1) * rh
            if r % 2 == 0: caixa(c, x, y, w, rh, 4, fill=t.caixa)
            xx = x
            for k, (tit, fr) in enumerate(colunas):
                cw = w * fr
                if k in checks: check(c, xx + cw / 2 - 6, y + rh / 2 - 6, 12, t.suave, 0.9, 3)
                if k in circulos:
                    for j in range(5):
                        c.saveState(); c.setStrokeColor(t.suave); c.setLineWidth(0.8); c.circle(xx + 14 + j * 18, y + rh / 2, 5.5, fill=0, stroke=1); c.restoreState()
                if valores and r in valores and k < len(valores[r]) and valores[r][k]:
                    v = str(valores[r][k]); txt(c, xx + 10, y + rh / 2 - 4, cortar(c, v, t.f_negrito, 11, cw - 16), t.f_negrito, 11, cor_valores or t.tinta)
                xx += cw
            c.setStrokeColor(t.linha); c.setLineWidth(0.6); c.line(x, y, x + w, y)
        return ytopo - 30 - n * rh

    # ------------------------------------------------------------ montagem
    def montar(self, destino, titulo_pdf):
        c = canvas.Canvas(destino, pagesize=(self.f.w, self.f.h)); c.setTitle(titulo_pdf); c.setAuthor("Plannita")
        for chave, fn in self.paginas:
            c.bookmarkPage(chave); fn(c); c.showPage()
        c.save()
        return len(self.paginas)


# ============================================================ página do mês (vira o bloco "mes")
def pagina_mes(P, c, i, caixas, y=None):
    t, f = P.t, P.f; ano, m = P.meses[i]
    if y is None:
        P.moldura(c, None, i); y = P.titulo(c, MESES[m - 1], str(ano), i)
    if P.atalhos.get(i):  # atalhos para as outras páginas deste mês
        P.pilulas(c, P.atalhos[i], f.x1 - 330 if not f.em_pe else f.x1 - 300, f.y1 - 46, f.x1)
    if f.em_pe:
        gw = f.largura; ybase_grade = f.y0 + 250
    else:
        lado = 250; gw = f.largura - lado - 18; ybase_grade = f.y0
    tw = 30; cw = (gw - tw) / 7
    nomes = DIAS[P.inicio_semana] if cw > 70 else DIAS_CURTO[P.inicio_semana]
    for k, dn in enumerate(nomes):
        caixa(c, f.x0 + tw + k * cw + 2, y - 24, cw - 4, 24, 8, fill=t.acentos[i % 6] if k < 5 else t.caixa)
        txt(c, f.x0 + tw + k * cw + cw / 2, y - 16, dn, t.f_negrito, 9.5, t.txt_acento if k < 5 else t.tinta, "center")
    semanas = calendar.Calendar(P.inicio_semana).monthdatescalendar(ano, m); rh = (y - 30 - ybase_grade) / len(semanas)
    for ri, sem in enumerate(semanas):
        yy = y - 30 - (ri + 1) * rh
        caixa(c, f.x0, yy + 3, tw - 6, rh - 6, 8, fill=t.botao)
        c.saveState(); c.translate(f.x0 + (tw - 6) / 2, yy + rh / 2); c.rotate(90)
        txt(c, 0, -3.5, "semana", t.f_negrito, 8, t.botao_txt, "center"); c.restoreState()
        link(c, P.chave_semana(sem[0]), f.x0, yy + 3, tw - 6, rh - 6)
        for k, dt in enumerate(sem):
            xx = f.x0 + tw + k * cw; no_mes = dt.month == m
            caixa(c, xx + 2, yy + 3, cw - 4, rh - 6, 10, fill=t.caixa if no_mes else t.fundo, stroke=t.linha, lw=0.8)
            if no_mes:
                txt(c, xx + 9, yy + rh - 20, str(dt.day), t.f_negrito, 12, t.tinta)
                link(c, P.chave_semana(dt), xx + 2, yy + rh - 28, 28, 24)
    if f.em_pe: P.caixas_lado(c, f.x0, f.y0 + 236, f.largura, f.y0, caixas, i)
    else: P.caixas_lado(c, f.x0 + gw + 18, y, 250, f.y0, caixas, i)
