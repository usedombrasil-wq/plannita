"""Experimento do enfeite desenhado na hora: sanitizador, desenho, fila e fluxo (com API falsa)."""
import json, os, tempfile, unittest
from types import SimpleNamespace
from unittest import mock

from plannita import enfeite_ia, svg_enfeite
from plannita.tema import tema_da_receita

SVG_BOM = ('<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><g fill="#F9D77E"><circle cx="50" cy="55" r="30"/></g>'
           '<ellipse cx="40" cy="50" rx="4" ry="6" fill="#3B2F33"/><path d="M40 68 q10 8 20 0" fill="none" stroke="#3B2F33" stroke-width="3"/>'
           '<path d="M10,90 A 15 15 0 0 1 40,90 Z" fill="#9ED9C7"/></svg>')


class Falso:
    """cliente falso: devolve, em ordem, as respostas (texto) dadas"""
    def __init__(self, *textos):
        self.textos = list(textos); self.chamadas = 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create)); self.messages = self.beta.messages

    def _create(self, **kw):
        self.chamadas += 1
        u = SimpleNamespace(input_tokens=1000, output_tokens=500, cache_read_input_tokens=0, cache_creation_input_tokens=0)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.textos.pop(0))], stop_reason="end_turn", usage=u)


def nota(a=5, b=5, c=5): return json.dumps({"o_que_voce_ve": "x", "parece_o_objeto": a, "no_estilo": b, "livre_de_personagem_e_marca": c, "o_que_melhorar": "y"})


class TesteSanitizar(unittest.TestCase):
    def setUp(self): self.pal = svg_enfeite.paleta_papeis(tema_da_receita({"base": "plannita"}))

    def test_aceita_formas_simples_e_troca_cores_por_papeis(self):
        m = svg_enfeite.sanitizar(SVG_BOM, self.pal)
        self.assertEqual(len(m["elementos"]), 4)
        self.assertTrue(all(e["fill"] in svg_enfeite.PAPEIS + ["none"] for e in m["elementos"]))

    def test_recusa_o_perigoso(self):
        ruins = ['<svg><script>alert(1)</script></svg>', '<svg><image href="http://x/y.png"/></svg>',
                 '<svg><text x="1">oi</text></svg>', '<svg><circle onload="x()" r="1"/></svg>',
                 '<svg><defs><linearGradient id="g"/></defs></svg>', '<svg><circle r="3" style="fill:red"/></svg>',
                 '<!DOCTYPE svg [<!ENTITY a "x">]><svg/>', '<svg><path d="L 1 2"/></svg>', '<svg><circle r="2" fill="red"/></svg>',
                 '<svg>' + '<circle r="1" fill="#000000"/>' * 70 + '</svg>', 'x' * 20000, '<svg><use href="#a"/></svg>']
        for s in ruins:
            with self.assertRaises(svg_enfeite.SvgRecusado, msg=s[:40]): svg_enfeite.sanitizar(s, self.pal)

    def test_desenha_e_repinta_com_o_tema(self):
        m = svg_enfeite.sanitizar(SVG_BOM, self.pal)
        a = enfeite_ia.png_modelo(m, tema_da_receita({"base": "plannita"}), 120)
        b = enfeite_ia.png_modelo(m, tema_da_receita({"base": "livre", "acentos": ["#2E86AB"] * 6, "marca": "#2E86AB"}), 120)
        self.assertTrue(a.startswith(b"\x89PNG")); self.assertNotEqual(a, b)


