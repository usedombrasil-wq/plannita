"""Gerador v2: receita -> PDF, checagem, blocos nos dois formatos, extras, conversor v1 e serviço."""
import copy, glob, io, json, os, sys, unittest, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pypdf import PdfReader
from plannita.blocos import BLOCOS, INTERNOS, catalogo
from plannita.checagem import checar
from plannita.conversor import receita_do_pedido, receita_padrao, ESTETICA_V1
from plannita.extras import gerar_caderno, gerar_figurinhas
from plannita.planner import gerar_planner, ErroReceita
from plannita.verificar import links_quebrados

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXEMPLOS = sorted(glob.glob(os.path.join(RAIZ, "exemplos_v2", "*.json")))
def carregar(p):
    with open(p, encoding="utf-8") as f: return json.load(f)
BASE = {"ano": 2027, "capa": {"titulo": "Teste"}, "paginas": [{"bloco": "indice"}]}

# parâmetros mínimos para os blocos que não têm padrão
MINIMOS = {"tabela": {"colunas": ["Coisa", "Feito"]}, "edital": {"materias": [{"nome": "Português", "topicos": ["Crase"]}]},
           "ciclo_estudos": {"materias": [{"nome": "Português", "horas": 2}]}, "materias": {"materias": ["Anatomia", "Histologia"]}}


def receita(**k):
    r = copy.deepcopy(BASE); r.update(k); return r


class Exemplos(unittest.TestCase):
    def test_oito_receitas_metade_em_pe_zero_links_quebrados(self):
        self.assertEqual(len(EXEMPLOS), 8)
        formatos = []
        for arq in EXEMPLOS:
            with self.subTest(arq=os.path.basename(arq)):
                pdf, info = gerar_planner(carregar(arq))
                n, quebrados = links_quebrados(pdf)
                self.assertGreater(n, 100); self.assertEqual(quebrados, [])
                self.assertEqual(len(PdfReader(io.BytesIO(pdf)).pages), info["paginas"])
                self.assertEqual(len(info["previa"]), 4)
                formatos.append(info["formato"])
        self.assertEqual(formatos.count("em_pe"), 4)

    def test_todo_bloco_nos_dois_formatos(self):
        for formato in ("deitado", "em_pe"):
            for nome, b in BLOCOS.items():
                if nome in ("capa", "indice") or nome in INTERNOS: continue
                with self.subTest(bloco=nome, formato=formato):
                    pg = {"bloco": nome, "params": MINIMOS.get(nome, {})}
                    if "mensal" in b.repetir: pg["repetir"] = "mensal"
                    pdf, _ = gerar_planner(receita(formato=formato, paginas=[pg]))
                    self.assertEqual(links_quebrados(pdf)[1], [])

    def test_capa_e_indice_entram_sozinhos_e_mes_garante_as_abas(self):
        pdf, info = gerar_planner(receita(paginas=[{"bloco": "notas"}]))
        self.assertEqual(info["secoes"], ["Mês", "Notas", "Figurinhas"])   # figurinhas: todo planner traz
        self.assertEqual(info["paginas"], 2 + 1 + 12 + 1 + 1)  # + divisória do planejamento + figurinhas (com notas, sem sessões extras)
        pdf, info = gerar_planner(receita(paginas=[{"bloco": "notas"}], abas_laterais="nenhuma"))
        self.assertEqual(info["paginas"], 3 + 1)

    def test_edital_uma_pagina_por_materia(self):
        mats = [{"nome": f"Matéria {i}"} for i in range(5)]
        _, info = gerar_planner(receita(abas_laterais="nenhuma", paginas=[{"bloco": "edital", "params": {"materias": mats}}]))
        self.assertEqual(info["paginas"], 2 + 10 + 6 + 1)   # cada matéria: tópicos + tópicos em branco; 6 anotações; figurinhas

    def test_pauta_das_anotacoes_aparece_em_todo_tema(self):
        from plannita.blocos.paginas import cor_pauta
        from plannita.cores import contraste
        from plannita.tema import PRESETS, tema_da_receita
        temas = [tema_da_receita({"base": b}) for b in PRESETS] + [tema_da_receita(carregar(a)["tema"]) for a in EXEMPLOS]
        for t in temas:
            for alvo in (1.45, 1.5, 2.2):
                self.assertGreaterEqual(contraste(cor_pauta(t, t.papel, alvo), t.papel), alvo - 0.01)

    def test_catalogo_para_a_ia_vem_dos_blocos(self):
        cat = catalogo()
        self.assertEqual({c["bloco"] for c in cat}, set(BLOCOS) - INTERNOS)
        self.assertGreaterEqual(len(cat), 28)
        self.assertTrue(all("properties" in c["params"] or c["params"].get("type") == "object" for c in cat))


