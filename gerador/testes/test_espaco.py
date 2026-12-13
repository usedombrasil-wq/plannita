"""Ajuste que não cabe: o código abre espaço no que a cliente não pediu."""
import copy
import unittest

from plannita.conversor import receita_padrao
from plannita.espaco import abrir_espaco, total
from plannita.receita import LIMITE_PAGINAS


def cheia():
    r = receita_padrao("concurso", "Zen", "Ana", 2027, "deitado")
    for p in r["paginas"]:
        if p["bloco"] == "notas": p["quantidade"] = 32     # cheio até perto do limite (com divisória e sessões livres)
    r["paginas"] += [{"bloco": "cornell", "quantidade": 40}, {"bloco": "diario", "quantidade": 40}]
    return r


class AbrirEspaco(unittest.TestCase):
    def test_pagina_pedida_entra_e_o_resto_encolhe(self):
        ant = cheia(); self.assertLessEqual(total(ant), LIMITE_PAGINAS)
        novo = copy.deepcopy(ant); novo["paginas"].append({"bloco": "leitura", "quantidade": 2})
        novo["paginas"].append({"bloco": "rotina", "quantidade": 20})
        self.assertGreater(total(novo), LIMITE_PAGINAS)
        cabe, frase = abrir_espaco(novo, ant)
        self.assertLessEqual(total(cabe), LIMITE_PAGINAS)
        blocos = {p["bloco"]: p for p in cabe["paginas"]}
        self.assertEqual(blocos["leitura"]["quantidade"], 2)     # o que ela pediu fica como pediu
        self.assertEqual(blocos["rotina"]["quantidade"], 20)
        self.assertLess(blocos["notas"]["quantidade"], 40)       # as notas encolhem primeiro
        self.assertIn("mes", blocos); self.assertIn("calendario_ano", blocos)
        self.assertIn("notas", frase)

    def test_quando_cabe_nao_mexe(self):
        r = receita_padrao("pet", "Zen", "Ana", 2027, "deitado")
        cabe, frase = abrir_espaco(r, r)
        self.assertEqual(cabe, r); self.assertIsNone(frase)

    def test_impossivel_devolve_none(self):
        ant = receita_padrao("concurso", "Zen", "Ana", 2027, "deitado")
        novo = copy.deepcopy(ant)
        novo["paginas"] += [{"bloco": b, "quantidade": 60} for b in ("diario", "rotina", "cornell", "notas")]
        self.assertGreater(total(novo), LIMITE_PAGINAS)
        self.assertEqual(abrir_espaco(novo, ant), (None, None))
