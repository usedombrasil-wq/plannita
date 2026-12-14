// Rotas da v2: pedido com prévia de verdade, ajustes, fonte, voz, compra, Meus planners (login por código) e admin de gastos.
// Todas precisam do Postgres (DATABASE_URL); sem ele respondem 503 e o site da fase 1 segue funcionando.
const express = require('express');
const crypto = require('crypto');
const db = require('./db');
const auth = require('./auth');
const pedidos = require('./pedidos');
const teto = require('./teto');
const voz = require('./voz');
const eventos = require('./eventos');
const meta = require('./meta');
const precos = require('./precos');
const seg = require('./seguranca');
const links = require('./links');
const metricas = require('./metricas');
const funilPrevia = require('./funil-previa');

const r = express.Router();

const checkoutAtivo = () => process.env.CHECKOUT_ATIVO === 'true';
// PULAR_STRIPE: aprova na hora, sem Stripe. SÓ no desenvolvimento local: nunca com AMBIENTE=producao e nunca no
// Railway (nem no staging, que usa o Checkout de verdade com a chave sk_test). O antigo PAGAMENTO_TESTE não vale mais.
const noRailway = () => Boolean(process.env.RAILWAY_ENVIRONMENT_ID || process.env.RAILWAY_ENVIRONMENT || process.env.RAILWAY_PROJECT_ID);
const pularStripe = () => process.env.PULAR_STRIPE === 'true' && process.env.AMBIENTE !== 'producao' && !noRailway();
// fora de produção o Checkout só abre com chave de teste: uma sk_live no staging é recusada
const chaveStripeOk = (key) => Boolean(key) && ((process.env.AMBIENTE || 'teste') === 'producao' || key.startsWith('sk_test_'));
if (process.env.PAGAMENTO_TESTE) console.warn('PAGAMENTO_TESTE não é mais usado: no Railway o pagamento passa pelo Stripe; localmente use PULAR_STRIPE=true');
const baseUrl = (req) => process.env.BASE_URL || `${req.protocol}://${req.get('host')}`;

// erros assíncronos viram 500 (ou o status que o erro trouxer) sem derrubar o servidor
const a = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch((e) => {
  if (e.status === 503) return res.status(503).json({ erro: 'Estamos ajustando umas coisinhas. Tenta de novo em instantes?' });
  console.error(req.method, req.path, e.message);
  res.status(e.status || 500).json({ erro: 'Algo deu errado do nosso lado. Tenta de novo?' });
});

r.use('/api/pedido', (req, res, next) => (db.ativo() ? next() : res.status(503).json({ erro: 'Indisponível agora.' })));

// ------------------------------------------------------------------ configuração para as telas
r.get('/api/v2/config', a(async (req, res) => {
  const liberado = db.ativo() ? await teto.liberado().catch(() => true) : true;
  res.json({
    precos, fontes: pedidos.FONTES, esteticas: pedidos.ESTETICAS, limites: pedidos.LIMITES,
    voz: voz.configurada() && liberado, checkoutAtivo: checkoutAtivo(), pularStripe: pularStripe(),
    ...(eventos.perguntaLigada() ? { perguntaPrevia: true } : {}),
  });
}));

// ------------------------------------------------------------------ pedido
r.post('/api/pedido', a(async (req, res) => {
  const b = req.body || {};
  const x = await pedidos.criar(b, req);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  eventos.gravar('planner_email_ok', { visitor_id: b.visitor_id, nicho: (b.respostas && b.respostas.nichos || [])[0], attr: b.attr, navegador: b.navegador, path: '/api/pedido' });
  res.json({ id: x.id, chave: x.chave });
}));

async function doPedido(req, res) {
  const p = await pedidos.acessar(req, req.params.id);
  if (!p) { res.status(404).json({ erro: 'Não achamos esse planner.' }); return null; }
  return p;
}

r.get('/api/pedido/:id', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const pub = pedidos.publico(p);
  pub.n_imagens = await pedidos.nImagens(p.id);
  res.set('Cache-Control', 'no-store').json(pub);
}));

