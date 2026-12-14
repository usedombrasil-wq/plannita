"""Serviço do gerador (FastAPI). Só o Express fala com ele (rede privada do Railway); o navegador nunca.

POST /gerar        {"receita": {...}, "produto": "planner"|"caderno"|"figurinhas", "previa": true, "registrar_enfeites": false,
                    "paginas_dela": false}
                   -> 200 {arquivo, paginas, arquivo_base64, previa_png_base64: [...], info,
                           capas_v3?: {atual, modelos: {inicial, estampa, ano}}}   (prévia de receita com modelo_capa)
                   -> 422 {problemas: [...]}   (receita reprovada na checagem: frases em português)
POST /receita      {"respostas": {...}, "receita_anterior": {...}?, "ajuste": "..."?, "desenhar_enfeites": true}
                   -> {receita, origem, segundos, modelo, custo_usd, enfeites_ia: [...], custo_enfeites_usd, versao}
                   (chama a IA; nunca falha: plano B. A chave ANTHROPIC_API_KEY fica só neste serviço)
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
from plannita.paginas_dela import escolher, imagens
from plannita.planner import ErroReceita, capas_v3_previa, gerar_planner
from plannita.relatorio_enfeites import relatorio
from plannita.mockup import ipad
from plannita.verificar import links_quebrados, png_paginas

VERSAO = (os.environ.get("RAILWAY_GIT_COMMIT_SHA") or os.environ.get("GERADOR_VERSAO") or "dev")[:12]
app = FastAPI(title="Plannita · gerador", docs_url=None, redoc_url=None, openapi_url=None)


def _token(x_gerador_token: Optional[str] = Header(None)):
    esperado = os.environ.get("GERADOR_TOKEN")
    if esperado and not hmac.compare_digest(x_gerador_token or "", esperado):
        raise HTTPException(401, "token inválido")


class PedidoGerar(BaseModel):
    receita: dict
    produto: Literal["planner", "caderno", "figurinhas"] = "planner"
    previa: bool = False
    paginas_dela: bool = False          # protótipo: com a prévia, 1 ou 2 páginas de dentro do PDF dela
    registrar_enfeites: bool = False
    capas_v3: bool = False              # ignorado: a receita decide a capa (modelo_capa); a flag só vale em /receita e /padrao


class PedidoPadrao(BaseModel):
    nicho: str = "bemestar"
    estetica: str = "Deixa com a gente"
    nome: str = ""
    ano: Optional[int] = None
    formato: Literal["deitado", "em_pe"] = "deitado"
    capas_v3: bool = False
    gostos: list = []                   # só para as figurinhas da capa v3; a receita padrão não muda


def _b64(b): return base64.b64encode(b).decode()


@app.get("/saude")
def saude(): return {"ok": True, "versao": VERSAO}


class PedidoReceita(BaseModel):
    respostas: dict
    receita_anterior: Optional[dict] = None
    ajuste: Optional[str] = None
    desenhar_enfeites: bool = True
    capas_v3: bool = False


@app.post("/receita", dependencies=[Depends(_token)])
def rota_receita(p: PedidoReceita):
    from plannita.ia import gerar_receita
    s = gerar_receita(p.respostas, p.receita_anterior, p.ajuste, desenhar_enfeites=p.desenhar_enfeites, capas_v3=p.capas_v3)
    enf = [{k: x.get(k) for k in ("palavra", "aceito", "nome", "custo_usd", "segundos", "motivo", "reaproveitado")}
           for x in s.enfeites_ia]
    return {"receita": s.receita, "origem": s.origem, "segundos": s.segundos,
            "modelo": s.chamadas[0].modelo if s.chamadas else None, "custo_usd": s.custo_usd,
            "enfeites_ia": enf, "custo_enfeites_usd": round(sum(x.get("custo_usd") or 0 for x in enf), 6),
            "n_problemas": len(s.problemas), "versao": VERSAO}


@app.post("/checar", dependencies=[Depends(_token)])
def rota_checar(p: PedidoGerar):
    r = checar(p.receita)
    return {"ok": r.ok, "problemas": r.problemas, "avisos": r.avisos}


@app.post("/padrao", dependencies=[Depends(_token)])
def rota_padrao(p: PedidoPadrao):
    rec = receita_padrao(p.nicho, p.estetica, p.nome, p.ano, p.formato)
    if p.capas_v3:   # a capa usa o que ela marcou em "Do que você gosta?"; o resto do planner padrão fica igual
        from plannita.biblioteca import GOSTOS
        from plannita.capas3 import completar
        perfil = {"concurso": "concurso", "faculdade": "estudante", "financas": "financas", "bemestar": "bemestar",
                  "pet": "mae_casa"}.get(p.nicho)       # nicho do site -> perfil que escolhe o modelo da capa
        capa = completar({**rec, "gostos": [g for g in p.gostos if g in GOSTOS][:17],
                          "nichos_exemplo": [perfil] if perfil else rec.get("nichos_exemplo") or []})
        rec.update(modelo_capa=capa["modelo_capa"], figurinhas_capa=capa["figurinhas_capa"])
    return {"receita": rec}


@app.post("/gerar", dependencies=[Depends(_token)])
def rota_gerar(p: PedidoGerar):
    try:
        if p.produto == "planner": dado, info = gerar_planner(p.receita, paginas_dela=p.previa and p.paginas_dela)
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
    if p.previa and p.produto == "planner":   # qualidade 3: a capa e o índice DELA, cada um num iPad
        previas = [_b64(ipad(x)) for x in png_paginas(pdf, [0, 1], 1.0)]
    elif p.previa: previas = [_b64(x) for x in png_paginas(pdf, [0, 1, 2, 3], 0.8)]
    capas = None
    if p.previa and p.produto == "planner" and info.get("modelo_capa"):
        # os três modelos, para ela trocar com um toque (sem IA); o escolhido é a própria capa do PDF
        try:
            capas = {"atual": info["modelo_capa"],
                     "modelos": {m: _b64(ipad(png)) for m, png in capas_v3_previa(p.receita).items()}}
        except Exception as e:   # a prévia sai do mesmo jeito, só sem a troca
            print("capas_v3:", type(e).__name__)
    dela, cand = [], info.pop("candidatas", None)
    if cand:
        try:
            escolhidas = escolher(pdf, cand)
            dela = [{"secao": e["secao"], "png_base64": _b64(a), "perto_base64": _b64(b)}
                    for e, (a, b) in zip(escolhidas, imagens(pdf, escolhidas))]
        except Exception as e:   # a prévia nunca deixa de sair por causa destas páginas
            print("paginas_dela:", type(e).__name__)
    return {**({"paginas_dela": dela} if cand else {}), **({"capas_v3": capas} if capas else {}),
            "arquivo": info.get("arquivo"), "paginas": info.get("paginas") or info.get("folha_paginas"),
            "arquivo_base64": _b64(dado), "previa_png_base64": previas, "info": info, "versao": VERSAO}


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