class CicloDeEstudos(unittest.TestCase):
    def test_horas_quebradas_do_ciclo_com_virgula(self):
        import pypdfium2 as pdfium
        mats = [{"nome": "Química", "horas": 1.5}, {"nome": "História", "horas": 3}]
        pdf, _ = gerar_planner(receita(paginas=[{"bloco": "ciclo_estudos", "params": {"materias": mats}}]))
        d = pdfium.PdfDocument(pdf)
        texto = next(t for t in (d[i].get_textpage().get_text_range() for i in range(len(d))) if "Química" in t and "VOLTA" in t.upper())
        self.assertIn("1,5 h", texto); self.assertIn("3 h", texto); self.assertIn("4,5 HORAS POR VOLTA", texto.upper())
        self.assertNotIn("1.5", texto); self.assertNotIn("4.5", texto)

    def test_uma_bolinha_por_hora_deitado_e_em_pe(self):
        from unittest import mock
        from plannita.blocos import paginas
        casos = {0.5: 1, 1: 1, 1.5: 2, 2: 2, 3: 3, 12: 12}
        mats = [{"nome": f"Matéria {k}", "horas": h} for k, h in enumerate(casos)]
        for formato in ("deitado", "em_pe"):
            with self.subTest(formato=formato), mock.patch.object(paginas, "_bolinhas", wraps=paginas._bolinhas) as desenha:
                gerar_planner(receita(formato=formato, paginas=[{"bloco": "ciclo_estudos", "params": {"materias": mats}}]))
                self.assertEqual([c.args[3] for c in desenha.call_args_list], list(casos.values()))
                for c in desenha.call_args_list:
                    x, cx, _, n, r, passo = c.args[:6]; tw = x.f.largura - (0 if x.f.em_pe else 266)
                    self.assertGreater(passo, 2 * r)                                      # não encostam uma na outra
                    self.assertLess(cx + (n - 1) * passo + r, x.f.x0 + tw)                # cabem na coluna


