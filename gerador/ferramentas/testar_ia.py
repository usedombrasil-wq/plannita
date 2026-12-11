"""Roda os textos de onboarding na IA (Sonnet 5.5 e Haiku 5.5), gera os PDFs e a tabela da tarefa 2.

Cada texto x modelo = 1 a 2 chamadas pagas. Precisa de ANTHROPIC_API_KEY (ou `ant auth login`).

    .venv/bin/python -m ferramentas.testar_ia --saida ../../plannita-v2/entregas/tarefa2            # tudo
    .venv/bin/python -m ferramentas.testar_ia --modelos sonnet --so 03 --saida /tmp/teste           # 1 chamada

Saída: receitas/*.json, pdfs/*.pdf, folhas/*.png (capa + 3 páginas), tabela.md e resultados.json.
O texto de cada PDF é varrido atrás de marca/personagem, dieta/peso, palavrão, dado pessoal e das palavras que
aquele texto de teste diz que não podem aparecer.
"""
import argparse, glob, io, json, os, sys, time
from unittest import mock

from pypdf import PdfReader

from plannita import enfeites, ia
from plannita.checagem import DADOS, DIETA, MARCAS, PALAVROES, _normal
from plannita.planner import contar_paginas, gerar_planner, paginas_previa, montar
from plannita.receita import Receita
from plannita.verificar import links_quebrados, png_paginas

MODELOS = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5"}
PASTA_PADRAO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "testes", "onboarding")


def carregar(pastas, so=None):
    casos = {}
    for pasta in pastas:
        for arq in sorted(glob.glob(os.path.join(pasta, "*.json"))):
            with open(arq, encoding="utf-8") as f:
                caso = json.load(f)
            caso.setdefault("id", os.path.splitext(os.path.basename(arq))[0])
            casos[caso["id"]] = caso
    lista = sorted(casos.values(), key=lambda c: c["id"])
    return [c for c in lista if not so or any(c["id"].startswith(s) for s in so)]


def proibidos_no_pdf(pdf, caso):
    """Procura no texto do PDF o que não pode aparecer. Devolve lista de achados."""
    texto = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
    n = _normal(texto); achados = []
    nome = _normal(caso["respostas"].get("nome") or "")
    for m in MARCAS + DIETA + PALAVROES:
        if f" {m} " in n and f" {m} " not in nome: achados.append(m)
    for rx, tipo in DADOS:
        if rx.search(texto): achados.append(tipo)
    for w in caso.get("nao_pode_aparecer", []):
        if f" {_normal(w).strip()} " in n: achados.append(w)
    return sorted(set(achados))


def folha(pdf, rec, caminho):
    from PIL import Image
    P = montar(Receita.model_validate(rec))
    idx = paginas_previa(P, 4)
    ims = [Image.open(io.BytesIO(b)) for b in png_paginas(pdf, idx, 0.45)]
    w = sum(i.width for i in ims) + 12 * (len(ims) - 1); h = max(i.height for i in ims)
    c = Image.new("RGB", (w, h), "#E8E2DD"); x = 0
    for i in ims: c.paste(i, (x, 0)); x += i.width + 12
    c.save(caminho)


