"""Relatório semanal: palavras que as clientes pediram como enfeite e que ainda não temos desenho.

Lê o registro que enfeites.registrar_faltante grava (data, palavra, o que foi usado no lugar) e conta.

Uso:
    .venv/bin/python -m plannita.relatorio_enfeites            # últimos 7 dias
    .venv/bin/python -m plannita.relatorio_enfeites --dias 30
    .venv/bin/python -m plannita.relatorio_enfeites --tudo --top 50
    .venv/bin/python -m plannita.relatorio_enfeites --csv > pedidos.csv
"""
import argparse, collections, csv, datetime, json, os, sys

from .enfeites import REGISTRO, reconhecer


def _ler(caminho):
    from . import banco
    if caminho is None and banco.ativo():
        for l in banco.executar("select data, palavra, usado from palavras_sem_enfeite order by id", todos=True):
            yield l["data"], l["palavra"], l["usado"] or "só cores"
        return
    caminho = caminho or REGISTRO
    if not os.path.exists(caminho): return
    with open(caminho, encoding="utf-8") as f:
        for linha in f:
            try:
                r = json.loads(linha)
                yield datetime.date.fromisoformat(r["data"]), r["palavra"], r.get("usado") or "só cores"
            except (ValueError, KeyError, TypeError):
                continue  # linha estragada não derruba o relatório


def _chave(palavra, todas):
    """junta plural e singular simples: 'unicornios' conta junto com 'unicornio'"""
    for fim, troca in (("oes", "ao"), ("aes", "ao"), ("es", ""), ("s", "")):
        if palavra.endswith(fim) and palavra[: -len(fim)] + troca in todas:
            return palavra[: -len(fim)] + troca
    return palavra


def relatorio(caminho=None, dias=7, hoje=None):
    """Lista de {palavra, pedidos, ultima_vez, usado}, da mais pedida pra menos pedida.
    dias=None conta o registro inteiro. Palavras que entraram na biblioteca depois de registradas somem do relatório."""
    hoje = hoje or datetime.date.today()
    desde = hoje - datetime.timedelta(days=dias - 1) if dias else datetime.date.min
    linhas = [(d, p, u) for d, p, u in _ler(caminho) if desde <= d <= hoje and not reconhecer(p)]
    todas = {p for _, p, _ in linhas}
    cont, ultima, usado = collections.Counter(), {}, collections.defaultdict(collections.Counter)
    for d, p, u in linhas:
        k = _chave(p, todas); cont[k] += 1; usado[k][u] += 1
        ultima[k] = max(ultima.get(k, d), d)
    return [{"palavra": k, "pedidos": n, "ultima_vez": ultima[k].isoformat(), "usado": usado[k].most_common(1)[0][0]}
            for k, n in sorted(cont.items(), key=lambda kv: (-kv[1], kv[0]))]


def como_texto(linhas, dias):
    periodo = f"últimos {dias} dias" if dias else "registro inteiro"
    if not linhas: return f"Nenhuma palavra sem enfeite nos {periodo}."
    larg = max(len(r["palavra"]) for r in linhas)
    saida = [f"Palavras pedidas sem enfeite ({periodo}): {sum(r['pedidos'] for r in linhas)} pedidos, {len(linhas)} palavras", ""]
    saida.append(f"{'palavra'.ljust(larg)}  pedidos  última vez   usamos no lugar")
    for r in linhas:
        saida.append(f"{r['palavra'].ljust(larg)}  {str(r['pedidos']).rjust(7)}  {r['ultima_vez']}  {r['usado']}")
    return "\n".join(saida)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Palavras mais pedidas sem enfeite na biblioteca")
    ap.add_argument("--dias", type=int, default=7, help="janela em dias (padrão 7)")
    ap.add_argument("--tudo", action="store_true", help="registro inteiro, sem janela")
    ap.add_argument("--top", type=int, default=30, help="quantas palavras mostrar (padrão 30)")
    ap.add_argument("--csv", action="store_true", help="sai em CSV")
    ap.add_argument("--registro", help="caminho do registro (padrão: ENFEITES_REGISTRO ou gerador/registros/)")
    a = ap.parse_args(argv)
    dias = None if a.tudo else a.dias
    linhas = relatorio(a.registro, dias)[: a.top]
    if a.csv:
        w = csv.DictWriter(sys.stdout, fieldnames=["palavra", "pedidos", "ultima_vez", "usado"]); w.writeheader(); w.writerows(linhas)
    else:
        print(como_texto(linhas, dias))


if __name__ == "__main__":
    main()