class Checagem(unittest.TestCase):
    def reprova(self, r, trecho):
        res = checar(r)
        self.assertFalse(res.ok, r)
        self.assertTrue(any(trecho in p for p in res.problemas), res.problemas)
        with self.assertRaises(ErroReceita): gerar_planner(r)

    def test_bloco_inexistente(self): self.reprova(receita(paginas=[{"bloco": "horoscopo"}]), "não existe")
    def test_texto_gigante(self): self.reprova(receita(capa={"titulo": "x" * 300}), "texto grande demais")
    def test_cor_ilegivel(self): self.reprova(receita(tema={"fundo": "#FFFFFF", "tinta": "#F4F4F4"}), "cor ilegível")
    def test_cor_invalida(self): self.reprova(receita(tema={"tinta": "rosa"}), "#RRGGBB")
    def test_hello_kitty(self): self.reprova(receita(capa={"titulo": "Meu ano Hello Kitty"}), "personagem ou marca")
    def test_marca_dentro_dos_params(self):
        self.reprova(receita(paginas=[{"bloco": "checklist", "params": {"itens": ["Assistir Harry Potter"]}}]), "personagem ou marca")
    def test_dieta_e_peso(self):
        self.reprova(receita(paginas=[{"bloco": "rastreador_mensal", "params": {"itens": ["Contar calorias"]}}]), "dieta")
        self.reprova(receita(capa={"titulo": "Meta de peso 2027"}), "dieta")
    def test_peso_do_pet_passa(self):
        self.assertTrue(checar(receita(paginas=[{"bloco": "tabela", "titulo": "Peso da Nami", "params": {"colunas": ["Data", "Peso (kg)"]}}])).ok)
    def test_dados_pessoais(self):
        self.reprova(receita(capa={"titulo": "Ana", "subtitulo": "CPF 123.456.789-10"}), "dado pessoal")
        self.reprova(receita(observacoes_para_a_cliente="me chama no (11) 98765-4321"), "telefone")
    def test_fotos_ainda_nao(self): self.reprova(receita(imagens=[{"tipo": "pet"}]), "fotos")
    def test_parametro_errado_do_bloco(self):
        self.reprova(receita(paginas=[{"bloco": "grade_horario", "params": {"inicio": "20:00", "fim": "08:00"}}]), "fim tem que ser depois")
        self.reprova(receita(paginas=[{"bloco": "notas", "params": {"cor": "azul"}}]), "esse campo não existe")
    def test_paginas_demais(self):
        self.reprova(receita(paginas=[{"bloco": "semana", "repetir": "semanal"}, {"bloco": "diario", "quantidade": 60},
                                      {"bloco": "rotina", "quantidade": 60}, {"bloco": "notas", "quantidade": 40}]), "máximo é 220")
    def test_contraste_baixo_e_corrigido_com_aviso(self):
        res = checar(receita(tema={"fundo": "#FFFFFF", "tinta": "#9A9A9A"}))
        self.assertTrue(res.ok); self.assertTrue(res.avisos)


class Extras(unittest.TestCase):
    def test_caderno_e_figurinhas_de_tres_receitas(self):
        for arq in EXEMPLOS[:3]:
            with self.subTest(arq=os.path.basename(arq)):
                r = carregar(arq)
                pdf, info = gerar_caderno(r)
                self.assertEqual(links_quebrados(pdf)[1], [])
                self.assertGreaterEqual(len(info["materias"]), 1)
                z, inf = gerar_figurinhas(r)
                nomes = zipfile.ZipFile(io.BytesIO(z)).namelist()
                pngs = [n for n in nomes if n.endswith(".png")]
                self.assertTrue(60 <= len(pngs) <= 110, len(pngs))   # ilustradas da biblioteca + as de texto
                self.assertIn("folha-de-figurinhas.pdf", nomes)

    def test_figurinha_tem_fundo_transparente(self):
        from PIL import Image
        z, _ = gerar_figurinhas(carregar(EXEMPLOS[0]))
        zf = zipfile.ZipFile(io.BytesIO(z)); png = [n for n in zf.namelist() if n.endswith(".png")][0]
        img = Image.open(io.BytesIO(zf.read(png)))
        self.assertEqual(img.mode, "RGBA"); self.assertEqual(img.getpixel((0, 0))[3], 0)

    def test_caderno_usa_as_materias_do_planner(self):
        _, info = gerar_caderno(carregar(os.path.join(RAIZ, "exemplos_v2", "04-bia-concurso-dark.json")))
        self.assertIn("Português", info["materias"])


