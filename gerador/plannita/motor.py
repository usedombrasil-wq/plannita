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
from reportlab.lib.colors import white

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
        self.periodo = (primeiro, ultimo)   # dias fora dele (bordas da 1ª e da última semana) saem apagados e sem link
        self.tem_semanas = False   # o bloco "semana" liga; sem ele, os links de semana vão para o mês
        self.abas = [(MES_AB[m - 1], f"m{i}") for i, (a, m) in enumerate(self.meses)]  # abas laterais; None = sem abas
        self.abas_min = 12        # altura das abas = espaço / max(abas_min, nº de abas)
        self.atalhos = {}          # mês -> [(rótulo, chave)] das outras páginas mensais (plantões, água...)
        self._fitas = 0; self._pag = 0  # washi tapes já postas nesta página / nº da página (varia os adornos)
        self.cores_materias = {}   # concurso: cada matéria tem uma cor fixa no planner inteiro (e no caderno)
        self.abas_cores = None     # cores das abas laterais (o caderno usa as cores das matérias)
        self.tem_meses = True      # há páginas de mês (o ícone de mês leva a elas)
        self.nav_chaves = {}       # ícones do canto: "todo" e "notas" -> chave da página (se o planner tiver)
        self.etiquetas = []        # (nome, cor, chave) do que ela citou pelo nome: matérias e negócio (semana, rotina)
        self.grupos = {}           # categoria do índice -> [(rótulo, chave, cor ou None)]
        self.sessoes = []          # chaves das sessões livres (coluna do índice)
        self.divisorias = {}       # categoria -> chave da divisória

    def cor_materia(self, nome):
        """a mesma cor para a mesma matéria em qualquer página; na ordem em que as matérias aparecem"""
        import unicodedata
        k = unicodedata.normalize("NFKD", str(nome or "").strip().lower()).encode("ascii", "ignore").decode()
        ac = getattr(self.t, "etiquetas", None) or self.t.acentos
        if not k: return ac[0]
        if k not in self.cores_materias:
            n = len(self.cores_materias)
            cor = ac[n % len(ac)]
            if n >= len(ac):  # mais matérias que cores: a segunda volta mistura duas cores vizinhas (mesma claridade, outro tom)
                cor = misturar(cor, ac[(n + 2) % len(ac)], 0.5)
            self.cores_materias[k] = cor
        return self.cores_materias[k]

    # ------------------------------------------------------------ registro
    def add(self, chave, fn): self.paginas.append((chave, fn))

    def secao(self, rotulo, chave, descricao="", paginas=1, grupo=None, cor=None):
        self.secoes.append([rotulo, chave, descricao, paginas])
        if grupo: self.grupos.setdefault(grupo, []).append((rotulo, chave, cor))

    def no_periodo(self, data):
        return self.periodo[0] <= data <= self.periodo[1]

    def semana_do_periodo(self, data):
        """índice da semana que contém `data`, ou None se a semana não é do planner (nada de link para outro ano)"""
        i = (data - self.semanas[0]).days // 7
        return i if 0 <= i < len(self.semanas) else None

    def chave_semana(self, data):
        if not self.tem_semanas:
            i = next((k for k, (a, m) in enumerate(self.meses) if (a, m) == (data.year, data.month)), 0)
            return f"m{i}"
        i = (data - self.semanas[0]).days // 7
        return f"sem{max(0, min(i, len(self.semanas) - 1))}"

    # ------------------------------------------------------------ moldura
    def moldura(self, c, ativa=None, mes=None, abas=None, aba_ativa=None):
        """papel limpo, abas laterais numa cor só (meses; numa seção com abas próprias, as dela) e os ícones de
        navegação no canto superior direito (início, mês, semana, to-do, notas)"""
        t, f = self.t, self.f; W, A = f.w, f.h
        self._fitas = 0; self._pag += 1; self._mes_atual = mes
        c.setFillColor(t.fundo); c.rect(0, 0, W, A, fill=1, stroke=0)
        if t.estilo == "dark_pastel":
            grade(c, f.x0 - 10, f.y0 - 10, f.largura + 20, f.altura + 18, 22, t.padrao.get("risco", t.linha), 0.4)
        # abas laterais
        lista = abas if abas is not None else (self.abas or [])
        atv_i = aba_ativa if abas is not None else mes
        if lista:
            c.setFillColor(t.destaque_claro); c.rect(W - 40, 0, 2.2, A, fill=1, stroke=0)    # borda das folhas
            ah = (A - 40) / max(self.abas_min if abas is None else 7, len(lista))
            for i, item in enumerate(lista):
                rot, chave = item[0], item[1]; cor = item[2] if len(item) > 2 and item[2] else t.destaque
                if abas is None and self.abas_cores and i < len(self.abas_cores): cor = self.abas_cores[i]; item = (rot, chave, cor)
                y = A - 20 - (i + 1) * ah; atv = atv_i == i
                x = W - 36 - (8 if atv else 0); lw = 36 + (8 if atv else 0) + 10
                caixa(c, x, y + 2, lw, ah - 4, 7, fill=cor if not atv else misturar(cor, t.tinta, 0.18) if len(item) > 2 and item[2] else misturar(cor, t.tinta, 0.14))
                fundo_aba = misturar(cor, t.tinta, 0.16) if atv else cor
                cor_txt = max((t.tinta, H("#1E1B1A"), white), key=lambda k: contraste(k, fundo_aba))
                tam = caber(c, rot, t.f_negrito, 9.5, ah - 12, TAM_MIN)
                c.saveState(); c.translate(x + 18 + (4 if atv else 0), y + ah / 2); c.rotate(-90)
                txt(c, 0, -3.4, cortar(c, rot, t.f_negrito, tam, ah - 10), t.f_negrito, tam, cor_txt, "center"); c.restoreState()
                link(c, chave, W - 44, y + 2, 44, ah - 4)
        self._icones(c, mes)

    def _icones(self, c, mes):
        """ícones discretos no canto superior direito"""
        t, f = self.t, self.f; y = f.h - 40; s = 17
        mes_i = mes if mes is not None else 0
        itens = [("casa", "indice"), ("mes", f"m{mes_i}" if self.tem_meses else None),
                 ("semana", self.chave_semana_do_mes(mes_i) if self.tem_semanas else None),
                 ("todo", self.nav_chaves.get("todo")), ("notas", self.nav_chaves.get("notas"))]
        itens = [(n, k) for n, k in itens if k]
        x = f.x1 - s
        for nome, chave in reversed(itens):
            icone(c, nome, x, y, s, t.tinta)
            link(c, chave, x - 3, y - 3, s + 6, s + 6); x -= s + 11
        self._x_icones = x + s + 11

    def chave_semana_do_mes(self, i):
        ano, m = self.meses[i]
        return self.chave_semana(datetime.date(ano, m, 1))

    def titulo(self, c, s, sub=None, i=0, nav=True):
        """título no alto à esquerda: serifa (família A) ou caixa alta pequena espaçada (família B), o subtítulo
        depois de um fio, e um enfeite pequeno ao lado. Devolve o topo da área livre."""
        from .tema import espacado
        t, f = self.t, self.f; base = f.h - 54
        limite = getattr(self, "_x_icones", f.x1 - 160) - 150
        if t.familia == "A":
            tam = caber(c, s, t.f_titulo, min(30, t.tam_titulo * 0.95), limite - f.x0 - 140, 16)
            txt(c, f.x0, base, s, t.f_titulo, tam, t.tinta); w = c.stringWidth(s, t.f_titulo, tam)
        else:     # família B: caixa alta espaçada na fonte de título dela (a negrito, se a de título for cursiva)
            from . import fontes as _fs
            ft = t.f_negrito if t.f_titulo in _fs.SCRIPT.values() or "Caveat" in t.f_titulo or "Dancing" in t.f_titulo else t.f_titulo
            ss = s.upper(); tam = 17
            while tam > 11 and c.stringWidth(ss, ft, tam) + 2.2 * len(ss) > limite - f.x0 - 140: tam -= 0.5
            w = espacado(c, f.x0, base, ss, ft, tam, t.tinta, 2.2, alinha="left")
        x = f.x0 + w + 12
        if sub:
            c.setStrokeColor(t.tinta); c.setLineWidth(0.9); c.line(x, base - 2, x, base + 14); x += 10
            ss = cortar(c, sub.upper(), t.f_texto, 10.5, max(40, limite - x - 40))
            w2 = espacado(c, x, base + 1, ss, t.f_texto, 10.5, t.tinta, 1.4, alinha="left"); x += w2 + 12
        t.ornar(c, x + 12, base + 6, 11, i)
        self._y_titulo = base
        return base - 26

    def subabas(self, c, itens, ativa, y=None):
        """subabas em pílula, centradas embaixo do título (Mês · Visão geral · Reflexão mensal · Quadro de visão)"""
        from .tema import espacado
        t, f = self.t, self.f; tam = 8.5
        y = y if y is not None else f.h - 86
        ws = [sum(c.stringWidth(ch, t.f_negrito, tam) for ch in r.upper()) + 1.2 * len(r) + 24 for r, _ in itens]
        total = sum(ws) + 8 * (len(ws) - 1); x = f.x0 + (f.largura - total) / 2
        for (rot, chave), w in zip(itens, ws):
            atv = chave == ativa
            caixa(c, x, y, w, 19, 9.5, fill=t.destaque_claro if atv else None, stroke=t.linha_forte if not atv else t.destaque, lw=0.6)
            espacado(c, x + w / 2, y + 6, rot.upper(), t.f_negrito, tam, t.tinta, 1.2)
            link(c, chave, x, y, w, 19); x += w + 8
        return y - 12

    def navegar(self, c, ant=None, prox=None, rot=("‹", "›")):
        """setas de página anterior/próxima (séries: semanas, meses, cópias), à esquerda dos ícones"""
        t, f = self.t, self.f; y = f.h - 43; x = getattr(self, "_x_icones", f.x1 - 140) - 74
        for k, (chave, r) in enumerate(((ant, rot[0]), (prox, rot[1]))):
            xx = x + k * 32
            caixa(c, xx, y, 26, 22, 11, stroke=t.linha_forte if chave else t.linha, lw=0.6)
            txt(c, xx + 13, y + 6, r, t.f_negrito, 12, t.tinta if chave else t.linha, "center")
            if chave: link(c, chave, xx, y, 26, 22)

    def pilulas(self, c, itens, x, y, xmax, tam=10):
        """pílulas pequenas de atalho (contorno fino); devolve até onde foi"""
        t = self.t
        for k, (rot, chave) in enumerate(itens):
            w = c.stringWidth(rot, t.f_negrito, tam) + 20
            if x + w > xmax: break
            caixa(c, x, y, w, 22, 11, stroke=t.linha_forte, lw=0.6)
            txt(c, x + w / 2, y + 7, rot, t.f_negrito, tam, t.tinta, "center"); link(c, chave, x, y, w, 22); x += w + 6
        return x

    def etiqueta(self, c, x, y, texto, cor, tam=9.5, link_=None):
        """etiqueta de matéria/seção: pílula fina com a bolinha da cor dela; devolve a largura"""
        t = self.t; w = c.stringWidth(texto, t.f_negrito, tam) + 30
        caixa(c, x, y, w, 20, 10, fill=misturar(t.papel, cor, 0.22), stroke=misturar(t.papel, cor, 0.9), lw=0.6)
        c.setFillColor(cor); c.circle(x + 10, y + 10, 4, fill=1, stroke=0)
        txt(c, x + 19, y + 6.5, texto, t.f_negrito, tam, t.tinta)
        if link_: link(c, link_, x, y, w, 20)
        return w

    # ------------------------------------------------------------ peças
    def pauta(self, fundo):
        """cor das linhas de escrever: fina, quase preta"""
        return self.t.linha

    def fita(self, c, x, y, w, k=0, forcar=False):
        """páginas limpas: sem washi tape (a fita fica para a capa e os exemplos preenchidos)"""
        return

    def rotulo(self, c, x, y, w, titulo, check_=False, centro=False):
        """cabeçalho de caixa: caixa alta pequena e um fio fino embaixo; devolve o y do fio"""
        from .tema import espacado
        t = self.t; ss = cortar(c, titulo.upper(), t.f_negrito, 9.5, w - 30)
        if centro: espacado(c, x + w / 2, y - 12, ss, t.f_negrito, 9.5, t.tinta, 1.4)
        else: espacado(c, x + (20 if check_ else 0), y - 12, ss, t.f_negrito, 9.5, t.tinta, 1.4, alinha="left")
        if check_: tique(c, x + 2, y - 13, 9, t.tinta)
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.8); c.line(x, y - 18, x + w, y - 18)
        return y - 18

    def bloco(self, c, x, y, w, h, titulo, cor=None, tipo="linhas", gap=26, fita=True):
        """caixa sem preenchimento: rótulo em caixa alta, fio fino e o miolo (linhas, bolinhas de tarefa ou pontos)"""
        t = self.t
        topo = self.rotulo(c, x, y + h, w, titulo, check_=tipo == "checks")
        pt = t.linha
        if tipo == "linhas": linhas(c, x, y + 2, topo, w, gap, pt, 0.45)
        elif tipo == "checks":
            yy = topo - gap
            while yy > y + 4:
                c.setStrokeColor(t.linha_forte); c.setLineWidth(0.6); c.circle(x + 8, yy + 7, 4.2, fill=0, stroke=1)
                c.setStrokeColor(pt); c.setLineWidth(0.45); c.line(x + 18, yy, x + w, yy); yy -= gap
        elif tipo == "pontos": grade(c, x, y + 4, w, topo - y - 8, 16, pt, pontos=True, r=0.7)
        return topo

    def _bloco_a(self, c, x, y, w, h, titulo, cor, tipo, gap):
        return self.bloco(c, x, y, w, h, titulo, cor, tipo, gap)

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
        """tabela limpa: cabeçalho em caixa alta pequena com fio, linhas finas, divisórias finas entre colunas.
        colunas: [(título, fração)]; checks/circulos: índices de colunas; valores: {linha: [textos]}
        moeda: colunas de dinheiro ("R$" no cabeçalho, valores à direita); total: rótulo da linha de total;
        cor_cab: cor da matéria (bolinha no cabeçalho); cores_linhas: {linha: cor} bolinha na ponta da linha"""
        from .tema import espacado
        t = self.t; xx = x; nl = n + (1 if total else 0)
        if ybase is not None: rh = (ytopo - 26 - ybase) / nl
        fim = ytopo - 26 - nl * rh
        for k, (tit, fr) in enumerate(colunas):
            cw = w * fr; dx = 0
            if cor_cab is not None and k == 0:
                c.setFillColor(cor_cab); c.circle(xx + 8, ytopo - 12, 4.5, fill=1, stroke=0); dx = 14
            larg = cw - 12 - dx - (c.stringWidth("R$", t.f_negrito, 9) + 6 if k in moeda else 0)
            ss = cortar(c, tit.upper(), t.f_negrito, 9, larg)
            espacado(c, xx + 4 + dx, ytopo - 16, ss, t.f_negrito, 9, t.tinta, 1.1, alinha="left")
            if k in moeda: txt(c, xx + cw - 6, ytopo - 16, "R$", t.f_negrito, 9, t.tinta, "right")
            xx += cw
        c.setStrokeColor(t.linha_forte); c.setLineWidth(0.9); c.line(x, ytopo - 24, x + w, ytopo - 24)
        for r in range(n):
            y = ytopo - 26 - (r + 1) * rh
            if cores_linhas and r in cores_linhas:
                c.setFillColor(cores_linhas[r]); c.circle(x + 7, y + rh / 2, 3.6, fill=1, stroke=0)
            xx = x
            for k, (tit, fr) in enumerate(colunas):
                cw = w * fr
                if k in checks: check(c, xx + cw / 2 - 5.5, y + rh / 2 - 5.5, 11, t.linha_forte, 0.6, 2)
                if k in circulos:
                    for j in range(5):
                        c.saveState(); c.setStrokeColor(t.linha_forte); c.setLineWidth(0.6); c.circle(xx + 14 + j * 17, y + rh / 2, 5, fill=0, stroke=1); c.restoreState()
                if valores and r in valores and k < len(valores[r]) and valores[r][k]:
                    v = cortar(c, str(valores[r][k]), t.f_texto, 10.5, cw - 14)
                    if k in moeda: txt(c, xx + cw - 6, y + rh / 2 - 4, v, t.f_texto, 10.5, cor_valores or t.tinta, "right")
                    else: txt(c, xx + (16 if cores_linhas and k == 0 else 4), y + rh / 2 - 4, v, t.f_texto, 10.5, cor_valores or t.tinta)
                xx += cw
            c.setStrokeColor(t.linha); c.setLineWidth(0.45); c.line(x, y, x + w, y)
        xx = x   # divisórias verticais finas
        c.setStrokeColor(t.linha); c.setLineWidth(0.45)
        for k, (tit, fr) in enumerate(colunas[:-1]):
            xx += w * fr; c.line(xx, ytopo - 24, xx, fim)
        if total:
            y = fim
            caixa(c, x, y + 1, w, rh - 2, 0, fill=t.destaque_claro)
            c.setStrokeColor(t.linha_forte); c.setLineWidth(0.9); c.line(x, y + rh, x + w, y + rh)
            ate = next((k for k in moeda if k > 0), len(colunas)) if moeda else min(2, len(colunas))
            larg_rot = w * sum(fr for _, fr in colunas[:ate]) - 12
            espacado(c, x + 4, y + rh / 2 - 4, cortar(c, total.upper(), t.f_negrito, 10, larg_rot), t.f_negrito, 10, t.tinta, 1.2, alinha="left")
            xx = x
            for k, (tit, fr) in enumerate(colunas):
                cw = w * fr
                if k in moeda and k > 0: txt(c, xx + cw - 6, y + rh / 2 - 4, "R$", t.f_negrito, 9.5, t.tinta, "right")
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


