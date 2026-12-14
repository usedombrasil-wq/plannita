// Ponte com a Plannita Fé: desligada sem FE_PONTE_TOKEN; com ela, só quem tem o token usa; o login é o mesmo do
// planner (mesmo código, mesmos limites); "Meus planners" mostra as Bíblias e nunca quebra se a Fé cair; o webhook do
// Stripe do planner ignora compras da Fé. Usa um Postgres local de teste só dele (plannita_teste_ponte, criado se faltar),
// porque os arquivos de teste rodam em paralelo e o v2.test.js limpa o plannita_teste.
const { test, before, after, beforeEach } = require('node:test');
const assert = require('node:assert');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'plannita-ponte-'));
process.env.DATA_DIR = tmp;
process.env.EMAILS_DIR = path.join(tmp, 'emails');
process.env.DATABASE_URL = process.env.DATABASE_URL_TESTE_PONTE || 'postgres://localhost/plannita_teste_ponte';
process.env.AMBIENTE = 'teste';
process.env.SEGREDO_SESSAO = 'segredo-dos-testes';
process.env.STRIPE_WEBHOOK_SECRET = 'whsec_teste';
process.env.ROTINAS_DESLIGADAS = 'true';
delete process.env.RESEND_API_KEY; delete process.env.FE_PONTE_TOKEN; delete process.env.FE_URL;

const TOKEN = 'token-da-ponte-de-teste-0123456789';
let db; let srv; let base; let ok = false;
// Fé de mentira: responde as Bíblias da conta (ou demora / cai, conforme o modo)
let modoFe = 'ok'; let pedidosFe = [];
const fe = http.createServer((req, res) => {
  pedidosFe.push({ url: req.url, auth: req.headers.authorization });
  if (modoFe === 'lenta') return setTimeout(() => res.end('{}'), 3000);
  if (modoFe === 'erro') { res.statusCode = 500; return res.end('x'); }
  res.setHeader('content-type', 'application/json');
  res.end(JSON.stringify({ biblias: [{ id: 'ana-a1b2', titulo: 'Bíblia da Ana', pago: true, criado_em: '2026-12-14T12:00:00Z' },
    { id: '../hack', titulo: 'x' }] }));
});

async function req(metodo, url, corpo, { cookie, auth, cabecalhos = {} } = {}) {
  const h = { ...cabecalhos };
  if (corpo !== undefined && typeof corpo !== 'string') h['content-type'] = 'application/json';
  if (cookie) h.cookie = cookie;
  if (auth) h.authorization = `Bearer ${auth}`;
  const r = await fetch(base + url, { method: metodo, headers: h, redirect: 'manual', body: corpo === undefined ? undefined : (typeof corpo === 'string' ? corpo : JSON.stringify(corpo)) });
  const txt = await r.text(); let json = null; try { json = JSON.parse(txt); } catch { /* html */ }
  return { status: r.status, json, txt, headers: r.headers };
}
const emails = () => (fs.existsSync(process.env.EMAILS_DIR) ? fs.readdirSync(process.env.EMAILS_DIR).filter((f) => f.endsWith('.json'))
  .map((f) => JSON.parse(fs.readFileSync(path.join(process.env.EMAILS_DIR, f), 'utf8'))) : []);
const ligar = () => { process.env.FE_PONTE_TOKEN = TOKEN; process.env.FE_URL = `http://127.0.0.1:${fe.address().port}`; };

before(async () => {
  await new Promise((r) => fe.listen(0, r));
  db = require('../lib/db');
  try {
    if (!process.env.DATABASE_URL_TESTE_PONTE) {   // cria o banco de teste local na primeira vez
      const { Client } = require('pg');
      const c = new Client({ connectionString: 'postgres://localhost/postgres' });
      await c.connect();
      if (!(await c.query("select 1 from pg_database where datname = 'plannita_teste_ponte'")).rows.length) await c.query('create database plannita_teste_ponte');
      await c.end();
    }
    await db.q('select 1'); await require('../scripts/migrar').migrar(process.env.DATABASE_URL, { log: () => {} }); ok = true; } catch { ok = false; }
  const { app } = require('../server');
  srv = app.listen(0);
  base = `http://127.0.0.1:${srv.address().port}`;
});
beforeEach(async () => {
  delete process.env.FE_PONTE_TOKEN; delete process.env.FE_URL; modoFe = 'ok'; pedidosFe = [];
  if (!ok) return;
  await db.q('truncate contas, codigos_login, sessoes, links_acesso, registros_acesso, pedidos, eventos, stripe_eventos restart identity cascade');
  fs.rmSync(process.env.EMAILS_DIR, { recursive: true, force: true });
});
after(async () => { srv && srv.close(); fe.close(); if (db) await db.fechar(); });
const t2 = (nome, fn) => test(nome, async (t) => { if (!ok) return t.skip('sem Postgres local de teste'); await fn(t); });

