// Registros simples (eventos, lista de espera, respostas da fase 1).
// Com DATABASE_URL: Postgres (eventos -> tabela eventos; o resto -> tabela registros). Sem ela: arquivos JSONL em
// ./data (desenvolvimento e os testes da fase 1). Mesma interface: add (grava) e listar (lê, assíncrono).
const fs = require('fs');
const path = require('path');
const db = require('./db');

const DIR = process.env.DATA_DIR || path.join(__dirname, '..', 'data');
fs.mkdirSync(DIR, { recursive: true });

function file(nome) { return path.join(DIR, `${nome}.jsonl`); }

function add(nome, obj) {
  const row = { ...obj, created_at: new Date().toISOString() };
  if (db.ativo()) {
    const feito = nome === 'events'
      ? db.q('insert into eventos (nome, visitor_id, nicho, dados) values ($1, $2, $3, $4)',
        [row.name, row.visitor_id || null, row.nicho || null, { attr: row.attr, navegador: row.navegador, path: row.path, props: row.props, interno: row.interno || undefined }])
      : db.q('insert into registros (colecao, dados) values ($1, $2)', [nome, row]);
    feito.catch((e) => console.error(`store ${nome}:`, e.message)); // medição nunca derruba a página
    return row;
  }
  fs.appendFileSync(file(nome), JSON.stringify(row) + '\n');
  return row;
}

// só arquivos (testes da fase 1)
function list(nome) {
  if (!fs.existsSync(file(nome))) return [];
  return fs.readFileSync(file(nome), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
}

async function listar(nome) {
  if (!db.ativo()) return list(nome);
  if (nome === 'events') {
    return (await db.q('select nome, visitor_id, nicho, dados, criado_em from eventos order by id')).map((r) => ({
      name: r.nome, visitor_id: r.visitor_id, nicho: r.nicho, ...r.dados, created_at: r.criado_em }));
  }
  return (await db.q('select dados from registros where colecao = $1 order by id', [nome])).map((r) => r.dados);
}

module.exports = { add, list, listar };
