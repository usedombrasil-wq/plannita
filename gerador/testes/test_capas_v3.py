"""Capas v3 (flag CAPAS_V3): três modelos, figurinhas da biblioteca, prévia = PDF, flag desligada = como antes."""
import copy, glob, io, json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageChops
from pypdf import PdfReader
from reportlab.pdfgen import canvas

from plannita import capas3, ia
from plannita.checagem import checar
from plannita.formato import de as formato_de
from plannita.planner import capas_v3_previa, gerar_planner
from plannita.tema import tema_da_receita
from plannita.verificar import links_quebrados, png_paginas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = json.load(open(os.path.join(RAIZ, "testes", "capas_v3_personas.json"), encoding="utf-8"))
EXEMPLOS = sorted(glob.glob(os.path.join(RAIZ, "exemplos_v2", "*.json")))
MODELOS = ("inicial", "estampa", "ano")
FORMATOS = ("em_pe", "deitado")
TEXTOS = ("nome", "tema", "ano", "marca")


def receita(nome="Julia", titulo="Medicina", modelo="inicial", formato="em_pe", figs=None, **extra):
    r = {"ano": 2027, "nome": nome, "formato": formato, "tema": {"marca": "#941E3B"}, "capa": {"titulo": titulo},
         "paginas": [{"bloco": "notas"}], "modelo_capa": modelo,
         "figurinhas_capa": figs if figs is not None else ["saude/05-estetoscopio.png", "plannita/02-coracao.png"]}
    r.update(extra); return r


def png0(pdf, escala=1.0):
    return png_paginas(pdf, [0], escala)[0]


def iguais(a, b):
    ia_, ib = Image.open(io.BytesIO(a)).convert("RGB"), Image.open(io.BytesIO(b)).convert("RGB")
    return ia_.size == ib.size and ImageChops.difference(ia_, ib).getbbox() is None


def desenhar(r, modelo=None):
    """desenha só a capa e devolve a Tela (caixas de cada elemento, em pixels da referência)"""
    rec = checar(r).receita
    f = formato_de(rec.formato); t = tema_da_receita(rec.tema.model_dump(exclude_none=True))
    c = canvas.Canvas(io.BytesIO(), pagesize=(f.w, f.h))
    return capas3.desenhar(c, t, f, rec, modelo)


def cruza(a, b, folga=0):
    return not (a[2] + folga <= b[0] or a[0] - folga >= b[2] or a[3] + folga <= b[1] or a[1] - folga >= b[3])


class AReceitaDecide(unittest.TestCase):
    """a capa é da receita: com modelo_capa sai a nova (com ou sem a flag); a flag só vale para pedidos novos"""

    def test_receita_com_modelo_usa_capa_nova_sem_flag(self):
        com = receita()
        sem = {k: v for k, v in com.items() if k not in ("modelo_capa", "figurinhas_capa")}
        a, ia_ = gerar_planner(com)                       # nenhuma flag em lugar nenhum
        b, ib = gerar_planner(sem)
        self.assertEqual(ia_["modelo_capa"], "inicial"); self.assertIsNone(ib["modelo_capa"])
        self.assertTrue(iguais(png0(a), capas_v3_previa(com)["inicial"]), "a capa nova saiu sem a flag")
        self.assertFalse(iguais(png0(a), png0(b)))
        self.assertEqual(ia_["paginas"], ib["paginas"])
        # o parâmetro antigo não muda nada
        c, _ = gerar_planner(com, capas_v3=False)
        self.assertTrue(iguais(png0(a), png0(c)))

    def test_receitas_antigas_saem_como_antes(self):
        """receita antiga (sem modelo_capa) sai com a capa de antes, igual em qualquer chamada"""
        for arq in EXEMPLOS[:4]:
            r = json.load(open(arq, encoding="utf-8"))
            a, info = gerar_planner(copy.deepcopy(r)); b, _ = gerar_planner(copy.deepcopy(r))
            self.assertTrue(iguais(png0(a, 0.5), png0(b, 0.5)), arq)
            self.assertIsNone(info["modelo_capa"])

    def test_flag_so_decide_pedidos_novos(self):
        """/padrao (e /receita) só escrevem modelo_capa com a flag; /gerar usa o que estiver na receita"""
        from fastapi.testclient import TestClient
        import servico
        c = TestClient(servico.app)
        self.assertNotIn("modelo_capa", c.post("/padrao", json={"nicho": "concurso", "nome": "Carol"}).json()["receita"])
        self.assertEqual(c.post("/padrao", json={"nicho": "concurso", "nome": "Carol", "capas_v3": True}).json()["receita"]["modelo_capa"], "ano")
        r = c.post("/gerar", json={"receita": receita(modelo="ano"), "previa": True}).json()
        self.assertEqual(r["info"]["modelo_capa"], "ano"); self.assertEqual(r["capas_v3"]["atual"], "ano")

    def test_schema_e_prompt_sem_flag_nao_mudam(self):
        self.assertNotIn("modelo_capa", ia.schema_ia()["properties"])
        self.assertNotIn("modelo_capa", ia.schema_ia(False)["required"])
        self.assertNotIn("figurinhas_capa", ia.prompt_sistema())
        self.assertIn("modelo_capa", ia.schema_ia(True)["required"])
        self.assertIn("figurinhas_capa", ia.prompt_sistema(True))