t2('sem FE_PONTE_TOKEN a ponte não existe (404) e o /api/eu segue igual', async () => {
  for (const [m, u] of [['POST', '/api/interno/fe/conta'], ['POST', '/api/interno/fe/codigo'], ['POST', '/api/interno/fe/codigo/conferir'],
    ['POST', '/api/interno/fe/entrada'], ['GET', '/fe/abrir/ana-a1b2']]) {
    assert.equal((await req(m, u, m === 'POST' ? { email: 'a@b.com' } : undefined, { auth: TOKEN })).status, 404, u);
  }
});

t2('com o token ligado: sem token ou com token errado, 401', async () => {
  ligar();
  assert.equal((await req('POST', '/api/interno/fe/conta', { email: 'ana@exemplo.com' })).status, 401);
  assert.equal((await req('POST', '/api/interno/fe/conta', { email: 'ana@exemplo.com' }, { auth: 'errado' })).status, 401);
  assert.equal((await db.um('select count(*)::int as n from contas')).n, 0);
});

t2('conta: acha ou cria pelo e-mail, sem duplicar; lista só liga com aceite', async () => {
  ligar();
  const a = await req('POST', '/api/interno/fe/conta', { email: ' Ana@Exemplo.com ' }, { auth: TOKEN });
  const b = await req('POST', '/api/interno/fe/conta', { email: 'ana@exemplo.com', lista: true }, { auth: TOKEN });
  assert.equal(a.status, 200); assert.equal(a.json.conta_id, b.json.conta_id); assert.equal(a.json.email, 'ana@exemplo.com');
  assert.deepEqual(await db.q('select email, lista from contas'), [{ email: 'ana@exemplo.com', lista: true }]);
  assert.equal((await req('POST', '/api/interno/fe/conta', { email: 'nada' }, { auth: TOKEN })).status, 400);
});

t2('login pela ponte: mesmo código do planner, conferido uma vez só, sem criar sessão do planner', async () => {
  ligar();
  await req('POST', '/api/interno/fe/conta', { email: 'ana@exemplo.com' }, { auth: TOKEN });
  const ipHash = crypto.createHash('sha256').update('x').digest('hex').slice(0, 32);
  assert.equal((await req('POST', '/api/interno/fe/codigo', { email: 'ana@exemplo.com', ip_hash: ipHash }, { auth: TOKEN })).status, 200);
  const m = emails().filter((e) => e.modelo === 'codigo').pop();
  const cod = /(\d{6})/.exec(m.assunto)[1];
  assert.equal((await db.um('select ip_hash from codigos_login')).ip_hash, ipHash);   // limite por IP usa o IP da cliente
  const errado = await req('POST', '/api/interno/fe/codigo/conferir', { email: 'ana@exemplo.com', codigo: cod === '000000' ? '111111' : '000000' }, { auth: TOKEN });
  assert.equal(errado.status, 400); assert.equal(errado.json.restantes, 4);
  const certo = await req('POST', '/api/interno/fe/codigo/conferir', { email: 'ana@exemplo.com', codigo: cod }, { auth: TOKEN });
  assert.equal(certo.status, 200); assert.ok(certo.json.conta_id); assert.equal(certo.json.email, 'ana@exemplo.com');
  assert.equal((await req('POST', '/api/interno/fe/codigo/conferir', { email: 'ana@exemplo.com', codigo: cod }, { auth: TOKEN })).status, 400);
  assert.equal((await db.um('select count(*)::int as n from sessoes')).n, 0);
});

async function sessaoPlanner(email = 'ana@exemplo.com') {
  ligar();
  const c = await req('POST', '/api/interno/fe/conta', { email }, { auth: TOKEN });
  const tk = await require('../lib/auth').criarSessao(c.json.conta_id);
  return { contaId: c.json.conta_id, cookie: `plannita_sessao=${encodeURIComponent(tk)}` };
}

