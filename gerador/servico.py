"""Serviço do gerador (FastAPI). Só o Express fala com ele (rede privada do Railway); o navegador nunca.

POST /gerar        {"receita": {...}, "produto": "planner"|"caderno"|"figurinhas", "previa": true, "registrar_enfeites": false}
                   -> 200 {arquivo, paginas, arquivo_base64, previa_png_base64: [...], info}
                   -> 422 {problemas: [...]}   (receita reprovada na checagem: frases em português)
POST /checar       {"receita": {...}} -> {ok, problemas, avisos}
POST /padrao       {"nicho", "estetica", "nome", "ano", "formato"} -> {receita}   (plano B)
GET  /saude        -> {ok: true}
GET  /relatorio/enfeites?dias=7&top=30  -> palavras mais pedidas sem enfeite (precisa de GERADOR_TOKEN)
GET  /enfeites/ia?status=pendentes      -> enfeites desenhados pela IA (experimento) para o admin revisar
POST /enfeites/ia/{id}                  {"aprovar": true|false} -> aprovado vira parte fixa da biblioteca

Se a variável GERADOR_TOKEN existir, toda rota (menos /saude) exige o cabeçalho X-Gerador-Token igual a ela.
Rodar: .venv/bin/uvicorn servico:app --host 0.0.0.0 --port ${PORT:-8000}"""
import base64, hmac, os
from typing import Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from plannita.checagem import checar
from plannita.conversor import receita_padrao
from plannita.enfeites import registrar_pedido
from plannita.extras import gerar_caderno, gerar_figurinhas
from plannita.planner import ErroReceita, gerar_planner
from plannita.relatorio_enfeites import relatorio
from plannita.verificar import links_quebrados, png_paginas

app = FastAPI(title="Plannita · gerador", docs_url=None, redoc_url=None, openapi_url=None)


def _token(x_gerador_token: Optional[str] = Header(None)):
    esperado = os.environ.get("GERADOR_TOKEN")
    if esperado and not hmac.compare_digest(x_gerador_token or "", esperado):
        raise HTTPException(401, "token inválido")


class PedidoGerar(BaseModel):
    receita: dict
    produto: Literal["planner", "caderno", "figurinhas"] = "planner"
    previa: bool = False
    registrar_enfeites: bool = False


class PedidoPadrao(BaseModel):
    nicho: str = "bemestar"
    estetica: str = "Deixa com a gente"
    nome: str = ""
    ano: Optional[int] = None
    formato: Literal["deitado", "em_pe"] = "deitado"


def _b64(b): return base64.b64encode(b).decode()


@app.get("/saude")
def saude(): return {"ok": True}


@app.post("/checar", dependencies=[Depends(_token)])
def rota_checar(p: PedidoGerar):
    r = checar(p.receita)
    return {"ok": r.ok, "problemas": r.problemas, "avisos": r.avisos}


@app.post("/padrao", dependencies=[Depends(_token)])
def rota_padrao(p: PedidoPadrao):
    return {"receita": receita_padrao(p.nicho, p.estetica, p.nome, p.ano, p.formato)}


@app.post("/gerar", dependencies=[Depends(_token)])
def rota_gerar(p: PedidoGerar):
    try:
        if p.produto == "planner": dado, info = gerar_planner(p.receita)
        elif p.produto == "caderno": dado, info = gerar_caderno(p.receita)
        else: dado, info = gerar_figurinhas(p.receita)
    except ErroReceita as e:
        return JSONResponse({"problemas": e.problemas}, status_code=422)
    pdf = info.pop("folha_pdf", None) if p.produto == "figurinhas" else dado
    _, quebrados = links_quebrados(pdf)
    if quebrados:  # nunca entregar PDF com link quebrado
        return JSONResponse({"problemas": ["link quebrado no PDF: " + q for q in quebrados[:5]]}, status_code=500)
    if p.registrar_enfeites and p.produto == "planner":
        tema = (p.receita.get("tema") or {})
        registrar_pedido(tema.get("enfeites_pedidos") or [], (info.get("tema") or {}).get("enfeites") or [])
    previas = []
    if p.previa: previas = [_b64(x) for x in png_paginas(pdf, info.get("previa") or [0, 1, 2, 3] if p.produto == "planner" else [0, 1, 2, 3], 0.8)]
    return {"arquivo": info.get("arquivo"), "paginas": info.get("paginas") or info.get("folha_paginas"),
            "arquivo_base64": _b64(dado), "previa_png_base64": previas, "info": info}


class Decisao(BaseModel):
    aprovar: bool


@app.get("/enfeites/ia", dependencies=[Depends(_token)])
def rota_enfeites_ia(status: Literal["pendentes", "aprovados", "recusados"] = "pendentes"):
    if not os.environ.get("GERADOR_TOKEN"): raise HTTPException(503, "admin desligado: falta GERADOR_TOKEN")
    from plannita import enfeite_ia
    campos = ("id", "palavra", "status", "nota", "desenhos", "criado", "decidido", "png_base64")
    return {"ativo": enfeite_ia.ativo(), "itens": [{k: e.get(k) for k in campos} for e in enfeite_ia.listar(status)][:200]}


@app.post("/enfeites/ia/{id_}", dependencies=[Depends(_token)])
def rota_decidir(id_: str, d: Decisao):
    if not os.environ.get("GERADOR_TOKEN"): raise HTTPException(503, "admin desligado: falta GERADOR_TOKEN")
    from plannita import enfeite_ia
    if not id_.isalnum(): raise HTTPException(400, "id inválido")
    item = enfeite_ia.decidir(id_, d.aprovar)
    if not item: raise HTTPException(404, "não encontrado")
    return {"id": item["id"], "status": item["status"]}


@app.get("/relatorio/enfeites", dependencies=[Depends(_token)])
def rota_relatorio(dias: int = 7, top: int = 30):
    if not os.environ.get("GERADOR_TOKEN"): raise HTTPException(503, "relatório desligado: falta GERADOR_TOKEN")
    return {"dias": dias, "palavras": relatorio(dias=None if dias <= 0 else dias)[:max(1, min(top, 200))]}
