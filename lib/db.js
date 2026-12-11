// Postgres do site (DATABASE_URL). Sem a variável, as rotas da v2 respondem 503 e o resto do site segue nos arquivos.
const { Pool, types } = require('pg');

types.setTypeParser(1700, (v) => (v === null ? null : Number(v))); // numeric -> número (gasto em US$)
types.setTypeParser(1082, (v) => v); // date fica como texto 'AAAA-MM-DD'

let pool = null;
let urlAtual = null;

function ativo() { return Boolean(process.env.DATABASE_URL); }

function p() {
  if (!ativo()) { const e = new Error('banco desligado (falta DATABASE_URL)'); e.status = 503; throw e; }
  if (!pool || urlAtual !== process.env.DATABASE_URL) {
    urlAtual = process.env.DATABASE_URL;
    pool = new Pool({
      connectionString: urlAtual,
      max: Number(process.env.DATABASE_POOL || 10),
      ssl: /sslmode=require/.test(urlAtual) ? { rejectUnauthorized: false } : undefined,
    });
    pool.on('error', (e) => console.error('postgres:', e.message));
  }
  return pool;
}

const q = async (sql, args = []) => (await p().query(sql, args)).rows;
const um = async (sql, args = []) => (await p().query(sql, args)).rows[0] || null;

async function fechar() { if (pool) { const x = pool; pool = null; await x.end(); } }

module.exports = { ativo, q, um, fechar, pool: p };