t2('Meus planners: /api/eu traz as Bíblias da Fé (só ids válidos) e pergunta com o token', async () => {
  const { cookie, contaId } = await sessaoPlanner();
  const eu = await req('GET', '/api/eu', undefined, { cookie });
  assert.equal(eu.status, 200);
  assert.deepEqual(eu.json.biblias.map((b) => [b.id, b.titulo, b.pago, b.abrir]), [['ana-a1b2', 'Bíblia da Ana', true, '/fe/abrir/ana-a1b2']]);
  assert.match(eu.json.biblias[0].capa, /\/p\/ana-a1b2\/capa\.png$/);
  assert.equal(pedidosFe[0].auth, `Bearer ${TOKEN}`); assert.ok(pedidosFe[0].url.includes(contaId));
});

t2('Meus planners nunca quebra: Fé fora do ar, com erro ou lenta = lista vazia, rápido', async () => {
  const { cookie } = await sessaoPlanner();
  for (const modo of ['erro', 'lenta']) {
    modoFe = modo;
    const t0 = Date.now();
    const eu = await req('GET', '/api/eu', undefined, { cookie });
    assert.equal(eu.status, 200); assert.deepEqual(eu.json.biblias, []); assert.ok(Date.now() - t0 < 2500, modo);
  }
  process.env.FE_URL = 'http://127.0.0.1:1';   // ninguém escutando
  assert.deepEqual((await req('GET', '/api/eu', undefined, { cookie })).json.biblias, []);
});

t2('Abrir minha Bíblia: link de uso único pra Fé, que vira a conta uma vez só; não serve como acesso do planner', async () => {
  const { cookie, contaId } = await sessaoPlanner();
  assert.equal((await req('GET', '/fe/abrir/ana-a1b2')).headers.get('location'), '/entrar');   // sem login
  assert.equal((await req('GET', '/fe/abrir/..%2Fx', undefined, { cookie })).status, 404);
  const r = await req('GET', '/fe/abrir/ana-a1b2', undefined, { cookie });
  assert.equal(r.status, 302);
  const u = new URL(r.headers.get('location'));
  assert.equal(u.origin, process.env.FE_URL); assert.equal(u.pathname, '/entrar/ponte'); assert.equal(u.searchParams.get('b'), 'ana-a1b2');
  const t = u.searchParams.get('t');
  await req('GET', `/acesso/${t}`);   // o token da Fé não entra no planner: nenhuma sessão nova além da do teste
  assert.equal((await db.um('select count(*)::int as n from sessoes where conta_id = $1', [contaId])).n, 1);
  assert.equal((await db.um('select usado_em from links_acesso')).usado_em, null);
  const e1 = await req('POST', '/api/interno/fe/entrada', { token: t }, { auth: TOKEN });
  assert.equal(e1.status, 200); assert.equal(e1.json.conta_id, contaId);
  assert.equal((await req('POST', '/api/interno/fe/entrada', { token: t }, { auth: TOKEN })).status, 410);
  // vencido
  const r2 = await req('GET', '/fe/abrir/ana-a1b2', undefined, { cookie });
  const t2x = new URL(r2.headers.get('location')).searchParams.get('t');
  await db.q("update links_acesso set expira_em = now() - interval '1 second' where usado_em is null");
  assert.equal((await req('POST', '/api/interno/fe/entrada', { token: t2x }, { auth: TOKEN })).status, 410);
});

t2('webhook do Stripe do planner ignora compra da Fé (sem pedido_id do planner)', async () => {
  const ev = { id: 'evt_fe_1', type: 'checkout.session.completed', data: { object: { payment_status: 'paid', amount_total: 3990,
    metadata: { produto: 'fe', fe_pedido_id: 'ana-a1b2' } } } };
  const cru = JSON.stringify(ev); const t = Math.floor(Date.now() / 1000);
  const sig = crypto.createHmac('sha256', 'whsec_teste').update(`${t}.${cru}`).digest('hex');
  const r = await req('POST', '/api/stripe/webhook', cru, { cabecalhos: { 'stripe-signature': `t=${t},v1=${sig}`, 'content-type': 'application/json' } });
  assert.equal(r.status, 200);
  assert.equal((await db.um('select count(*)::int as n from stripe_eventos')).n, 0);
  assert.equal((await db.um("select count(*)::int as n from pedidos where status = 'pago'")).n, 0);
});