r.post('/api/pedido/:id/gerar', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const x = await pedidos.gerar(p, req.body || {}, req);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  res.json({ ok: true });
}));

r.post('/api/pedido/:id/ajuste', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const x = await pedidos.ajustar(p, (req.body || {}).texto);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  res.json({ ok: true });
}));

r.post('/api/pedido/:id/fonte', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const x = await pedidos.trocarFonte(p, (req.body || {}).fonte);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  res.json({ ok: true });
}));

r.post('/api/pedido/:id/capa', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const x = await pedidos.trocarCapa(p, (req.body || {}).modelo);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  res.json(x);
}));

r.get('/api/pedido/:id/previa/:n.png', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const n = Number(req.params.n);
  const png = ['caderno', 'figurinhas'].includes(req.params.n)
    ? await pedidos.imagemExtra(p, req.params.n)
    : (Number.isInteger(n) && n >= 0 && n < 23 ? await pedidos.imagem(p.id, n) : null);   // 20 a 22: os 3 modelos de capa
  if (!png) return res.status(404).end();
  res.set('Cache-Control', 'private, max-age=300').type('png').send(png);
}));

r.get('/api/pedido/:id/baixar/:produto', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const f = await pedidos.arquivo(p, req.params.produto);
  if (!f) return res.status(403).json({ erro: 'Esse arquivo ainda não foi comprado.' });
  eventos.gravar('planner_pdf_baixado', { nicho: p.nicho, props: { tipo: req.params.produto } });
  res.set('Cache-Control', 'no-store').attachment(f.nome).type(f.nome.endsWith('.zip') ? 'zip' : 'pdf').send(f.bytes);
}));

// ------------------------------------------------------------------ compra (planner e/ou extras de um planner)
r.post('/api/pedido/:id/comprar', a(async (req, res) => {
  const p = await doPedido(req, res); if (!p) return;
  const b = req.body || {};
  if (p.status !== 'previa' && p.status !== 'pago') return res.status(409).json({ erro: 'A prévia ainda não está pronta.' });
  if (p.status !== 'pago' && b.aceite !== true) return res.status(400).json({ erro: 'Marca a caixa dos Termos e da Política para continuar.' });
  const itens = pedidos.itensDaCompra(p, { caderno: b.caderno, figurinhas: b.figurinhas });
  if (!itens.length) return res.status(400).json({ erro: 'Nada para comprar aqui.' });
  if (itens.includes('caderno') && pedidos.FOLHAS.includes(b.caderno_folha)) {   // tipo de folha do caderno
    await db.q("update pedidos set respostas = respostas || jsonb_build_object('caderno_folha', $2::text) where id = $1", [p.id, b.caderno_folha]);
  }
  const total = pedidos.totalCentavos(itens);
  eventos.gravar('planner_checkout_iniciado', { visitor_id: b.visitor_id, nicho: p.nicho, attr: b.attr, navegador: b.navegador,
    path: '/api/pedido/comprar', props: { valor: (total / 100).toFixed(2), caderno: itens.includes('caderno') ? 'sim' : 'nao' } });
  if (meta.recusou(req)) await db.q('update pedidos set sem_medicao = true where id = $1', [p.id]);   // nem o Purchase sai
  else meta.enviar('InitiateCheckout', { eventId: b.eventId, fbp: b.fbp, fbc: b.fbc, url: `${baseUrl(req)}/montar` });

  if (checkoutAtivo()) {
    const key = process.env.STRIPE_SECRET_KEY;
    if (!chaveStripeOk(key)) return res.status(503).json({ erro: 'Pagamento indisponível agora.' });
    const form = new URLSearchParams({
      mode: 'payment', customer_email: p.email, locale: 'pt-BR',
      allow_promotion_codes: 'true',           // campo de cupom no checkout (os cupons são criados no painel do Stripe)
      success_url: `${baseUrl(req)}/prontinho?pedido=${p.id}`,
      cancel_url: `${baseUrl(req)}/montar?pedido=${p.id}`,
      'metadata[pedido_id]': p.id, 'metadata[itens]': itens.join(','),
      'metadata[purchase_event_id]': `pur_${crypto.randomUUID()}`,
    });
    itens.forEach((k, i) => {
      form.set(`line_items[${i}][quantity]`, '1');
      const preco = process.env[`STRIPE_PRECO_${k.toUpperCase()}`];
      if (preco) form.set(`line_items[${i}][price]`, preco);
      else {
        form.set(`line_items[${i}][price_data][currency]`, 'brl');
        form.set(`line_items[${i}][price_data][unit_amount]`, String(precos[k].centavos));
        form.set(`line_items[${i}][price_data][product_data][name]`, precos[k].nome);
      }
    });
    const resp = await fetch('https://api.stripe.com/v1/checkout/sessions', {
      method: 'POST', headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/x-www-form-urlencoded' }, body: form,
    });
    const j = await resp.json().catch(() => ({}));
    if (!resp.ok) return res.status(502).json({ erro: 'Não deu para abrir o pagamento. Tenta de novo?' });
    await db.q('update pedidos set stripe_sessao = $2 where id = $1', [p.id, j.id]);
    return res.json({ url: j.url });
  }
  if (pularStripe()) {
    await pedidos.confirmarPagamento(p.id, itens, { base: baseUrl(req), eventId: b.eventIdCompra });
    return res.json({ ok: true, teste: true, url: `/prontinho?pedido=${p.id}` });
  }
  res.status(403).json({ erro: 'O pagamento abre em breve.', checkoutAtivo: false });
}));

