// Módulo da Meta com a flag META_PIXEL_ATIVO desligada (padrão da fase 1): nada sai, token nem é lido.
const { test } = require('node:test');
const assert = require('node:assert');
delete process.env.META_PIXEL_ATIVO; process.env.AMBIENTE = 'producao'; // nem em produção liga sem a flag
 delete process.env.META_CAPI_TOKEN; delete process.env.META_TEST_EVENT_CODE;
process.env.META_CAPI_TOKEN_FILE = '/caminho/que/nao/existe';
const meta = require('../lib/meta');

test('meta: flag desligada por padrão (mesmo com AMBIENTE=producao), nenhum envio e nenhum pixel no navegador', async () => {
  assert.equal(meta.ATIVO, false);
  assert.equal(meta.PODE_ENVIAR, false);
  assert.equal(meta.PIXEL_NAVEGADOR, null);
  let chamou = false; const f = async () => { chamou = true; return { ok: true }; };
  for (const n of ['Lead', 'InitiateCheckout', 'Purchase']) assert.equal(await meta.enviar(n, { email: 'a@b.com' }, { fetchFn: f }), 'desligado');
  assert.equal(chamou, false);
});

test('meta: PageView, IniciouPlanner, Lead, InitiateCheckout e Purchase (Política final, seção 6); nada de ViewContent', () => {
  assert.deepEqual([...meta.EVENTOS], ['PageView', 'IniciouPlanner', 'Lead', 'InitiateCheckout', 'Purchase']);
  assert.deepEqual([...meta.DO_NAVEGADOR], ['PageView', 'IniciouPlanner']);
  const fs = require('fs'); const path = require('path');
  const pub = (f) => fs.readFileSync(path.join(__dirname, '..', 'public', f), 'utf8');
  for (const f of ['comum.js', 'montar.js', 'previa.js', 'checkout.html', 'prontinho.js']) {
    if (!fs.existsSync(path.join(__dirname, '..', 'public', f))) continue;
    assert.ok(!/ViewContent/.test(pub(f).replace(/\/\/.*$/gm, '')), f);
  }
  assert.match(pub('comum.js'), /PERMITIDOS = \['PageView', 'IniciouPlanner', 'Lead', 'InitiateCheckout', 'Purchase'\]/);
  assert.match(pub('comum.js'), /fbq\('consent', 'revoke'\)/);
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'lib', 'pagina-venda.js'), 'utf8'), /data-meta="IniciouPlanner"/);
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'lib', 'home-v4.js'), 'utf8'), /data-meta="IniciouPlanner"/);
});

test('meta: e-mail só em SHA-256, mesmo event_id, sem IP nem navegador', () => {
  const e = meta.montar('Lead', { eventId: 'lead_1234abcd', email: ' Ana@Exemplo.com ', visitor_id: 'v1', ip: '1.2.3.4', ua: 'Mozilla', fbp: 'fb.1.x', fbc: 'lixo' });
  const json = JSON.stringify(e);
  assert.equal(e.event_id, 'lead_1234abcd');
  assert.deepEqual(e.user_data.em, [meta.sha('ana@exemplo.com')]);
  assert.match(e.user_data.em[0], /^[a-f0-9]{64}$/);
  assert.ok(!/ana@exemplo|1\.2\.3\.4|Mozilla|fb\.1\.x/i.test(json));
  for (const k of ['client_ip_address', 'client_user_agent', 'external_id']) assert.ok(!(k in e.user_data), k);
  assert.equal(e.user_data.fbp, undefined, 'fbp inválido descartado');
});

test('meta: nenhuma página HTML carrega script da Meta direto (só via comum.js com a flag ligada)', () => {
  const fs = require('fs');
  for (const f of fs.readdirSync('public').filter((x) => x.endsWith('.html'))) assert.ok(!/fbevents|connect\.facebook/.test(fs.readFileSync('public/' + f, 'utf8')), f);
  assert.match(fs.readFileSync('public/comum.js', 'utf8'), /c\.meta && c\.meta\.ativo\)\) return null/);
});