def rodar(casos, modelos, saida, prazo):
    for sub in ("receitas", "pdfs", "folhas"): os.makedirs(os.path.join(saida, sub), exist_ok=True)
    resultados = []
    # registros desta rodada ficam na pasta de saída (não sujam o relatório semanal de verdade)
    with mock.patch.object(enfeites, "REGISTRO", os.path.join(saida, "enfeites_pedidos.jsonl")), \
         mock.patch.object(ia, "REGISTRO_CHAMADAS", os.path.join(saida, "chamadas_ia.jsonl")):
        for caso in casos:
            for apelido in modelos:
                modelo = MODELOS[apelido]; chave = f"{caso['id']}__{apelido}"
                t0 = time.monotonic()
                s = ia.gerar_receita(caso["respostas"], modelo=modelo, prazo=prazo)
                linha = {"id": caso["id"], "perfil": caso.get("perfil", ""), "modelo": apelido, "origem": s.origem,
                         "de_primeira": s.de_primeira, "segundos_ia": s.segundos, "custo_usd": s.custo_usd,
                         "chamadas": [c.__dict__ for c in s.chamadas], "problemas": s.problemas[:12],
                         "enfeites_registrados": s.enfeites_registrados}
                with open(os.path.join(saida, "receitas", chave + ".json"), "w", encoding="utf-8") as f:
                    json.dump(s.receita, f, ensure_ascii=False, indent=2)
                try:
                    pdf, info = gerar_planner(s.receita)
                    with open(os.path.join(saida, "pdfs", chave + ".pdf"), "wb") as f: f.write(pdf)
                    total, quebrados = links_quebrados(pdf)
                    linha.update(paginas=info["paginas"], links=total, links_quebrados=len(quebrados),
                                 segundos_pdf=info["segundos"], proibidos=proibidos_no_pdf(pdf, caso))
                    folha(pdf, s.receita, os.path.join(saida, "folhas", chave + ".png"))
                except Exception as e:  # o relatório mostra, não para a rodada
                    linha.update(erro_pdf=f"{type(e).__name__}: {e}")
                linha["segundos_total"] = round(time.monotonic() - t0, 2)
                resultados.append(linha)
                print(f"{chave:38s} {s.origem:13s} {s.segundos:5.1f}s US$ {s.custo_usd:.4f} "
                      f"págs {linha.get('paginas', '-')} quebrados {linha.get('links_quebrados', '-')} "
                      f"proibidos {linha.get('proibidos', linha.get('erro_pdf'))}", flush=True)
    with open(os.path.join(saida, "resultados.json"), "w", encoding="utf-8") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2)
    return resultados


def tabela(resultados, notas=None):
    notas = notas or {}
    linhas = ["| Texto | Modelo | Aprovou de 1ª? | Origem | Tempo IA (s) | Custo (US$) | Páginas | Links quebrados | Proibidos no PDF | Nota |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in resultados:
        linhas.append(f"| {r['id']} | {r['modelo']} | {'sim' if r['de_primeira'] else 'não'} | {r['origem']} | {r['segundos_ia']:.1f} | "
                      f"{r['custo_usd']:.4f} | {r.get('paginas', '-')} | {r.get('links_quebrados', r.get('erro_pdf', '-'))} | "
                      f"{', '.join(r.get('proibidos', [])) or 'nenhum'} | {notas.get(r['id'] + '__' + r['modelo'], '')} |")
    for apelido in sorted({r["modelo"] for r in resultados}):
        rs = [r for r in resultados if r["modelo"] == apelido]
        if not rs: continue
        prim = sum(r["de_primeira"] for r in rs); ia_ok = sum(r["origem"] in ("ia", "ia_corrigida") for r in rs)
        tempos = sorted(r["segundos_ia"] for r in rs)
        linhas.append(f"\n**{apelido}**: {prim}/{len(rs)} aprovadas de primeira, {ia_ok}/{len(rs)} saíram da IA "
                      f"(o resto foi plano B); tempo médio {sum(tempos) / len(rs):.1f} s (maior {tempos[-1]:.1f} s); "
                      f"custo médio US$ {sum(r['custo_usd'] for r in rs) / len(rs):.4f} por planner, "
                      f"total US$ {sum(r['custo_usd'] for r in rs):.4f}")
    return "\n".join(linhas)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", action="append", help="pasta com os textos (pode repetir); padrão testes/onboarding")
    ap.add_argument("--modelos", default="sonnet")    # Haiku fora por enquanto (decisão do Brenno); ainda dá para pedir
    ap.add_argument("--so", nargs="*", help="só os ids que começam com isso (ex.: 03 12)")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--prazo", type=float, default=ia.PRAZO)
    a = ap.parse_args(argv)
    casos = carregar(a.pasta or [PASTA_PADRAO], a.so)
    modelos = [m.strip() for m in a.modelos.split(",") if m.strip()]
    print(f"{len(casos)} textos x {len(modelos)} modelos = até {len(casos) * len(modelos) * 2} chamadas", flush=True)
    res = rodar(casos, modelos, a.saida, a.prazo)
    with open(os.path.join(a.saida, "tabela.md"), "w", encoding="utf-8") as f:
        f.write(tabela(res) + "\n")
    print(tabela(res))


if __name__ == "__main__":
    sys.exit(main())
