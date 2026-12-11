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
                # folha de figurinhas: cada uma precisa de ar em volta pro laço do app; conferida a olho (rodada final)
                self.assertLessEqual(v, 0.25 if nome == "Figurinhas" else 0.2, f"{nome} ({fmt}) com {v:.0%} em branco")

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
        # qualidade 3: sem escolha, a capa padrão é a "aura" (cor/degradê + ano gigante), às vezes a cursiva
        self.assertEqual(vistas, {"aura", "cursiva"})


if __name__ == "__main__":
    unittest.main()


class TesteRegrasNovas(unittest.TestCase):
    def _rec(self, titulo="Meu ano", **tema):
        r = _ler("02-lara-nuvens.json"); r["capa"]["titulo"] = titulo; r["tema"].update(tema); return r

    def test_clube_reprova_estadio_e_cores_passam(self):
        from plannita.checagem import checar
        for t in ("Planner do Mengão", "Sou flamenguista", "Timão 2027", "Corinthians"):
            self.assertFalse(checar(self._rec(t)).ok, t)
        for t in ("Dia de jogo no Maracanã", "Meu time do coração", "Santos e praia", "Vermelho e preto"):
            self.assertTrue(checar(self._rec(t)).ok, t)

    def test_ia_pode_pedir_capa_selo(self):
        from plannita import ia
        self.assertIn("selo", ia.schema_ia()["properties"]["tema"]["properties"]["capa"]["enum"])
        self.assertEqual(tema_da_receita(self._rec(capa="selo")["tema"]).capa_estilo, "selo")

    def test_combinacao_de_fontes(self):
        from plannita import fontes
        tm = {"base": "livre", "fontes": "elegante"}
        t = tema_da_receita(tm)
        self.assertEqual((t.fonte_titulo, t.fonte_texto), fontes.COMBINACOES["elegante"][:2])
        self.assertEqual(tema_da_receita({**tm, "fonte_titulo": "Caveat"}).fonte_titulo, "Caveat")   # explícita manda
