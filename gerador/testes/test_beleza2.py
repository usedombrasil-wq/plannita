"""Rodada de beleza 2: famílias A e B, fontes do seletor, capas novas, home, frase da semana, figurinhas de frase."""
import copy, io, json, os, unittest, zipfile
from reportlab.pdfgen import canvas
from reportlab.pdfbase.ttfonts import TTFont
from plannita import fontes
from plannita.base import quebrar_equilibrado
from plannita.enfeites import reconhecer, CATALOGO
from plannita.extras import gerar_figurinhas
from plannita.planner import gerar_planner
from plannita.tema import tema_da_receita
from plannita.verificar import links_quebrados

AQUI = os.path.dirname(__file__); RAIZ = os.path.join(AQUI, "..")
ACENTOS = "çãõéêáíóúâôàÇÃÕÉÊ"


def _receita(**mud):
    with open(os.path.join(RAIZ, "exemplos_v2", "01-julia-girassol.json"), encoding="utf-8") as f: r = json.load(f)
    r = copy.deepcopy(r); r.update(mud)
    return r


class TestFontes(unittest.TestCase):
    def test_seis_combinacoes_do_guia(self):
        self.assertEqual(set(fontes.COMBINACOES), {"elegante", "editorial", "caderno", "romantica", "fofa", "retro"})
        self.assertEqual(set(fontes.NOMES), set(fontes.COMBINACOES))

    def test_licenca_ofl_e_acentos(self):
        for arq in ("DMSerifDisplay-Regular", "Fraunces", "DancingScript", "Shrikhand-Regular"):  # Fraunces: licença do repo oficial
            nome_lic = {"DMSerifDisplay-Regular": "DMSerifDisplay", "Shrikhand-Regular": "Shrikhand"}.get(arq, arq)
            with open(os.path.join(RAIZ, "fontes", "licencas", f"OFL-{nome_lic}.txt"), encoding="utf-8") as f:
                self.assertIn("SIL OPEN FONT LICENSE Version 1.1", f.read())
        for k, (tit, tex, scr) in fontes.COMBINACOES.items():
            for arq in (fontes.titulo(tit)[0], fontes.texto(tex)[0], fontes.script(scr)):
                face = TTFont(arq + "_acento", os.path.join(RAIZ, "fontes", arq + ".ttf")).face
                self.assertFalse([ch for ch in ACENTOS if ord(ch) not in face.charToGlyph], f"{k}: {arq}")

    def test_fonte_vai_embutida_no_pdf(self):
        import re
        for k in fontes.COMBINACOES:
            r = _receita(); r["tema"] = {"base": "livre", "fontes": k}; r["paginas"] = r["paginas"][:4]
            pdf, _ = gerar_planner(r)
            self.assertIn(b"/FontFile2", pdf)                       # TrueType embutida (subconjunto)
            nomes = {n.decode() for n in re.findall(rb"/BaseFont /([^\s/>]+)", pdf)}
            arq = fontes.titulo(fontes.COMBINACOES[k][0])[0]
            self.assertTrue(any(arq.split("-")[0] in n for n in nomes), f"{k}: {arq} fora do PDF ({nomes})")


class TestFamilias(unittest.TestCase):
    def test_familia_padrao_por_estetica(self):
        self.assertEqual(tema_da_receita({"base": "zen"}).familia, "A")
        self.assertEqual(tema_da_receita({"base": "syllabus"}).familia, "A")
        self.assertEqual(tema_da_receita({"base": "visao"}).familia, "B")
        self.assertEqual(tema_da_receita({"base": "visao", "familia": "A"}).familia, "A")

    def test_familia_a_livre_creme_serifa_um_enfeite(self):
        t = tema_da_receita({"base": "livre", "familia": "A", "enfeites": ["lua", "estrela", "flor"]})
        self.assertEqual(t.fonte_titulo, fontes.COMBINACOES["elegante"][0])
        self.assertEqual(len(t.enfeites), 1)
        self.assertIn(t.capa_estilo, ("aura", "cursiva"))

    def test_familia_a_um_enfeite_por_pagina(self):
        t = tema_da_receita({"base": "livre", "familia": "A", "enfeites": ["lua"]})
        c = canvas.Canvas(io.BytesIO())
        for _ in range(4): t.ornar(c, 10, 10, 8)
        self.assertEqual(t.ornados, 1)

    def test_capas_e_home_nos_dois_formatos_sem_link_quebrado(self):
        for capa in ("ano", "arcos"):
            for fmt in ("deitado", "em_pe"):
                r = _receita(formato=fmt, frases=["Devagar também é caminho"])
                r["tema"] = {"base": "livre", "familia": "A", "capa": capa}
                r["paginas"] = [{"bloco": "home", "params": {"lembretes": ["Lição de casa"]}}] + r["paginas"]
                pdf, info = gerar_planner(r)
                total, ruins = links_quebrados(pdf)
                self.assertEqual(ruins, [], f"{capa}/{fmt}"); self.assertGreater(total, 100)

    def test_capa_ano_em_estetica(self):
        r = _receita(); r["tema"] = {"base": "zen", "capa": "ano"}
        self.assertEqual(tema_da_receita(r["tema"]).capa_estilo, "ano")
        gerar_planner(r)


