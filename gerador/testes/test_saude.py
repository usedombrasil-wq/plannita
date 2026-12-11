"""Trava de saúde: o planner não escreve dose, remédio, tratamento, diagnóstico, doença, dieta nem transtorno."""
import json, os, unittest
from plannita.checagem import checar, fala_de_saude
from plannita.ia import _frase_saude, FRASE_SAUDE

BASE = json.load(open(os.path.join(os.path.dirname(__file__), "receitas_layout", "10-todos-os-blocos.json")))


def com(paginas):
    r = dict(BASE); r["paginas"] = paginas; return checar(r)


class TestSaude(unittest.TestCase):
    def test_bloqueia_dose_remedio_doenca_dieta_e_transtorno(self):
        for pg in ({"bloco": "rotina", "params": {"lembretes": ["Tomar 1 comprimido às 8h"]}},
                   {"bloco": "rotina", "params": {"lembretes": ["Sertralina de manhã"]}},
                   {"bloco": "checklist", "titulo": "Tratamento da gastrite"},
                   {"bloco": "checklist", "titulo": "Dieta pra diabetes"},
                   {"bloco": "checklist", "titulo": "Lidando com a bipolaridade"},
                   {"bloco": "rotina", "params": {"lembretes": ["Vitamina D 2000 UI"]}}):
            self.assertFalse(com([pg]).ok, pg)

    def test_libera_paginas_neutras_agua_e_materias_de_estudo(self):
        self.assertTrue(com([{"bloco": "controle_remedios"}]).ok)
        self.assertTrue(com([{"bloco": "rotina", "params": {"lembretes": ["Beber 2000 ml de água", "Consulta às 15h"]}}]).ok)
        self.assertTrue(com([{"bloco": "cronograma_estudos", "params": {"materias": ["Farmacologia", "Saúde coletiva"]}}]).ok)

    def test_frase_gentil_so_quando_ela_fala_de_saude(self):
        self.assertTrue(fala_de_saude("tomo remédio pra ansiedade e quero lembrar"))
        self.assertTrue(fala_de_saude("tomo 50mg de manhã"))
        self.assertFalse(fala_de_saude("planner rosa pra faculdade de direito"))
        rec = {"observacoes_para_a_cliente": "Coloquei girassóis."}
        _frase_saude(rec, "quero controlar meu remédio da tireoide"); _frase_saude(rec, "remédio")
        self.assertEqual(rec["observacoes_para_a_cliente"].count(FRASE_SAUDE), 1)
        self.assertLessEqual(len(rec["observacoes_para_a_cliente"]), 400)
        rec2 = {"observacoes_para_a_cliente": "Coloquei girassóis."}
        _frase_saude(rec2, "quero um planner de estudos"); self.assertNotIn(FRASE_SAUDE, rec2["observacoes_para_a_cliente"])
        rec3 = {"observacoes_para_a_cliente": "Deixei os horários em branco pra você preencher."}
        _frase_saude(rec3, "tomo remédio"); self.assertNotIn(FRASE_SAUDE, rec3["observacoes_para_a_cliente"])


if __name__ == "__main__":
    unittest.main()