class TesteFluxo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(); self.env = mock.patch.dict(os.environ, {"ENFEITES_IA_DIR": self.dir, "ENFEITE_IA_ATIVO": "1"})
        self.env.start(); enfeite_ia._carregar_aprovados.cache = None
        self.tema = tema_da_receita({"base": "plannita"})

    def tearDown(self): self.env.stop(); enfeite_ia._carregar_aprovados.cache = None

    def test_desligado_nao_chama_api(self):
        with mock.patch.dict(os.environ, {"ENFEITE_IA_ATIVO": ""}):
            f = Falso(); r = enfeite_ia.desenhar_palavra("capivara", self.tema, f)
        self.assertFalse(r["aceito"]); self.assertEqual(f.chamadas, 0)

    def test_aceito_vai_para_pendentes_e_desenha_no_planner(self):
        f = Falso(SVG_BOM, nota())
        r = enfeite_ia.desenhar_palavra("capivara", self.tema, f)
        self.assertTrue(r["aceito"]); self.assertEqual(f.chamadas, 2)
        self.assertEqual([e["palavra"] for e in enfeite_ia.listar("pendentes")], ["capivara"])
        f2 = Falso(); r2 = enfeite_ia.desenhar_palavra("Capivara", self.tema, f2)   # reaproveita, sem API
        self.assertTrue(r2["reaproveitado"]); self.assertEqual(f2.chamadas, 0)
        from plannita.planner import gerar_planner
        from plannita.verificar import links_quebrados
        rec = {"nome": "Ana", "ano": 2027, "tema": {"base": "livre", "enfeites": [r["nome"], "flor"]}, "capa": {"titulo": "Teste"},
               "paginas": [{"bloco": "notas"}]}
        pdf, info = gerar_planner(rec)
        self.assertEqual(info["tema"]["enfeites"][0], r["nome"]); self.assertEqual(links_quebrados(pdf)[1], [])

    def test_reprovado_redesenha_uma_vez_e_desiste(self):
        f = Falso(SVG_BOM, nota(2, 5, 5), SVG_BOM, nota(3, 4, 5))
        r = enfeite_ia.desenhar_palavra("lhama", self.tema, f)
        self.assertFalse(r["aceito"]); self.assertEqual(r["desenhos"], 2); self.assertEqual(enfeite_ia.listar("pendentes"), [])

    def test_svg_perigoso_e_recusado_antes_da_nota(self):
        f = Falso('<svg><script>x</script></svg>', SVG_BOM, nota())
        r = enfeite_ia.desenhar_palavra("polvo", self.tema, f)
        self.assertTrue(r["aceito"]); self.assertIn("checagem", r["notas"][0]["erro"])

    def test_marca_ou_personagem_reprova(self):
        f = Falso(SVG_BOM, nota(5, 5, 2), SVG_BOM, nota(5, 5, 1))
        self.assertFalse(enfeite_ia.desenhar_palavra("foguete", self.tema, f)["aceito"])

    def test_aprovar_vira_biblioteca_e_recusar_some(self):
        r = enfeite_ia.desenhar_palavra("pipoca", self.tema, Falso(SVG_BOM, nota()))
        enfeite_ia.decidir(r["nome"][3:], True)
        self.assertEqual(enfeite_ia.reconhecer_ia("pipocas"[:-1]), r["nome"])
        self.assertIn(r["nome"], tema_da_receita({"base": "livre", "enfeites": ["pipoca"]}).enfeites)
        enfeite_ia.decidir(r["nome"][3:], False)
        self.assertIsNone(enfeite_ia.reconhecer_ia("pipoca"))                       # não é oferecido para ninguém novo
        self.assertNotIn(r["nome"], tema_da_receita({"base": "livre", "enfeites": ["pipoca"]}).enfeites)
        self.assertIsNotNone(enfeite_ia.modelo_de(r["nome"]))                       # mas a receita que já usa continua igual
        self.assertIsNone(enfeite_ia.desenhar_palavra("pipoca", self.tema, Falso())["nome"])  # e não é redesenhada

    def test_completar_receita_poe_o_novo_na_frente(self):
        rec = {"tema": {"base": "livre", "enfeites": ["estrela", "brilho", "folha"], "enfeites_pedidos": ["capivara", "estrelinhas"]}}
        res = enfeite_ia.completar_receita(rec, Falso(SVG_BOM, nota()))
        self.assertEqual(len(res), 1); self.assertTrue(rec["tema"]["enfeites"][0].startswith("ia:"))
        self.assertEqual(len(rec["tema"]["enfeites"]), 3)

    def test_api_fora_nao_derruba(self):
        class Quebrado(Falso):
            def _create(self, **kw): raise RuntimeError("fora")
        r = enfeite_ia.desenhar_palavra("girafa", self.tema, Quebrado())
        self.assertFalse(r["aceito"]); self.assertIn("API", r["motivo"])


class TestePdfiumEmThreads(unittest.TestCase):
    def test_previas_em_paralelo_nao_derrubam(self):
        """o serviço atende em várias threads; sem a trava o pdfium derruba o processo (SIGABRT)"""
        from concurrent.futures import ThreadPoolExecutor
        from plannita.planner import gerar_planner
        from plannita.verificar import png_paginas
        pdf, _ = gerar_planner({"nome": "Ana", "ano": 2027, "tema": {"base": "plannita"}, "capa": {"titulo": "T"}, "paginas": [{"bloco": "notas"}]})
        tema = tema_da_receita({"base": "plannita"})
        with ThreadPoolExecutor(6) as ex:
            fut = [ex.submit(png_paginas, pdf, [0, 1, 2], 0.3) for _ in range(6)] + \
                  [ex.submit(enfeite_ia.png_biblioteca, "gatinho", tema, 80) for _ in range(6)]
            self.assertTrue(all(f.result() for f in fut))


class TesteSemelhanca(unittest.TestCase):
    def test_biblioteca_por_semelhanca_antes_de_desenhar(self):
        from plannita.enfeites import reconhecer
        casos = {"cacto em vaso": "cacto", "cactos": "cacto", "florzinhas": "flor", "estrelinha": "estrela",
                 "corações": "coracao", "girasol": "girassol", "gato preto": "gatinho", "livros de romance": "livro"}
        for palavra, enfeite in casos.items():
            self.assertEqual(reconhecer(palavra), enfeite, palavra)
        for palavra in ("capivara", "lhama", "foguete", "pato"):
            self.assertIsNone(reconhecer(palavra), palavra)
        self.assertEqual(enfeite_ia.palavras_faltando(["cacto em vaso", "capivara", "Capivaras"]), ["capivara"])


