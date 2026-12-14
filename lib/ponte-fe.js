// Ponte com a Plannita Fé (fe.plannita.com.br): a Fé usa a MESMA conta do "Meus planners" sem tocar no banco do planner.
// - Rotas /api/interno/fe/*: só servidor com servidor, com FE_PONTE_TOKEN (Bearer). Sem a variável, a ponte fica
//   DESLIGADA (404), e o planner funciona exatamente como antes.
// - O login continua sendo o do planner: mesmo código, mesmos limites, mesmo e-mail. A Fé cria a sessão dela.
// - "Meus planners" pergunta à Fé (FE_URL) as Bíblias da conta, com 1,5 s de limite. Falhou: lista vazia, nunca quebra.
// - "Abrir minha Bíblia": link de entrada de uso único, válido por 2 minutos (hash em links_acesso, com prefixo próprio,
//   que não serve como link de acesso do planner).
const express = require('express');
const db = require('./db');
const seg = require('./seguranca');
const auth = require('./auth');

const MINUTOS_ENTRADA = 2;
const ID_FE = /^[a-z0-9][a-z0-9-]{2,59}$/;
const hashEntrada = (t) => seg.hmac(`fe-entrada:${t}`);
const token = () => process.env.FE_PONTE_TOKEN || '';
const feUrl = () => (process.env.FE_URL || '').replace(/\/+$/, '');
const ligada = () => Boolean(token());

const r = express.Router();

// só a Fé, com o token; sem a variável, a rota nem existe
function soAFe(req, res, next) {
  if (!ligada() || !db.ativo()) return res.status(404).end();
  const m = /^Bearer (.+)$/.exec(req.get('authorization') || '');
  if (!m || !seg.iguais(seg.hmac(m[1]), seg.hmac(token()))) return res.status(401).json({ erro: 'token' });
  res.set('Cache-Control', 'no-store');
  next();
}
const a = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch(next);

// acha ou cria a conta pelo e-mail (compra da Fé). lista: só liga se a pessoa aceitou novidades.
r.post('/api/interno/fe/conta', soAFe, a(async (req, res) => {
  const e = seg.normalizarEmail((req.body || {}).email);
  if (!seg.emailValido(e)) return res.status(400).json({ erro: 'email' });
  const lista = (req.body || {}).lista === true;
  const c = await db.um(`insert into contas (email, lista) values ($1, $2)
    on conflict (email) do update set lista = contas.lista or excluded.lista returning id, email`, [e, lista]);
  res.json({ conta_id: c.id, email: c.email });
}));

// pede o código de login. ip_hash vem da Fé (o IP de quem pediu), senão o limite por IP pegaria o servidor da Fé.
r.post('/api/interno/fe/codigo', soAFe, a(async (req, res) => {
  const b = req.body || {};
  const ip = /^[0-9a-f]{32}$/.test(b.ip_hash || '') ? b.ip_hash : seg.hmac(`ip:fe-sem-ip`).slice(0, 32);
  const x = await auth.pedirCodigo(b.email, req, ip);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  res.json({ ok: true });
}));

// confere o código; não cria sessão do planner (a Fé cria a dela)
r.post('/api/interno/fe/codigo/conferir', soAFe, a(async (req, res) => {
  const b = req.body || {};
  const x = await auth.verificarCodigo(b.email, b.codigo, { sessao: false });
  if (x.erro) return res.status(400).json({ erro: x.erro, restantes: x.restantes });
  res.json({ conta_id: x.conta.id, email: x.conta.email });
}));

// troca o link de entrada (vindo do "Meus planners") pela conta. Uso único.
r.post('/api/interno/fe/entrada', soAFe, a(async (req, res) => {
  const t = String((req.body || {}).token || '');
  if (!/^[A-Za-z0-9_-]{20,100}$/.test(t)) return res.status(400).json({ erro: 'invalido' });
  const ok = await db.um(`update links_acesso set usado_em = now() where token_hash = $1 and usado_em is null and expira_em > now()
    returning conta_id`, [hashEntrada(t)]);
  if (!ok) return res.status(410).json({ erro: 'usado_ou_vencido' });
  const c = await db.um('update contas set ultimo_login = now() where id = $1 returning id, email', [ok.conta_id]);
  res.json({ conta_id: c.id, email: c.email });
}));

// "Abrir minha Bíblia" no Meus planners: precisa estar logado no planner
r.get('/fe/abrir/:id', a(async (req, res) => {
  if (!ligada() || !feUrl() || !db.ativo()) return res.status(404).send('Não encontrado');
  res.set('Cache-Control', 'no-store');
  if (!ID_FE.test(req.params.id)) return res.status(404).send('Não encontrado');
  const conta = await auth.contaDaSessao(req);
  if (!conta) return res.redirect(302, '/entrar');
  const t = seg.token();
  await db.q(`insert into links_acesso (token_hash, conta_id, expira_em) values ($1, $2, now() + interval '${MINUTOS_ENTRADA} minutes')`,
    [hashEntrada(t), conta.id]);
  res.redirect(302, `${feUrl()}/entrar/ponte?t=${t}&b=${req.params.id}`);
}));

// Bíblias da conta, perguntadas à Fé. Qualquer falha (desligada, fora do ar, lenta, resposta estranha): []
async function bibliasDaConta(contaId, limiteMs = 1500) {
  if (!ligada() || !feUrl()) return [];
  try {
    const resp = await fetch(`${feUrl()}/api/interno/biblias?conta=${encodeURIComponent(contaId)}`, {
      headers: { authorization: `Bearer ${token()}` }, signal: AbortSignal.timeout(limiteMs) });
    if (!resp.ok) return [];
    const j = await resp.json();
    return (Array.isArray(j.biblias) ? j.biblias : []).filter((b) => b && ID_FE.test(String(b.id))).slice(0, 20).map((b) => ({
      id: b.id, titulo: String(b.titulo || 'Minha Bíblia').slice(0, 60), pago: b.pago === true,
      criado_em: b.criado_em || null, capa: `${feUrl()}/p/${b.id}/capa.png`, abrir: `/fe/abrir/${b.id}` }));
  } catch (e) {
    return [];
  }
}

module.exports = { router: r, bibliasDaConta, hashEntrada, MINUTOS_ENTRADA };
