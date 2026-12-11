"""Estrutura do planner: navegação, moldura das páginas e páginas comuns a todos os nichos."""
import calendar, datetime
from reportlab.pdfgen import canvas
from .base import *

ABA = 56                      # largura das abas de mês à direita
X0, X1, Y0, Y1 = 36, W - ABA - 22, 30, A - 62
DIAS = {0: ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"], 6: ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"]}
DIAS_AB = {0: ["S", "T", "Q", "Q", "S", "S", "D"], 6: ["D", "S", "T", "Q", "Q", "S", "S"]}


class Livro:
    def __init__(self, tema, dados, nicho):
        self.t = tema; self.d = dados; self.nicho = nicho
        self.paginas = []           # (chave, função)
        self.secoes = []            # (rótulo curto, chave, descrição) -> abas do topo e índice
        self.inicio_semana = 6 if dados["semana_comeca"] == "domingo" else 0
        ano, m = dados["ano"], dados["mes_inicio"]
        self.meses = [((ano + (m - 1 + i) // 12), (m - 1 + i) % 12 + 1) for i in range(12)]
        primeiro = datetime.date(*self.meses[0], 1)
        ult_ano, ult_mes = self.meses[-1]
        ultimo = datetime.date(ult_ano, ult_mes, calendar.monthrange(ult_ano, ult_mes)[1])
        desloc = (primeiro.weekday() - (0 if self.inicio_semana == 0 else 6)) % 7
        d = primeiro - datetime.timedelta(days=desloc)
        self.semanas = []
        while d <= ultimo:
            self.semanas.append(d); d += datetime.timedelta(days=7)

    # ------------------------------------------------------------ registro
    def add(self, chave, fn):
        self.paginas.append((chave, fn))

    def secao(self, rotulo, chave, descricao=""):
        self.secoes.append((rotulo, chave, descricao))

    def chave_semana(self, data):
        i = (data - self.semanas[0]).days // 7
        return f"sem{max(0, min(i, len(self.semanas) - 1))}"

    # ------------------------------------------------------------ moldura
    def moldura(self, c, ativa=None, mes=None):
        t = self.t
        c.setFillColor(t.fundo); c.rect(0, 0, W, A, fill=1, stroke=0)
        if t.nome == "xadrez":
            from .temas import xadrez
            xadrez(c, 0, A - 16, W, 16, H("#7FA6D9"), 16); xadrez(c, 0, 0, W, 10, H("#7FA6D9"), 16)
        if t.escuro: grade(c, X0 - 10, Y0 - 10, X1 - X0 + 20, Y1 - Y0 + 18, 22, t.linha, 0.5)
        ah = (A - 40) / 12
        for i, (ano, m) in enumerate(self.meses):
            y = A - 20 - (i + 1) * ah; atv = mes == i
            cor = t.acentos[i % len(t.acentos)]
            x = W - ABA + (0 if atv else 8)
            caixa(c, x, y + 2, ABA + 12, ah - 4, 10, fill=cor if (atv or not t.escuro) else t.caixa)
            c.saveState(); c.translate(x + (ABA - 4) / 2 + 2, y + ah / 2); c.rotate(-90)
            txt(c, 0, -4, MES_AB[m - 1], t.f_negrito, 10.5, t.txt_acento if (atv or not t.escuro) else cor, "center"); c.restoreState()
            link(c, f"m{i}", W - ABA, y + 2, ABA, ah - 4)
        x = X0
        for rot, chave, _ in [("Início", "indice", "")] + self.secoes:
            tam = 10.5; w = c.stringWidth(rot, t.f_negrito, tam) + 22
            if x + w > X1: break
            atv = ativa == chave
            caixa(c, x, A - 42, w, 28, 14, fill=t.botao if atv else t.caixa, stroke=None if atv or t.escuro else t.linha, lw=0.8)
            txt(c, x + w / 2, A - 32, rot, t.f_negrito, tam, t.botao_txt if atv else t.tinta, "center")
            link(c, chave, x, A - 42, w, 28); x += w + 6

    def titulo(self, c, s, sub=None, i=0):
        t = self.t
        t.enfeite(c, X0 + 16, Y1 - 22, 14, i)
        tam = caber(c, s, t.f_titulo, t.tam_titulo, X1 - X0 - 380)
        txt(c, X0 + 44, Y1 - 34, s, t.f_titulo, tam, t.tinta)
        if sub:
            w = c.stringWidth(s, t.f_titulo, tam)
            txt(c, X0 + 58 + w, Y1 - 32, cortar(c, sub, t.f_texto, 12, X1 - X0 - w - 70), t.f_texto, 12, t.suave)
        return Y1 - 64

    # ------------------------------------------------------------ blocos reutilizáveis
    def bloco(self, c, x, y, w, h, titulo, cor=None, tipo="linhas", gap=26, n_checks=None):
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

    def tabela(self, c, x, ytopo, w, colunas, n, rh=28, checks=(), circulos=(), valores=None, ybase=None):
        """colunas: [(titulo, fração)]; checks/circulos: índices de colunas; valores: {linha: [textos]}"""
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
                    v = str(valores[r][k]); txt(c, xx + 10, y + rh / 2 - 4, cortar(c, v, t.f_negrito, 11, cw - 16), t.f_negrito, 11, t.tinta)
                xx += cw
            c.setStrokeColor(t.linha); c.setLineWidth(0.6); c.line(x, y, x + w, y)
        return ytopo - 30 - n * rh

    # ------------------------------------------------------------ páginas comuns
    def pg_capa(self, c, titulo, sub):
        self.t.capa(c, self.t, titulo, sub, self.d.get("nome", ""))
        link(c, "indice", 0, 0, W, A)

    def pg_indice(self, c):
        t = self.t; self.moldura(c, "indice")
        nome = self.d.get("nome", "").split(" ")[0] if self.d.get("nome") else ""
        y = self.titulo(c, f"Oi, {nome}!" if nome else "Índice", "toque em um cartão para ir até a página")
        itens = [("Calendário do ano", "ano", "os 12 meses num relance")] + [(r, k, dsc) for r, k, dsc in self.secoes if k != "ano"]
        cols = 4; rows = (len(itens) + cols - 1) // cols
        gx, gy = 18, 16; bw = (X1 - X0 - gx * (cols - 1)) / cols; bh = min(150, (y - Y0 - 10 - gy * (rows - 1)) / rows)
        for i, (rot, chave, dsc) in enumerate(itens):
            r, cc = divmod(i, cols); x = X0 + cc * (bw + gx); yy = y - 10 - (r + 1) * bh - r * gy
            cor = t.acentos[i % len(t.acentos)]
            caixa(c, x, yy, bw, bh, 18, fill=cor); caixa(c, x + 6, yy + 6, bw - 12, bh - 12, 14, fill=t.caixa)
            t.enfeite(c, x + 30, yy + bh - 34, 13, i)
            txt(c, x + 20, yy + bh / 2 - 8, cortar(c, rot, t.f_negrito, 15, bw - 40), t.f_negrito, 15, t.tinta)
            for k, ln in enumerate(quebrar(c, dsc, t.f_texto, 10.5, bw - 40)[:2]): txt(c, x + 20, yy + bh / 2 - 28 - k * 14, ln, t.f_texto, 10.5, t.suave)
            link(c, chave, x, yy, bw, bh)

    def pg_ano(self, c):
        t = self.t; self.moldura(c, "ano")
        a0, a1 = self.meses[0][0], self.meses[-1][0]
        y = self.titulo(c, f"Calendário {a0}" if a0 == a1 else f"Calendário {a0}–{a1}", "toque no mês ou numa semana")
        cols, rows, gx, gy = 6, 2, 12, 14
        bw = (X1 - X0 - gx * (cols - 1)) / cols; bh = (y - Y0 - gy) / rows
        cal = calendar.Calendar(self.inicio_semana)
        for i, (ano, m) in enumerate(self.meses):
            r, cc = divmod(i, cols); x = X0 + cc * (bw + gx); yy = y - (r + 1) * bh - r * gy
            cor = t.acentos[i % len(t.acentos)]
            caixa(c, x, yy, bw, bh, 12, fill=t.caixa, stroke=None if t.escuro else t.linha, lw=0.8)
            caixa(c, x, yy + bh - 26, bw, 26, 12, fill=cor); c.setFillColor(cor); c.rect(x, yy + bh - 26, bw, 12, fill=1, stroke=0)
            txt(c, x + bw / 2, yy + bh - 18, MESES[m - 1] + ("" if a0 == a1 else f" {ano}"), t.f_negrito, 11, t.txt_acento, "center")
            link(c, f"m{i}", x, yy + bh - 26, bw, 26)
            cw = (bw - 12) / 7
            for k, dl in enumerate(DIAS_AB[self.inicio_semana]): txt(c, x + 6 + cw * (k + .5), yy + bh - 42, dl, t.f_negrito, 8, t.suave, "center")
            semanas = cal.monthdatescalendar(ano, m); rh = (bh - 52) / 6
            for ri, sem in enumerate(semanas):
                y2 = yy + bh - 48 - (ri + 1) * rh
                for k, dt in enumerate(sem):
                    if dt.month == m: txt(c, x + 6 + cw * (k + .5), y2 + rh * .3, str(dt.day), t.f_texto, 8.5, t.tinta, "center")
                link(c, self.chave_semana(sem[0]), x + 4, y2, bw - 8, rh)

    def pg_mes(self, c, i, caixas):
        t = self.t; ano, m = self.meses[i]; self.moldura(c, None, i)
        y = self.titulo(c, MESES[m - 1], str(ano), i)
        lado = 250; gw = X1 - X0 - lado - 18; tw = 30; cw = (gw - tw) / 7
        for k, dn in enumerate(DIAS[self.inicio_semana]):
            caixa(c, X0 + tw + k * cw + 2, y - 24, cw - 4, 24, 8, fill=t.acentos[i % 6] if k < 5 else t.caixa)
            txt(c, X0 + tw + k * cw + cw / 2, y - 16, dn, t.f_negrito, 9.5, t.txt_acento if k < 5 else t.tinta, "center")
        semanas = calendar.Calendar(self.inicio_semana).monthdatescalendar(ano, m); rh = (y - 30 - Y0) / len(semanas)
        for ri, sem in enumerate(semanas):
            yy = y - 30 - (ri + 1) * rh
            caixa(c, X0, yy + 3, tw - 6, rh - 6, 8, fill=t.botao)
            c.saveState(); c.translate(X0 + (tw - 6) / 2, yy + rh / 2); c.rotate(90)
            txt(c, 0, -3.5, "semana", t.f_negrito, 8, t.botao_txt, "center"); c.restoreState()
            link(c, self.chave_semana(sem[0]), X0, yy + 3, tw - 6, rh - 6)
            for k, dt in enumerate(sem):
                xx = X0 + tw + k * cw; no_mes = dt.month == m
                caixa(c, xx + 2, yy + 3, cw - 4, rh - 6, 10, fill=t.caixa if no_mes else t.fundo, stroke=t.linha, lw=0.8)
                if no_mes:
                    txt(c, xx + 9, yy + rh - 20, str(dt.day), t.f_negrito, 12, t.tinta)
                    link(c, self.chave_semana(dt), xx + 2, yy + rh - 28, 28, 24)
        sx = X0 + gw + 18; n = len(caixas); h = (y - Y0 - 12 * (n - 1)) / n
        for k, (tit, tipo) in enumerate(caixas):
            self.bloco(c, sx, y - (k + 1) * h - k * 12, lado, h, tit, t.acentos[(i + k + 1) % 6], tipo, 24)

    def pg_semana(self, c, idx, caixas):
        t = self.t; ini = self.semanas[idx]; fim = ini + datetime.timedelta(days=6)
        mi = next((k for k, (a, m) in enumerate(self.meses) if (a, m) == (ini.year, ini.month)), 0 if ini < datetime.date(*self.meses[0], 1) else None)
        if mi is None: mi = next((k for k, (a, m) in enumerate(self.meses) if (a, m) == (fim.year, fim.month)), 11)
        self.moldura(c, None, mi)
        y = self.titulo(c, f"Semana {idx + 1}", f"{ini.day:02d}/{ini.month:02d} a {fim.day:02d}/{fim.month:02d}", idx)
        bx = X1 - 190
        if idx > 0:
            caixa(c, bx, Y1 - 46, 86, 26, 13, fill=t.caixa, stroke=t.linha); txt(c, bx + 43, Y1 - 37, "‹ anterior", t.f_negrito, 10, t.tinta, "center"); link(c, f"sem{idx - 1}", bx, Y1 - 46, 86, 26)
        if idx < len(self.semanas) - 1:
            caixa(c, bx + 94, Y1 - 46, 86, 26, 13, fill=t.caixa, stroke=t.linha); txt(c, bx + 137, Y1 - 37, "próxima ›", t.f_negrito, 10, t.tinta, "center"); link(c, f"sem{idx + 1}", bx + 94, Y1 - 46, 86, 26)
        lado = 250; gw = X1 - X0 - lado - 16; gx = gy = 12; bw = (gw - 3 * gx) / 4; bh = (y - Y0 - gy) / 2
        for k in range(7):
            r, cc = divmod(k, 4); x = X0 + cc * (bw + gx); yy = y - (r + 1) * bh - r * gy; dt = ini + datetime.timedelta(days=k)
            topo = self.bloco(c, x, yy, bw, bh, DIAS[self.inicio_semana][k], t.acentos[k % 6], "checks", 28)
            txt(c, x + bw - 12, yy + bh - 21, f"{dt.day:02d}/{dt.month:02d}", t.f_negrito, 10.5, t.txt_acento, "right")
        x = X0 + 3 * (bw + gx); yy = Y0
        caixa(c, x, yy, bw, bh, 14, fill=clarear(t.acentos[idx % 6], 0.5) if not t.escuro else t.caixa)
        t.enfeite(c, x + bw / 2, yy + bh / 2 + 20, 30, idx + 2)
        txt(c, x + bw / 2, yy + 44, "um dia de cada vez", t.f_negrito, 12, t.tinta if not t.escuro else t.tinta, "center")
        sx = X0 + gw + 16; n = len(caixas); h = (y - Y0 - 12 * (n - 1)) / n
        for k, (tit, tipo) in enumerate(caixas):
            self.bloco(c, sx, y - (k + 1) * h - k * 12, lado, h, tit, t.acentos[(idx + k + 3) % 6], tipo, 24)

    def pg_notas(self, c, k, chave_secao):
        t = self.t; self.moldura(c, chave_secao)
        y = self.titulo(c, "Anotações", f"página {k + 1}", k)
        grade(c, X0, Y0, X1 - X0, y - Y0, 18, t.linha if not t.escuro else H("#4A4757"), pontos=True, r=1)

    # ------------------------------------------------------------ montagem
    def montar(self, caminho, titulo_pdf):
        c = canvas.Canvas(caminho, pagesize=(W, A)); c.setTitle(titulo_pdf); c.setAuthor("Plannita")
        for chave, fn in self.paginas:
            c.bookmarkPage(chave); fn(c); c.showPage()
        c.save()
        return len(self.paginas)
