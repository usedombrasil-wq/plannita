#!/usr/bin/env node
// Roda os testes: os arquivos que não usam Postgres em paralelo; os que usam Postgres (definem DATABASE_URL de teste)
// um de cada vez, pra não darem deadlock entre si (migração e truncate ao mesmo tempo no banco local).
// Uso: npm test   (ou: node scripts/testar.js testes/v2.test.js  pra rodar só alguns)
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const pasta = path.join(__dirname, '..', 'testes');
const todos = process.argv.slice(2).length ? process.argv.slice(2)
  : fs.readdirSync(pasta).filter((f) => f.endsWith('.test.js')).sort().map((f) => path.join('testes', f));
const usaPostgres = (f) => /process\.env\.DATABASE_URL\s*=/.test(fs.readFileSync(f, 'utf8'));
const comBanco = todos.filter(usaPostgres);
const semBanco = todos.filter((f) => !usaPostgres(f));

function rodar(arquivos, extra) {
  if (!arquivos.length) return 0;
  const r = spawnSync(process.execPath, ['--test', ...extra, ...arquivos], { stdio: 'inherit' });
  return r.status ?? 1;
}
const a = rodar(semBanco, []);
const b = rodar(comBanco, ['--test-concurrency=1']);
process.exit(a || b);
