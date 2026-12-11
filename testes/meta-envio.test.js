// Flag LIGADA só neste teste: envio com test_event_code (token falso, fetch simulado: nada sai da máquina).
const { test } = require('node:test');
const assert = require('node:assert');
process.env.META_PIXEL_ATIVO = 'true';
process.env.META_CAPI_TOKEN = 'token-falso-de-teste';
process.env.META_TEST_EVENT_CODE = 'TEST12345';
delete process.env.AMBIENTE;
const meta = require('../lib/meta');

function simulado() {
  const chamadas = [];
  return { chamadas, fetchFn: async (url, o) => { chamadas.push({ url, corpo: JSON.parse(o.body) }); return { ok: true }; } };
}

test('envio: flag ligada vai com test_event_code, mesmo event_id, e-mail em hash, _fbp e _fbc, sem IP nem navegador', async () => {
  const s = simulado();
  const r = await meta.enviar('Lead', { eventId: 'lead_abcdef12', email: 'Ana@x.com',
    fbp: 'fb.1.1700000000000.123456', fbc: 'fb.1.1700000000000.IwAR-abc', url: 'http://localhost:4310/previa?utm_source=meta#x', ip: '1.2.3.4', ua: 'Mozilla' }, s);
  assert.equal(r, 'enviado');
  assert.equal(s.chamadas.length, 1);
  const { url, corpo } = s.chamadas[0];
  assert.match(url, /graph\.facebook\.com\/v\d+\.\d+\/3619723811522932\/events/);
  assert.equal(corpo.test_event_code, 'TEST12345');
  const d = corpo.data[0];
  assert.equal(d.event_id, 'lead_abcdef12');
  assert.equal(d.event_source_url, 'http://localhost:4310/previa');
  assert.deepEqual(Object.keys(d.user_data).sort(), ['em', 'fbc', 'fbp']);
  assert.equal(d.user_data.em[0], meta.sha('ana@x.com'));
  assert.equal(d.custom_data, undefined, 'valor só no Purchase');
  assert.ok(!/1\.2\.3\.4|Mozilla|ana@x/i.test(JSON.stringify(corpo)));
});

test('envio: PageView e IniciouPlanner saem com o mesmo event_id do Pixel e sem valor', async () => {
  for (const n of ['PageView', 'IniciouPlanner']) {
    const s = simulado();
    assert.equal(await meta.enviar(n, { eventId: `${n.toLowerCase()}_abcdef12`, fbp: 'fb.1.1700000000000.123456', url: 'http://localhost/montar?x=1' }, s), 'enviado');
    const d = s.chamadas[0].corpo.data[0];
    assert.equal(d.event_name, n); assert.equal(d.event_id, `${n.toLowerCase()}_abcdef12`);
    assert.equal(d.event_source_url, 'http://localhost/montar'); assert.equal(d.custom_data, undefined);
  }
});

test('envio: Purchase leva valor e moeda', async () => {
  const s = simulado();
  await meta.enviar('Purchase', { eventId: 'pur_abcdef12', email: 'a@b.com', custom: meta.valor(3980) }, s);
  assert.deepEqual(s.chamadas[0].corpo.data[0].custom_data, { currency: 'BRL', value: 39.8 });
});

test('envio: só a flag liga o Pixel e a API (sem AMBIENTE)', () => {
  assert.equal(meta.ATIVO, true);
  assert.equal(meta.PODE_ENVIAR, true);
  assert.equal(meta.PIXEL_NAVEGADOR, '3619723811522932');
});

test('envio: sem e-mail, _fbp nem _fbc, não chama a Meta (ela recusaria com 2804050)', async () => {
  const s = simulado();
  assert.equal(await meta.enviar('InitiateCheckout', { eventId: 'initiatecheckout_abcdef12', url: 'http://x/' }, s), 'sem_dados');
  assert.equal(s.chamadas.length, 0);
  assert.equal(await meta.enviar('InitiateCheckout', { eventId: 'initiatecheckout_abcdef12', fbp: 'fb.1.1700000000000.123456' }, s), 'enviado');
  assert.equal(await meta.enviar('ViewContent', { eventId: 'viewcontent_abcdef12', fbp: 'fb.1.1700000000000.123456' }, s), 'evento_desconhecido');
});
