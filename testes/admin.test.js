const { test, before, after } = require('node:test');
const assert = require('node:assert');
const http = require('http');
const os = require('os');
const fs = require('fs');
const path = require('path');

process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'plannita-'));
delete process.env.ADMIN_SENHA;
const { app } = require('../server');
let srv, base, falso;
const pedidos = [];

before(async () => {
  // gerador falso: responde o relatório e confere o token
  falso = http.createServer((req, res) => {
    pedidos.push({ url: req.url, token: req.headers['x-gerador-token'] });
    res.setHeader('Content-Type', 'application/json');
    res.end(JSON.stringify({ dias: 7, palavras: [{ palavra: 'unicornio', pedidos: 3, ultima_vez: '2026-12-10', usado: 'Estrela' }, { palavra: '<b>x</b>', pedidos: 1, ultima_vez: '2026-12-09', usado: null }] }));
  });
  await new Promise((ok) => falso.listen(0, ok));
  process.env.GERADOR_URL = `http://127.0.0.1:${falso.address().port}`;
  process.env.GERADOR_TOKEN = 'segredo-teste';
  await new Promise((ok) => { srv = app.listen(0, () => { base = `http://127.0.0.1:${srv.address().port}`; ok(); }); });
});
after(() => { srv.close(); falso.close(); });
const auth = (s) => ({ Authorization: 'Basic ' + Buffer.from('admin:' + s).toString('base64') });

test('admin de enfeites fica desligado sem ADMIN_SENHA', async () => {
  delete process.env.ADMIN_SENHA;
  assert.equal((await fetch(base + '/admin/enfeites')).status, 404);
});

test('admin de enfeites pede senha e recusa a errada', async () => {
  process.env.ADMIN_SENHA = 'certa';
  const r = await fetch(base + '/admin/enfeites');
  assert.equal(r.status, 401);
  assert.match(r.headers.get('www-authenticate') || '', /Basic/);
  assert.equal((await fetch(base + '/admin/enfeites', { headers: auth('errada') })).status, 401);
});

test('admin de enfeites mostra a contagem, escapa HTML e manda o token ao gerador', async () => {
  process.env.ADMIN_SENHA = 'certa';
  const r = await fetch(base + '/admin/enfeites?dias=30', { headers: auth('certa') });
  assert.equal(r.status, 200);
  const html = await r.text();
  assert.match(html, /unicornio/);
  assert.match(html, /&lt;b&gt;x&lt;\/b&gt;/);
  assert.doesNotMatch(html, /\[|\]/);
  assert.equal(r.headers.get('cache-control'), 'no-store');
  const ultimo = pedidos.at(-1);
  assert.equal(ultimo.token, 'segredo-teste');
  assert.match(ultimo.url, /dias=30/);
  const csv = await (await fetch(base + '/admin/enfeites?formato=csv', { headers: auth('certa') })).text();
  assert.match(csv.split('\n')[1], /"unicornio","3"/);
});
