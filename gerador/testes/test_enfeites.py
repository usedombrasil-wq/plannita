"""Testes da biblioteca de enfeites e do relatório de palavras sem enfeite.
Rodar: .venv/bin/python -m unittest discover -s testes -t ."""
import contextlib, datetime, io, json, os, tempfile, unittest

from reportlab.lib.colors import white
from reportlab.pdfgen import canvas

from plannita import enfeites
from plannita.enfeites import CATALOGO, DA_CLIENTE, desenhar, reconhecer, registrar_faltante
from plannita import relatorio_enfeites as rel
from plannita.tema import tema_da_receita

# o que o Brenno pediu em 10/12/2026 (palavra que a cliente usaria -> enfeite esperado)
PEDIDOS = {
    "ursinho": "ursinho", "coelhinho": "coelhinho", "morango": "morango", "laço": "laco", "vela": "vela",
    "notas musicais": "notas", "fones de ouvido": "fones", "câmera": "camera", "avião": "aviao", "mala": "mala",
    "praia": "onda", "onda": "onda", "montanha": "montanha", "cacto": "cacto", "tulipa": "tulipa", "rosa": "rosa",
    "margarida": "margarida", "cerejeira": "cerejeira", "arco": "arco", "estetoscópio": "estetoscopio",
    "seringa": "seringa", "balança da justiça": "balanca", "régua": "regua", "lápis": "lapis", "maçã": "maca",
    "xícara de chá": "cha", "donut": "donut", "sorvete": "sorvete", "planeta": "planeta", "cometa": "cometa",
    "trevo": "trevo", "gota": "gota", "água": "gota",
    # os 15 da primeira leva
    "nuvem": "nuvem", "girassol": "girassol", "flor": "flor", "folha": "folha", "estrela": "estrela",
    "coração": "coracao", "lua": "lua", "borboleta": "borboleta", "patinha": "patinha", "café": "cafe",
    "livro": "livro", "planta": "planta", "cereja": "cereja", "arco-íris": "arco_iris", "concha": "concha",
}
MARCAS = ["hello kitty", "kitty", "disney", "mickey", "minnie", "sanrio", "snoopy", "pokemon", "pikachu",
          "barbie", "harry potter", "stitch", "cinnamoroll", "kuromi", "my melody", "pompompurin", "starbucks"]
TEMAS = [{"base": "livre"}, {"base": "dark_pastel"}, {"base": "zen"},
         {"base": "livre", "fundo": "#FBF3DC", "papel": "#FFFDF6", "tinta": "#4A3A1E", "marca": "#E8B83A",
          "acentos": ["#E8B83A", "#7FA35B", "#F2D98A", "#B9CF8E", "#D9A441", "#9DBF7A"]}]


class Biblioteca(unittest.TestCase):
    def test_tamanho(self):
        self.assertGreaterEqual(len(DA_CLIENTE), 50)

    def test_todo_pedido_tem_enfeite(self):
        for palavra, nome in PEDIDOS.items():
            with self.subTest(palavra=palavra):
                self.assertEqual(reconhecer(palavra), nome)

    def test_plural_maiuscula_e_acento(self):
        for palavra, nome in {"Morangos": "morango", "CORAÇÕES": "coracao", "arco íris": "arco_iris",
                              "Fone de ouvido": "fones", "arco de cabelo": "arco", "flor de cerejeira": "cerejeira"}.items():
            self.assertEqual(reconhecer(palavra), nome, palavra)

    def test_sem_personagem_nem_marca(self):
        for m in MARCAS:
            self.assertIsNone(reconhecer(m), m)
        texto = " ".join((n + " " + v[1] + " " + v[2]).lower() for n, v in CATALOGO.items())
        for m in MARCAS:
            self.assertNotIn(m, texto, m)

    def test_sinonimo_nao_repete_entre_enfeites(self):
        visto = {}
        for nome, v in CATALOGO.items():
            for p in v[2].split(","):
                k = enfeites._normal(p)
                self.assertNotIn(k, visto, f"'{p.strip()}' está em {visto.get(k)} e em {nome}")
                visto[k] = nome

    def test_desenha_nos_dois_estilos_em_todos_os_temas(self):
        for rt in TEMAS:
            t = tema_da_receita(rt)
            buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=(400, 400))
            for k, nome in enumerate(CATALOGO):
                with self.subTest(tema=rt["base"], enfeite=nome):
                    desenhar(c, nome, 100, 100, 30, t, k)                   # chapado (páginas)
                    desenhar(c, nome, 300, 300, 30, t, k, contorno=white)   # com contorno (figurinha)
                    desenhar(c, nome, 200, 200, 6, t, k, ang=20)            # bem pequeno, girado (abas)
            c.showPage(); c.save()
            self.assertTrue(buf.getvalue().startswith(b"%PDF"))

    def test_sem_tema_tambem_desenha(self):
        c = canvas.Canvas(io.BytesIO())
        for nome in CATALOGO: desenhar(c, nome, 50, 50, 20)