def _sse(texto, passo=25):
    """eventos de texto como o SDK entrega no streaming (snapshot = tudo o que chegou até agora)"""
    return [SimpleNamespace(type="text", text=texto[i:i + passo], snapshot=texto[: i + passo]) for i in range(0, len(texto), passo)]


class TesteDesenhoEmParalelo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.env = mock.patch.dict(os.environ, {"ENFEITES_IA_DIR": self.dir, "ENFEITE_IA_ATIVO": "1"}); self.env.start()
        enfeite_ia._carregar_aprovados.cache = None

    def tearDown(self): self.env.stop(); enfeite_ia._carregar_aprovados.cache = None

    def test_enfeite_comeca_antes_da_receita_terminar(self):
        import threading
        from plannita import ia
        from testes.test_ia import RESP, boa
        d = boa(); d["tema"]["enfeites_pedidos"] = ["capivara", "cacto em vaso"]
        texto = json.dumps(d, ensure_ascii=False)
        comecou_durante = threading.Event(); ordem = []

        class Fluxo:
            def __init__(s, kw): s.kw = kw
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def __iter__(s):
                for ev in _sse(texto):
                    ordem.append("pedaco")
                    yield ev
                    if any(t.name.startswith("enfeite") for t in threading.enumerate()): comecou_durante.set()
            def get_final_message(s):
                ordem.append("fim")
                u = SimpleNamespace(input_tokens=1000, output_tokens=900, cache_read_input_tokens=0, cache_creation_input_tokens=0)
                return SimpleNamespace(content=[SimpleNamespace(type="text", text=texto)], stop_reason="end_turn", usage=u)

        class CliReceita:
            def __init__(s):
                s.beta = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: Fluxo(kw), create=None))
                s.messages = s.beta.messages

        class Lento(Falso):
            def _create(s, **kw):
                import time; time.sleep(0.3); return super()._create(**kw)

        s = ia.gerar_receita(RESP | {"texto": RESP["texto"] + " Quero capivara e cacto em vaso."},
                             cliente=CliReceita(), cliente_enfeite=Lento(SVG_BOM, nota()))
        self.assertEqual(s.origem, "ia", s.problemas)
        self.assertTrue(comecou_durante.is_set(), "o desenho só começou depois da receita")
        self.assertEqual([e["palavra"] for e in s.enfeites_ia], ["capivara"])      # cacto veio da biblioteca
        self.assertTrue(s.receita["tema"]["enfeites"][0].startswith("ia:"))

    def test_teto_desliga_o_desenho(self):
        from plannita import ia
        from testes.test_ia import RESP, ClienteFalso, boa
        d = boa(); d["tema"]["enfeites_pedidos"] = ["capivara"]
        s = ia.gerar_receita(RESP, cliente=ClienteFalso(d), desenhar_enfeites=False, cliente_enfeite=Falso())
        self.assertEqual(s.origem, "ia", s.problemas)
        self.assertEqual(s.enfeites_ia, []); self.assertFalse(any(str(e).startswith("ia:") for e in s.receita["tema"].get("enfeites", [])))


@unittest.skipUnless(os.environ.get("DATABASE_URL_TESTE"), "sem Postgres de teste (DATABASE_URL_TESTE)")
class TesteFilaNoPostgres(unittest.TestCase):
    def setUp(self):
        from plannita import banco
        self.env = mock.patch.dict(os.environ, {"DATABASE_URL": os.environ["DATABASE_URL_TESTE"], "ENFEITE_IA_ATIVO": "1"})
        self.env.start(); enfeite_ia._carregar_aprovados.cache = None; enfeite_ia._MODELOS.clear()
        banco.executar("delete from enfeites_ia"); banco.executar("delete from palavras_sem_enfeite")

    def tearDown(self): self.env.stop(); enfeite_ia._carregar_aprovados.cache = None

    def test_fila_e_palavras_no_banco(self):
        from plannita import banco
        from plannita.enfeites import registrar_faltante
        from plannita.relatorio_enfeites import relatorio
        tema = tema_da_receita({"base": "plannita"})
        r = enfeite_ia.desenhar_palavra("capivara", tema, Falso(SVG_BOM, nota()))
        self.assertTrue(r["aceito"])
        self.assertEqual([e["palavra"] for e in enfeite_ia.listar("pendentes")], ["capivara"])
        self.assertEqual(enfeite_ia.desenhar_palavra("capivaras", tema, Falso())["reaproveitado"], False)  # outra palavra
        enfeite_ia.decidir(r["nome"][3:], True)
        self.assertEqual(enfeite_ia.reconhecer_ia("capivarinha"), r["nome"])
        self.assertEqual(banco.executar("select status from enfeites_ia where id=%s", (r["nome"][3:],), um=True)["status"], "aprovados")
        registrar_faltante("lhama", "estrela"); registrar_faltante("lhama", None)
        self.assertEqual(relatorio(dias=1)[0]["palavra"], "lhama"); self.assertEqual(relatorio(dias=1)[0]["pedidos"], 2)