class PreviaIgualAoPdf(unittest.TestCase):
    def test_previa_dos_tres_modelos_igual_a_capa_do_pdf(self):
        for fmt in FORMATOS:
            base = receita(formato=fmt)
            previa = capas_v3_previa(base)
            self.assertEqual(set(previa), set(MODELOS))
            for m in MODELOS:
                pdf, info = gerar_planner({**base, "modelo_capa": m})
                self.assertEqual(info["modelo_capa"], m)
                self.assertTrue(iguais(previa[m], png0(pdf)), f"{m} {fmt}: prévia diferente do PDF")
                self.assertEqual(links_quebrados(pdf)[1], [])

    def test_capa_continua_levando_ao_indice(self):
        pdf, _ = gerar_planner(receita())
        annots = PdfReader(io.BytesIO(pdf)).pages[0].get("/Annots") or []
        self.assertTrue(annots, "a capa perdeu o link para o índice")

    def test_servico_devolve_os_tres_modelos(self):
        from fastapi.testclient import TestClient
        import base64, servico
        c = TestClient(servico.app)
        r = c.post("/gerar", json={"receita": receita(modelo="estampa"), "previa": True})
        self.assertEqual(r.status_code, 200); j = r.json()
        self.assertEqual(j["capas_v3"]["atual"], "estampa")
        self.assertEqual(set(j["capas_v3"]["modelos"]), set(MODELOS))
        # a do modelo escolhido é a mesma imagem que a prévia mostra como capa
        self.assertEqual(j["capas_v3"]["modelos"]["estampa"], j["previa_png_base64"][0])
        # plano B (/padrao): com a flag, a capa vem completa e usa os gostos dela; sem a flag, nada muda
        pb = c.post("/padrao", json={"nicho": "faculdade", "nome": "Maria", "formato": "em_pe", "capas_v3": True, "gostos": ["bichinhos"]}).json()["receita"]
        self.assertEqual(pb["modelo_capa"], "inicial"); self.assertTrue(pb["figurinhas_capa"][0].startswith("bichinhos/")); self.assertNotIn("gostos", pb)
        self.assertNotIn("modelo_capa", c.post("/padrao", json={"nicho": "faculdade", "nome": "Maria"}).json()["receita"])
        sem = {k: v for k, v in receita().items() if k not in ("modelo_capa", "figurinhas_capa")}
        r = c.post("/gerar", json={"receita": sem, "previa": True})
        self.assertNotIn("capas_v3", r.json())   # receita antiga: sem a troca
        self.assertTrue(base64.b64decode(r.json()["arquivo_base64"]).startswith(b"%PDF"))


