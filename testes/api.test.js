const { test, before, after } = require('node:test');
const assert = require('node:assert');
const os = require('os');
const fs = require('fs');
const path = require('path');

process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'plannita-'));
delete process.env.CHECKOUT_ATIVO;
const { app } = require('../server');
let srv, base;

before(() => new Promise((ok) => { srv = app.listen(0, () => { base = `http://127.0.0.1:${srv.address().port}`; ok(); }); }));
after(() => srv.close());
const post = (u, b) => fetch(base + u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) });

test('config: checkout desligado por padrão e preços certos', async () => {
  const c = await (await fetch(base + '/api/config')).json();
  assert.equal(c.checkoutAtivo, false);
  assert.equal(c.precos.planner.centavos, 2990);
  assert.equal(c.precos.caderno.centavos, 990);
});

test('checkout desligado sempre responde 403', async () => {
  const r = await post('/api/checkout', { caderno: true });
  assert.equal(r.status, 403);
});

test('respostas: valida obrigatórias e descarta campo desconhecido', async () => {
  let r = await post('/api/respostas', { nicho: 'pet', respostas: { nome: 'Ana' } });
  assert.equal(r.status, 400);
  r = await post('/api/respostas', { nicho: 'pet', respostas: {
    nome: 'Ana', estetica: 'Floral', nome_pet: 'Pipoca', especie_idade: 'gato, 2 anos',
    tarefas: ['ração', 'água'], anotacoes: 'Sim', cpf: '123' } });
  assert.equal(r.status, 200);
  const j = await r.json();
  assert.ok(j.id);
  assert.equal(j.respostas.cpf, undefined);
});

test('nicho inválido é recusado', async () => {
  assert.equal((await post('/api/respostas', { nicho: 'xyz', respostas: {} })).status, 400);
});

test('lista: exige consentimento e não duplica e-mail', async () => {
  assert.equal((await post('/api/lista', { email: 'a@b.com' })).status, 400);
  const a = await (await post('/api/lista', { email: 'A@b.com', consentimento: true, nicho: 'pet' })).json();
  const b = await (await post('/api/lista', { email: 'a@b.com', consentimento: true })).json();
  assert.equal(a.novo, true);
  assert.equal(b.novo, false);
});

test('eventos: só nomes conhecidos', async () => {
  assert.equal((await post('/api/events', { name: 'previa_vista', props: { nicho: 'pet' } })).status, 200);
  assert.equal((await post('/api/events', { name: 'qualquer' })).status, 400);
});