class ConversorV1(unittest.TestCase):
    def test_35_pedidos_do_v1_viram_receita_e_pdf(self):
        total = 0
        for arq in sorted(glob.glob(os.path.join(RAIZ, "exemplos", "*.json"))):
            for e in ESTETICA_V1:
                with self.subTest(arq=os.path.basename(arq), estetica=e):
                    pdf, _ = gerar_planner(receita_do_pedido(dict(carregar(arq), estetica=e)))
                    self.assertEqual(links_quebrados(pdf)[1], []); total += 1
        self.assertEqual(total, 35)

    def test_telefone_do_vet_nao_entra(self):
        r = receita_do_pedido(carregar(os.path.join(RAIZ, "exemplos", "pet.json")))
        self.assertNotIn("0000-0000", json.dumps(r, ensure_ascii=False))

    def test_plano_b_para_todo_nicho_do_site(self):
        for n in ("concurso", "faculdade", "financas", "bemestar", "pet", "outro", "qualquer"):
            for fm in ("deitado", "em_pe"):
                with self.subTest(nicho=n, formato=fm):
                    pdf, _ = gerar_planner(receita_padrao(n, "Deixa com a gente", "Ana", 2027, fm))
                    self.assertEqual(links_quebrados(pdf)[1], [])


class Servico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import warnings; warnings.simplefilter("ignore")
        from fastapi.testclient import TestClient
        import servico
        os.environ.pop("GERADOR_TOKEN", None)
        cls.c = TestClient(servico.app)

    def test_gerar_com_previa(self):
        r = self.c.post("/gerar", json={"receita": carregar(EXEMPLOS[1]), "previa": True}).json()
        self.assertEqual(len(r["previa_png_base64"]), 2); self.assertTrue(r["arquivo"].endswith(".pdf"))   # capa e índice no iPad
        import base64, io
        from PIL import Image
        self.assertEqual(Image.open(io.BytesIO(base64.b64decode(r["previa_png_base64"][0]))).mode, "RGBA")   # moldura com sombra

    def test_paginas_dela_so_com_o_que_ela_contou(self):
        def pedir(paginas, **k):
            return self.c.post("/gerar", json={"receita": receita(paginas=paginas), "previa": True, **k}).json()
        hab = {"bloco": "orcamento_mes", "params": {"categorias": ["Plantas", "Aula de violão", "Presente da vó"]}}
        self.assertNotIn("paginas_dela", pedir([hab]))                                   # desligado: resposta igual à de hoje
        r = pedir([{"bloco": "notas"}, hab], paginas_dela=True)
        self.assertEqual(len(r["previa_png_base64"]), 2); self.assertNotIn("candidatas", r["info"])
        self.assertEqual([r["info"]["secoes_detalhe"][d["secao"]]["rotulo"] for d in r["paginas_dela"]], ["Orçamento"])
        self.assertTrue(r["paginas_dela"][0]["png_base64"] and r["paginas_dela"][0]["perto_base64"])
        edital = {"bloco": "edital", "params": {"materias": [{"nome": "Português", "topicos": ["Crase", "Pontuação", "Regência", "Ortografia"]}]}}
        self.assertEqual(pedir([edital, {"bloco": "notas"}], paginas_dela=True)["paginas_dela"], [])   # tópico do edital é sugestão nossa
        self.assertEqual(pedir([{"bloco": "notas"}, {"bloco": "rotina"}, {"bloco": "orcamento_mes"}], paginas_dela=True)["paginas_dela"], [])   # nada dela

    def test_recorte_dela_comeca_no_titulo_e_nao_corta_texto(self):
        from plannita.paginas_dela import escolher, _achar, TITULO
        import pypdfium2 as pdfium
        notas, rot = {"bloco": "notas"}, lambda **p: {"bloco": "rotina", "params": p}
        cardapio = {"bloco": "orcamento_mes", "params": {"categorias": ["Aluguel do ateliê", "Linhas e agulhas", "Correio", "Embalagens"]}}
        for formato in ("deitado", "em_pe"):
            pdf, info = gerar_planner(receita(paginas=[cardapio, rot(habitos=["Regar as plantas"]), notas], formato=formato), paginas_dela=True)
            cand = info["candidatas"]; achou = escolher(pdf, cand); self.assertTrue(achou, formato)
            doc = pdfium.PdfDocument(pdf)
            for e in achou:
                x0, y0, x1, y1 = e["corte"]; achados, caixas, larg, alt = _achar(doc[e["pagina"]], cand["palavras"])
                self.assertTrue(x0 < 36 and y0 < 20 and any(c[0] >= x0 and c[1] >= y0 and c[3] <= TITULO and c[2] <= x1 for c in caixas), "título inteiro à vista")
                self.assertFalse([c for c in caixas if c[1] < y1 and c[3] > y0 and c[0] < x1 < c[2]], "texto cortado do lado")
                self.assertFalse([a for a in achados if a[4] <= y1 and a[3] > x1], "lista dela cortada do lado")
                self.assertGreaterEqual(len(e["palavras"]), 3)
            doc.close()
        # rotina em pé ou deitada com o que é dela só nas anotações do rodapé: não mostra; "Viagem" e "Viagem de dezembro" contam como uma só
        for pgs in ([rot(lembretes=["Estágio de manhã", "Estudar à tarde", "Separar o uniforme"]), notas],
                    [{"bloco": "orcamento_mes", "params": {"categorias": ["Viagem de dezembro", "Cartão da loja"]}}, rot(habitos=["Viagem"]), notas]):
            pdf, info = gerar_planner(receita(paginas=pgs), paginas_dela=True); self.assertEqual(escolher(pdf, info["candidatas"]), [])

    def test_ciclo_mostra_a_ultima_coluna_inteira(self):
        from plannita.paginas_dela import escolher, _achar, SOME
        import pypdfium2 as pdfium
        ciclo = {"bloco": "ciclo_estudos", "params": {"materias": [{"nome": n, "horas": 3} for n in ("Direito Civil", "Matemática", "Atualidades", "Informática")]}}
        pdf, info = gerar_planner(receita(paginas=[ciclo, {"bloco": "notas"}], formato="em_pe"), paginas_dela=True)
        e, = escolher(pdf, info["candidatas"]); doc = pdfium.PdfDocument(pdf)
        _, caixas, _, _ = _achar(doc[e["pagina"]], []); doc.close()
        coluna = [c for c in caixas if 80 < c[1] < 110 and c[0] > 350]                  # "Uma bolinha por hora"
        self.assertTrue(coluna and all(c[2] + SOME <= e["corte"][2] for c in coluna))

    def test_paginas_dela_com_erro_nao_derruba_a_previa(self):
        from unittest import mock
        hab = {"bloco": "rotina", "params": {"habitos": ["Regar as plantas", "Ligar para a vó", "Tocar violão"]}}
        for alvo in ("plannita.paginas_dela.candidatas", "servico.escolher", "servico.imagens"):
            with mock.patch(alvo, side_effect=RuntimeError("falhou")):
                r = self.c.post("/gerar", json={"receita": receita(paginas=[{"bloco": "notas"}, hab]), "previa": True, "paginas_dela": True})
            self.assertEqual(r.status_code, 200, alvo); self.assertEqual(len(r.json()["previa_png_base64"]), 2); self.assertFalse(r.json().get("paginas_dela"))

    def test_receita_reprovada_volta_422_com_problemas(self):
        r = self.c.post("/gerar", json={"receita": receita(paginas=[{"bloco": "horoscopo"}])})
        self.assertEqual(r.status_code, 422); self.assertIn("não existe", r.json()["problemas"][0])

    def test_token(self):
        os.environ["GERADOR_TOKEN"] = "abc"
        try:
            self.assertEqual(self.c.post("/checar", json={"receita": BASE}).status_code, 401)
            self.assertEqual(self.c.post("/checar", json={"receita": BASE}, headers={"X-Gerador-Token": "abc"}).status_code, 200)
            self.assertEqual(self.c.get("/saude").status_code, 200)
        finally:
            os.environ.pop("GERADOR_TOKEN")

    def test_relatorio_desligado_sem_token(self):
        self.assertEqual(self.c.get("/relatorio/enfeites").status_code, 503)