class CasosDificeis(unittest.TestCase):
    NOMES = ["Maria Eduarda Albuquerque", "Ágatha Conceição", "Lu", "Júlia", "Ítalo", "Çandra", None]
    TITULOS = ["Medicina", "Ciências Contábeis — ênfase em gestão", "Rumo à aprovação na PF 2027!"]

    def test_textos_dentro_da_pagina_e_sem_figurinha_em_cima(self):
        for nome in self.NOMES:
            for titulo in self.TITULOS:
                for m in MODELOS:
                    for fmt in FORMATOS:
                        tela = desenhar(receita(nome=nome, titulo=titulo, modelo=m, formato=fmt))
                        caso = f"{nome} / {titulo} / {m} / {fmt}"
                        textos = [b for b in tela.caixas if b[0] in TEXTOS]
                        self.assertTrue(any(b[0] == "nome" for b in textos), caso)
                        for b in textos:   # nenhum texto passa da margem
                            self.assertTrue(b[1] >= 20 and b[2] >= 20 and b[3] <= tela.W - 20 and b[4] <= tela.H - 20, f"{caso}: {b}")
                        figs = [b for b in tela.caixas if b[0] == "figurinha"]
                        if m == "estampa":
                            et = next(b for b in tela.caixas if b[0] == "etiqueta")
                            for b in textos: self.assertTrue(et[1] < b[1] and b[3] < et[3] and et[2] < b[2] and b[4] < et[4], f"{caso}: {b}")
                            for f in figs: self.assertFalse(cruza(f[1:], et[1:]), f"{caso}: figurinha em cima da etiqueta")
                        else:
                            self.assertEqual(len(figs), 2, caso)
                            for f in figs:
                                self.assertTrue(f[1] >= 0 and f[2] >= 0 and f[3] <= tela.W and f[4] <= tela.H, f"{caso}: figurinha fora")
                                for b in textos: self.assertFalse(cruza(f[1:], b[1:]), f"{caso}: figurinha em cima de {b[0]}")
                        # textos não se encostam (nome x tema x ano)
                        for i, a in enumerate(textos):
                            for b in textos[i + 1:]:
                                if a[0] != b[0]: self.assertFalse(cruza(a[1:], b[1:]), f"{caso}: {a[0]} encosta em {b[0]}")

    def test_nome_inteiro_no_pdf_com_acentos(self):
        """o nome sai inteiro (sem reticências nem corte) e com os acentos, nos três modelos e nas duas orientações"""
        for nome in ("Maria Eduarda Albuquerque", "Ágatha Conceição", "Lu"):
            for m in MODELOS:
                for fmt in FORMATOS:
                    pdf, _ = gerar_planner(receita(nome=nome, titulo="Ciências Contábeis", modelo=m, formato=fmt))
                    txt = " ".join(PdfReader(io.BytesIO(pdf)).pages[0].extract_text().split())
                    for parte in nome.split(): self.assertIn(parte, txt, f"{nome} {m} {fmt}")
                    self.assertNotIn("…", txt)
                    self.assertIn("CIÊNCIAS CONTÁBEIS", txt)

    def test_inicial_sem_acento_e_sem_nome(self):
        tela = desenhar(receita(nome="Ágatha", modelo="inicial"))
        self.assertEqual(tela.modelo, "inicial")
        r = checar(receita(nome=None, modelo=None)).receita
        self.assertEqual(capas3.modelo_padrao(r), "ano")   # sem nome não tem inicial


class Cores(unittest.TestCase):
    def test_tinta_da_familia_do_fundo(self):
        """tinta neutra na receita: a capa usa a marca escurecida (como nas referências); tinta colorida fica"""
        import colorsys
        from plannita.cores import H, contraste
        rec = checar(receita(tema={"fundo": "#FFF3F6", "tinta": "#3B332E", "marca": "#E8A0B4"})).receita
        fundo, tinta = capas3.cores(None, rec)
        h_t, _, s_t = colorsys.rgb_to_hls(tinta.red, tinta.green, tinta.blue)
        h_m, _, _ = colorsys.rgb_to_hls(*(v / 255 for v in (0xE8, 0xA0, 0xB4)))
        self.assertGreater(s_t, 0.3); self.assertLess(abs(h_t - h_m), 0.04)
        self.assertGreaterEqual(contraste(tinta, fundo), 4.5); self.assertGreaterEqual(contraste(tinta, capas3.PAPEL_ETIQUETA), 4.5)
        rec = checar(receita(tema={"fundo": "#DCE8FA", "tinta": "#173378", "marca": "#173378"})).receita
        self.assertEqual(capas3.cores(None, rec), (H("#DCE8FA"), H("#173378")))

    def test_inicial_aparece_em_fundo_quase_branco(self):
        from plannita.cores import H, contraste
        rec = checar(receita(tema={"fundo": "#FFFFFF", "marca": "#2F6F8F"})).receita
        fundo, tinta = capas3.cores(None, rec, "inicial")
        self.assertGreaterEqual(contraste(capas3.LETRA_CLARA, fundo), 1.2)
        self.assertGreaterEqual(contraste(tinta, fundo), 4.5)
        for p in DADOS["personas"]:   # as referências aprovadas não mudam de cor
            rec = checar(receita(tema={"fundo": p["fundo"], "tinta": p["tinta"], "marca": p["marca"]})).receita
            self.assertEqual(capas3.cores(None, rec, p["modelo"]), (H(p["fundo"]), H(p["tinta"])), p["id"])