// ------------------------------------------------------------------ webhook do Stripe (corpo cru, assinatura conferida)
function assinaturaStripeOk(cru, cabecalho, segredo, toleranciaS = 300) {
  const partes = Object.fromEntries(String(cabecalho || '').split(',').map((x) => x.split('=')).filter((x) => x.length === 2 && x[0] !== 'v1'));
  const v1 = String(cabecalho || '').split(',').filter((x) => x.startsWith('v1=')).map((x) => x.slice(3));
  const t = Number(partes.t);
  if (!t || !v1.length || Math.abs(Date.now() / 1000 - t) > toleranciaS) return false;
  const esperado = crypto.createHmac('sha256', segredo).update(`${t}.${cru}`).digest('hex');
  return v1.some((s) => seg.iguais(s, esperado));
}

r.post('/api/stripe/webhook', express.raw({ type: '*/*', limit: '1mb' }), a(async (req, res) => {
  const segredo = process.env.STRIPE_WEBHOOK_SECRET;
  if (!segredo) return res.status(503).end();
  const cru = req.body.toString('utf8');
  if (!assinaturaStripeOk(cru, req.get('stripe-signature'), segredo)) return res.status(400).end();
  const ev = JSON.parse(cru);
  if (ev.type === 'checkout.session.completed' || ev.type === 'checkout.session.async_payment_succeeded') {
    const s = ev.data.object;
    // cupom de 100%: o Stripe fecha a sessão sem cobrança, com payment_status 'no_payment_required'
    const quitado = s.payment_status === 'paid' || s.payment_status === 'no_payment_required';
    if (quitado && s.metadata && s.metadata.pedido_id) {
      const itens = String(s.metadata.itens || 'planner').split(',').filter((k) => pedidos.PRODUTOS.includes(k));
      // idempotente: o Stripe pode mandar o mesmo evento mais de uma vez
      const novo = await db.um('insert into stripe_eventos (id) values ($1) on conflict do nothing returning id', [ev.id]);
      const valorPago = Number.isInteger(s.amount_total) ? s.amount_total : undefined;   // já com o desconto do cupom
      if (novo) await pedidos.confirmarPagamento(s.metadata.pedido_id, itens, { base: process.env.BASE_URL, eventId: s.metadata.purchase_event_id, valorCentavos: valorPago });
    }
  }
  res.json({ recebido: true });
}));

