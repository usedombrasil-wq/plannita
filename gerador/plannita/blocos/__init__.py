"""Biblioteca de blocos: cada tipo de página que a receita pode pedir.

Um bloco tem nome (o que a receita usa), rótulo curto (barra de navegação), descrição (índice e catálogo da IA),
um modelo de parâmetros (pydantic, com valores padrão) e a função que desenha a página.
O motor (`plannita.planner`) desenha a moldura e o título; o bloco desenha o miolo, entre `x.f.x0..x.f.x1`
e `x.f.y0..x.y`. Todo bloco funciona deitado e em pé (`x.f.em_pe`).
"""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, StringConstraints

BLOCOS = {}

Curto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=28)]
Medio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Vazio(Params):
    pass


class Bloco:
    def __init__(self, nome, rotulo, descricao, params, fn, titulo, repetir=("",), sub=None, cru=False, paginas=None, max_qtd=30):
        self.nome, self.rotulo, self.descricao, self.Params, self.fn = nome, rotulo, descricao, params, fn
        self.titulo = titulo          # título padrão (aceita {mes} {ano} {n} {nome} {materia})
        self.repetir = repetir        # repetições permitidas: "" (nenhuma), "mensal", "semanal"
        self.sub = sub                # função (ctx) -> subtítulo
        self.cru = cru                # True: sem moldura nem título (capa)
        self.paginas = paginas        # função (params) -> nº de páginas que o próprio bloco pede (ex.: 1 por matéria)
        self.max_qtd = max_qtd


def bloco(nome, rotulo, descricao, params=Vazio, titulo="", **k):
    def dec(fn):
        BLOCOS[nome] = Bloco(nome, rotulo, descricao, params, fn, titulo or rotulo, **k)
        return fn
    return dec


class Ctx:
    """O que o bloco recebe para desenhar uma página."""
    ant = prox = mes = None
    i, n = 0, 1

    def __init__(self, **k): self.__dict__.update(k)


INTERNOS = {"divisoria", "materia_pag", "negocio_pag", "sessao_livre", "figurinhas_kit"}   # o planner põe sozinho; a IA não escolhe


def catalogo():
    """Lista de blocos para o prompt da IA: nome, descrição, repetições e parâmetros (JSON Schema)."""
    return [{"bloco": b.nome, "descricao": b.descricao, "repetir": [r for r in b.repetir if r],
             "params": b.Params.model_json_schema()} for b in BLOCOS.values() if b.nome not in INTERNOS]


from . import paginas  # noqa: E402,F401  (registra os blocos)
from . import financas, concurso  # noqa: E402,F401  (lista do Theo: finanças e concurso)
from . import qualidade  # noqa: E402,F401  (rodada de qualidade 3: blocos novos e refeitos)
