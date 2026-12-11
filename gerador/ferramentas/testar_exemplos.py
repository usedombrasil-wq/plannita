"""Gera o PDF de cada receita de exemplos_v2/, confere os links e salva PNGs para conferir.
Uso: .venv/bin/python ferramentas/testar_exemplos.py <pasta-de-saída> [--folha]"""
import glob, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from plannita.planner import gerar_planner, montar
from plannita.checagem import checar
from plannita.verificar import links_quebrados, png_paginas
from ferramentas.folha_paginas import folha

COMUNS = {"Ano", "Mês", "Semana", "Notas"}


def paginas_de_secao(rec):
    """índice da 1ª página de cada seção (capa=0, índice=1)"""
    P = montar(rec); chaves = [k for k, _ in P.paginas]
    return [(s[0], chaves.index(s[1])) for s in P.secoes]


def main(saida, com_folha):
    os.makedirs(saida, exist_ok=True); tempos = []
    for arq in sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exemplos_v2", "*.json"))):
        nome = os.path.splitext(os.path.basename(arq))[0]; bruto = json.load(open(arq, encoding="utf-8"))
        t0 = time.time(); pdf, info = gerar_planner(bruto); dt = time.time() - t0; tempos.append(dt)
        n_links, quebrados = links_quebrados(pdf)
        secs = paginas_de_secao(checar(bruto).receita)
        especificas = [i for r, i in secs if r not in COMUNS][:2] or [i for r, i in secs][:2]
        escolha = [0, 1] + especificas
        for k, png in enumerate(png_paginas(pdf, escolha, 0.7)):
            open(os.path.join(saida, f"{nome}-{k + 1}.png"), "wb").write(png)
        if com_folha: folha(pdf, [0, 1] + [i for _, i in secs][:10], 4).save(os.path.join(saida, f"{nome}-folha.png"))
        open(os.path.join(saida, f"{nome}.pdf"), "wb").write(pdf)
        print(f"{nome:28s} {info['formato']:8s} {info['paginas']:4d} págs  {dt:5.2f} s  {n_links:5d} links  quebrados: {len(quebrados)}"
              + (f"  avisos: {info['avisos']}" if info["avisos"] else ""))
        for q in quebrados[:5]: print("   ", q)
    print(f"tempo médio por PDF: {sum(tempos) / len(tempos):.2f} s")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "saida/exemplos_v2", "--folha" in sys.argv)