class Figurinhas(unittest.TestCase):
    def test_tema_sem_figurinha_usa_par_neutro(self):
        r = checar(receita(titulo="Surf e campeonatos", figs=[])).receita
        self.assertEqual(capas3.par_de_figurinhas(r, []), list(capas3.NEUTRAS))

    def test_figurinha_invalida_e_trocada_e_nunca_falta(self):
        r = checar(receita(figs=["../../segredo.png", "nao/existe.png"], figurinhas_kits=["pet"])).receita
        par = capas3.par_de_figurinhas(r, r.figurinhas_capa)
        self.assertEqual(len(par), 2)
        self.assertTrue(par[0].startswith("pet/"))
        for x in par: self.assertTrue(os.path.exists(capas3.caminho(x)))
        for m in MODELOS:   # e a capa sai com elas
            self.assertTrue(any(b[0] == "figurinha" for b in desenhar(receita(figs=["x/y.png"], modelo=m)).caixas))

    def test_figurinhas_da_receita_sao_usadas(self):
        tela = desenhar(receita(figs=["moda/02-sacola.png", "lacos/04-laco-vermelho.png"], modelo="estampa"))
        self.assertEqual(tela.figurinhas, ["moda/02-sacola.png", "lacos/04-laco-vermelho.png"])

    def test_completar_pelo_perfil(self):
        for nicho, esperado in capas3.MODELO_DO_NICHO.items():
            r = receita(modelo=None, figs=[], nichos_exemplo=[nicho]); r.pop("modelo_capa"); r.pop("figurinhas_capa")
            capas3.completar(r)
            self.assertEqual(r["modelo_capa"], esperado, nicho)
            self.assertEqual(len(r["figurinhas_capa"]), 2)
            self.assertTrue(checar(r).ok)

    def test_da_ia_filtra(self):
        self.assertEqual(capas3.da_ia({"modelo_capa": "outro", "figurinhas_capa": ["x.png"]}), {})
        d = capas3.da_ia({"modelo_capa": "ano", "figurinhas_capa": ["zen/06-lotus.png", "zen/06-lotus.png"]})
        self.assertEqual(d, {"modelo_capa": "ano", "figurinhas_capa": ["zen/06-lotus.png"]})
        rec = {"modelo_capa": "ano", **d}; capas3.completar(rec)
        self.assertEqual(len(rec["figurinhas_capa"]), 2)


class Personas(unittest.TestCase):
    def test_sete_personas_pelo_gerador_real(self):
        """as sete referências saem no modelo, na orientação e com as figurinhas de modelos.json"""
        for p in DADOS["personas"]:
            r = receita(nome=p["nome"], titulo=p["titulo"], modelo=p["modelo"], formato=p["formato"], figs=p["figurinhas"],
                        tema={"fundo": p["fundo"], "tinta": p["tinta"], "marca": p["marca"]})
            pdf, info = gerar_planner(r)
            self.assertEqual(info["modelo_capa"], p["modelo"])
            w, h = Image.open(io.BytesIO(png0(pdf, 0.2))).size
            self.assertEqual(w > h, p["formato"] == "deitado", p["id"])
            tela = desenhar(r)
            self.assertEqual(tela.figurinhas, p["figurinhas"])


if __name__ == "__main__":
    unittest.main()
