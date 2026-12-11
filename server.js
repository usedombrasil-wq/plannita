const express = require('express');
const crypto = require('crypto');
const path = require('path');
const store = require('./lib/store');
const precos = require('./lib/precos');
const cadernos = require('./lib/cadernos');
const meta = require('./lib/meta');
const gerador = require('./lib/gerador');
const PERGUNTAS = require('./content/perguntas.json');

const app = express();
app.set('trust proxy', 1); // Railway na frente: req.protocol vira https
app.disable('x-powered-by');
app.use(express.json({ limit: '32kb' }));

const PORT = Number(process.env.PORT || 4310);
const AMBIENTE = process.env.AMBIENTE || 'teste';
// Trava: checkout só liga com CHECKOUT_ATIVO=true (depois do texto da advogada + aval do Raul).
const CHECKOUT_ATIVO = process.env.CHECKOUT_ATIVO === 'true';

// Nomes exatos do plano do Bruno (Shared/planner-personalizado/metricas-v1.md, seção 2).
// planner_email_ok, planner_checkout_iniciado e planner_pagou só o servidor grava.
const EVENTOS_NAVEGADOR = new Set([
  'planner_visita', 'planner_nicho_clique', 'planner_form_inicio', 'planner_pergunta', 'planner_form_fim',
  'planner_previa_vista', 'planner_preco_visto', 'planner_quero_clique', 'planner_caderno_opcao',
]);
// Só estes dados entram num evento. Nunca resposta, nome ou e-mail.
const PROPS = ['onde', 'etapa', 'total', 'pergunta_id', 'pulou', 'marcado', 'caderno', 'valor'];
const NAVEGADORES = new Set(['instagram', 'facebook', 'outro']);
const UTM = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'];

function limpo(v, max) { return String(v ?? '').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max); }
function utmDe(obj) {
  const out = {};
  for (const k of UTM) if (obj && obj[k]) out[k] = limpo(obj[k], 100);
  return out;
}
function attrDe(a) { return { first: utmDe(a && a.first), last: utmDe(a && a.last) }; }
function nichoDe(n) { return PERGUNTAS.nichos[n] ? n : null; }
function gravarEvento(name, { visitor_id, nicho, attr, navegador, path: p, props } = {}) {
  const pr = {};
  for (const k of PROPS) if (props && props[k] !== undefined && props[k] !== '') pr[k] = limpo(props[k], 40);
  store.add('events', {
    name, visitor_id: visitante(visitor_id), nicho: nichoDe(nicho), attr: attrDe(attr),
    navegador: NAVEGADORES.has(navegador) ? navegador : 'outro', path: limpo(p, 60), props: pr,
  });
}
function urlDe(req, p) { return `${process.env.BASE_URL || `${req.protocol}://${req.get('host')}`}${String(p || '').startsWith('/') ? p : '/'}`; }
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
  res.json({ ambiente: AMBIENTE, checkoutAtivo: CHECKOUT_ATIVO, precos, cadernos: { lista: cadernos.LISTA, sugeridos: cadernos.SUGERIDOS }, meta: { ativo: meta.ATIVO, pixel: meta.PIXEL_NAVEGADOR } });
});

app.get('/api/perguntas', (req, res) => res.json(PERGUNTAS));

app.post('/api/respostas', (req, res) => {
  const { nicho, respostas, visitor_id, aceite } = req.body || {};
  // Caixa da Política de Privacidade: obrigatória para usar o formulário.
  if (aceite !== true) return res.status(400).json({ erro: 'aceite obrigatório' });
  const r = validarRespostas(nicho, respostas);
  if (r.erro) return res.status(400).json({ erro: r.erro });
  const id = crypto.randomUUID();
  store.add('respostas', { id, nicho, respostas: r.respostas, visitor_id: visitante(visitor_id) });
  res.json({ id, respostas: r.respostas });
});

app.post('/api/lista', (req, res) => {
  const { email, nicho, consentimento, visitor_id, respostas_id, attr, navegador, eventId, fbp, fbc } = req.body || {};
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
      attr: attrDe(attr),
    });
  }
  gravarEvento('planner_email_ok', { visitor_id, nicho, attr, navegador, path: '/api/lista' });
  // Lead na Meta: mesmo event_id do Pixel, e-mail só em hash.
  if (!ja) meta.enviar('Lead', { eventId, email: e, fbp, fbc, url: urlDe(req, '/previa') });
  res.json({ ok: true, novo: !ja });
});

app.post('/api/events', (req, res) => {
  const b = req.body || {};
  if (!EVENTOS_NAVEGADOR.has(b.name)) return res.status(400).json({ erro: 'evento desconhecido' });
  gravarEvento(b.name, b);
  res.json({ ok: true });
});

