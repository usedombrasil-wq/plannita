"""Tarefa 2 sem gastar API: a IA é trocada por um cliente falso que devolve respostas prontas."""
import copy, json, os, tempfile, unittest
from types import SimpleNamespace as NS
from unittest import mock

from plannita import enfeites, ia
from plannita.checagem import checar
from plannita.planner import gerar_planner
from plannita.verificar import links_quebrados


def resposta_ia(d, parada="end_turn"):
    uso = NS(input_tokens=900, output_tokens=2500, cache_read_input_tokens=7000, cache_creation_input_tokens=0)
    texto = d if isinstance(d, str) else json.dumps(d, ensure_ascii=False)
    return NS(content=[NS(type="thinking", thinking=""), NS(type="text", text=texto)], usage=uso, stop_reason=parada,
              _request_id="req_teste")


class ClienteFalso:
    """Devolve, em ordem, o que estiver em `respostas` (dict, texto ou exceção) e guarda o que foi pedido."""
    def __init__(self, *respostas):
        self.fila = list(respostas); self.pedidos = []
        self.messages = NS(create=self._create); self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kw):
        self.pedidos.append(copy.deepcopy({k: v for k, v in kw.items() if k != "system"}) | {"system": kw.get("system")})
        r = self.fila.pop(0)
        if isinstance(r, Exception): raise r
        if isinstance(r, tuple): return resposta_ia(*r)
        return resposta_ia(r)


RESP = {"pedido_id": "PL-T1", "nichos": ["concurso", "bemestar"], "nome": "Júlia", "ano": 2027, "estetica": "Deixa com a gente",
        "texto": "Técnica de enfermagem, 12x36, estudando pra residência. Amo girassol. Meu cel é (11) 98765-4321."}


def boa():
    """receita no formato da IA, válida"""
    arq, resp, extra = ia.EXEMPLOS[0]
    return ia._receita_exemplo(arq, extra)