// ------------------------------------------------------------------ voz: transcreve e descarta o áudio
// limite por IP: 20 áudios por hora (na memória do processo; o teto diário de IA segura o resto)
const VOZ_POR_HORA = 20;
const usosVoz = new Map();
function vozDentroDoLimite(ip) {
  const agora = Date.now();
  const lista = (usosVoz.get(ip) || []).filter((t) => agora - t < 3600000);
  if (lista.length >= VOZ_POR_HORA) { usosVoz.set(ip, lista); return false; }
  lista.push(agora); usosVoz.set(ip, lista);
  if (usosVoz.size > 5000) for (const [k, v] of usosVoz) if (!v.some((t) => agora - t < 3600000)) usosVoz.delete(k);
  return true;
}
r.post('/api/voz', express.raw({ type: 'audio/*', limit: voz.MAX_BYTES }), a(async (req, res) => {
  if (!voz.configurada() || !db.ativo()) return res.status(503).json({ erro: 'A voz está desligada agora. Dá para digitar?' });
  if (!(await teto.liberado())) return res.status(503).json({ erro: 'A voz está desligada agora. Dá para digitar?' });
  if (!vozDentroDoLimite(seg.ipHash(req))) {
    eventos.gravar('planner_limite_pessoa', { props: { tipo: 'voz_ip' } });
    return res.status(429).json({ erro: 'Muitos áudios seguidos. Dá para digitar?' });
  }
  try {
    const t = await voz.transcrever(req.body, req.get('content-type'), req.get('x-segundos'));
    await teto.registrar('openai', 'voz', t.custo_usd);
    eventos.gravar('planner_voz_usada', { props: { segundos: Math.round(t.segundos) } });
    res.json({ texto: t.texto });
  } catch (e) {
    res.status(e.status && e.status < 500 ? e.status : 502).json({ erro: 'Não deu para entender o áudio. Tenta de novo ou digita?' });
  } finally {
    req.body = null; // o áudio só existiu na memória deste pedido
  }
}));

// ------------------------------------------------------------------ Meus planners: login por código
const semBanco = (res) => res.status(503).json({ erro: 'Indisponível agora.' });

r.post('/api/entrar', a(async (req, res) => {
  if (!db.ativo()) return semBanco(res);
  const x = await auth.pedirCodigo((req.body || {}).email, req);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  res.json({ ok: true }); // igual para e-mail com ou sem conta
}));

r.post('/api/entrar/codigo', a(async (req, res) => {
  if (!db.ativo()) return semBanco(res);
  const { email, codigo } = req.body || {};
  const x = await auth.verificarCodigo(email, codigo);
  if (x.erro) return res.status(400).json({ erro: x.erro, restantes: x.restantes });
  req._contaId = x.conta && x.conta.id;
  auth.definirCookie(req, res, x.token);
  res.json({ ok: true });
}));

r.post('/api/sair', a(async (req, res) => { await auth.sair(req, res); res.json({ ok: true }); }));

// ------------------------------------------------------------------ links dos e-mails
// "Baixar meu planner" (entrega): uso único, 7 dias, entra direto em Meus planners. Usado, vencido ou inválido:
// vai para a tela de entrar com um aviso gentil, nunca para uma página de erro.
r.get('/acesso/:token', a(async (req, res) => {
  res.set('Cache-Control', 'no-store'); res.set('Referrer-Policy', 'no-referrer');
  if (!db.ativo()) return res.redirect(302, '/entrar?aviso=link');
  const x = await links.usarAcesso(req.params.token);
  if (!x.sessao) return res.redirect(302, `/entrar?aviso=${x.motivo === 'vencido' ? 'vencido' : 'link'}`);
  req._contaId = x.contaId;
  auth.definirCookie(req, res, x.sessao);
  res.redirect(302, x.destino);
}));

