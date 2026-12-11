"""Rodada de beleza: letra mínima, espaço vazio, cor forte, capas desenhadas."""
import glob, json, os, unittest
from unittest import mock

from reportlab.pdfgen.canvas import Canvas

from plannita.cores import contraste
from plannita.planner import gerar_planner
from plannita.tema import PRESETS, COMPOSICOES, tema_da_receita
from plannita.verificar import links_quebrados

AQUI = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(os.path.dirname(AQUI), "exemplos_v2")
LAY = os.path.join(AQUI, "receitas_layout")


def _ler(nome):
    if not nome.startswith(("01", "02")): return json.load(open(os.path.join(LAY, nome), encoding="utf-8"))
    with open(os.path.join(EX, nome), encoding="utf-8") as f: return json.load(f)


class TesteBeleza(unittest.TestCase):
    def test_nenhuma_letra_abaixo_de_9pt(self):
        tamanhos = []
        orig = Canvas.setFont
        def grava(self_, nome, tam, *a, **k):
            tamanhos.append(tam); return orig(self_, nome, tam, *a, **k)
        with mock.patch.object(Canvas, "setFont", grava):
            for arq in ("10-todos-os-blocos.json", "01-julia-girassol.json", "09-minimalista-calmo.json"):
                for fmt in ("deitado", "em_pe"):
                    r = _ler(arq); r["formato"] = fmt; gerar_planner(r)
        self.assertGreaterEqual(min(tamanhos), 9)

    def test_espaco_vazio_ate_20_por_cento(self):
        from ferramentas.espaco import medir
        for fmt in ("deitado", "em_pe"):
            r = _ler("10-todos-os-blocos.json"); r["formato"] = fmt
            for nome, v in medir(r):
                self.assertLessEqual(v, 0.2, f"{nome} ({fmt}) com {v:.0%} em branco")

    def test_cor_forte_em_todo_tema(self):
        for base in PRESETS:
            t = tema_da_receita({"base": base})
            self.assertGreaterEqual(contraste(t.forte, t.fundo), 3.0, base)
            self.assertGreaterEqual(contraste(t.forte_txt, t.forte), 4.5, base)
            for a in t.acentos:
                for k in (0.16, 0.34):
                    self.assertGreaterEqual(contraste(t.suave, t.tinto(a, k)), 4.5, base)
                    self.assertGreaterEqual(contraste(t.tinta, t.tinto(a, k)), 4.5, base)
            if not t.escuro:
                for a in t.acentos: self.assertGreaterEqual(contraste(a, t.papel), 1.3, base)

    def test_cores_calmas_nao_ficam_lavadas(self):
        t = tema_da_receita(_ler("09-minimalista-calmo.json")["tema"])
        for a in t.acentos: self.assertGreaterEqual(contraste(a, t.papel), 1.4)

    def test_capas_desenhadas_nos_dois_formatos(self):
        r = _ler("02-lara-nuvens.json")
        for cp in ("canto", "padrao", "faixa", None):
            for fmt in ("deitado", "em_pe"):
                x = json.loads(json.dumps(r)); x["formato"] = fmt; x["tema"]["capa"] = cp
                pdf, info = gerar_planner(x)
                self.assertEqual(links_quebrados(pdf)[1], [])
                self.assertIn(info["tema"]["capa"], COMPOSICOES)

    def test_capa_sem_escolha_e_estavel(self):
        a = tema_da_receita({"base": "livre", "enfeites": ["flor"]}).capa_estilo
        self.assertEqual(a, tema_da_receita({"base": "livre", "enfeites": ["flor"]}).capa_estilo)
        vistas = {tema_da_receita({"base": "livre", "enfeites": [e]}).capa_estilo for e in ("flor", "nuvem", "lua", "cafe", "gota", "livro", "rosa")}
        self.assertGreaterEqual(len(vistas), 3)


if __name__ == "__main__":
    unittest.main()