// Espelho dos eventos de página do Pixel (PageView e ViewContent) na API de Conversões, com o mesmo event_id.
// Sem IP, navegador, nome ou respostas (Jason, 10/12).
app.post('/api/meta', (req, res) => {
  if (!meta.ATIVO) return res.status(204).end(); // META_PIXEL_ATIVO desligada: não faz nada
  const { evento, eventId, fbp, fbc, path: p } = req.body || {};
  if (!['PageView', 'ViewContent'].includes(evento) || !meta.idEvento(eventId)) return res.status(400).json({ erro: 'evento inválido' });
  meta.enviar(evento, { eventId, fbp, fbc, url: urlDe(req, limpo(p, 60)) });
  res.json({ ok: true });
});

// Checkout: pronto, mas desligado. Com a trava ligada, sempre 403.
app.post('/api/checkout', async (req, res) => {
  if (!CHECKOUT_ATIVO) return res.status(403).json({ erro: 'checkout desligado', checkoutAtivo: false });
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) return res.status(503).json({ erro: 'pagamento não configurado' });
  const { respostas_id, caderno, visitor_id, nicho, attr, navegador, aceite, eventId, fbp, fbc } = req.body || {};
  // Caixa "Li e aceito os Termos e a Política de Privacidade": obrigatória para concluir a compra.
  if (aceite !== true) return res.status(400).json({ erro: 'aceite obrigatório' });
  // Escolha única: só um id válido da lista entra; qualquer outra coisa = sem caderno.
  const cad = typeof caderno === 'string' ? cadernos.porId(caderno) : null;
  const itens = [precos.planner, ...(cad ? [{ ...precos.caderno, nome: `${precos.caderno.nome}: ${cad.nome}` }] : [])];
  const base = process.env.BASE_URL || `http://localhost:${PORT}`;
  const form = new URLSearchParams({
    mode: 'payment',
    success_url: `${base}/obrigado?s={CHECKOUT_SESSION_ID}`,
    cancel_url: `${base}/checkout`,
    'metadata[respostas_id]': limpo(respostas_id, 36),
    'metadata[caderno]': cad ? cad.id : 'nao',
    // Para o Purchase do webhook (ainda não feito): o id é o mesmo do Pixel na página de obrigado.
    'metadata[purchase_event_id]': `pur_${crypto.randomUUID()}`,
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
    const valor = itens.reduce((t, it) => t + it.centavos, 0);
    gravarEvento('planner_checkout_iniciado', { visitor_id, nicho, attr, navegador, path: '/api/checkout',
      props: { valor: (valor / 100).toFixed(2), caderno: cad ? cad.id : 'nao' } });
    // Valor e moeda só no Purchase (Jason, 10/12). O Purchase sai do webhook do Stripe, que ainda não existe.
    meta.enviar('InitiateCheckout', { eventId, fbp, fbc, url: urlDe(req, '/checkout') });
    // planner_pagou: entra com o webhook do Stripe, antes de ligar o checkout (fora da fase 1).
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
app.get('/termos', pagina('termos.html'));
app.get('/healthz', (req, res) => res.send('ok'));
// ---------------------------------------------------------------- admin: palavras pedidas sem enfeite
// Desligada (404) enquanto ADMIN_SENHA não existir. Login: usuário qualquer, senha = ADMIN_SENHA (HTTP Basic).
function senhaAdminOk(req) {
  const senha = process.env.ADMIN_SENHA;
  if (!senha) return null;
  const m = /^Basic (.+)$/.exec(req.get('authorization') || '');
  const dada = m ? Buffer.from(m[1], 'base64').toString().split(':').slice(1).join(':') : '';
  const a = crypto.createHash('sha256').update(dada).digest();
  const b = crypto.createHash('sha256').update(senha).digest();
  return crypto.timingSafeEqual(a, b);
}
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

app.get('/admin/enfeites', async (req, res) => {
  const ok = senhaAdminOk(req);
  if (ok === null) return res.status(404).send('Não encontrado');
  res.set('Cache-Control', 'no-store').set('X-Robots-Tag', 'noindex');
  if (!ok) return res.set('WWW-Authenticate', 'Basic realm="Plannita admin"').status(401).send('Senha necessária');
  const dias = Math.max(0, Math.min(365, Number(req.query.dias ?? 7) || 0));
  let r;
  try { r = await gerador.relatorioEnfeites(dias, 100); } catch (e) { r = { status: 502, json: {} }; }
  if (r.status !== 200) return res.status(502).send('O gerador não respondeu. Tente de novo em instantes.');
  const linhas = r.json.palavras || [];
  if (req.query.formato === 'csv') {
    const csv = ['palavra,pedidos,ultima_vez,usado']
      .concat(linhas.map((l) => [l.palavra, l.pedidos, l.ultima_vez, l.usado].map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')));
    return res.type('text/csv').attachment(`enfeites-${dias || 'tudo'}.csv`).send(csv.join('\n'));
  }
  res.type('html').send(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Enfeites pedidos · Plannita</title>
<link rel="stylesheet" href="/ds/tokens.css"><style>body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 16px;color:#3D2B33}
table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #eee;text-align:left}th{font-size:13px;color:#8a7a80}
nav a{margin-right:12px}</style></head><body>
<h1>Palavras pedidas sem enfeite</h1>
<p>${dias ? `Últimos ${dias} dias` : 'Desde sempre'} · ${linhas.length} palavras. Cada pedido conta uma vez.</p>
<nav><a href="?dias=7">7 dias</a><a href="?dias=30">30 dias</a><a href="?dias=0">Tudo</a><a href="?dias=${dias}&formato=csv">Baixar CSV</a></nav>
<table><thead><tr><th>Palavra</th><th>Pedidos</th><th>Última vez</th><th>O que usamos no lugar</th></tr></thead><tbody>
${linhas.map((l) => `<tr><td>${esc(l.palavra)}</td><td>${esc(l.pedidos)}</td><td>${esc(l.ultima_vez)}</td><td>${esc(l.usado || 'só cores')}</td></tr>`).join('')
  || '<tr><td colspan="4">Nenhuma palavra no período.</td></tr>'}
</tbody></table></body></html>`);
});

// ---------------------------------------------------------------- admin: enfeites desenhados pela IA (experimento)
// Mesma senha do admin. Aprovado vira parte fixa da biblioteca; recusado nunca mais é usado.
function admin(req, res) {
  const ok = senhaAdminOk(req);
  if (ok === null) { res.status(404).send('Não encontrado'); return false; }
  res.set('Cache-Control', 'no-store').set('X-Robots-Tag', 'noindex');
  if (!ok) { res.set('WWW-Authenticate', 'Basic realm="Plannita admin"').status(401).send('Senha necessária'); return false; }
  return true;
}
const STATUS_IA = { pendentes: 'Pendentes', aprovados: 'Aprovados', recusados: 'Recusados' };

app.get('/admin/enfeites/novos', async (req, res) => {
  if (!admin(req, res)) return;
  const status = STATUS_IA[req.query.status] ? req.query.status : 'pendentes';
  let r;
  try { r = await gerador.enfeitesIa(status); } catch (e) { r = { status: 502, json: {} }; }
  if (r.status !== 200) return res.status(502).send('O gerador não respondeu. Tente de novo em instantes.');
  const itens = r.json.itens || [];
  const nota = (n) => n ? `parece ${esc(n.parece_o_objeto)} · estilo ${esc(n.no_estilo)} · sem marca ${esc(n.livre_de_personagem_e_marca)}` : '';
  res.type('html').send(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Enfeites novos · Plannita</title>
<style>body{font-family:system-ui,sans-serif;max-width:900px;margin:40px auto;padding:0 16px;color:#3D2B33}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:16px}
.card{border:1px solid #eee;border-radius:16px;padding:12px;text-align:center}.card img{width:160px;height:160px}
.card b{display:block;font-size:18px;margin:4px 0}.card small{color:#8a7a80;display:block;margin-bottom:8px}
button{border:0;border-radius:999px;padding:8px 14px;margin:2px;cursor:pointer;font-weight:600}
.sim{background:#1A8F5A;color:#fff}.nao{background:#f1e4e8;color:#8a2140}nav a{margin-right:12px}</style></head><body>
<h1>Enfeites desenhados pela IA</h1>
<p>O recurso está <b>${r.json.ativo ? 'ligado' : 'desligado'}</b> (ENFEITE_IA_ATIVO). Aprovado vira parte fixa da biblioteca.</p>
<nav>${Object.entries(STATUS_IA).map(([k, v]) => `<a href="?status=${k}">${k === status ? '<b>' + v + '</b>' : v}</a>`).join('')}<a href="/admin/enfeites">Palavras pedidas</a></nav>
<div class="grade">${itens.map((e) => `<div class="card"><img alt="${esc(e.palavra)}" src="data:image/png;base64,${esc(e.png_base64)}">
<b>${esc(e.palavra)}</b><small>${nota(e.nota)}<br>${esc((e.criado || '').slice(0, 10))}</small>
${status === 'pendentes' ? `<form method="post" action="/admin/enfeites/novos/${esc(e.id)}"><button class="sim" name="aprovar" value="1">Aprovar</button><button class="nao" name="aprovar" value="0">Recusar</button></form>` : ''}</div>`).join('')
  || '<p>Nada por aqui.</p>'}</div></body></html>`);
});

app.post('/admin/enfeites/novos/:id', express.urlencoded({ extended: false }), async (req, res) => {
  if (!admin(req, res)) return;
  if (!/^[a-z0-9]{1,40}$/i.test(req.params.id)) return res.status(400).send('id inválido');
  let r;
  try { r = await gerador.decidirEnfeite(req.params.id, req.body.aprovar === '1'); } catch (e) { r = { status: 502 }; }
  if (r.status !== 200) return res.status(r.status === 404 ? 404 : 502).send('Não deu para salvar. Tente de novo.');
  res.redirect(303, '/admin/enfeites/novos');
});

app.use(express.static(path.join(__dirname, 'public'), { maxAge: AMBIENTE === 'teste' ? 0 : '1h' }));

if (require.main === module) {
  app.listen(PORT, () => console.log(`plannita (${AMBIENTE}) em http://localhost:${PORT} · checkout ${CHECKOUT_ATIVO ? 'LIGADO' : 'desligado'}`));
}
module.exports = { app, validarRespostas };
