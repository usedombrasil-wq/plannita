"""Motor v2: o "livro" do planner. Guarda páginas e seções, desenha a moldura (abas dos meses, barra de seções,
enfeites) e oferece peças de desenho que os blocos usam. Funciona nos dois formatos (deitado e em pé)."""
import calendar, datetime
from reportlab.pdfgen import canvas
from .base import txt, caber, cortar, quebrar, caixa, linhas, grade, check, link, MESES, MES_AB
from .cores import clarear, H
from .enfeites import desenhar
from .tema import xadrez
from .adorno import washi, marca_texto, PADROES
from .cores import misturar, contraste

TAM_MIN = 9          # nenhuma letra abaixo de 9 pt nas páginas
FITAS_POR_PAGINA = 2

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
        self._fitas = 0; self._pag = 0  # washi tapes já postas nesta página / nº da página (varia os adornos)
        self.cores_materias = {}   # concurso: cada matéria tem uma cor fixa no planner inteiro (e no caderno)
        self.abas_cores = None     # cores das abas laterais (o caderno usa as cores das matérias)

    def cor_materia(self, nome):
        """a mesma cor para a mesma matéria em qualquer página; na ordem em que as matérias aparecem"""
        import unicodedata
        k = unicodedata.normalize("NFKD", str(nome or "").strip().lower()).encode("ascii", "ignore").decode()
        if not k: return self.t.acentos[0]
        if k not in self.cores_materias:
            n = len(self.cores_materias); ac = self.t.acentos
            cor = ac[n % len(ac)]
            if n >= len(ac):  # mais matérias que cores: a segunda volta mistura duas cores vizinhas (mesma claridade, outro tom)
                cor = misturar(cor, ac[(n + 2) % len(ac)], 0.5)
            self.cores_materias[k] = cor
        return self.cores_materias[k]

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
        self._fitas = 0; self._pag += 1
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
            cor = self.abas_cores[i] if self.abas_cores and i < len(self.abas_cores) else t.acentos[i % len(t.acentos)]
            x = W - f.aba + (0 if atv else 8)
            if t.familia == "A" and not atv: cor = t.tinto(cor, 0.5)     # família A: abas em tom suave, a ativa na cor cheia
            caixa(c, x, y + 2, f.aba + 12, ah - 4, 4 if t.familia == "A" else 10, fill=cor if (atv or not t.escuro) else t.caixa)
            enf = t.enfeites and ah > 50 and t.familia != "A"
            meio = y + ah / 2 - (6 if enf else 0)
            tam = caber(c, rot, t.f_negrito, 10.5, ah - (26 if enf else 12), TAM_MIN)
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
            if t.familia == "A":    # família A: etiquetas finas, só a ativa preenchida
                caixa(c, x, f.nav_y + 2, w, 24, 12, fill=t.botao if atv else None, stroke=t.tinta, lw=0.6)
                txt(c, x + w / 2, f.nav_y + 10, rot, t.f_negrito, 10, t.botao_txt if atv else t.tinta, "center")
                link(c, chave, x, f.nav_y, w, 28); x += w + 6; continue
            caixa(c, x, f.nav_y, w, 28, 14, fill=t.botao if atv else t.caixa, stroke=None if atv or t.escuro else t.linha, lw=0.8)
            txt(c, x + w / 2, f.nav_y + 10, rot, t.f_negrito, tam, t.botao_txt if atv else t.tinta, "center")
            link(c, chave, x, f.nav_y, w, 28); x += w + 6
        if t.enfeites and t.familia != "A":  # cantinho com enfeites (família A: no máximo 1 enfeite, o do título)
            e = t.enfeites
            desenhar(c, e[0], f.x1 - 34, A - 26, 15, t, 0, ang=-12)
            desenhar(c, e[1 % len(e)], f.x1 - 66, A - 38, 8, t, 2, ang=10)
            desenhar(c, e[2 % len(e)], f.x1 - 8, A - 46, 6, t, 3)

    def titulo(self, c, s, sub=None, i=0, nav=True):
        """título da página; `nav` reserva o canto direito para os botões anterior/próxima"""
        t, f = self.t, self.f; reserva = 200 if nav else 24
        if t.familia == "A": return self._titulo_a(c, s, sub, i, reserva)
        t.ornar(c, f.x0 + 16, f.y1 - 26, 16, i)
        tam = caber(c, s, t.f_titulo, t.tam_titulo * 1.28, f.largura - reserva - 120, 20)
        w = c.stringWidth(s, t.f_titulo, tam); base = f.y1 - 40
        cor_mt = t.tinto(t.acentos[i % len(t.acentos)], 0.75) if not t.escuro else misturar(t.fundo, t.acentos[i % len(t.acentos)], 0.35)
        marca_texto(c, f.x0 + 38, base - 5, w + 16, tam * 0.42, cor_mt, padrao=True)
        txt(c, f.x0 + 44, base, s, t.f_titulo, tam, t.forte if contraste(t.forte, cor_mt) >= 3 else t.tinta)
        if sub:
            txt(c, f.x0 + 66 + w, base + 2, cortar(c, sub, t.f_texto, 12.5, max(40, f.largura - w - 80 - reserva)), t.f_texto, 12.5, t.suave)
        return f.y1 - 66

    def _titulo_a(self, c, s, sub, i, reserva):
        """família A: título em serifa, sem marca-texto; subtítulo numa etiqueta pequena arredondada; fio fino embaixo"""
        from .tema import espacado
        t, f = self.t, self.f; base = f.y1 - 42
        tam = caber(c, s, t.f_titulo, t.tam_titulo * 1.3, f.largura - reserva - 160, 20)
        txt(c, f.x0, base, s, t.f_titulo, tam, t.tinta); w = c.stringWidth(s, t.f_titulo, tam)
        x = f.x0 + w + 16
        if sub:
            ss = cortar(c, sub.upper(), t.f_negrito, 9.5, max(40, f.largura - w - 120 - reserva))
            ew = sum(c.stringWidth(ch, t.f_negrito, 9.5) for ch in ss) + 1.6 * (len(ss) - 1) + 24
            caixa(c, x, base - 2, ew, 20, 10, fill=t.tinto(t.acentos[i % len(t.acentos)], 0.4))
            espacado(c, x + ew / 2, base + 4.5, ss, t.f_negrito, 9.5, t.tinta, 1.6); x += ew + 14
        t.ornar(c, x + 10, base + 6, 9, i)
        c.setStrokeColor(t.tinta); c.setLineWidth(0.6); c.line(f.x0, f.y1 - 56, f.x1 - (reserva - 24 if reserva > 24 else 0), f.y1 - 56)
        return f.y1 - 68

    def navegar(self, c, ant=None, prox=None, rot=("‹ anterior", "próxima ›")):
        """botões de página anterior/próxima no canto do título (séries: semanas, meses, cópias)"""
        t, f = self.t, self.f; bx = f.x1 - 186
        for k, (chave, r) in enumerate(((ant, rot[0]), (prox, rot[1]))):
            if not chave: continue
            x = bx + k * 96
            if t.familia == "A": caixa(c, x, f.y1 - 48, 88, 26, 13, stroke=t.tinta, lw=0.6)
            else: caixa(c, x, f.y1 - 48, 88, 28, 14, fill=t.tinto(t.forte, 0.14), stroke=t.forte, lw=1)
            cor = t.tinta if (t.escuro or t.familia == "A") else t.forte
            txt(c, x + 44, f.y1 - 38, r, t.f_negrito, 10.5, cor, "center"); link(c, chave, x, f.y1 - 48, 88, 28)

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
    def pauta(self, fundo):
        """cor das linhas de escrever sobre `fundo`: visível, mas discreta"""
        t = self.t; cor = t.linha; k = 0.0
        alvo = 4.5 if t.familia == "A" else 1.35            # família A: linhas finas, mas com contraste de leitura
        while contraste(cor, fundo) < alvo and k < 1: k += 0.05; cor = misturar(t.linha, t.tinta, k)
        return cor

    def fita(self, c, x, y, w, k=0, forcar=False):
        """washi tape no alto de uma caixa (no máximo FITAS_POR_PAGINA por página, em caixas largas)"""
        t = self.t
        if t.familia == "A": return            # família A: sem washi nas páginas internas
        if not forcar and (self._fitas >= FITAS_POR_PAGINA or w < 150): return
        n = self._fitas + self._pag; self._fitas += 1
        cor = t.acentos[(k + 3 + n) % len(t.acentos)]
        fx = x + (w * 0.78 if n % 2 else w * 0.22)
        washi(c, fx, y + 2, min(78, w * 0.3), 20, cor, ang=(-7 if n % 2 else 6), padrao=PADROES[n % len(PADROES)], t=t)

    def bloco(self, c, x, y, w, h, titulo, cor=None, tipo="linhas", gap=26, fita=True):
        t = self.t; cor = cor or t.acentos[0]; miolo = t.tinto(cor, 0.16)
        if t.familia == "A": return self._bloco_a(c, x, y, w, h, titulo, cor, tipo, gap)
        caixa(c, x, y, w, h, 14, fill=miolo, stroke=None if t.escuro else misturar(miolo, cor, 0.8), lw=0.9)
        caixa(c, x, y + h - 32, w, 32, 14, fill=cor); c.setFillColor(cor); c.rect(x, y + h - 32, w, 14, fill=1, stroke=0)
        txt(c, x + 14, y + h - 22, cortar(c, titulo, t.f_negrito, 12, w - 28), t.f_negrito, 12, t.txt_acento)
        topo = y + h - 32; pt = self.pauta(miolo)
        if tipo == "linhas": linhas(c, x + 12, y + 4, topo, w - 24, gap, pt)
        elif tipo == "checks":
            yy = topo - gap + 6
            while yy > y + 10:
                check(c, x + 12, yy - 2, 11, t.suave, 0.9, 3); c.setStrokeColor(pt); c.setLineWidth(0.7); c.line(x + 30, yy - 3, x + w - 12, yy - 3); yy -= gap
        elif tipo == "pontos": grade(c, x + 8, y + 8, w - 16, h - 48, 16, pt, pontos=True, r=1)
        if fita and h > 90: self.fita(c, x, y + h, w)
        return topo

    def _bloco_a(self, c, x, y, w, h, titulo, cor, tipo, gap):
        """família A: caixa de papel com fio fino, faixa de cor suave na lateral (a cor do dia/assunto)
        e o título numa etiqueta pequena arredondada"""
        from .tema import espacado
        t = self.t
        caixa(c, x, y, w, h, 4, fill=t.papel, stroke=t.linha_forte, lw=0.6)
        caixa(c, x, y, 6, h, 0, fill=t.tinto(cor, 0.85))
        ss = cortar(c, titulo.upper(), t.f_negrito, 10.5, w - 50)
        ew = sum(c.stringWidth(ch, t.f_negrito, 10.5) for ch in ss) + 1.6 * max(0, len(ss) - 1) + 22
        caixa(c, x + 14, y + h - 28, ew, 21, 10.5, fill=t.tinto(cor, 0.6))
        espacado(c, x + 14 + ew / 2, y + h - 21.5, ss, t.f_negrito, 10.5, t.tinta, 1.6)
        topo = y + h - 34; pt = self.pauta(t.papel)
        if tipo == "linhas": linhas(c, x + 14, y + 4, topo, w - 26, gap, pt)
        elif tipo == "checks":
            yy = topo - gap + 6
            while yy > y + 10:
                check(c, x + 14, yy - 2, 10, t.suave, 0.7, 2); c.setStrokeColor(pt); c.setLineWidth(0.5); c.line(x + 31, yy - 3, x + w - 12, yy - 3); yy -= gap
        elif tipo == "pontos": grade(c, x + 10, y + 8, w - 20, h - 48, 16, pt, pontos=True, r=0.8)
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

    def tabela(self, c, x, ytopo, w, colunas, n, rh=28, checks=(), circulos=(), valores=None, ybase=None, cor_valores=None,
               moeda=(), total=None, cor_cab=None, cores_linhas=None, sobrio=False):
        """colunas: [(título, fração)]; checks/circulos: índices de colunas; valores: {linha: [textos]}
        moeda: colunas de dinheiro ("R$" no cabeçalho, valores à direita); total: rótulo da linha de total em destaque;
        cor_cab: uma cor só para o cabeçalho (ex.: a cor da matéria); cores_linhas: {linha: cor} faixa na ponta da linha;
        sobrio: preto e branco com um único destaque de cor (caderno de erros, finanças família A)"""
        t = self.t; xx = x; nl = n + (1 if total else 0)
        if ybase is not None: rh = (ytopo - 30 - ybase) / nl
        fim = ytopo - 30 - nl * rh; listra = t.tinto(t.acentos[0], 0.13)
        caixa(c, x, fim - 4, w, ytopo - fim + 4, 12, fill=t.papel if not t.escuro else t.caixa, stroke=None if t.escuro else (t.linha_forte if t.familia == "A" else misturar(t.papel, t.acentos[0], 0.7)), lw=0.6 if t.familia == "A" else 0.9)
        for k, (tit, fr) in enumerate(colunas):
            cw = w * fr
            if sobrio:
                c.setStrokeColor(t.tinta); c.setLineWidth(1.1); c.line(xx + 4, ytopo - 28, xx + cw - 4, ytopo - 28); cor_txt = t.tinta
            elif t.familia == "A":
                caixa(c, xx + 1, ytopo - 28, cw - 2, 28, 3, fill=t.tinto(cor_cab or t.acentos[k % len(t.acentos)], 0.45)); cor_txt = t.tinta
            else:
                caixa(c, xx + 1, ytopo - 28, cw - 2, 28, 9, fill=cor_cab or t.acentos[k % len(t.acentos)]); cor_txt = t.txt_acento
            if k in moeda:
                w_rs = c.stringWidth("R$", t.f_negrito, 10.5)
                txt(c, xx + 10, ytopo - 18, cortar(c, tit, t.f_negrito, 10.5, cw - 26 - w_rs), t.f_negrito, 10.5, cor_txt)
                txt(c, xx + cw - 10, ytopo - 18, "R$", t.f_negrito, 10.5, cor_txt, "right")
            else:
                txt(c, xx + 10, ytopo - 18, cortar(c, tit, t.f_negrito, 10.5, cw - 16), t.f_negrito, 10.5, cor_txt)
            xx += cw
        for r in range(n):
            y = ytopo - 30 - (r + 1) * rh
            if r % 2 == 0 and not sobrio: caixa(c, x + 2, y, w - 4, rh, 4, fill=listra)
            if cores_linhas and r in cores_linhas: caixa(c, x + 3, y + 3, 6, rh - 6, 3, fill=cores_linhas[r])
            xx = x
            for k, (tit, fr) in enumerate(colunas):
                cw = w * fr
                if k in checks: check(c, xx + cw / 2 - 6, y + rh / 2 - 6, 12, t.suave, 0.9, 3)
                if k in circulos:
                    for j in range(5):
                        c.saveState(); c.setStrokeColor(t.suave); c.setLineWidth(0.8); c.circle(xx + 14 + j * 18, y + rh / 2, 5.5, fill=0, stroke=1); c.restoreState()
                if valores and r in valores and k < len(valores[r]) and valores[r][k]:
                    v = cortar(c, str(valores[r][k]), t.f_negrito, 11, cw - 16)
                    if k in moeda: txt(c, xx + cw - 10, y + rh / 2 - 4, v, t.f_negrito, 11, cor_valores or t.tinta, "right")
                    else: txt(c, xx + (14 if cores_linhas and k == 0 else 10), y + rh / 2 - 4, v, t.f_negrito, 11, cor_valores or t.tinta)
                xx += cw
            c.setStrokeColor(self.pauta(t.papel)); c.setLineWidth(0.5 if sobrio else 0.6); c.line(x + 4, y, x + w - 4, y)
        if total:   # linha de total: fundo da cor de destaque, traço mais grosso em cima, valores à direita
            y = ytopo - 30 - nl * rh
            caixa(c, x + 2, y + 1, w - 4, rh - 2, 6, fill=t.tinto(t.acentos[0], 0.35) if not t.escuro else t.acentos[0])
            c.setStrokeColor(t.tinta if not t.escuro else t.suave); c.setLineWidth(1.2); c.line(x + 4, y + rh, x + w - 4, y + rh)
            cor_tot = t.tinta if not t.escuro else t.txt_acento
            ate = next((k for k in moeda if k > 0), len(colunas)) if moeda else min(2, len(colunas))   # o rótulo usa as colunas antes do dinheiro
            larg_rot = w * sum(fr for _, fr in colunas[:ate]) - 16
            txt(c, x + 10, y + rh / 2 - 4, cortar(c, total, t.f_negrito, 11.5, larg_rot), t.f_negrito, 11.5, cor_tot)
            xx = x
            for k, (tit, fr) in enumerate(colunas):
                cw = w * fr
                if k in moeda and k > 0: txt(c, xx + cw - 10, y + rh / 2 - 4, "R$", t.f_negrito, 10, cor_tot, "right")
                xx += cw
        return fim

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
        caixa(c, f.x0 + tw + k * cw + 2, y - 24, cw - 4, 24, 8, fill=t.acentos[i % 6] if k < 5 else t.tinto(t.acentos[(i + 2) % 6], 0.45))
        txt(c, f.x0 + tw + k * cw + cw / 2, y - 16, dn, t.f_negrito, 10, t.txt_acento if k < 5 else t.tinta, "center")
    semanas = calendar.Calendar(P.inicio_semana).monthdatescalendar(ano, m); rh = (y - 30 - ybase_grade) / len(semanas)
    for ri, sem in enumerate(semanas):
        yy = y - 30 - (ri + 1) * rh
        caixa(c, f.x0, yy + 3, tw - 6, rh - 6, 8, fill=t.botao)
        c.saveState(); c.translate(f.x0 + (tw - 6) / 2, yy + rh / 2); c.rotate(90)
        txt(c, 0, -3.5, "semana", t.f_negrito, TAM_MIN, t.botao_txt, "center"); c.restoreState()
        link(c, P.chave_semana(sem[0]), f.x0, yy + 3, tw - 6, rh - 6)
        for k, dt in enumerate(sem):
            xx = f.x0 + tw + k * cw; no_mes = dt.month == m
            fim_sem = k >= 5
            fundo_dia = (t.tinto(t.acentos[(i + 2) % 6], 0.2) if fim_sem else t.papel) if no_mes else t.fundo
            caixa(c, xx + 2, yy + 3, cw - 4, rh - 6, 10, fill=fundo_dia if not t.escuro else (t.caixa if no_mes else t.fundo),
                  stroke=misturar(t.papel, t.acentos[i % 6], 0.75) if not t.escuro else t.linha, lw=0.9)
            if no_mes:
                c.setFillColor(t.tinto(t.acentos[i % 6], 0.55) if not t.escuro else t.acentos[i % 6]); c.circle(xx + 17, yy + rh - 16, 10.5, fill=1, stroke=0)
                txt(c, xx + 17, yy + rh - 20, str(dt.day), t.f_negrito, 11.5, t.tinta if not t.escuro else t.txt_acento, "center")
                link(c, P.chave_semana(dt), xx + 2, yy + rh - 28, 28, 24)
    if f.em_pe: P.caixas_lado(c, f.x0, f.y0 + 236, f.largura, f.y0, caixas, i)
    else: P.caixas_lado(c, f.x0 + gw + 18, y, 250, f.y0, caixas, i)