class TestCapasEContraste(unittest.TestCase):
    def test_familia_a_contraste_de_leitura(self):
        from plannita.cores import contraste
        from plannita.motor import Planner
        from plannita.formato import de as formato_de
        for rt in ({"base": "zen"}, {"base": "syllabus"}, {"base": "livre", "familia": "A"},
                   {"base": "visao", "familia": "A"}):
            t = tema_da_receita(rt)
            P = Planner(t, formato_de("deitado"), 2027)
            for fundo in (t.fundo, t.papel):
                self.assertGreaterEqual(contraste(t.tinta, fundo), 4.5, rt)
                self.assertGreaterEqual(contraste(t.suave, fundo), 4.5, rt)
                self.assertGreaterEqual(contraste(P.pauta(fundo), fundo), 4.5, rt)
                self.assertGreaterEqual(contraste(t.linha_forte, fundo), 4.5, rt)
            for cor in t.acentos:   # etiqueta de seção e abas: texto sobre o tom suave
                for k in (0.5, 0.6, 0.85):
                    self.assertGreaterEqual(contraste(t.txt_acento, t.tinto(cor, k)), 4.5, (rt, k))

    def test_titulo_da_capa_ano_tem_um_terco_do_ano(self):
        """mede no desenho: tamanho da fonte do título >= 1/3 do tamanho dos algarismos do ano"""
        from plannita import tema as tm
        tamanhos = []
        orig = tm.txt
        def espiao(c, x, y, s, f, tam, *a, **k):
            tamanhos.append((s, tam)); return orig(c, x, y, s, f, tam, *a, **k)
        tm.txt = espiao
        try:
            for titulo in ("Rumo ao INSS", "Quitando minhas dívidas uma por uma", "Rotina calma"):
                for fmt in ("deitado", "em_pe"):
                    tamanhos.clear()
                    r = _receita(formato=fmt); r["tema"] = {"base": "syllabus", "capa": "ano"}
                    r["capa"] = {"titulo": titulo}; r["paginas"] = r["paginas"][:2]
                    gerar_planner(r)
                    ano = max(tam for s, tam in tamanhos if s in ("20", "27"))
                    tit = max(tam for s, tam in tamanhos if s and s in titulo and s not in ("20", "27"))
                    self.assertGreaterEqual(tit, ano / 3, (titulo, fmt, tit, ano))
        finally:
            tm.txt = orig

    def test_tres_capas_da_familia_a_e_b_sem_caixinha(self):
        vistas = {tema_da_receita({"base": "livre", "familia": "A", "acentos": [a]}).capa_estilo
                  for a in ("#C9A98C", "#A7B89A", "#D9B8B0", "#B7C4CF", "#E3CFA6", "#BFA6B8", "#AAB0C0", "#C0B0A0")}
        self.assertEqual(vistas, {"aura", "cursiva"})          # qualidade 3: capa padrão nas duas famílias
        b = {tema_da_receita({"base": "livre", "familia": "B", "acentos": [a]}).capa_estilo
             for a in ("#F4A6B8", "#9ED9C7", "#B9A6E8", "#A9CFE8", "#F7C59F", "#F9D77E")}
        self.assertTrue(b <= {"aura", "cursiva"}, b)
        for capa in ("editorial",):
            for fmt in ("deitado", "em_pe"):
                r = _receita(formato=fmt); r["tema"] = {"base": "zen", "capa": capa}; gerar_planner(r)


class TestKit(unittest.TestCase):
    def test_quebra_equilibrada(self):
        c = canvas.Canvas(io.BytesIO()); f = fontes.titulo("Fredoka")[0]
        self.assertEqual(quebrar_equilibrado(c, "Psicologia no céu", f, 84, 480), ["Psicologia", "no céu"])

    def test_cofrinho(self):
        self.assertIn("cofrinho", CATALOGO)
        for p in ("cofrinho", "porquinho", "poupança"): self.assertEqual(reconhecer(p), "cofrinho")

    def test_frases_da_semana_passam_pela_trava_de_saude(self):
        from plannita.checagem import checar
        r = _receita(frases=["Tomar o remédio 20 mg"])
        self.assertFalse(checar(r).ok)

    def test_figurinhas_de_frase_nos_4_estilos(self):
        r = _receita(); r["extras"] = {"figurinhas": {"frases": ["Bora!", "Você consegue", "Orgulho de mim", "Respira"]}}
        zbuf, info = gerar_figurinhas(r)
        nomes = zipfile.ZipFile(io.BytesIO(zbuf)).namelist()
        self.assertGreaterEqual(sum("frase-" in n for n in nomes), 4)


if __name__ == "__main__":
    unittest.main()
