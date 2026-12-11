const { test, before, after } = require('node:test');
const assert = require('node:assert');
const http = require('http');
const os = require('os');
const fs = require('fs');
const path = require('path');

process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'plannita-'));
const { app } = require('../server');
let srv, base, falso;
const pedidos = [];

before(async () => {
  falso = http.createServer((req, res) => {
    let corpo = '';
    req.on('data', (d) => { corpo += d; });
    req.on('end', () => {
      pedidos.push({ metodo: req.method, url: req.url, corpo, token: req.headers['x-gerador-token'] });
      res.setHeader('Content-Type', 'application/json');
      if (req.method === 'POST') return res.end(JSON.stringify({ id: 'abc123', status: 'aprovados' }));
      res.end(JSON.stringify({ ativo: false, itens: [{ id: 'abc123', palavra: '<i>capivara</i>', status: 'pendentes',
        nota: { parece_o_objeto: 5, no_estilo: 4, livre_de_personagem_e_marca: 5 }, criado: '2026-12-10T10:00:00', png_base64: 'AAAA' }] }));
    });
  });
  await new Promise((ok) => falso.listen(0, ok));
  process.env.GERADOR_URL = `http://127.0.0.1:${falso.address().port}`;
  process.env.GERADOR_TOKEN = 'segredo-teste';
  await new Promise((ok) => { srv = app.listen(0, () => { base = `http://127.0.0.1:${srv.address().port}`; ok(); }); });
});
after(() => { srv.close(); falso.close(); });
const auth = (s) => ({ Authorization: 'Basic ' + Buffer.from('admin:' + s).toString('base64') });

test('enfeites novos: desligado sem senha, pede senha, recusa a errada', async () => {
  delete process.env.ADMIN_SENHA;
  assert.equal((await fetch(base + '/admin/enfeites/novos')).status, 404);
  process.env.ADMIN_SENHA = 'certa';
  assert.equal((await fetch(base + '/admin/enfeites/novos')).status, 401);
  assert.equal((await fetch(base + '/admin/enfeites/novos/abc123', { method: 'POST', headers: auth('errada') })).status, 401);
});

test('enfeites novos: lista com escape e manda a decisão ao gerador com o token', async () => {
  process.env.ADMIN_SENHA = 'certa';
  const r = await fetch(base + '/admin/enfeites/novos', { headers: auth('certa') });
  const html = await r.text();
  assert.equal(r.status, 200);
  assert.match(html, /&lt;i&gt;capivara&lt;\/i&gt;/);
  assert.doesNotMatch(html, /<i>capivara/);
  assert.match(html, /Aprovar/);
  const p = await fetch(base + '/admin/enfeites/novos/abc123', { method: 'POST', redirect: 'manual',
    headers: { ...auth('certa'), 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'aprovar=1' });
  assert.equal(p.status, 303);
  const ult = pedidos.at(-1);
  assert.equal(ult.metodo, 'POST'); assert.equal(ult.url, '/enfeites/ia/abc123');
  assert.deepEqual(JSON.parse(ult.corpo), { aprovar: true }); assert.equal(ult.token, 'segredo-teste');
  assert.equal((await fetch(base + '/admin/enfeites/novos/..%2Fx', { method: 'POST', headers: auth('certa') })).status, 400);
});