class TesteIA(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.p1 = mock.patch.object(ia, "REGISTRO_CHAMADAS", os.path.join(self.tmp, "chamadas.jsonl"))
        self.p2 = mock.patch.object(enfeites, "REGISTRO", os.path.join(self.tmp, "enfeites.jsonl"))
        self.p1.start(); self.p2.start()

    def tearDown(self):
        self.p1.stop(); self.p2.stop()

    # ------------------------------------------------------------ fluxo
    def test_aprovada_de_primeira(self):
        cli = ClienteFalso(boa())
        s = ia.gerar_receita(RESP, cliente=cli)
        self.assertEqual(s.origem, "ia"); self.assertTrue(s.de_primeira); self.assertEqual(len(s.chamadas), 1)
        self.assertTrue(checar(s.receita).ok)
        self.assertEqual((s.receita["nome"], s.receita["ano"], s.receita["pedido_id"]), ("Júlia", 2027, "PL-T1"))
        ch = s.chamadas[0]
        self.assertEqual((ch.entrada, ch.saida, ch.cache_lido), (900, 2500, 7000))
        self.assertAlmostEqual(ch.custo_usd, (900 * 2 + 2500 * 10 + 7000 * 0.10) / 1e6)
        self.assertAlmostEqual(s.custo_usd, ch.custo_usd)
        pedido = cli.pedidos[0]
        self.assertEqual(pedido["model"], "claude-sonnet-5-5")
        self.assertEqual(pedido["system"][0]["cache_control"], {"type": "ephemeral"})
        self.assertEqual(pedido["output_config"]["format"]["type"], "json_schema")
        self.assertEqual(pedido["fallbacks"], "default")
        self.assertNotIn("98765", pedido["messages"][0]["content"])      # telefone não vai para a API
        with open(ia.REGISTRO_CHAMADAS, encoding="utf-8") as f:
            linha = json.loads(f.readline())
        self.assertEqual((linha["pedido_id"], linha["etapa"], linha["saida"]), ("PL-T1", "primeira", 2500))
        self.assertNotIn("girassol", json.dumps(linha))                    # nada do texto dela no registro

    def test_haiku_sem_fallback(self):
        cli = ClienteFalso(boa())
        s = ia.gerar_receita(RESP, cliente=cli, modelo="claude-haiku-5-5")
        self.assertEqual(s.origem, "ia"); self.assertNotIn("fallbacks", cli.pedidos[0])
        self.assertAlmostEqual(s.chamadas[0].custo_usd, (900 * 0.10 + 2500 * 0.50 + 7000 * 0.01) / 1e6)

    def test_corrige_uma_vez(self):
        ruim = boa(); ruim["paginas"][0]["bloco"] = "horoscopo"
        cli = ClienteFalso(ruim, boa())
        s = ia.gerar_receita(RESP, cliente=cli)
        self.assertEqual(s.origem, "ia_corrigida"); self.assertFalse(s.de_primeira); self.assertEqual(len(s.chamadas), 2)
        self.assertEqual([c.etapa for c in s.chamadas], ["primeira", "correcao"])
        conversa = cli.pedidos[1]["messages"]
        self.assertEqual([m["role"] for m in conversa], ["user", "assistant", "user"])
        self.assertIn("horoscopo", conversa[2]["content"])

    def test_reprova_duas_vezes_vai_pro_plano_b(self):
        ruim = boa(); ruim["capa"]["titulo"] = "Planner da Hello Kitty"
        s = ia.gerar_receita(RESP, cliente=ClienteFalso(ruim, ruim))
        self.assertEqual(s.origem, "plano_b"); self.assertEqual(len(s.chamadas), 2)
        self.assertTrue(checar(s.receita).ok)
        self.assertTrue(any("Hello Kitty" in p for p in s.problemas))
        self.assertEqual(s.receita["nome"], "Júlia")

    def test_params_quebrados_voltam_como_problema(self):
        ruim = boa(); ruim["paginas"][1]["params_json"] = "{regime: 12x36"
        cli = ClienteFalso(ruim, boa())
        s = ia.gerar_receita(RESP, cliente=cli)
        self.assertEqual(s.origem, "ia_corrigida"); self.assertIn("params_json", cli.pedidos[1]["messages"][2]["content"])

    def test_erros_da_api_vao_pro_plano_b(self):
        import anthropic, httpx2
        req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
        for erro, parada in ((anthropic.APITimeoutError(request=req), None), (anthropic.APIConnectionError(request=req), None),
                             (None, "refusal"), (None, "max_tokens")):
            item = erro if erro else (boa(), parada)
            s = ia.gerar_receita({**RESP, "nichos": ["pet"]}, cliente=ClienteFalso(item))
            self.assertEqual(s.origem, "plano_b", (erro, parada)); self.assertTrue(checar(s.receita).ok)
            self.assertEqual(len(s.chamadas), 1)
        s = ia.gerar_receita(RESP, cliente=ClienteFalso("isso não é json"))
        self.assertEqual(s.origem, "plano_b"); self.assertIn("JSON inválido", s.problemas)

    def test_prazo_de_30s(self):
        relogio = iter([0.0, 0.0, 29.0, 29.0, 29.5, 29.5])
        with mock.patch.object(ia.time, "monotonic", lambda: next(relogio, 29.5)):
            ruim = boa(); ruim["paginas"][0]["bloco"] = "horoscopo"
            s = ia.gerar_receita(RESP, cliente=ClienteFalso(ruim, boa()))
        self.assertEqual(s.origem, "plano_b"); self.assertEqual(len(s.chamadas), 1); self.assertIn("passou de 30 s", s.problemas)

    def test_sem_credencial_vai_pro_plano_b(self):
        with mock.patch.object(ia, "_cliente_padrao", side_effect=RuntimeError("sem chave")):
            s = ia.gerar_receita({"nichos": ["outro"], "nome": "Bia"})
        self.assertEqual(s.origem, "plano_b"); self.assertTrue(checar(s.receita).ok); self.assertEqual(s.chamadas, [])

    def test_plano_b_por_nicho_e_respostas(self):
        for nichos, titulo in ((["financas"], None), (["outro"], None), ([], None), (["outro", "pet"], None)):
            r = ia.Respostas(nichos=nichos, nome="Ana", ano=2028, mes_inicio=8, semana_comeca="domingo", formato="em_pe",
                             estetica="Zen")
            rec = ia._plano_b(r)
            self.assertTrue(checar(rec).ok)
            self.assertEqual((rec["ano"], rec["mes_inicio"], rec["semana_comeca"], rec["formato"], rec["tema"]["base"]),
                             (2028, 8, "domingo", "em_pe", "zen"))

    def test_estetica_escolhida_fixa_a_base(self):
        d = boa(); d["tema"]["base"] = "livre"
        s = ia.gerar_receita({**RESP, "estetica": "Dark Pastel"}, cliente=ClienteFalso(d))
        self.assertEqual(s.receita["tema"]["base"], "dark_pastel")

    # ------------------------------------------------------------ ajuste da prévia
    def test_ajuste(self):
        anterior = ia.criar_receita(RESP, cliente=ClienteFalso(boa()))
        novo = boa(); novo["paginas"] = [p for p in novo["paginas"] if p["bloco"] != "rastreador_mensal"]
        novo["paginas"].insert(3, {"bloco": "treino", "titulo": "Treino", "rotulo": "", "repetir": "", "quantidade": 4, "params_json": "{}"})
        cli = ClienteFalso(novo)
        s = ia.gerar_receita(RESP, receita_anterior=anterior, ajuste="tira a água e põe treino", cliente=cli)
        self.assertEqual(s.origem, "ajuste"); self.assertEqual(s.chamadas[0].etapa, "ajuste")
        msg = cli.pedidos[0]["messages"][0]["content"]
        self.assertIn("Receita atual", msg); self.assertIn("tira a água e põe treino", msg)
        self.assertIn("treino", [p["bloco"] for p in s.receita["paginas"]])
        self.assertEqual(s.enfeites_registrados, [])   # registro de enfeite é só quando a receita nasce

    def test_ajuste_pode_trazer_secao_que_o_texto_original_nao_citava(self):
        # RESP não fala de livro; o ajuste "põe leitura" é o motivo da seção nova
        anterior = ia.criar_receita(RESP, cliente=ClienteFalso(boa()))
        novo = boa(); novo["paginas"].insert(3, {"bloco": "leitura", "titulo": "Leituras", "rotulo": "", "repetir": "",
                                                 "quantidade": 1, "params_json": "{}", "motivo": "ela pediu no ajuste"})
        s = ia.gerar_receita(RESP, receita_anterior=anterior, ajuste="põe uma página de controle de leitura dos livros",
                             cliente=ClienteFalso(novo))
        self.assertEqual(s.origem, "ajuste", s.problemas)
        self.assertIn("leitura", [p["bloco"] for p in s.receita["paginas"]])

    def test_ajuste_que_falha_mantem_a_previa(self):
        anterior = ia.criar_receita(RESP, cliente=ClienteFalso(boa()))
        ruim = boa(); ruim["paginas"][0]["bloco"] = "horoscopo"
        s = ia.gerar_receita(RESP, receita_anterior=anterior, ajuste="põe horóscopo", cliente=ClienteFalso(ruim, ruim))
        self.assertEqual(s.origem, "ajuste_recusado"); self.assertEqual(s.receita, anterior)

    # ------------------------------------------------------------ enfeites pedidos
    def test_registra_enfeite_faltante_uma_vez(self):
        d = boa(); d["tema"]["enfeites_pedidos"] = ["girassol", "unicórnio"]; d["tema"]["enfeites"] = ["girassol", "estrela"]
        s = ia.gerar_receita(RESP, cliente=ClienteFalso(d))
        self.assertEqual(s.enfeites_registrados, ["unicornio"])
        with open(enfeites.REGISTRO, encoding="utf-8") as f:
            self.assertEqual(len(f.readlines()), 1)

    # ------------------------------------------------------------ peças fixas
    def test_schema_aceito_pela_api(self):
        proibidos = {"minLength", "maxLength", "minimum", "maximum", "pattern", "minItems", "maxItems", "default", "title"}
        def andar(n, caminho="raiz"):
            if isinstance(n, dict):
                self.assertFalse(proibidos & set(n), caminho)
                if n.get("type") == "object":
                    self.assertIs(n["additionalProperties"], False, caminho)
                    self.assertEqual(sorted(n["required"]), sorted(n["properties"]), caminho)
                for k, v in n.items(): andar(v, f"{caminho}.{k}")
            elif isinstance(n, list):
                for v in n: andar(v, caminho)
        andar(ia.schema_ia())
        blocos = ia.schema_ia()["properties"]["paginas"]["items"]["properties"]["bloco"]["enum"]
        self.assertNotIn("capa", blocos); self.assertNotIn("indice", blocos); self.assertIn("edital", blocos)

    def test_prompt_fixo_e_gerado_da_biblioteca(self):
        from plannita.blocos import BLOCOS, INTERNOS
        ia.prompt_sistema.cache_clear(); a = ia.prompt_sistema(); ia.prompt_sistema.cache_clear(); b = ia.prompt_sistema()
        self.assertEqual(a, b)                                    # igual byte a byte: o cache funciona
        for nome in BLOCOS:
            if nome not in ("capa", "indice") and nome not in INTERNOS: self.assertIn(f"\n- {nome}", a)
        for n in enfeites.DA_CLIENTE: self.assertIn(f"\n- {n}: ", a)
        self.assertIn('"sugeridos":true', a.replace(" ", ""))
        self.assertNotIn("[", a.split("## Catálogo")[0].replace("[0]", ""))  # regras sem colchetes soltos

    def test_respostas_limpas(self):
        r = ia.Respostas(nichos=["pet", "astrologia", "PET"], nome="  Ana   Maria ", estetica="Hello Kitty", texto="x" * 900)
        self.assertEqual((r.nichos, r.nome, r.estetica, len(r.texto)), (["pet"], "Ana Maria", "Deixa com a gente", 600))
        m = ia.mensagem_respostas(ia.Respostas(texto="meu email é ana@x.com e moro na Rua das Flores, 123"))
        self.assertNotIn("ana@x.com", m); self.assertNotIn("Flores, 123", m)
        self.assertIn("(vazio", ia.mensagem_respostas(ia.Respostas()))


class TesteTopicosSugeridos(unittest.TestCase):
    def test_edital_marca_sugestao(self):
        for formato in ("deitado", "em_pe"):
            rec = {"ano": 2027, "formato": formato, "capa": {"titulo": "Residência"},
                   "paginas": [{"bloco": "edital", "params": {"materias": [
                       {"nome": "Farmacologia", "topicos": ["Cálculo de medicação", "Antibióticos"], "sugeridos": True},
                       {"nome": "Saúde coletiva", "topicos": ["SUS"]}]}}], "abas_laterais": "nenhuma"}
            self.assertTrue(checar(rec).ok)
            pdf, info = gerar_planner(rec)
            self.assertEqual(links_quebrados(pdf)[1], [])
            from pypdf import PdfReader
            import io
            textos = [p.extract_text().lower() for p in PdfReader(io.BytesIO(pdf)).pages]
            sug = next(t for t in textos if "farmacologia" in t and "antibióticos" in t)
            self.assertIn("tópicos sugeridos", sug); self.assertIn("sugestão da plannita", sug)
            dela = next(t for t in textos if "sus" in t and "farmacologia" not in t)
            self.assertNotIn("sugestão da plannita", dela)

    def test_palavrao_reprova(self):
        rec = {"ano": 2027, "capa": {"titulo": "Meu planner do caralho"}, "paginas": [{"bloco": "notas"}]}
        r = checar(rec)
        self.assertFalse(r.ok); self.assertTrue(any("palavrão" in p for p in r.problemas))
        self.assertTrue(checar({"ano": 2027, "capa": {"titulo": "Cuidar de mim"}, "paginas": [{"bloco": "notas"}]}).ok)


if __name__ == "__main__":
    unittest.main()


class TesteRoteiroDeTeste(unittest.TestCase):
    """ferramentas/testar_ia.py roda de ponta a ponta sem API (cliente falso)."""
    def test_textos_de_onboarding_validos(self):
        from ferramentas import testar_ia
        casos = testar_ia.carregar([testar_ia.PASTA_PADRAO])
        self.assertGreaterEqual(len(casos), 20)
        for c in casos:
            ia.Respostas.model_validate(c["respostas"])

    def test_rodada_sem_api(self):
        def simples():   # receita que cabe no texto 17 (casamento): só seções de base
            d = boa(); d["paginas"] = [p for p in d["paginas"] if p["bloco"] in ("calendario_ano", "mes", "rotina", "semana", "notas")]
            return d
        from ferramentas import testar_ia
        casos = testar_ia.carregar([testar_ia.PASTA_PADRAO], ["12", "17"])
        saida = tempfile.mkdtemp()
        hk = boa(); hk["capa"]["titulo"] = "Planner da Kuromi"   # reprova 2x -> plano B
        with mock.patch.object(ia, "_cliente_padrao", side_effect=[ClienteFalso(hk, hk), ClienteFalso(hk, hk),
                                                                   ClienteFalso(simples()), ClienteFalso(simples())]):
            res = testar_ia.rodar(casos, ["sonnet", "haiku"], saida, 30)
        self.assertEqual([r["origem"] for r in res], ["plano_b", "plano_b", "ia", "ia"])
        for r in res:
            self.assertEqual(r["links_quebrados"], 0); self.assertIn("proibidos", r)
        self.assertTrue(os.path.exists(os.path.join(saida, "folhas", "12-personagem__sonnet.png")))
        self.assertIn("| 17-dados-pessoais | haiku |", testar_ia.tabela(res))


class TesteRegrasDoPedido(unittest.TestCase):
    def _r(self, texto, nichos): return ia.Respostas(texto=texto, nichos=nichos)

    def test_secao_sem_motivo_reprova(self):
        from plannita.checagem import checar_pedido
        rec = {"paginas": [{"bloco": "dividas"}, {"bloco": "orcamento_mes"}, {"bloco": "mes"}]}
        txt = "Quero juntar dinheiro pros jogos e controlar meus gastos"
        pr = checar_pedido(rec, txt, ["financas"])
        self.assertEqual(len(pr), 1); self.assertIn("dividas", pr[0])
        self.assertEqual(checar_pedido(rec, "Meu cartão estourou", ["financas"]), [])
        self.assertEqual(checar_pedido(rec, "", ["financas"]), [])          # texto vazio: o nicho decide

    def test_materia_citada_precisa_de_pagina(self):
        from plannita.checagem import checar_pedido
        rec = {"paginas": [{"bloco": "cornell", "params": {"materias": ["Tipografia", "Fotografia"]}}]}
        pr = checar_pedido(rec, "aulas", ["faculdade"], ["Tipografia", "Fotografia", "História da Arte"])
        self.assertTrue(any("História da Arte" in p for p in pr))
        self.assertTrue(any("bloco materias" in p for p in pr))    # qualidade 3: matéria citada ganha aba (bloco materias)

    def test_pedido_da_ana_vira_materias_e_loja(self):
        from plannita.checagem import checar_pedido
        from plannita.planner import contar_paginas, montar
        from plannita.receita import Receita
        texto = ("Faço faculdade de biomedicina, estou indo pro terceiro período e quero organizar uma rotina de estudos não "
                 "muito puxada. Tenho uma loja de roupa online e também gostaria de focar nela. Matérias do ano que vem: "
                 "morfologia, biotecnologia, farmacologia, parasitologia, patologia, reprodução humana.")
        mats = ["Morfologia", "Biotecnologia", "Farmacologia", "Parasitologia", "Patologia", "Reprodução humana"]
        rec = {"paginas": [{"bloco": "cornell", "titulo": "Aulas", "quantidade": 18}]}
        pr = checar_pedido(rec, texto, ["faculdade"], mats)
        self.assertTrue(any("bloco materias" in p for p in pr)); self.assertTrue(any("bloco negocio" in p for p in pr))
        rec = {"versao": 1, "nome": "Ana", "ano": 2027, "tema": {"base": "livre"}, "capa": {"titulo": "Biomedicina e loja"},
               "paginas": [{"bloco": "mes", "repetir": "mensal"}, {"bloco": "materias", "params": {"materias": mats}},
                           {"bloco": "negocio", "params": {"nome": "Minha loja", "tipo": "loja_roupas"}}]}
        self.assertEqual(checar_pedido(rec, texto, ["faculdade"], mats), [])
        P = montar(Receita.model_validate(rec))
        abas = [s for s in P.secoes if s[0] in mats]
        self.assertEqual(len(abas), 6)                          # N matérias = N abas, cada uma com a sua cor
        self.assertEqual(len({P.cor_materia(m) for m in mats}), 6)
        self.assertTrue(any("Pedidos" in s[0] or "Estoque" in s[0] for s in P.secoes))

    def test_ia_nao_manda_ignorar(self):
        from plannita import ia
        r = ia.Respostas.model_validate({"nichos": ["faculdade"], "estetica": "deixa", "texto": "começo em março"})
        d = {"tema": {"base": "livre"}, "capa": {"titulo": "Oi"}, "paginas": [{"bloco": "mes", "repetir": "mensal"}],
             "mes_inicio": 3, "nichos_exemplo": ["estudante"],
             "observacoes_para_a_cliente": "Começa em janeiro, é só ignorar janeiro e fevereiro."}
        rec, problemas = ia.da_ia(d, r, None)
        self.assertEqual(rec["mes_inicio"], 3); self.assertEqual(rec["nichos_exemplo"], ["estudante"])
        self.assertTrue(any("ignorar" in p for p in problemas))

    def test_contagem_com_mes_citado(self):
        from plannita.checagem import checar_pedido
        rec = {"paginas": [{"bloco": "contagem_regressiva", "params": {"evento": "Prova de abril"}}]}
        self.assertEqual(len(checar_pedido(rec, "prova em abril", ["faculdade"])), 1)
        rec["paginas"][0]["params"]["mes"] = 4
        self.assertEqual(checar_pedido(rec, "prova em abril", ["faculdade"]), [])

    def test_contagem_sem_data_mostra_campo(self):
        from plannita.planner import gerar_planner
        from pypdf import PdfReader
        import io
        r = {"nome": "Ana", "ano": 2027, "tema": {"base": "livre"}, "capa": {"titulo": "Teste"},
             "paginas": [{"bloco": "contagem_regressiva", "params": {"evento": "Prova de abril", "mes": 4}},
                         {"bloco": "contagem_regressiva", "params": {"evento": "Viagem"}},
                         {"bloco": "cornell", "params": {"materias": ["Tipografia", "Fotografia"], "folhas_por_materia": 2}}]}
        pdf, info = gerar_planner(r)
        texto = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages).lower()   # subtítulos em caixa alta
        self.assertIn("data da prova: ____/04/2027", texto); self.assertIn("data: ____/____/______", texto)
        self.assertIn("tipografia", texto)
        self.assertEqual(info["paginas"], 2 + 1 + 12 + 2 + 4 + 6 + 1)   # o mês entra sozinho (abas), com divisória, sessões livres e figurinhas
