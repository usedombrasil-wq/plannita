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
  const r = await post('/api/checkout', { caderno: '04' });
  assert.equal(r.status, 403);
});

test('respostas: valida obrigatórias e descarta campo desconhecido', async () => {
  let r = await post('/api/respostas', { nicho: 'pet', respostas: { nome: 'Ana' } });
  assert.equal(r.status, 400);
  r = await post('/api/respostas', { nicho: 'pet', respostas: {
    nome: 'Ana', estetica: 'Zen', nome_pet: 'Pipoca', especie_idade: 'gato, 2 anos',
    tarefas: ['ração', 'água'], anotacoes: 'Sim', cpf: '123' }, aceite: true });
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

test('eventos: só os nomes do plano do Bruno, com prefixo planner_', async () => {
  assert.equal((await post('/api/events', { name: 'planner_previa_vista', nicho: 'pet' })).status, 200);
  for (const velho of ['previa_vista', 'visita', 'page_view', 'pagou', 'planner_pagou', 'planner_email_ok', 'planner_checkout_iniciado']) {
    assert.equal((await post('/api/events', { name: velho })).status, 400, velho);
  }
});

test('eventos: nunca gravam resposta, nome ou e-mail; guardam origem e navegador', async () => {
  await post('/api/events', { name: 'planner_pergunta', nicho: 'concurso', navegador: 'instagram',
    attr: { first: { utm_source: 'meta' }, last: { utm_source: 'instagram' } },
    props: { etapa: 2, total: 7, pergunta_id: 'alvo', pulou: 'nao', email: 'x@y.com', nome: 'Ana', resposta: 'INSS' } });
  const store = require('../lib/store');
  const ev = store.list('events').find((e) => e.name === 'planner_pergunta');
  assert.deepEqual(ev.props, { etapa: '2', total: '7', pergunta_id: 'alvo', pulou: 'nao' });
  assert.equal(ev.navegador, 'instagram');
  assert.equal(ev.attr.first.utm_source, 'meta');
  assert.equal(ev.attr.last.utm_source, 'instagram');
  assert.ok(!JSON.stringify(ev).includes('x@y.com'));
});

test('lista: servidor grava planner_email_ok sem o e-mail', async () => {
  await post('/api/lista', { email: 'z@w.com', consentimento: true, nicho: 'pet' });
  const store = require('../lib/store');
  const ev = store.list('events').filter((e) => e.name === 'planner_email_ok').pop();
  assert.equal(ev.nicho, 'pet');
  assert.ok(!JSON.stringify(ev).includes('z@w.com'));
});

test('cadernos: 5 na lista, nomes provisórios e ordem por nicho', async () => {
  const c = await (await fetch(base + '/api/config')).json();
  assert.deepEqual(c.cadernos.lista.map((k) => k.id), ['01', '02', '03', '04', '05']);
  assert.equal(c.cadernos.lista.find((k) => k.id === '03').nome, 'Caderno Lettering ENEM');
  assert.deepEqual(c.cadernos.sugeridos, { concurso: ['04'], faculdade: ['05', '03'], financas: ['02'], bemestar: ['01'], pet: ['01'] });
  assert.ok(!JSON.stringify(c.cadernos).match(/Caderno de Erros|M[ée]todo Preto|Caderno Verde|Vestibular/));
});

test('respostas: sem a caixa da Política de Privacidade marcada, recusa (sem pergunta de idade)', async () => {
  const ok = { nome: 'Ana', estetica: 'Zen', nome_pet: 'Pipoca', especie_idade: 'gato', tarefas: ['água'], anotacoes: 'Não' };
  assert.equal((await post('/api/respostas', { nicho: 'pet', respostas: ok })).status, 400);
  assert.equal((await post('/api/respostas', { nicho: 'pet', respostas: ok, aceite: 'true' })).status, 400);
  assert.equal((await post('/api/respostas', { nicho: 'pet', respostas: ok, aceite: true })).status, 200);
});

test('páginas jurídicas: texto final, sem espaço reservado e com links certos', async () => {
  const p = await (await fetch(base + '/privacidade')).text();
  const t = await (await fetch(base + '/termos')).text();
  assert.match(p, /Política de Privacidade da Plannita/);
  assert.match(t, /Termos de Uso e Condições de Compra da Plannita/);
  for (const h of [p, t]) {
    assert.ok(!/advogada|\.md"/.test(h));
  }
  assert.match(t, /href="\/privacidade"/);
  // termos V2 (11/12/2026): o Brenno decidiu citar os apps compatíveis pelo nome
  assert.match(t, /GoodNotes, Notability e Noteshelf/);
  assert.match(p, /Anthropic/); assert.match(p, /OpenAI/); assert.match(p, /13 anos/);
});

test('meta: flag META_PIXEL_ATIVO desligada por padrão, nada da Meta na config nem nas páginas', async () => {
  const c = await (await fetch(base + '/api/config')).json();
  assert.deepEqual(c.meta, { ativo: false, pixel: null });
  // Espelho de PageView/IniciouPlanner: com a flag desligada aceita e não envia nada; evento fora da lista é recusado.
  assert.equal((await post('/api/meta', { evento: 'PageView', eventId: 'pageview_12345678' })).status, 204);
  assert.equal((await post('/api/meta', { evento: 'ViewContent', eventId: 'viewcontent_12345678' })).status, 400);
  assert.equal((await post('/api/meta', { evento: 'Purchase', eventId: 'purchase_12345678' })).status, 400);
  for (const p of ['/', '/comecar', '/previa', '/checkout', '/privacidade', '/termos', '/comum.js']) {
    const h = await (await fetch(base + p)).text();
    if (p === '/comum.js') continue; // o código existe, mas só roda com a flag ligada (meta.ativo)
    assert.ok(!/fbevents|connect\.facebook|fbq\(/.test(h), p);
  }
});

test('páginas públicas: nenhum espaço reservado, nenhuma promessa de prazo de 24h', async () => {
  for (const p of ['/', '/comecar', '/previa', '/checkout', '/privacidade', '/termos', '/landing.js', '/comecar.js', '/previa.js', '/api/perguntas']) {
    const r = await fetch(base + p); if (r.status === 404) continue;
    const h = await r.text();
    assert.ok(!/reservad|\[exemplo a criar|Preciso de algum app/i.test(h), p + ': espaço reservado');
    assert.ok(!/24 ?h|24 horas|vinte e quatro horas/i.test(h), p + ': prazo de 24h');
    if (['/', '/comecar', '/previa', '/checkout'].includes(p)) assert.ok(!/\[[^\]]*\]/.test(h.replace(/<script[\s\S]*?<\/script>/g, '')), p + ': colchete na página');
  }
});
