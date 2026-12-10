const express = require('express');
const crypto = require('crypto');
const path = require('path');
const store = require('./lib/store');
const precos = require('./lib/precos');
const PERGUNTAS = require('./content/perguntas.json');

const app = express();
app.disable('x-powered-by');
app.use(express.json({ limit: '32kb' }));

const PORT = Number(process.env.PORT || 4310);
const AMBIENTE = process.env.AMBIENTE || 'teste';
// Trava: checkout só liga com CHECKOUT_ATIVO=true (depois do texto da advogada + aval do Raul).
const CHECKOUT_ATIVO = process.env.CHECKOUT_ATIVO === 'true';

const EVENTOS = new Set([
  'visita', 'cta_lista', 'nicho_clicado', 'etapa_respondida', 'formulario_concluido', 'email_lista',
  'previa_vista', 'checkout_aberto', 'caderno_marcado', 'caderno_desmarcado', 'pagar_clicado',
]);
const UTM = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'];

function limpo(v, max) { return String(v ?? '').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max); }
function utmDe(obj) {
  const out = {};
  for (const k of UTM) if (obj && obj[k]) out[k] = limpo(obj[k], 100);
  return out;
}
function visitante(v) { return /^[a-f0-9-]{8,40}$/i.test(String(v || '')) ? v : null; }

// Valida as respostas contra o arquivo de perguntas. Campo desconhecido é descartado.
function validarRespostas(nicho, respostas) {
  const def = PERGUNTAS.nichos[nicho];
  if (!def) return { erro: 'nicho inválido' };
  const out = {};
  for (const p of [...PERGUNTAS.comuns, ...def.perguntas]) {
    let v = respostas ? respostas[p.id] : undefined;
    if (p.tipo === 'lista') {
      v = (Array.isArray(v) ? v : String(v || '').split(','))
        .map((x) => limpo(x, 40)).filter(Boolean).slice(0, p.max || 10);
      if (p.obrigatoria && !v.length) return { erro: `falta: ${p.id}` };
    } else if (p.tipo === 'multipla') {
      v = (Array.isArray(v) ? v : []).filter((x) => p.opcoes.includes(x));
      if (p.obrigatoria && !v.length) return { erro: `falta: ${p.id}` };
    } else if (p.tipo === 'escolha') {
      v = p.opcoes.includes(v) ? v : '';
      if (p.obrigatoria && !v) return { erro: `falta: ${p.id}` };
    } else {
      v = limpo(v, p.max || 60);
      if (p.obrigatoria && !v) return { erro: `falta: ${p.id}` };
    }
    out[p.id] = v;
  }
  return { respostas: out };
}

app.get('/api/config', (req, res) => {
  res.json({ ambiente: AMBIENTE, checkoutAtivo: CHECKOUT_ATIVO, precos });
});

app.get('/api/perguntas', (req, res) => res.json(PERGUNTAS));

app.post('/api/respostas', (req, res) => {
  const { nicho, respostas, visitor_id } = req.body || {};
  const r = validarRespostas(nicho, respostas);
  if (r.erro) return res.status(400).json({ erro: r.erro });
  const id = crypto.randomUUID();
  store.add('respostas', { id, nicho, respostas: r.respostas, visitor_id: visitante(visitor_id) });
  res.json({ id, respostas: r.respostas });
});

app.post('/api/lista', (req, res) => {
  const { email, nicho, consentimento, visitor_id, respostas_id, utm } = req.body || {};
  const e = limpo(email, 120).toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(e)) return res.status(400).json({ erro: 'e-mail inválido' });
  if (consentimento !== true) return res.status(400).json({ erro: 'consentimento obrigatório' });
  const ja = store.list('lista').some((x) => x.email === e);
  if (!ja) {
    store.add('lista', {
      email: e,
      nicho: PERGUNTAS.nichos[nicho] ? nicho : null,
      respostas_id: /^[a-f0-9-]{36}$/.test(String(respostas_id || '')) ? respostas_id : null,
      visitor_id: visitante(visitor_id),
      utm: utmDe(utm),
    });
  }
  res.json({ ok: true, novo: !ja });
});

app.post('/api/events', (req, res) => {
  const { name, visitor_id, props, utm, path: p } = req.body || {};
  if (!EVENTOS.has(name)) return res.status(400).json({ erro: 'evento desconhecido' });
  const pr = {};
  for (const [k, v] of Object.entries(props || {}).slice(0, 8)) pr[limpo(k, 30)] = limpo(v, 60);
  store.add('events', { name, visitor_id: visitante(visitor_id), path: limpo(p, 60), props: pr, utm: utmDe(utm) });
  res.json({ ok: true });
});

// Checkout: pronto, mas desligado. Com a trava ligada, sempre 403.
app.post('/api/checkout', async (req, res) => {
  if (!CHECKOUT_ATIVO) return res.status(403).json({ erro: 'checkout desligado', checkoutAtivo: false });
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) return res.status(503).json({ erro: 'pagamento não configurado' });
  const { respostas_id, caderno } = req.body || {};
  const itens = [precos.planner, ...(caderno === true ? [precos.caderno] : [])];
  const base = process.env.BASE_URL || `http://localhost:${PORT}`;
  const form = new URLSearchParams({
    mode: 'payment',
    success_url: `${base}/obrigado?s={CHECKOUT_SESSION_ID}`,
    cancel_url: `${base}/checkout`,
    'metadata[respostas_id]': limpo(respostas_id, 36),
    'metadata[caderno]': caderno === true ? 'sim' : 'nao',
  });
  itens.forEach((it, i) => {
    form.set(`line_items[${i}][quantity]`, '1');
    form.set(`line_items[${i}][price_data][currency]`, 'brl');
    form.set(`line_items[${i}][price_data][unit_amount]`, String(it.centavos));
    form.set(`line_items[${i}][price_data][product_data][name]`, it.nome);
  });
  try {
    const r = await fetch('https://api.stripe.com/v1/checkout/sessions', {
      method: 'POST',
      headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/x-www-form-urlencoded' },
      body: form,
    });
    const j = await r.json();
    if (!r.ok) return res.status(502).json({ erro: 'falha no pagamento' });
    res.json({ url: j.url });
  } catch {
    res.status(502).json({ erro: 'falha no pagamento' });
  }
});

const pagina = (arq) => (req, res) => res.sendFile(path.join(__dirname, 'public', arq));
app.get('/', pagina('index.html'));
app.get('/comecar', pagina('comecar.html'));
app.get('/previa', pagina('previa.html'));
app.get('/checkout', pagina('checkout.html'));
app.get('/privacidade', pagina('privacidade.html'));
app.get('/healthz', (req, res) => res.send('ok'));
app.use(express.static(path.join(__dirname, 'public'), { maxAge: AMBIENTE === 'teste' ? 0 : '1h' }));

if (require.main === module) {
  app.listen(PORT, () => console.log(`plannita (${AMBIENTE}) em http://localhost:${PORT} · checkout ${CHECKOUT_ATIVO ? 'LIGADO' : 'desligado'}`));
}
module.exports = { app, validarRespostas };