class Registro(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.antigo = enfeites.REGISTRO
        enfeites.REGISTRO = os.path.join(self.dir.name, "r.jsonl")

    def tearDown(self):
        enfeites.REGISTRO = self.antigo; self.dir.cleanup()

    def test_grava_sem_dado_pessoal(self):
        self.assertTrue(registrar_faltante("Unicórnio", "estrela"))
        self.assertFalse(registrar_faltante("maria@gmail.com", None))
        self.assertFalse(registrar_faltante("rua das flores 123", None))
        self.assertFalse(registrar_faltante("uma frase bem comprida demais aqui", None))
        with open(enfeites.REGISTRO, encoding="utf-8") as f: linhas = [json.loads(l) for l in f]
        self.assertEqual(len(linhas), 1)
        self.assertEqual(set(linhas[0]), {"data", "palavra", "usado"})
        self.assertEqual(linhas[0]["palavra"], "unicornio")


    def test_registra_uma_vez_por_pedido(self):
        gravadas = enfeites.registrar_pedido(["Unicórnios", "morango", "dinossauro", "unicórnios"], ["estrela", "brilho"])
        self.assertEqual(gravadas, ["unicornios", "dinossauro"])
        with open(enfeites.REGISTRO, encoding="utf-8") as f: linhas = [json.loads(l) for l in f]
        self.assertEqual([l["usado"] for l in linhas], ["estrela, brilho"] * 2)

    def test_tema_aceita_a_palavra_dela(self):
        t = tema_da_receita({"base": "livre", "enfeites": ["Morangos", "unicórnio", "laço"]})
        self.assertEqual(t.enfeites, ["morango", "laco"])


class Relatorio(unittest.TestCase):
    HOJE = datetime.date(2026, 12, 10)

    def _registro(self, linhas):
        f = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8")
        for l in linhas: f.write(l if isinstance(l, str) else json.dumps(l, ensure_ascii=False) + "\n")
        f.close(); self.addCleanup(os.unlink, f.name); return f.name

    def _l(self, dias_atras, palavra, usado="só cores"):
        return {"data": (self.HOJE - datetime.timedelta(days=dias_atras)).isoformat(), "palavra": palavra, "usado": usado}

    def test_conta_ordena_e_respeita_janela(self):
        r = self._registro([self._l(0, "unicornio", "estrela"), self._l(1, "unicornios", "estrela"), self._l(2, "unicornio"),
                            self._l(3, "dinossauro"), self._l(3, "dinossauro"), self._l(5, "abacate"),
                            self._l(20, "abacate"), self._l(20, "abacate"), self._l(20, "abacate")])
        semana = rel.relatorio(r, dias=7, hoje=self.HOJE)
        self.assertEqual([(x["palavra"], x["pedidos"]) for x in semana], [("unicornio", 3), ("dinossauro", 2), ("abacate", 1)])
        self.assertEqual(semana[0]["usado"], "estrela")
        self.assertEqual(semana[0]["ultima_vez"], "2026-12-10")
        tudo = rel.relatorio(r, dias=None, hoje=self.HOJE)
        self.assertEqual(tudo[0], {"palavra": "abacate", "pedidos": 4, "ultima_vez": "2026-12-05", "usado": "só cores"})

    def test_some_quando_o_enfeite_passa_a_existir(self):
        r = self._registro([self._l(0, "morango"), self._l(0, "unicornio")])   # morango entrou na biblioteca depois
        self.assertEqual([x["palavra"] for x in rel.relatorio(r, hoje=self.HOJE)], ["unicornio"])

    def test_aguenta_registro_vazio_e_linha_estragada(self):
        self.assertEqual(rel.relatorio("/caminho/que/nao/existe.jsonl", hoje=self.HOJE), [])
        r = self._registro(["isto não é json\n", '{"data": "ontem"}\n', self._l(0, "unicornio")])
        self.assertEqual(len(rel.relatorio(r, hoje=self.HOJE)), 1)

    def test_comando(self):
        r = self._registro([self._l(0, "unicornio"), self._l(0, "dinossauro"), self._l(0, "unicornio")])
        for args, esperado in ((["--tudo"], "unicornio"), (["--tudo", "--csv"], "palavra,pedidos,ultima_vez,usado")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out): rel.main(["--registro", r] + args)
            self.assertIn(esperado, out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out): rel.main(["--registro", r, "--tudo", "--top", "1"])
        self.assertNotIn("dinossauro", out.getvalue())


if __name__ == "__main__":
    unittest.main()