class FeedbackVestibular(unittest.TestCase):
    """feedback do estudante (staging, 13/12/2026): semanas de borda, matérias, questões e anotações"""
    def test_semanas_de_borda_sem_semana_inteira_de_outro_ano(self):
        import datetime
        from plannita.planner import montar
        for ano, mes, sem in ((2027, 1, "segunda"), (2027, 1, "domingo"), (2026, 8, "segunda"), (2026, 8, "domingo")):
            with self.subTest(ano=ano, mes=mes, sem=sem):
                rec = checar(receita(ano=ano, mes_inicio=mes, semana_comeca=sem, paginas=[{"bloco": "semana", "repetir": "semanal"}])).receita
                P = montar(rec); ini, fim = P.periodo
                for s in P.semanas:   # toda semana tem pelo menos um dia do período
                    self.assertTrue(any(P.no_periodo(s + datetime.timedelta(days=k)) for k in range(7)))
                self.assertTrue(P.semanas[0] <= ini < P.semanas[0] + datetime.timedelta(days=7))
                self.assertTrue(P.semanas[-1] <= fim < P.semanas[-1] + datetime.timedelta(days=7))
                self.assertIsNone(P.semana_do_periodo(ini - datetime.timedelta(days=8)))   # nada de link pro ano anterior
                self.assertIsNone(P.semana_do_periodo(fim + datetime.timedelta(days=8)))
                pdf, _ = gerar_planner(receita(ano=ano, mes_inicio=mes, semana_comeca=sem, paginas=[{"bloco": "semana", "repetir": "semanal"}]))
                self.assertEqual(links_quebrados(pdf)[1], [])

    def test_todo_gosto_tem_kit_de_figurinhas(self):
        from plannita.biblioteca import GOSTOS, catalogo, kits_do_planner
        self.assertEqual([g for g in GOSTOS if g not in catalogo()["figurinhas"]], [])
        rec = checar(receita(gostos=["minimalista", "musica", "arte"])).receita
        self.assertTrue({"minimalista", "musica", "arte"} <= set(kits_do_planner(rec)))

    def test_um_controle_de_questoes_so(self):
        mats = ["Matemática", "Redação", "Biologia"]
        r = receita(paginas=[{"bloco": "edital", "params": {"materias": [{"nome": m} for m in mats]}},
                             {"bloco": "controle_questoes", "params": {"materias": mats}},
                             {"bloco": "controle_questoes", "quantidade": 2}])
        _, info = gerar_planner(r)
        det = [s for s in info["secoes_detalhe"] if s["rotulo"] == "Questões"]
        self.assertEqual(len(det), 1)
        self.assertEqual(det[0]["paginas"], 1 + len(mats))     # resumo geral + uma por matéria
        # sem matérias no pedido: pega as do planner
        _, info = gerar_planner(receita(paginas=[{"bloco": "edital", "params": {"materias": [{"nome": m} for m in mats]}},
                                                 {"bloco": "controle_questoes"}]))
        self.assertEqual([s["paginas"] for s in info["secoes_detalhe"] if s["rotulo"] == "Questões"], [4])

    def test_sem_sessoes_so_anotacoes_pautadas(self):
        from plannita.planner import montar
        for pags in ([{"bloco": "indice"}], [{"bloco": "indice"}, {"bloco": "notas", "params": {"estilo": "pontilhada"}, "quantidade": 3}]):
            rec = checar(receita(paginas=pags)).receita
            P = montar(rec)
            self.assertFalse(any(k.startswith("s_") or "sessao" in k for k, _ in P.paginas))
            self.assertNotIn("Sessão", [s[0] for s in P.secoes])
            self.assertTrue(P.sessoes)                          # coluna "Anotações" do índice
        from plannita.planner import _entradas
        notas = [it for it in _entradas(checar(receita(paginas=pags)).receita) if it[1].bloco == "notas"]
        self.assertEqual([it[3].estilo for it in notas], ["pautada"])


if __name__ == "__main__":
    unittest.main()
