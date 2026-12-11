// Aplica as migrações de db/migracoes/*.sql em ordem, uma vez cada (tabela `migracoes`). Rodar antes de subir o site:
//   DATABASE_URL=postgres://... npm run migrar
const fs = require('fs');
const path = require('path');
const { Client } = require('pg');

async function migrar(url = process.env.DATABASE_URL, { log = console.log } = {}) {
  if (!url) throw new Error('falta DATABASE_URL');
  const c = new Client({ connectionString: url });
  await c.connect();
  try {
    await c.query('create table if not exists migracoes (nome text primary key, aplicada_em timestamptz not null default now())');
    const feitas = new Set((await c.query('select nome from migracoes')).rows.map((r) => r.nome));
    const dir = path.join(__dirname, '..', 'db', 'migracoes');
    for (const arq of fs.readdirSync(dir).filter((f) => f.endsWith('.sql')).sort()) {
      if (feitas.has(arq)) continue;
      await c.query('begin');
      try {
        await c.query(fs.readFileSync(path.join(dir, arq), 'utf8'));
        await c.query('insert into migracoes (nome) values ($1)', [arq]);
        await c.query('commit');
        log(`migração aplicada: ${arq}`);
      } catch (e) {
        await c.query('rollback');
        throw new Error(`migração ${arq} falhou: ${e.message}`);
      }
    }
  } finally {
    await c.end();
  }
}

if (require.main === module) migrar().catch((e) => { console.error(e.message); process.exit(1); });
module.exports = { migrar };