// Sair da lista: GET (link do rodapé) e POST (botão "cancelar inscrição" do Gmail, RFC 8058). Um clique, sem login,
// sem confirmação; responde 200 sempre. Não mexe nos e-mails de serviço (código e entrega).
function paginaSair(ok) {
  const titulo = ok ? 'Pronto, você saiu da lista' : 'Não achamos esse link';
  const texto = ok
    ? 'Você não vai mais receber nossas novidades. Os e-mails do seu planner (código para entrar e entrega) continuam chegando normalmente.'
    : 'Se você quer sair da lista, usa o link do rodapé do e-mail que a gente mandou. Qualquer coisa, responde aquele e-mail.';
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>${titulo} · Plannita</title>
<link rel="icon" href="/ds/logos/plannita-coracao.svg" type="image/svg+xml">
<link rel="stylesheet" href="/ds/tokens.css"><link rel="stylesheet" href="/ds/bundle.css"><link rel="stylesheet" href="/v2.css"></head>
<body class="pl-root"><main id="app"><section class="tela" style="text-align:center">
<div class="marca-topo"><a href="/"><img src="/ds/logos/plannita-wordmark.svg" alt="Plannita"></a></div>
<h1 class="t1">${titulo}</h1><p class="sub">${texto}</p>
<p style="margin-top:24px"><a class="pl-btn pl-btn--secondary" href="/">Voltar para a Plannita</a></p>
</section></main></body></html>`;
}
const sair = a(async (req, res) => {
  res.set('Cache-Control', 'no-store'); res.set('Referrer-Policy', 'no-referrer');
  const ok = db.ativo() && req.params.token ? await links.sairDaLista(req.params.token) : false;
  res.status(200).type('html').send(paginaSair(ok));
});
r.get('/sair', sair);
r.get('/sair/:token', sair);
r.post('/sair/:token', express.urlencoded({ extended: false, limit: '2kb' }), sair);

r.get('/api/eu', a(async (req, res) => {
  res.set('Cache-Control', 'no-store');
  const conta = await auth.contaDaSessao(req);
  if (!conta) return res.status(401).json({ erro: 'Entra com seu e-mail para ver seus planners.' });
  const lista = await pedidos.daConta(conta.id);
  // respostas do último planner, para "Montar outro planner" já vir preenchido
  const ultimo = await db.um("select respostas from pedidos where conta_id = $1 and status in ('previa', 'pago') order by criado_em desc limit 1", [conta.id]);
  const biblias = await require('./ponte-fe').bibliasDaConta(conta.id);   // Plannita Fé; falhou: []
  res.json({ email: conta.email, planners: lista, biblias, respostas: ultimo ? ultimo.respostas : null });
}));

// "Montar outro planner": cria um pedido novo na conta logada, com as respostas anteriores
r.post('/api/eu/novo', a(async (req, res) => {
  const conta = await auth.contaDaSessao(req);
  if (!conta) return res.status(401).json({ erro: 'Entra de novo, por favor.' });
  const x = await pedidos.criar({ ...(req.body || {}), email: conta.email, aceite: true }, req);
  if (x.erro) return res.status(x.status).json({ erro: x.erro });
  res.json({ id: x.id, chave: x.chave });
}));

// ------------------------------------------------------------------ admin: gastos de IA
function adminOk(req, res) {
  const senha = process.env.ADMIN_SENHA;
  if (!senha) { res.status(404).send('Não encontrado'); return false; }
  res.set('Cache-Control', 'no-store').set('X-Robots-Tag', 'noindex');
  const m = /^Basic (.+)$/.exec(req.get('authorization') || '');
  const dada = m ? Buffer.from(m[1], 'base64').toString().split(':').slice(1).join(':') : '';
  const ok = crypto.timingSafeEqual(crypto.createHash('sha256').update(dada).digest(), crypto.createHash('sha256').update(senha).digest());
  if (!ok) { res.set('WWW-Authenticate', 'Basic realm="Plannita admin"').status(401).send('Senha necessária'); return false; }
  return true;
}

// reenvia o e-mail de entrega de um pedido pago (ex.: o Resend recusou na hora da compra)
r.post('/admin/pedidos/:id/entrega', a(async (req, res) => {
  if (!adminOk(req, res)) return;
  if (!db.ativo()) return res.status(503).json({ erro: 'Banco desligado' });
  if (!/^[0-9a-f-]{36}$/i.test(req.params.id)) return res.status(400).json({ erro: 'Id inválido' });
  try {
    const r2 = await pedidos.reenviarEntrega(req.params.id, { base: process.env.BASE_URL });
    if (r2.erro) return res.status(r2.status).json({ erro: r2.erro });
    res.json({ ok: true });
  } catch (e) { res.status(502).json({ erro: `E-mail não saiu: ${e.message}` }); }
}));

r.get('/admin/gastos', a(async (req, res) => {
  if (!adminOk(req, res)) return;
  if (!db.ativo()) return res.status(503).send('Banco desligado');
  const g = await teto.resumo();
  const usd = (v) => `US$ ${Number(v || 0).toFixed(2)}`;
  const pct = Math.min(100, (g.hoje / g.teto) * 100);
  res.type('html').send(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Gastos de IA · Plannita</title>
<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 16px;color:#3D2B33}
table{width:100%;border-collapse:collapse;margin:8px 0 24px}td,th{padding:8px;border-bottom:1px solid #eee;text-align:left}
th{font-size:13px;color:#8a7a80}td.n{text-align:right;font-variant-numeric:tabular-nums}
.barra{height:12px;border-radius:6px;background:#f1e4e8}.barra span{display:block;height:12px;border-radius:6px;background:${pct >= 100 ? '#B3261E' : pct >= 80 ? '#C77700' : '#1A8F5A'}}
.big{font-size:32px;font-weight:700}</style></head><body>
<h1>Gastos de IA</h1>
<p>Hoje (${g.dia}, Brasília): <span class="big">${usd(g.hoje)}</span> de ${usd(g.teto)} · ${pct.toFixed(0)}%</p>
<div class="barra"><span style="width:${pct}%"></span></div>
<p>${g.liberado ? 'IA ligada.' : '<b>Teto batido:</b> prévias novas saem com o planner padrão; voz e enfeite desenhado desligados até a meia-noite.'} Alertas por e-mail em 50, 80 e 100%.</p>
<h2>Hoje por tipo</h2><table><thead><tr><th>Serviço</th><th>Tipo</th><th>Chamadas</th><th>Gasto</th></tr></thead><tbody>
${g.porTipoDia.map((x) => `<tr><td>${x.servico}</td><td>${x.tipo}</td><td class="n">${x.chamadas}</td><td class="n">${usd(x.total)}</td></tr>`).join('') || '<tr><td colspan="4">Nada hoje.</td></tr>'}
</tbody></table>
<h2>Mês (${g.mes}): ${usd(g.mesTotal)}</h2><table><thead><tr><th>Dia</th><th>Gasto</th></tr></thead><tbody>
${g.porDiaMes.map((x) => `<tr><td>${x.dia}</td><td class="n">${usd(x.total)}</td></tr>`).join('') || '<tr><td colspan="2">Nada no mês.</td></tr>'}
</tbody></table><p><a href="/admin/metricas">Métricas</a> · <a href="/admin/enfeites">Palavras pedidas</a> · <a href="/admin/enfeites/novos">Enfeites novos</a></p></body></html>`);
}));

// ------------------------------------------------------------------ admin: métricas do site (funil, vendas, origem)
r.get('/admin/metricas', a(async (req, res) => {
  if (!adminOk(req, res)) return;
  if (!db.ativo()) return res.status(503).send('Banco desligado');
  res.type('html').send(metricas.pagina(await metricas.resumo(req.query.periodo)));
}));

// marca o navegador de quem é do time, para os testes saírem do funil da prévia (vale também para o que já foi gravado)
r.post('/admin/metricas/time', a(async (req, res) => {
  if (!adminOk(req, res)) return;
  if (!db.ativo()) return res.status(503).json({ erro: 'Banco desligado' });
  const { visitor_id, acao } = req.body || {};
  const v = eventos.visitante(visitor_id);
  if (!v || !['ver', 'marcar', 'desmarcar'].includes(acao)) return res.status(400).json({ erro: 'Pedido inválido' });
  res.json({ marcado: await funilPrevia.marcarTime(v, acao) });
}));

module.exports = { router: r, assinaturaStripeOk };
