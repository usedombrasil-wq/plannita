// Armazenamento da fase 1 (teste): arquivos JSONL em ./data (fora do Git).
// Antes de produção: trocar por Postgres (mesma interface: add/list).
const fs = require('fs');
const path = require('path');

const DIR = process.env.DATA_DIR || path.join(__dirname, '..', 'data');
fs.mkdirSync(DIR, { recursive: true });

function file(nome) { return path.join(DIR, `${nome}.jsonl`); }

function add(nome, obj) {
  const row = { ...obj, created_at: new Date().toISOString() };
  fs.appendFileSync(file(nome), JSON.stringify(row) + '\n');
  return row;
}

function list(nome) {
  if (!fs.existsSync(file(nome))) return [];
  return fs.readFileSync(file(nome), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
}

module.exports = { add, list };