# ============================================================ ícones (traço fino, desenhados em código)
def tique(c, x, y, s, cor, lw=1.1):
    c.saveState(); c.setStrokeColor(cor); c.setLineWidth(lw); c.setLineCap(1); c.setLineJoin(1)
    p = c.beginPath(); p.moveTo(x, y + s * 0.5); p.lineTo(x + s * 0.38, y + s * 0.12); p.lineTo(x + s, y + s * 0.9)
    c.drawPath(p, fill=0, stroke=1); c.restoreState()


def icone(c, nome, x, y, s, cor, lw=0.9):
    """casa, mes, semana, todo, notas — quadradinhos de s×s com canto em (x, y)"""
    c.saveState(); c.setStrokeColor(cor); c.setFillColor(cor); c.setLineWidth(lw); c.setLineJoin(1); c.setLineCap(1)
    if nome == "casa":
        p = c.beginPath(); p.moveTo(x + s * 0.1, y + s * 0.52); p.lineTo(x + s * 0.5, y + s * 0.92); p.lineTo(x + s * 0.9, y + s * 0.52)
        c.drawPath(p, fill=0, stroke=1)
        c.rect(x + s * 0.22, y + s * 0.08, s * 0.56, s * 0.5, fill=0, stroke=1)
        c.rect(x + s * 0.42, y + s * 0.08, s * 0.16, s * 0.26, fill=0, stroke=1)
    elif nome in ("mes", "semana"):
        c.roundRect(x + s * 0.06, y + s * 0.06, s * 0.88, s * 0.78, s * 0.12, fill=0, stroke=1)
        c.line(x + s * 0.06, y + s * 0.62, x + s * 0.94, y + s * 0.62)
        for k in (0.3, 0.7): c.line(x + s * k, y + s * 0.76, x + s * k, y + s * 0.96)
        if nome == "mes":     # pontinhos dos dias (sem letra miúda)
            for r in range(2):
                for k in range(3): c.circle(x + s * (0.28 + k * 0.22), y + s * (0.42 - r * 0.2), s * 0.05, fill=1, stroke=0)
        else:
            for k in range(3): c.line(x + s * 0.2, y + s * (0.46 - k * 0.13), x + s * 0.8, y + s * (0.46 - k * 0.13))
    elif nome == "todo":
        for k in range(3):
            yy = y + s * (0.72 - k * 0.3)
            c.rect(x + s * 0.06, yy, s * 0.2, s * 0.2, fill=0, stroke=1)
            c.line(x + s * 0.38, yy + s * 0.1, x + s * 0.94, yy + s * 0.1)
    elif nome == "notas":
        p = c.beginPath(); p.moveTo(x + s * 0.16, y + s * 0.04); p.lineTo(x + s * 0.16, y + s * 0.96); p.lineTo(x + s * 0.62, y + s * 0.96)
        p.lineTo(x + s * 0.86, y + s * 0.72); p.lineTo(x + s * 0.86, y + s * 0.04); p.close(); c.drawPath(p, fill=0, stroke=1)
        for k in range(3): c.line(x + s * 0.3, y + s * (0.56 - k * 0.15), x + s * 0.72, y + s * (0.56 - k * 0.15))
    c.restoreState()
