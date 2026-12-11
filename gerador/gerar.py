#!/usr/bin/env python3
"""Gerador de planners da Plannita.

Uso na linha de comando:
    python gerar.py exemplos/faculdade.json                 # gera em saida/
    python gerar.py pedido.json -o /tmp/planner.pdf         # escolhe o arquivo de saída

Uso dentro do servidor (Python):
    from gerar import gerar_planner
    pdf_bytes, info = gerar_planner(dados_do_formulario)    # dict -> bytes do PDF
"""
import argparse, io, json, os, re, sys, time, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plannita.pedido import validar, ErroPedido
from plannita.temas import carregar
from plannita.livro import Livro
from plannita.nichos import MONTADORES

TITULOS = {"concurso": "Planner de concurso", "faculdade": "Planner de estudos", "metas_financas": "Planner de metas e finanças", "bem_estar": "Planner de bem-estar", "pet": "Planner do pet"}


def nome_arquivo(d):
    base = f"Plannita {TITULOS[d['nicho']]} {d['ano']}"
    if d.get("nome"): base += f" {d['nome'].split(' ')[0]}"
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9 _.-]", "", base).strip() + ".pdf"


def gerar_planner(bruto, destino=None):
    """Recebe o pedido (dict), valida e devolve (bytes do PDF, info). Se `destino` for um caminho, também salva lá."""
    inicio = time.time()
    d = validar(bruto)
    tema = carregar(d["estetica"])
    L = Livro(tema, d, d["nicho"])
    MONTADORES[d["nicho"]](L)
    buf = io.BytesIO()
    paginas = L.montar(buf, f"{TITULOS[d['nicho']]} {d['ano']} · Plannita")
    pdf = buf.getvalue()
    if destino:
        with open(destino, "wb") as f: f.write(pdf)
    return pdf, {"paginas": paginas, "arquivo": nome_arquivo(d), "segundos": round(time.time() - inicio, 2), "nicho": d["nicho"], "estetica": d["estetica"], "pedido_id": d.get("pedido_id", "")}


def main():
    ap = argparse.ArgumentParser(description="Gera o PDF do planner a partir do arquivo de respostas.")
    ap.add_argument("pedido", help="arquivo .json com as respostas do formulário")
    ap.add_argument("-o", "--saida", help="caminho do PDF (padrão: pasta saida/)")
    a = ap.parse_args()
    with open(a.pedido, encoding="utf-8") as f: bruto = json.load(f)
    try:
        d = validar(bruto)
    except ErroPedido as e:
        print(f"ERRO no pedido: {e}", file=sys.stderr); sys.exit(2)
    destino = a.saida or os.path.join(os.path.dirname(os.path.abspath(__file__)), "saida", nome_arquivo(d))
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    _, info = gerar_planner(bruto, destino)
    print(f"OK: {destino}  ({info['paginas']} páginas, {info['segundos']} s)")


if __name__ == "__main__":
    main()
