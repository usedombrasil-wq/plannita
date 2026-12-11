"""Postgres do gerador: só as tabelas de enfeites (enfeites_ia e palavras_sem_enfeite).

Com DATABASE_URL, grava no Postgres (o esquema é criado pelo site: `npm run migrar`). Sem ela, cada módulo usa os
arquivos de antes (desenvolvimento e testes). Uma conexão por thread, refeita se cair.
"""
import os, threading

_local = threading.local()


def ativo(): return bool(os.environ.get("DATABASE_URL"))


def conexao():
    import psycopg
    c = getattr(_local, "c", None)
    if c is None or c.closed or getattr(_local, "url", None) != os.environ["DATABASE_URL"]:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, connect_timeout=5)
        _local.c, _local.url = c, os.environ["DATABASE_URL"]
    return c


def executar(sql, args=(), um=False, todos=False):
    """roda um comando; devolve um dict (um=True), uma lista de dicts (todos=True) ou nada. Tenta de novo uma vez se a
    conexão tiver caído."""
    from psycopg.rows import dict_row
    for tentativa in (0, 1):
        try:
            with conexao().cursor(row_factory=dict_row) as cur:
                cur.execute(sql, args)
                if um: return cur.fetchone()
                if todos: return cur.fetchall()
                return None
        except Exception as e:
            import psycopg
            if tentativa == 0 and isinstance(e, psycopg.OperationalError):
                _local.c = None; continue
            raise
