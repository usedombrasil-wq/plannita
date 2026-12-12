// Com a Meta LIGADA (token falso, fetch simulado): os eventos internos do funil ficam só no nosso banco (Raul, 12/12/2026).
const { test, after } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'plannita-meta-'));
process.env.META_PIXEL_ATIVO = 'true'; process.env.META_CAPI_TOKEN = 'token-falso-de-teste';
delete process.env.DATABASE_URL;
const real = global.fetch; const externas = [];
global.fetch = async (url, o) => { if (String(url).startsWith('http://127.0.0.1')) return real(url, o); externas.push(String(url).split('?')[0]); return { ok: true, json: async () => ({}) }; };
const meta = require('../lib/meta'); const eventos = require('../lib/eventos'); const store = require('../lib/store');
const srv = require('../server').app.listen(0);
after(() => { srv.close(); global.fetch = real; });
const INTERNOS = eventos.NOMES_NAVEGADOR;

test('nenhum evento do funil vai para a Meta; a lista da Meta continua com os 5 aprovados', async () => {
  const post = (rota, corpo) => fetch(`http://127.0.0.1:${srv.address().port}${rota}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
  for (const name of ['planner_finalizar_aberto', 'planner_pagamento_erro', 'planner_previa_saiu', 'planner_exemplos_vistos', 'planner_previa_faltou', 'planner_previa_faltou_vista']) assert.ok(INTERNOS.has(name));
  for (const name of INTERNOS) {
    await post('/api/events', { name, visitor_id: 'aaaaaaaa-0000', fbp: 'fb.1.1700000000000.123456', props: {} });
    assert.equal((await post('/api/meta', { evento: name, eventId: 'abcdef1234', fbp: 'fb.1.1700000000000.123456' })).status, 400, name);
    assert.equal(await meta.enviar(name, { fbp: 'fb.1.1700000000000.123456' }), 'evento_desconhecido', name);
  }
  assert.deepEqual(externas, []);
  assert.ok(store.list('events').some((e) => e.name === 'planner_previa_saiu'));
  assert.deepEqual([...meta.EVENTOS], ['PageView', 'IniciouPlanner', 'Lead', 'InitiateCheckout', 'Purchase']);
  // a simulação funciona: um evento aprovado sai
  await post('/api/meta', { evento: 'PageView', eventId: 'abcdef1234', fbp: 'fb.1.1700000000000.123456' });
  await new Promise((r) => setTimeout(r, 100)); assert.equal(externas.length, 1);
});
