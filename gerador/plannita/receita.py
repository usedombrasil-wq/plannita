"""Formato da receita (o JSON que a IA escreve e o gerador desenha). Ver docs/receita-exemplo.json.

O schema confere tipos, tamanhos e cores; `checagem.py` confere o resto (blocos, parâmetros de cada bloco,
total de páginas, marcas, dieta, dados pessoais) e devolve mensagens em português."""
from typing import Annotated, List, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import fontes
from .tema import BASES, CAPAS_LIVRE, TEXTURAS

LIMITE_PAGINAS = 220        # páginas no PDF
LIMITE_TIPOS = 40           # itens na lista `paginas`

Hex = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]
Texto = lambda n: Annotated[str, StringConstraints(strip_whitespace=True, max_length=n)]  # noqa: E731


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


_COMBOS = tuple(fontes.COMBINACOES)


class TemaReceita(_M):
    base: Literal[tuple(BASES)] = "livre"
    fundo: Optional[Hex] = None
    papel: Optional[Hex] = None
    tinta: Optional[Hex] = None
    marca: Optional[Hex] = None
    acentos: Optional[List[Hex]] = Field(None, min_length=1, max_length=6)
    fonte_titulo: Optional[Literal[tuple(fontes.TITULO)]] = None
    fonte_texto: Optional[Literal[tuple(fontes.TEXTO)]] = None
    fontes: Optional[Literal[_COMBOS]] = Field(None, description="combinação pronta de fontes (título, texto e cursiva)")
    enfeites: List[Texto(30)] = Field(default_factory=list, max_length=6,
                                      description="até 3 enfeites do catálogo para desenhar (id ou palavra)")
    enfeites_pedidos: List[Texto(30)] = Field(default_factory=list, max_length=8,
                                              description="as palavras que a cliente pediu de enfeite, como ela escreveu")
    enfeite: Optional[Texto(30)] = None          # formato antigo (um só); vira `enfeites`
    capa: Optional[Literal[tuple(CAPAS_LIVRE)]] = None
    textura: Optional[Literal[tuple(TEXTURAS)]] = Field(None, description="estampa da capa 'textura' (biblioteca fixa)")
    familia: Optional[Literal["A", "B"]] = Field(None, description="A = clean editorial (creme, serifa, enfeite mínimo); "
                                                 "B = fofa ilustrada (pastel, enfeites, washi)")


class Capa(_M):
    titulo: Texto(40) = Field(min_length=1)
    subtitulo: Optional[Texto(60)] = None


class Pagina(_M):
    bloco: Texto(30) = Field(min_length=1)
    titulo: Optional[Texto(48)] = None
    rotulo: Optional[Texto(16)] = Field(None, description="nome curto na barra e no índice")
    grupo: Optional[Texto(28)] = Field(None, description="categoria no índice (ex.: Faculdade, Loja, Planejamento)")
    repetir: Optional[Literal["mensal", "semanal"]] = None
    quantidade: int = Field(1, ge=1, le=60)
    params: dict = Field(default_factory=dict)


class CadernoReceita(_M):
    materias: List[Texto(24)] = Field(default_factory=list, max_length=12, description="seções do caderno (viram abas)")
    estilo: Literal["pontilhada", "pautada", "quadriculada", "lisa"] = "pautada"
    paginas_por_materia: int = Field(8, ge=1, le=20)


class FigurinhasReceita(_M):
    palavras: List[Texto(18)] = Field(default_factory=list, max_length=24, description="etiquetas curtas (Prova, Pago, Plantão...)")
    frases: List[Texto(32)] = Field(default_factory=list, max_length=8, description="frases de incentivo curtas")


class Extras(_M):
    caderno: CadernoReceita = Field(default_factory=CadernoReceita)
    figurinhas: FigurinhasReceita = Field(default_factory=FigurinhasReceita)


class Receita(_M):
    versao: Literal[1] = 1
    pedido_id: Optional[Texto(40)] = None
    nome: Optional[Texto(40)] = None
    ano: int = Field(ge=2025, le=2032)
    mes_inicio: int = Field(1, ge=1, le=12)
    semana_comeca: Literal["segunda", "domingo"] = "segunda"
    formato: Literal["deitado", "em_pe"] = "deitado"
    tema: TemaReceita = Field(default_factory=TemaReceita)
    capa: Capa
    paginas: List[Pagina] = Field(min_length=1, max_length=LIMITE_TIPOS)
    abas_laterais: Literal["meses", "nenhuma"] = "meses"
    observacoes_para_a_cliente: Optional[Texto(400)] = None
    # exemplos preenchidos que a prévia mostra (qualidade 3); não muda o PDF
    figurinhas_kits: List[Literal["saude", "moda", "concurso", "faculdade", "casa", "pet", "bebe", "financas", "leitura",
                                  "academia", "viagem", "cozinha"]] = Field(default_factory=list, max_length=4,
                                  description="kits de figurinha de contexto deduzidos do texto dela")
    gostos: List[Literal["minimalista", "plantas", "cafe", "flores", "viagem", "livros", "musica", "academia", "moda", "estrelas_lua",
                         "praia", "cozinha", "arte", "bichinhos", "lacos", "doces", "frutas"]] = \
        Field(default_factory=list, max_length=17, description="o que ela marcou em 'Do que você gosta?' (tela 'Deixa com a sua cara')")
    nichos_exemplo: List[Literal["estudante", "concurso", "mae_casa", "empreendedora", "financas", "bemestar", "leitura"]] = \
        Field(default_factory=list, max_length=2)
    frases: List[Texto(60)] = Field(default_factory=list, max_length=12,
                                    description="frases curtas da semana, no tom dela (uma por semana, em rodízio)")
    extras: Extras = Field(default_factory=Extras, description="caderno e figurinhas (order bumps), no mesmo tema")
    imagens: List[dict] = Field(default_factory=list, description="reservado para depois (foto do pet): na fase 1 fica vazio")
    # capas v3 (flag CAPAS_V3): sem estes campos a capa é a de antes; com a flag desligada eles são ignorados
    modelo_capa: Optional[Literal["inicial", "estampa", "ano"]] = Field(None, description="modelo da capa v3")
    figurinhas_capa: List[Texto(60)] = Field(default_factory=list, max_length=2,
                                             description="duas figurinhas da biblioteca para a capa v3 (kit/arquivo.png)")
