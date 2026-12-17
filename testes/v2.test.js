// v2: pedido com prévia, limites, ajustes, fonte, teto de IA, compra em modo de teste, login por código, guarda de 30 dias,
// eventos e webhook do Stripe. Usa o Postgres local de teste (DATABASE_URL_TESTE, padrão postgres://localhost/plannita_teste)
// e um gerador falso (nenhuma chamada de IA). Sem Postgres, os testes são pulados.
const { test, before, after, beforeEach } = require('node:test');
const assert = require('node:assert');
const http = require('node:http');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'plannita-v2-'));
process.env.DATA_DIR = tmp;
process.env.EMAILS_DIR = path.join(tmp, 'emails');
process.env.DATABASE_URL = process.env.DATABASE_URL_TESTE || 'postgres://localhost/plannita_teste';
process.env.PULAR_STRIPE = 'true';
process.env.AMBIENTE = 'teste';
process.env.SEGREDO_SESSAO = 'segredo-dos-testes';
process.env.STRIPE_WEBHOOK_SECRET = 'whsec_teste';
process.env.ALERTAS_EMAIL = 'equipe@exemplo.com';
process.env.IA_TETO_DIARIO_USD = '20';
delete process.env.OPENAI_API_KEY;
delete process.env.RESEND_API_KEY;
delete process.env.CHECKOUT_ATIVO;

const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
const RECEITA = { versao: 1, nome: 'Ana', ano: 2027, formato: 'deitado', tema: { base: 'livre', enfeites_pedidos: ['girassol'] },
  capa: { titulo: 'Rumo à posse' }, paginas: [{ bloco: 'calendario_ano' }], observacoes_para_a_cliente: 'Separei o edital.' };

// ------------------------------------------------------------------ gerador falso
const chamadas = [];
let receitaAjuste = null; let falhaDela = false;
const gerador = http.createServer((req, res) => {
  let corpo = '';
  req.on('data', (c) => { corpo += c; });
  req.on('end', () => {
    const b = corpo ? JSON.parse(corpo) : {};
    chamadas.push({ rota: req.url, corpo: b });
    const json = (o) => { res.setHeader('Content-Type', 'application/json'); res.end(JSON.stringify(o)); };
    if (req.url === '/receita') {
      if (b.ajuste) return json({ receita: receitaAjuste || { ...b.receita_anterior, paginas: [...b.receita_anterior.paginas, { bloco: 'leitura' }] }, origem: 'ajuste', custo_usd: 0.05, custo_enfeites_usd: 0 });
      const rec = b.capas_v3 ? { ...RECEITA, modelo_capa: 'inicial', figurinhas_capa: ['concurso/03-livros.png', 'plannita/04-estrelinhas.png'] } : RECEITA;
      return json({ receita: rec, origem: 'ia', modelo: 'claude-sonnet-5-5', custo_usd: 0.07, custo_enfeites_usd: 0.02 });
    }
    if (req.url === '/padrao') return json({ receita: { ...RECEITA, capa: { titulo: 'Planner padrão' } } });
    if (req.url === '/gerar') {
      if (falhaDela && b.paginas_dela) { if (falhaDela === 'cai') return req.socket.destroy(); res.statusCode = 500; return json({ problemas: ['x'] }); }
      return json({ arquivo: `plannita-${b.produto}.${b.produto === 'figurinhas' ? 'zip' : 'pdf'}`, paginas: 12, arquivo_base64: Buffer.from(`%PDF ${b.produto}`).toString('base64'),
        previa_png_base64: b.previa ? [PNG.toString('base64'), PNG.toString('base64')] : [], info: { secoes_detalhe: [{ rotulo: 'Ano', descricao: '', paginas: 1 }] }, versao: 'teste',
        ...(b.paginas_dela ? { paginas_dela: [{ secao: 0, png_base64: PNG.toString('base64'), perto_base64: PNG.toString('base64') }] } : {}),
        // capas v3: o gerador de verdade desenha os 3 modelos; aqui cada um é um "PNG" com o nome do modelo
        ...(b.previa && b.receita.modelo_capa ? { capas_v3: { atual: b.receita.modelo_capa,
          modelos: Object.fromEntries(['inicial', 'estampa', 'ano'].map((m) => [m, Buffer.from(`capa-${m}`).toString('base64')])) } } : {}) });
    }
    res.statusCode = 404; res.end('{}');
  });
});

let base; let srv; let db; let ok = false;
const conta = (rota) => chamadas.filter((c) => c.rota === rota).length;
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

async function req(metodo, url, corpo, { chave, cookie, ip, cabecalhos = {} } = {}) {
  const h = { 'Content-Type': 'application/json', ...cabecalhos };
  if (chave) h['X-Pedido-Chave'] = chave;
  if (cookie) h.Cookie = cookie;
  if (ip) h['X-Forwarded-For'] = ip;
  const r = await fetch(base + url, { method: metodo, headers: h, body: corpo === undefined ? undefined : (typeof corpo === 'string' ? corpo : JSON.stringify(corpo)), redirect: 'manual' });
  const tipo = r.headers.get('content-type') || '';
  return { status: r.status, h: r.headers, json: tipo.includes('json') ? await r.json() : null, bytes: tipo.includes('json') ? null : Buffer.from(await r.arrayBuffer()) };
}

const RESP = { nichos: ['concurso'], nome: 'Ana', ano: 2027, mes_inicio: 1, semana_comeca: 'segunda', aparelho: 'ipad', texto: 'Estudo pro INSS. Amo girassol.' };
let ipSeq = 1;
async function novoPedido(email = 'ana@exemplo.com', extra = {}) {
  const ip = `10.0.0.${ipSeq++}`;
  const r = await req('POST', '/api/pedido', { email, aceite: true, respostas: RESP, ...extra }, { ip });
  assert.equal(r.status, 200, JSON.stringify(r.json));
  return { ...r.json, ip };
}
async function ate(id, chave, cond, max = 80) {
  for (let i = 0; i < max; i++) {
    const r = await req('GET', `/api/pedido/${id}`, undefined, { chave });
    if (cond(r.json)) return r.json;
    await espera(50);
  }
  throw new Error('demorou');
}
async function comPrevia(email, opcoes = {}) {
  const p = await novoPedido(email);
  const g = await req('POST', `/api/pedido/${p.id}/gerar`, { estetica: 'Zen', formato: 'em_pe', fonte: opcoes.fonte || null }, { chave: p.chave, ip: p.ip });
  assert.equal(g.status, 200, JSON.stringify(g.json));
  await ate(p.id, p.chave, (x) => x.status === 'previa');
  return p;
}
const emails = () => (fs.existsSync(process.env.EMAILS_DIR) ? fs.readdirSync(process.env.EMAILS_DIR).filter((f) => f.endsWith('.json'))
  .map((f) => JSON.parse(fs.readFileSync(path.join(process.env.EMAILS_DIR, f), 'utf8'))) : []);

before(async () => {
  await new Promise((r) => gerador.listen(0, r));
  process.env.GERADOR_URL = `http://127.0.0.1:${gerador.address().port}`;
  db = require('../lib/db');
  try {
    await db.q('select 1');
    await require('../scripts/migrar').migrar(process.env.DATABASE_URL);
    ok = true;
  } catch (e) { ok = false; }
  const { app } = require('../server');
  srv = app.listen(0);
  base = `http://127.0.0.1:${srv.address().port}`;
});

beforeEach(async () => {
  if (!ok) return;
  chamadas.length = 0; receitaAjuste = null;
  await db.q(`truncate contas, codigos_login, sessoes, links_acesso, registros_acesso, pedidos, previa_imagens, gasto_ia, alertas_teto, eventos, registros, rotinas,
    stripe_eventos restart identity cascade`);
  fs.rmSync(process.env.EMAILS_DIR, { recursive: true, force: true });
});

after(async () => { srv && srv.close(); gerador.close(); if (db) await db.fechar(); });

const t2 = (nome, fn) => test(nome, async (t) => { if (!ok) return t.skip('sem Postgres local de teste'); await fn(t); });

// ------------------------------------------------------------------ pedido e prévia
t2('pedido: e-mail e caixa da Política obrigatórios; respostas validadas', async () => {
  assert.equal((await req('POST', '/api/pedido', { email: 'ana@exemplo.com', respostas: RESP })).status, 400);
  assert.equal((await req('POST', '/api/pedido', { email: 'ana@', aceite: true, respostas: RESP })).status, 400);
  assert.equal((await req('POST', '/api/pedido', { email: 'ana@exemplo.com', aceite: true, respostas: { nichos: ['xyz'] } })).status, 400);
  const p = await novoPedido('Ana@Exemplo.com', { lista: true });
  const c = await db.um('select email, lista from contas');
  assert.deepEqual(c, { email: 'ana@exemplo.com', lista: true });
  assert.ok(p.chave.length > 30);
  assert.ok(!(await db.um('select chave_hash from pedidos')).chave_hash.includes(p.chave)); // só o hash fica no banco
});

t2('prévia: IA no gerador, imagens só com a chave do aparelho, sem respostas nem e-mail na resposta', async () => {
  const p = await comPrevia('ana@exemplo.com');
  assert.equal(conta('/receita'), 1);
  const r = await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave });
  assert.equal(r.json.titulo, 'Rumo à posse'); assert.equal(r.json.n_imagens, 2); assert.equal(r.json.ajustes_restantes, 3);
  assert.equal(r.json.formato, 'em_pe'); assert.deepEqual(r.json.secoes, [{ rotulo: 'Ano', paginas: 1, ...(process.env.PREVIA_PAGINAS_DELA === 'true' ? { previa: 0 } : {}) }]);
  assert.ok(!JSON.stringify(r.json).includes('ana@exemplo.com')); assert.ok(!JSON.stringify(r.json).includes('INSS. Amo'));
  assert.equal((await req('GET', `/api/pedido/${p.id}`)).status, 404);
  assert.equal((await req('GET', `/api/pedido/${p.id}`, undefined, { chave: 'outra' })).status, 404);
  const img = await req('GET', `/api/pedido/${p.id}/previa/0.png?chave=${encodeURIComponent(p.chave)}`);
  assert.equal(img.status, 200); assert.deepEqual(img.bytes, PNG);
  // gasto registrado (receita + enfeites) e evento do servidor, sem texto da cliente
  assert.equal((await db.um('select round(sum(custo_usd)::numeric, 2) as t from gasto_ia')).t, 0.09);
  const ev = await db.um("select nicho, dados from eventos where nome = 'planner_previa_gerada'");
  assert.equal(ev.nicho, 'concurso'); assert.equal(ev.dados.props.modelo, 'claude-sonnet-5-5'); assert.equal(ev.dados.props.estetica, 'Zen');
  // miniaturas do caderno e das figurinhas ficam prontas para a tela de finalizar
  await espera(150);
  assert.equal((await db.um('select count(*)::int as n from previa_imagens where pedido_id = $1 and ordem >= 100', [p.id])).n, 2);
  // prévia pronta não é gerada de novo (para mudar: ajuste)
  assert.equal((await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave })).status, 409);
});

t2('limite: até 3 prévias por e-mail por dia', async () => {
  for (let i = 0; i < 3; i++) await comPrevia('bia@exemplo.com');
  const p = await novoPedido('bia@exemplo.com');
  const g = await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: p.ip });
  assert.equal(g.status, 429); assert.match(g.json.erro, /3 prévias hoje/);
  await espera(150); // o evento é gravado depois da resposta
  assert.equal((await db.um("select dados from eventos where nome = 'planner_limite_pessoa'")).dados.props.tipo, 'previas_email');
  await comPrevia('outra@exemplo.com'); // outro e-mail segue normal
});

t2('limite: prévias por IP (produção: 10 por dia)', async () => {
  process.env.AMBIENTE = 'producao';
  try {
    for (let i = 0; i < 10; i++) {
      const p = await novoPedido(`p${i}@exemplo.com`);
      await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: '10.9.9.9' });
      await ate(p.id, p.chave, (x) => x.status === 'previa');
    }
    const p = await novoPedido('p11@exemplo.com');
    assert.equal((await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: '10.9.9.9' })).status, 429);
  } finally { process.env.AMBIENTE = 'teste'; }
});

t2('limite: prévias por IP no ambiente de teste (staging) é 50 por dia; a 11ª passa', async () => {
  const pedidos = require('../lib/pedidos');
  assert.equal(pedidos.LIMITES.previasIpDia, 50);
  process.env.AMBIENTE = 'producao'; assert.equal(pedidos.LIMITES.previasIpDia, 10);
  delete process.env.AMBIENTE; assert.equal(pedidos.LIMITES.previasIpDia, 50);   // sem a variável o site assume teste
  process.env.AMBIENTE = 'teste';
  for (let i = 0; i < 10; i++) {
    const p = await novoPedido(`q${i}@exemplo.com`);
    await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: '10.8.8.8' });
    await ate(p.id, p.chave, (x) => x.status === 'previa');
  }
  const p = await novoPedido('q11@exemplo.com');
  const g = await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: '10.8.8.8' });
  assert.notEqual(g.status, 429); assert.ok(g.status < 300, `status ${g.status}`);
  await ate(p.id, p.chave, (x) => x.status === 'previa');   // termina antes do próximo teste
});

// ------------------------------------------------------------------ capas v3 (flag CAPAS_V3)
t2('capas v3 desligada (padrão): nada muda, nem a chamada ao gerador, e a troca de capa não existe', async () => {
  delete process.env.CAPAS_V3;
  const p = await comPrevia('ana@exemplo.com');
  for (const c of chamadas) assert.equal(c.corpo.capas_v3, undefined, c.rota);
  const x = await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave });
  assert.equal(x.json.capas_v3, undefined); assert.equal(x.json.capa_modelo, undefined);
  assert.equal((await req('POST', `/api/pedido/${p.id}/capa`, { modelo: 'ano' }, { chave: p.chave })).status, 404);
  assert.equal(await db.um('select count(*)::int as n from previa_imagens where ordem between 20 and 22').then((y) => y.n), 0);
});

t2('capas v3 ligada: 3 modelos na prévia; trocar é na hora, sem IA, sem gerar de novo e sem gastar ajuste; o PDF sai com a escolhida', async () => {
  process.env.CAPAS_V3 = 'true';
  try {
    const p = await comPrevia('ana@exemplo.com');
    assert.equal(chamadas.find((c) => c.rota === '/receita').corpo.capas_v3, true);
    assert.equal(chamadas.filter((c) => c.rota === '/gerar').pop().corpo.capas_v3, undefined);   // a receita decide
    let x = (await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave })).json;
    assert.deepEqual(x.capas_v3, ['inicial', 'estampa', 'ano']); assert.equal(x.capa_modelo, 'inicial');
    for (const [n, m] of [[20, 'inicial'], [21, 'estampa'], [22, 'ano']]) {
      const im = await req('GET', `/api/pedido/${p.id}/previa/${n}.png`, undefined, { chave: p.chave });
      assert.equal(im.status, 200); assert.equal(im.bytes.toString(), `capa-${m}`);
    }
    const antes = chamadas.length;
    const t = await req('POST', `/api/pedido/${p.id}/capa`, { modelo: 'ano' }, { chave: p.chave });
    assert.equal(t.status, 200); assert.equal(t.json.modelo, 'ano'); assert.equal(t.json.refazendo, undefined);
    assert.equal(chamadas.length, antes, 'trocar a capa não chama o gerador nem a IA');
    x = (await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave })).json;
    assert.equal(x.status, 'previa'); assert.equal(x.capa_modelo, 'ano'); assert.equal(x.ajustes_restantes, 3);
    const capa = await req('GET', `/api/pedido/${p.id}/previa/0.png?v=${x.v}`, undefined, { chave: p.chave });
    assert.equal(capa.bytes.toString(), 'capa-ano', 'a capa da prévia passa a ser a do modelo escolhido');
    assert.equal((await req('POST', `/api/pedido/${p.id}/capa`, { modelo: 'outro' }, { chave: p.chave })).status, 400);
    assert.equal((await req('POST', `/api/pedido/${p.id}/capa`, { modelo: 'estampa' })).status, 404);   // sem a chave do pedido
    // ajuste depois da troca: a IA recebe a receita com o modelo escolhido
    await req('POST', `/api/pedido/${p.id}/ajuste`, { texto: 'põe leitura' }, { chave: p.chave });
    await ate(p.id, p.chave, (y) => y.status === 'previa' && y.ajustes_restantes === 2);
    assert.equal(chamadas.filter((c) => c.rota === '/receita').pop().corpo.receita_anterior.modelo_capa, 'ano');
    // comprado: o PDF final sai da receita salva, com a capa escolhida; depois de pago não troca mais
    assert.equal((await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave })).status, 200);
    const pdf = await req('GET', `/api/pedido/${p.id}/baixar/planner`, undefined, { chave: p.chave });
    assert.equal(pdf.status, 200);
    const final = chamadas.filter((c) => c.rota === '/gerar').pop().corpo;
    assert.equal(final.receita.modelo_capa, 'ano'); assert.equal(final.previa, false);
    assert.equal((await req('POST', `/api/pedido/${p.id}/capa`, { modelo: 'inicial' }, { chave: p.chave })).status, 409);
  } finally { delete process.env.CAPAS_V3; }
});

t2('capas v3: a receita decide; pedido feito com a flag segue com a capa nova depois que a flag desliga', async () => {
  process.env.CAPAS_V3 = 'true';
  let p;
  try { p = await comPrevia('cora@exemplo.com'); } finally { delete process.env.CAPAS_V3; }
  // flag desligada daqui em diante
  let x = (await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave })).json;
  assert.deepEqual(x.capas_v3, ['inicial', 'estampa', 'ano']); assert.equal(x.capa_modelo, 'inicial');
  const t = await req('POST', `/api/pedido/${p.id}/capa`, { modelo: 'estampa' }, { chave: p.chave });
  assert.equal(t.status, 200); assert.equal(t.json.modelo, 'estampa');
  // trocar a letra redesenha da receita salva: a capa nova continua (os 3 modelos voltam com ela)
  await req('POST', `/api/pedido/${p.id}/fonte`, { fonte: 'elegante' }, { chave: p.chave });
  x = await ate(p.id, p.chave, (y) => y.status === 'previa' && y.fonte === 'elegante');
  assert.equal(x.capa_modelo, 'estampa');
  assert.equal((await req('GET', `/api/pedido/${p.id}/previa/21.png?v=${x.v}`, undefined, { chave: p.chave })).bytes.toString(), 'capa-estampa');
  assert.equal(chamadas.filter((c) => c.rota === '/gerar').pop().corpo.receita.modelo_capa, 'estampa');
  // pedido novo com a flag desligada não ganha os campos
  const n = await comPrevia('dora@exemplo.com');
  assert.equal(chamadas.filter((c) => c.rota === '/receita').pop().corpo.capas_v3, undefined);
  assert.equal((await req('GET', `/api/pedido/${n.id}`, undefined, { chave: n.chave })).json.capas_v3, undefined);
});

t2('capas v3: receita antiga (sem modelo_capa) segue com a capa de antes, sem a troca', async () => {
  process.env.CAPAS_V3 = 'true';
  try {
    delete process.env.CAPAS_V3; const p = await comPrevia('bia@exemplo.com'); process.env.CAPAS_V3 = 'true';
    const x = (await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave })).json;
    assert.equal(x.capas_v3, undefined);
    assert.equal((await req('POST', `/api/pedido/${p.id}/capa`, { modelo: 'ano' }, { chave: p.chave })).status, 404);
  } finally { delete process.env.CAPAS_V3; }
});

// ------------------------------------------------------------------ ajustes e fonte
t2('ajustes: até 3; ajuste que não muda nada não conta; trocar a fonte não chama a IA nem conta', async () => {
  const p = await comPrevia('ana@exemplo.com');
  const f = await req('POST', `/api/pedido/${p.id}/fonte`, { fonte: 'elegante' }, { chave: p.chave });
  assert.equal(f.status, 200);
  let x = await ate(p.id, p.chave, (y) => y.status === 'previa' && y.fonte === 'elegante');
  assert.equal(x.ajustes_restantes, 3); assert.equal(conta('/receita'), 1);
  assert.equal(chamadas.filter((c) => c.rota === '/gerar').pop().corpo.receita.tema.fontes, 'elegante');
  // ajuste sem mudança: não desconta
  receitaAjuste = { ...RECEITA, observacoes_para_a_cliente: 'Não deu para colocar isso.' };
  await req('POST', `/api/pedido/${p.id}/ajuste`, { texto: 'põe horóscopo' }, { chave: p.chave });
  x = await ate(p.id, p.chave, (y) => y.status === 'previa' && /não foi descontado/.test(y.erro || ''));
  assert.equal(x.ajustes_restantes, 3);
  receitaAjuste = null;
  for (let i = 0; i < 3; i++) {
    assert.equal((await req('POST', `/api/pedido/${p.id}/ajuste`, { texto: `põe leitura ${i}` }, { chave: p.chave })).status, 200);
    x = await ate(p.id, p.chave, (y) => y.status === 'previa' && y.ajustes_restantes === 2 - i);
  }
  assert.equal(chamadas.filter((c) => c.rota === '/gerar').pop().corpo.receita.tema.fontes, 'elegante'); // a fonte escolhida continua
  const r = await req('POST', `/api/pedido/${p.id}/ajuste`, { texto: 'mais uma' }, { chave: p.chave });
  assert.equal(r.status, 429);
  assert.equal(await db.um("select count(*)::int as n from eventos where nome = 'planner_ajuste_pedido'").then((y) => y.n), 3);
});

// ------------------------------------------------------------------ teto de IA
t2('teto: alertas em 50/80/100% uma vez por dia; no teto a prévia sai do planner padrão e a voz desliga', async () => {
  const teto = require('../lib/teto');
  await teto.registrar('anthropic', 'receita', 10.5);
  await teto.registrar('openai', 'voz', 6);
  await teto.registrar('anthropic', 'enfeite', 0.1);
  let al = (await db.q('select nivel from alertas_teto order by nivel')).map((a) => a.nivel);
  assert.deepEqual(al, [50, 80]);
  await teto.registrar('anthropic', 'receita', 4);
  al = (await db.q('select nivel from alertas_teto order by nivel')).map((a) => a.nivel);
  assert.deepEqual(al, [50, 80, 100]);
  await espera(100);
  const alertas = emails().filter((e) => e.modelo === 'alerta-teto');
  assert.equal(alertas.length, 3); assert.ok(alertas.every((e) => /alertas@/.test(e.de) && e.para === 'equipe@exemplo.com'));
  assert.equal((await db.um("select dados from eventos where nome = 'planner_teto_ia'")).dados.interno, true);

  const p = await comPrevia('ana@exemplo.com');
  assert.equal(conta('/receita'), 0); assert.equal(conta('/padrao'), 1);
  assert.equal((await db.um('select origem from pedidos')).origem, 'plano_b');
  assert.equal((await db.um("select dados from eventos where nome = 'planner_plano_b'")).dados.props.motivo, 'teto');
  assert.equal((await req('POST', `/api/pedido/${p.id}/ajuste`, { texto: 'põe treino' }, { chave: p.chave })).status, 503);
  process.env.OPENAI_API_KEY = 'falsa';
  const v = await req('POST', '/api/voz', 'x', { cabecalhos: { 'Content-Type': 'audio/webm' } });
  delete process.env.OPENAI_API_KEY;
  assert.equal(v.status, 503);
  assert.equal((await req('GET', '/api/v2/config')).json.voz, false);
});

t2('teto: o dia vira à meia-noite de Brasília', async () => {
  const { hojeBR } = require('../lib/datas');
  assert.equal(hojeBR(new Date('2026-12-11T02:59:00Z')), '2026-12-10'); // 23h59 em Brasília
  assert.equal(hojeBR(new Date('2026-12-11T03:00:00Z')), '2026-12-11'); // meia-noite em Brasília
});

// ------------------------------------------------------------------ compra e download
t2('compra: aceite obrigatório, extras nunca marcados, modo de teste aprova; PDF só depois de pago; e-mail de entrega', async () => {
  const p = await comPrevia('ana@exemplo.com');
  assert.equal((await req('GET', `/api/pedido/${p.id}/baixar/planner`, undefined, { chave: p.chave })).status, 403);
  assert.equal((await req('POST', `/api/pedido/${p.id}/comprar`, {}, { chave: p.chave })).status, 400);
  const c = await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true, figurinhas: true }, { chave: p.chave });
  assert.equal(c.status, 200); assert.equal(c.json.teste, true);
  const ped = await db.um('select status, caderno, figurinhas from pedidos');
  assert.deepEqual(ped, { status: 'pago', caderno: false, figurinhas: true });
  const pdf = await req('GET', `/api/pedido/${p.id}/baixar/planner`, undefined, { chave: p.chave });
  assert.equal(pdf.status, 200); assert.match(pdf.h.get('content-disposition'), /attachment/); assert.equal(pdf.bytes.toString(), '%PDF planner');
  assert.equal((await req('GET', `/api/pedido/${p.id}/baixar/caderno`, undefined, { chave: p.chave })).status, 403);
  assert.equal((await req('GET', `/api/pedido/${p.id}/baixar/figurinhas`, undefined, { chave: p.chave })).status, 200);
  await espera(200);
  const entrega = emails().find((e) => e.modelo === 'entrega');
  assert.ok(entrega); assert.match(entrega.texto, /\/acesso\/[A-Za-z0-9_-]{40,}/); assert.deepEqual(entrega.anexos, ['plannita-planner.pdf']);
  const pagou = await db.um("select dados from eventos where nome = 'planner_pagou'");
  assert.equal(pagou.dados.props.valor, '49.80');
});

t2('admin: reenvia o e-mail de entrega de um pedido pago (com senha); prévia não pago dá 409', async () => {
  const p = await comPrevia('ana@exemplo.com');
  const url = `/api/../admin/pedidos/${p.id}/entrega`.replace('/api/..', '');
  process.env.ADMIN_SENHA = 'senha-teste';
  const auth = (s) => ({ cabecalhos: { Authorization: 'Basic ' + Buffer.from('x:' + s).toString('base64') } });
  try {
    assert.equal((await req('POST', url, {}, auth('errada'))).status, 401);
    assert.equal((await req('POST', url, {}, auth('senha-teste'))).status, 409);   // ainda é prévia
    await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave });
    for (let i = 0; i < 80 && !emails().some((e) => e.modelo === 'entrega'); i++) await espera(50);   // 1º envio (da compra) terminou
    const antes = emails().filter((e) => e.modelo === 'entrega').length;
    const r = await req('POST', url, {}, auth('senha-teste'));
    assert.equal(r.status, 200, JSON.stringify(r.json));
    const entregas = emails().filter((e) => e.modelo === 'entrega');
    assert.equal(entregas.length, antes + 1);
    assert.deepEqual(entregas.at(-1).anexos, ['plannita-planner.pdf']);
    assert.match(entregas.at(-1).texto, /\/acesso\/[A-Za-z0-9_-]{40,}/);
  } finally { delete process.env.ADMIN_SENHA; }
});

t2('admin: métricas com senha mostram funil, vendas e receita; sem senha 401; período inválido cai em 7 dias', async () => {
  const p = await comPrevia('mari@exemplo.com');
  await req('POST', '/api/events', { name: 'planner_visita', visitor_id: 'abcdef12-3456', attr: { last: { utm_campaign: 'lanc_dez' } } });
  await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave });
  for (let i = 0; i < 80 && !(await db.um("select 1 from eventos where nome = 'planner_pagou'")); i++) await espera(50);
  process.env.ADMIN_SENHA = 'senha-teste';
  const auth = (s) => ({ cabecalhos: { Authorization: 'Basic ' + Buffer.from('x:' + s).toString('base64') } });
  try {
    assert.equal((await req('GET', '/admin/metricas', undefined, auth('errada'))).status, 401);
    for (const per of ['hoje', '7', '30', 'tudo', 'xyz']) {
      const r = await req('GET', `/admin/metricas?periodo=${per}`, undefined, auth('senha-teste'));
      assert.equal(r.status, 200);
      assert.match(r.bytes.toString(), /Funil/);
      assert.match(r.bytes.toString(), /Prévias geradas/);
      assert.match(r.bytes.toString(), /R\$ 29,90|R\$ \d+,\d\d/);
      assert.doesNotMatch(r.bytes.toString(), /mari@exemplo\.com/);
    }
    const r = await req('GET', '/admin/metricas?periodo=tudo', undefined, auth('senha-teste'));
    assert.match(r.bytes.toString(), /lanc_dez/);
    assert.match(r.bytes.toString(), /<small>Vendas<\/small><b>1<\/b>/);
  } finally { delete process.env.ADMIN_SENHA; }
  delete process.env.ADMIN_SENHA;
  assert.equal((await req('GET', '/admin/metricas')).status, 404);
});

// ------------------------------------------------------------------ funil da prévia (dados inventados)
const vidN = (n) => `aaaaaaaa-0000-4000-8000-${String(n).padStart(12, '0')}`;
const evt = (nome, vid, quando, dados = {}) => db.q('insert into eventos (nome, visitor_id, dados, criado_em) values ($1, $2, $3, $4)', [nome, vid, dados, quando]);
const NA = { path: '/montar', props: {} };
const pedidoDe = async (vid, email, pagoEm) => {
  const c = await db.um('insert into contas (email) values ($1) on conflict (email) do update set email = excluded.email returning id', [email]);
  await db.q(`insert into pedidos (conta_id, chave_hash, respostas, visitor_id, status, criado_em, pago_em) values ($1, 'x', '{}', $2, $3, $4, $5)`,
    [c.id, vid, pagoEm ? 'pago' : 'previa', pagoEm || '2026-12-11T12:00:00-03:00', pagoEm]);
};

t2('funil da prévia: por pessoa, dia da primeira prévia, página de venda separada, Finalizar e erros só daqui para frente', async () => {
  const { resumo, pagina } = require('../lib/metricas');
  const D11 = '2026-12-11T23:50:00-03:00'; const D12 = '2026-12-12T00:10:00-03:00';
  // 1: viu duas vezes, chegou ao preço. 2: cliques só na página de venda não contam. 3: pagou no dia seguinte, sem o evento de preço
  await evt('planner_previa_vista', vidN(1), D11, NA); await evt('planner_previa_vista', vidN(1), D12, NA); await evt('planner_preco_visto', vidN(1), D11, NA);
  await evt('planner_visita', vidN(2), D11, { path: '/' }); await evt('planner_preco_visto', vidN(2), D11, { path: '/', props: { onde: 'venda' } });
  await evt('planner_quero_clique', vidN(2), D11, { path: '/', props: { onde: 'hero' } }); await evt('planner_quero_clique', vidN(2), D11, { path: '/', props: { onde: 'preco' } });
  await evt('planner_previa_vista', vidN(2), D11, NA);
  await evt('planner_previa_vista', vidN(3), D11, NA); await evt('planner_quero_clique', vidN(3), D11, { path: '/montar', props: { onde: 'previa' } });
  await evt('planner_checkout_iniciado', vidN(3), D12, { path: '/api/pedido/comprar' }); await pedidoDe(vidN(3), 'cliente@exemplo.com', D12);
  let m = await resumo('tudo');
  assert.deepEqual(m.previa.dias.map((d) => [d.dia, d.previa, d.preco, d.quero, d.medidos, d.pagamento, d.pagou]), [['11/12', 3, 2, 1, 0, 1, 1]]);
  assert.equal(m.previa.total.completadas, 1); assert.equal(m.previa.finalizarDesde, null);
  assert.deepEqual(m.venda, { visitas: 1, preco: 1, clique: 1, clique_topo: 1, clique_preco: 1 });
  assert.match(pagina(m), /Abriram o Finalizar<\/div><div class=bar><\/div><div class=v>sem dado/);
  assert.match(pagina(m), /Sem dado ainda: os erros/);

  // versão nova no ar: 4 abriu o Finalizar e teve erro; 5 esqueceu a caixa; 6 só viu a prévia
  const N = '2026-12-12T18:00:00-03:00';
  for (const n of [4, 5, 6]) await evt('planner_previa_vista', vidN(n), '2026-12-12T18:01:00-03:00', NA);
  for (const n of [4, 5]) { await evt('planner_quero_clique', vidN(n), '2026-12-12T18:02:00-03:00', { path: '/montar', props: { onde: 'previa' } }); await evt('planner_finalizar_aberto', vidN(n), n === 4 ? N : '2026-12-12T18:02:00-03:00', NA); }
  await evt('planner_checkout_iniciado', vidN(4), '2026-12-12T18:03:00-03:00', { path: '/api/pedido/comprar' });
  await evt('planner_pagamento_erro', vidN(4), '2026-12-12T18:03:00-03:00', { path: '/montar', props: { motivo: 'stripe' } });
  await evt('planner_pagamento_erro', vidN(5), '2026-12-12T18:03:00-03:00', { path: '/montar', props: { motivo: 'sem_aceite' } });
  await evt('planner_preco_visto', vidN(6), '2026-12-12T18:02:00-03:00', { path: '/montar', props: { onde: 'previa_fixa' } });
  // 5 clicou nos dois botões; 6 também viu o de cima (segue contando como "só na barra dos cookies")
  await evt('planner_quero_clique', vidN(5), '2026-12-12T18:02:00-03:00', { path: '/montar', props: { onde: 'previa_topo' } });
  await evt('planner_preco_visto', vidN(6), '2026-12-12T18:02:00-03:00', { path: '/montar', props: { onde: 'previa_topo' } });
  for (const n of [5, 6]) await evt('planner_previa_saiu', vidN(n), '2026-12-12T18:04:00-03:00', { path: '/montar', props: { tipo: 'viu_preco' } });   // 5 voltou e clicou: não conta
  for (const n of [5, 6]) await evt('planner_exemplos_vistos', vidN(n), '2026-12-12T18:03:00-03:00', { path: '/montar' });
  m = await resumo('tudo');
  const t = m.previa.total;
  assert.deepEqual([t.exemplos, t.exemplos_quero], [2, 1]);
  assert.deepEqual([t.saiu, t.saiu_viu_preco, t.preco_fixo], [1, 1, 1]);
  assert.deepEqual([t.quero_topo, t.quero_fim, t.preco_so_topo], [1, 3, 0]);
  assert.match(pagina(m), /Clicaram no de cima: 1\. Clicaram no do fim: 3\./);
  assert.deepEqual([t.previa, t.quero, t.medidos, t.quero_medido, t.finalizar, t.pagamento, t.pagou], [6, 3, 3, 2, 2, 2, 1]);
  assert.deepEqual([t.erro, t.erro_sem_pagar, t.sem_aceite, t.sem_aceite_parou], [1, 1, 1, 1]);
  assert.ok(t.previa >= t.preco && t.preco >= t.quero && t.quero >= t.pagamento && t.pagamento >= t.pagou);
  assert.match(pagina(m), /só desde 12\/12, 18:00[\s\S]{0,120}2 de 2/);
  // 7 só viu o botão de cima, 8 clicou só nele: contam como viu o preço e como Quero
  for (const n of [7, 8]) { await evt('planner_previa_vista', vidN(n), '2026-12-12T18:05:00-03:00', NA); await evt('planner_preco_visto', vidN(n), '2026-12-12T18:05:00-03:00', { path: '/montar', props: { onde: 'previa_topo' } }); }
  await evt('planner_quero_clique', vidN(8), '2026-12-12T18:06:00-03:00', { path: '/montar', props: { onde: 'previa_topo' } });
  const d = (await resumo('tudo')).previa.total;
  assert.deepEqual([d.previa - t.previa, d.preco - t.preco, d.quero - t.quero, d.quero_topo, d.quero_fim, d.preco_so_topo], [2, 2, 1, 2, 3, 2]);
  // 9 tocou no botão preso no rodapé (aviso de cookies aberto): é Quero, mas não é clique no do fim
  await evt('planner_previa_vista', vidN(9), '2026-12-12T18:05:00-03:00', NA); await evt('planner_quero_clique', vidN(9), '2026-12-12T18:06:00-03:00', { path: '/montar', props: { onde: 'previa_fixa' } });
  const b = (await resumo('tudo')).previa.total;
  assert.deepEqual([b.quero - d.quero, b.quero_barra, b.quero_fim, b.quero_topo], [1, 1, 3, 2]);
});

t2('por origem: Prévias (prévia vista) e Pagaram (pedido pago ligado à última visita antes do pagamento)', async () => {
  const { resumo, pagina } = require('../lib/metricas');
  const agora = Date.now(); const h = (n) => new Date(agora - n * 3600e3).toISOString();
  const utm = (source, campaign) => ({ path: '/', attr: { first: {}, last: { utm_source: source, utm_medium: 'organico', utm_campaign: campaign } } });
  // 1: TikTok bio, viu a prévia e pagou. 2: Instagram post, viu a prévia e não pagou. 3: veio do Instagram, depois voltou pelo TikTok e pagou.
  // 4: sem UTM, pagou. 5: pedido pago sem visitante. 6: pedido do TikTok ainda em prévia (não conta).
  await evt('planner_visita', vidN(1), h(5), utm('tiktok', 'bio')); await evt('planner_previa_vista', vidN(1), h(4), { ...utm('tiktok', 'bio'), path: '/montar' });
  await pedidoDe(vidN(1), 'um@exemplo.com', h(3));
  await evt('planner_visita', vidN(2), h(5), utm('instagram', 'post-1612')); await evt('planner_previa_vista', vidN(2), h(4), { ...utm('instagram', 'post-1612'), path: '/montar' });
  await evt('planner_visita', vidN(3), h(6), utm('instagram', 'post-1612')); await evt('planner_visita', vidN(3), h(2), utm('tiktok', 'bio'));
  await pedidoDe(vidN(3), 'tres@exemplo.com', h(1));
  await evt('planner_visita', vidN(3), h(0.5), utm('instagram', 'outra'));   // visita depois do pagamento: não muda a origem da venda
  await evt('planner_visita', vidN(4), h(5), { path: '/' }); await pedidoDe(vidN(4), 'quatro@exemplo.com', h(4));
  await pedidoDe(null, 'cinco@exemplo.com', h(2));
  await evt('planner_visita', vidN(6), h(5), utm('tiktok', 'bio')); await pedidoDe(vidN(6), 'seis@exemplo.com', null);
  const m = await resumo('7');
  const linha = (tab, chave) => { const l = m[tab].find((x) => x.chave === chave); return l && [l.visitas, l.previas, l.pagaram]; };
  assert.deepEqual(linha('porFonte', 'tiktok'), [3, 1, 2]);
  assert.deepEqual(linha('porFonte', 'instagram'), [2, 1, 0]);
  assert.deepEqual(linha('porFonte', '(direto)'), [1, 0, 2]);
  assert.deepEqual(linha('porCampanha', 'bio'), [3, 1, 2]);
  assert.deepEqual(linha('porCampanha', 'post-1612'), [2, 1, 0]);
  assert.deepEqual(linha('porCampanha', '(sem campanha)'), [1, 0, 2]);
  assert.equal(m.porNavegador.reduce((s, l) => s + l.pagaram, 0), 4);
  // venda paga há 20 dias não entra nos 7 dias, mas entra em 30
  await evt('planner_visita', vidN(7), h(24 * 20 + 1), utm('tiktok', 'bio')); await pedidoDe(vidN(7), 'sete@exemplo.com', h(24 * 20));
  assert.deepEqual([(await resumo('7')).porFonte.find((x) => x.chave === 'tiktok').pagaram, (await resumo('30')).porFonte.find((x) => x.chave === 'tiktok').pagaram], [2, 3]);
  const html = pagina(m);
  assert.match(html, /<th>Origem<\/th><th class=n>Visitas<\/th><th class=n>Começaram<\/th><th class=n>E-mail<\/th><th class=n>Prévias<\/th><th class=n>Pagamento<\/th><th class=n>Pagaram<\/th>/);
  assert.match(html, /<td>tiktok<\/td><td class=n>3<\/td><td class=n>0<\/td><td class=n>0<\/td><td class=n>1<\/td><td class=n>0<\/td><td class=n>2<\/td>/);
  assert.doesNotMatch(html, /exemplo\.com/);
});

t2('funil da prévia: testes do time saem da conta (botão do painel e METRICAS_TIME_EMAILS) e nenhum e-mail aparece', async () => {
  const { resumo, pagina } = require('../lib/metricas');
  const agora = new Date().toISOString();
  for (const n of [1, 2, 3]) { await evt('planner_previa_vista', vidN(n), agora, NA); await evt('planner_visita', vidN(n), agora, { path: '/' }); }
  await pedidoDe(vidN(2), 'time@exemplo.com', agora); await pedidoDe(null, 'semvisita@exemplo.com', agora);
  process.env.ADMIN_SENHA = 'senha-teste'; process.env.METRICAS_TIME_EMAILS = ' Time@exemplo.com ,';
  const auth = { cabecalhos: { Authorization: 'Basic ' + Buffer.from('x:senha-teste').toString('base64') } };
  const url = '/admin/metricas/time';
  try {
    assert.equal((await req('POST', url, { visitor_id: vidN(1), acao: 'marcar' })).status, 401);
    assert.equal((await req('POST', url, { visitor_id: "x' or 1=1", acao: 'marcar' }, auth)).status, 400);
    assert.deepEqual((await req('POST', url, { visitor_id: vidN(1), acao: 'ver' }, auth)).json, { marcado: false });
    for (let i = 0; i < 2; i++) assert.deepEqual((await req('POST', url, { visitor_id: vidN(1), acao: 'marcar' }, auth)).json, { marcado: true });
    const m = await resumo('hoje');
    assert.equal(m.previa.total.previa, 1); assert.equal(m.previa.time.previa, 2); assert.equal(m.previa.time.pagou, 1); assert.equal(m.venda.visitas, 1);
    assert.equal(m.previa.vendasSemPrevia, 1);
    assert.doesNotMatch(pagina(m), /@exemplo\.com|aaaaaaaa-0000/);
    assert.deepEqual((await req('POST', url, { visitor_id: vidN(1), acao: 'desmarcar' }, auth)).json, { marcado: false });
    assert.equal((await resumo('hoje')).previa.total.previa, 2);
  } finally { delete process.env.ADMIN_SENHA; delete process.env.METRICAS_TIME_EMAILS; }
});

t2('erro ao pagar: só motivos da lista; qualquer texto vira "outro"', async () => {
  for (const motivo of ['stripe', 'cartão da ana@exemplo.com']) await req('POST', '/api/events', { name: 'planner_pagamento_erro', visitor_id: vidN(1), props: { motivo } });
  await req('POST', '/api/events', { name: 'planner_finalizar_aberto', visitor_id: vidN(1), path: '/montar' });
  await espera(150);
  assert.deepEqual((await db.q("select dados->'props'->>'motivo' as m from eventos where nome = 'planner_pagamento_erro' order by id")).map((x) => x.m).sort(), ['outro', 'stripe']);
  assert.equal((await db.um("select count(*)::int as n from eventos where nome = 'planner_finalizar_aberto'")).n, 1);
});

t2('compra: com o checkout desligado e sem modo de teste, 403', async () => {
  const p = await comPrevia('ana@exemplo.com');
  process.env.PULAR_STRIPE = 'false';
  const r = await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave });
  process.env.PULAR_STRIPE = 'true';
  assert.equal(r.status, 403);
  assert.equal((await db.um('select status from pedidos')).status, 'previa');
});

t2('webhook do Stripe: assinatura conferida, marca pago uma vez só', async () => {
  const p = await comPrevia('ana@exemplo.com');
  const ev = { id: 'evt_1', type: 'checkout.session.completed', data: { object: { payment_status: 'paid', metadata: { pedido_id: p.id, itens: 'planner,caderno' } } } };
  const cru = JSON.stringify(ev);
  const t = Math.floor(Date.now() / 1000);
  const sig = crypto.createHmac('sha256', 'whsec_teste').update(`${t}.${cru}`).digest('hex');
  assert.equal((await req('POST', '/api/stripe/webhook', cru, { cabecalhos: { 'Stripe-Signature': `t=${t},v1=${'0'.repeat(64)}` } })).status, 400);
  assert.equal((await req('POST', '/api/stripe/webhook', cru, { cabecalhos: { 'Stripe-Signature': `t=${t},v1=${sig}` } })).status, 200);
  assert.equal((await req('POST', '/api/stripe/webhook', cru, { cabecalhos: { 'Stripe-Signature': `t=${t},v1=${sig}` } })).status, 200);
  assert.deepEqual(await db.um('select status, caderno from pedidos'), { status: 'pago', caderno: true });
  assert.equal((await db.um("select count(*)::int as n from eventos where nome = 'planner_pagou'")).n, 1);
});

t2('PULAR_STRIPE não vale no Railway (staging): sem checkout ligado, a compra não é aprovada', async () => {
  const p = await comPrevia('ana@exemplo.com');
  process.env.RAILWAY_ENVIRONMENT_ID = 'staging-falso';
  try {
    const r = await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave });
    assert.equal(r.status, 403);
  } finally { delete process.env.RAILWAY_ENVIRONMENT_ID; }
  assert.equal((await db.um('select status from pedidos')).status, 'previa');
});

t2('staging (AMBIENTE=teste): chave sk_live é recusada, nada vai pro Stripe', async () => {
  const p = await comPrevia('ana@exemplo.com');
  const fetchReal = globalThis.fetch; let chamou = false;
  globalThis.fetch = async (url, op) => { if (String(url).startsWith('https://api.stripe.com/')) chamou = true; return fetchReal(url, op); };
  process.env.CHECKOUT_ATIVO = 'true'; process.env.STRIPE_SECRET_KEY = 'sk_live_falsa';
  try {
    assert.equal((await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave })).status, 503);
  } finally { globalThis.fetch = fetchReal; delete process.env.CHECKOUT_ATIVO; delete process.env.STRIPE_SECRET_KEY; }
  assert.equal(chamou, false);
});

t2('checkout do Stripe: abre com o campo de cupom; o pedido só vira pago quando o webhook chega', async () => {
  const p = await comPrevia('ana@exemplo.com');
  const fetchReal = globalThis.fetch; let enviado = null;
  globalThis.fetch = async (url, op) => {
    if (String(url).startsWith('https://api.stripe.com/')) {
      enviado = new URLSearchParams(String(op.body));
      return new Response(JSON.stringify({ id: 'cs_test_1', url: 'https://checkout.stripe.com/c/pay/cs_test_1' }), { status: 200 });
    }
    return fetchReal(url, op);
  };
  process.env.CHECKOUT_ATIVO = 'true'; process.env.STRIPE_SECRET_KEY = 'sk_test_falsa';
  try {
    const r = await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave });
    assert.equal(r.status, 200); assert.equal(r.json.url, 'https://checkout.stripe.com/c/pay/cs_test_1');
  } finally { globalThis.fetch = fetchReal; delete process.env.CHECKOUT_ATIVO; delete process.env.STRIPE_SECRET_KEY; }
  assert.equal(enviado.get('allow_promotion_codes'), 'true');
  assert.equal((await db.um('select status from pedidos')).status, 'previa');   // abrir o checkout não paga nada
  assert.equal(enviado.get('mode'), 'payment'); assert.equal(enviado.get('metadata[pedido_id]'), p.id);
});

t2('webhook do Stripe: cupom de 100% (R$ 0, no_payment_required) vai pra Prontinho e manda a entrega', async () => {
  const p = await comPrevia('ana@exemplo.com');
  const ev = { id: 'evt_cupom', type: 'checkout.session.completed', data: { object: {
    payment_status: 'no_payment_required', amount_total: 0, amount_subtotal: 2990, metadata: { pedido_id: p.id, itens: 'planner' } } } };
  const cru = JSON.stringify(ev);
  const t = Math.floor(Date.now() / 1000);
  const sig = crypto.createHmac('sha256', 'whsec_teste').update(`${t}.${cru}`).digest('hex');
  assert.equal((await req('POST', '/api/stripe/webhook', cru, { cabecalhos: { 'Stripe-Signature': `t=${t},v1=${sig}` } })).status, 200);
  assert.equal((await db.um('select status from pedidos')).status, 'pago');
  const pub = await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave });
  assert.equal(pub.json.status, 'pago');                                  // é o status que a tela Prontinho espera
  for (let i = 0; i < 40 && !emails().some((e) => e.modelo === 'entrega'); i++) await espera(50);
  const entrega = emails().find((e) => e.modelo === 'entrega');
  assert.ok(entrega); assert.deepEqual(entrega.anexos, ['plannita-planner.pdf']);
  assert.equal((await db.um("select dados from eventos where nome = 'planner_pagou'")).dados.props.valor, '0.00');
});

t2('webhook do Stripe: sessão ainda não paga (unpaid) não marca pago', async () => {
  const p = await comPrevia('ana@exemplo.com');
  const ev = { id: 'evt_unpaid', type: 'checkout.session.completed', data: { object: { payment_status: 'unpaid', metadata: { pedido_id: p.id, itens: 'planner' } } } };
  const cru = JSON.stringify(ev); const t = Math.floor(Date.now() / 1000);
  const sig = crypto.createHmac('sha256', 'whsec_teste').update(`${t}.${cru}`).digest('hex');
  assert.equal((await req('POST', '/api/stripe/webhook', cru, { cabecalhos: { 'Stripe-Signature': `t=${t},v1=${sig}` } })).status, 200);
  assert.equal((await db.um('select status from pedidos')).status, 'previa');
});

// ------------------------------------------------------------------ login por código
async function entrar(email, ip = '10.1.1.1') {
  await req('POST', '/api/entrar', { email }, { ip });
  const m = emails().filter((e) => e.modelo === 'codigo' && e.para === email).pop();
  return m && /(\d{6})/.exec(m.assunto)[1];
}

t2('login: resposta igual com ou sem conta; só quem tem conta recebe o código', async () => {
  await comPrevia('ana@exemplo.com');
  const a = await req('POST', '/api/entrar', { email: 'ana@exemplo.com' });
  const b = await req('POST', '/api/entrar', { email: 'ninguem@exemplo.com' });
  assert.equal(a.status, 200); assert.equal(b.status, 200); assert.deepEqual(a.json, b.json);
  assert.equal(emails().filter((e) => e.modelo === 'codigo').length, 1);
  assert.ok(!(await db.um("select codigo_hash from codigos_login where email = 'ana@exemplo.com'")).codigo_hash.match(/^\d{6}$/));
});

t2('login: código errado conta tentativas; 5 erradas bloqueiam; certo entra uma vez só; cookie seguro de 30 dias', async () => {
  await comPrevia('ana@exemplo.com');
  const cod = await entrar('ana@exemplo.com');
  const errado = cod === '000000' ? '111111' : '000000';
  const r1 = await req('POST', '/api/entrar/codigo', { email: 'ana@exemplo.com', codigo: errado });
  assert.equal(r1.status, 400); assert.equal(r1.json.restantes, 4); assert.match(r1.json.erro, /mais 4 tentativas/);
  const ok1 = await req('POST', '/api/entrar/codigo', { email: 'ana@exemplo.com', codigo: cod });
  assert.equal(ok1.status, 200);
  const sc = ok1.h.get('set-cookie');
  assert.match(sc, /plannita_sessao=/); assert.match(sc, /HttpOnly/); assert.match(sc, /SameSite=Lax/); assert.match(sc, /Max-Age=2592000/);
  assert.equal((await req('POST', '/api/entrar/codigo', { email: 'ana@exemplo.com', codigo: cod })).status, 400); // uso único
  const cookie = sc.split(';')[0];
  const eu = await req('GET', '/api/eu', undefined, { cookie });
  assert.equal(eu.status, 200); assert.equal(eu.json.planners.length, 1); assert.equal(eu.json.respostas.nome, 'Ana');
  // a dona logada vê a prévia sem a chave do aparelho
  assert.equal((await req('GET', `/api/pedido/${eu.json.planners[0].id}`, undefined, { cookie })).status, 200);
  await req('POST', '/api/sair', {}, { cookie });
  assert.equal((await req('GET', '/api/eu', undefined, { cookie })).status, 401);

  const cod2 = await entrar('ana@exemplo.com', '10.1.1.2');
  const errado2 = cod2 === '000000' ? '111111' : '000000';
  for (let i = 0; i < 5; i++) await req('POST', '/api/entrar/codigo', { email: 'ana@exemplo.com', codigo: errado2 });
  const bloqueado = await req('POST', '/api/entrar/codigo', { email: 'ana@exemplo.com', codigo: cod2 });
  assert.equal(bloqueado.status, 400); assert.match(bloqueado.json.erro, /Pede um novo/);
});

t2('login: código vence em 10 minutos; limites por e-mail e por IP', async () => {
  await comPrevia('ana@exemplo.com');
  const cod = await entrar('ana@exemplo.com');
  await db.q("update codigos_login set expira_em = now() - interval '1 second'");
  assert.equal((await req('POST', '/api/entrar/codigo', { email: 'ana@exemplo.com', codigo: cod })).status, 400);
  for (let i = 0; i < 4; i++) await req('POST', '/api/entrar', { email: 'ana@exemplo.com' }, { ip: `10.2.0.${i}` });
  assert.equal(emails().filter((e) => e.modelo === 'codigo').length, 3); // 3 por 15 minutos
  for (let i = 0; i < 10; i++) await req('POST', '/api/entrar', { email: `x${i}@exemplo.com` }, { ip: '10.3.3.3' });
  assert.equal((await req('POST', '/api/entrar', { email: 'y@exemplo.com' }, { ip: '10.3.3.3' })).status, 429);
});

t2('Meus planners: compra de extra de um planner já pago e "montar outro" com a conta', async () => {
  const p = await comPrevia('ana@exemplo.com');
  await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave });
  const cod = await entrar('ana@exemplo.com');
  const cookie = (await req('POST', '/api/entrar/codigo', { email: 'ana@exemplo.com', codigo: cod })).h.get('set-cookie').split(';')[0];
  const c = await req('POST', `/api/pedido/${p.id}/comprar`, { caderno: true }, { cookie });
  assert.equal(c.status, 200);
  assert.equal((await db.um('select caderno from pedidos')).caderno, true);
  assert.equal((await db.um("select dados from eventos where nome = 'planner_recompra'")).dados.props.tipo, 'caderno');
  const n = await req('POST', '/api/eu/novo', { respostas: RESP }, { cookie });
  assert.equal(n.status, 200);
  assert.equal((await db.um('select count(distinct conta_id)::int as c, count(*)::int as n from pedidos')).n, 2);
  assert.equal((await req('POST', '/api/eu/novo', { respostas: RESP })).status, 401);
});

// ------------------------------------------------------------------ guarda de dados
t2('rotina diária: apaga prévias não compradas com mais de 30 dias (com imagens), mantém as pagas; roda uma vez por dia', async () => {
  const velha = await comPrevia('ana@exemplo.com');
  const paga = await comPrevia('bia@exemplo.com');
  await req('POST', `/api/pedido/${paga.id}/comprar`, { aceite: true }, { chave: paga.chave });
  const nova = await comPrevia('cris@exemplo.com');
  await db.q("update pedidos set criado_em = now() - interval '31 days' where id = any($1)", [[velha.id, paga.id]]);
  await db.q("insert into codigos_login (email, codigo_hash, expira_em, criado_em) values ('a@b.com', '-', now(), now() - interval '3 days')");
  const rotinas = require('../lib/rotinas');
  const r = await rotinas.diaria();
  assert.equal(r.previas, 1); assert.equal(r.codigos, 1);
  const ids = (await db.q('select id from pedidos')).map((x) => x.id).sort();
  assert.deepEqual(ids, [paga.id, nova.id].sort());
  assert.equal((await db.um('select count(*)::int as n from previa_imagens where pedido_id = $1', [velha.id])).n, 0);
  assert.equal(await rotinas.diaria(), null); // já rodou hoje
});

t2('lembrete "falta pagar": 1 dia depois da prévia, uma vez, só para quem aceitou a lista', async () => {
  const sim = await novoPedido('sim@exemplo.com', { lista: true });
  const nao = await novoPedido('nao@exemplo.com');
  for (const p of [sim, nao]) {
    await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: p.ip });
    await ate(p.id, p.chave, (x) => x.status === 'previa');
  }
  await db.q("update pedidos set gerado_em = now() - interval '25 hours'");
  const rotinas = require('../lib/rotinas');
  assert.equal(await rotinas.lembrarQuemNaoPagou('http://site'), 1);
  assert.equal(await rotinas.lembrarQuemNaoPagou('http://site'), 0);
  const m = emails().filter((e) => e.modelo === 'falta-pagar');
  assert.deepEqual(m.map((e) => e.para), ['sim@exemplo.com']);
});

// ------------------------------------------------------------------ e-mails: modelos, link de acesso e descadastro
test('e-mails: os 4 modelos do Theo preenchem tudo, escapam HTML e recusam variável faltando', () => {
  const email = require('../lib/email');
  const casos = { codigo: { codigo: '123456' }, entrega: { nome: 'Ana <b>', titulo: 'Rumo à posse', link: 'https://x/acesso/abc', data: '13/12' },
    'falta-pagar': { nome: 'Ana', titulo: 'Meu ano', link: 'https://x/meus-planners', link_sair: 'https://x/sair/tok' },
    'alerta-teto': { nivel: 80, gasto: '8.00', teto: '10.00', dia: '2026-12-11' } };
  for (const [modelo, vars] of Object.entries(casos)) {
    const m = email.montar(modelo, vars);
    assert.ok(m.assunto && m.html.includes('<html') && m.texto.length > 20, modelo);
    assert.ok(!/\{\{\w+\}\}/.test(m.html + m.texto + m.assunto), `${modelo}: sobrou variável`);
  }
  const e = email.montar('entrega', casos.entrega);
  assert.ok(e.html.includes('Ana &lt;b&gt;') && !e.html.includes('Ana <b>'));
  assert.ok(email.montar('falta-pagar', casos['falta-pagar']).html.includes('https://x/sair/tok'));
  assert.throws(() => email.montar('falta-pagar', { nome: 'Ana', titulo: 'x', link: 'y' }), /link_sair/);
});

test('e-mails de serviço (código e entrega): visual da marca sem imagem, assunto direto, reply-to', () => {
  const email = require('../lib/email');
  const c = email.montar('codigo', { codigo: '123456' });
  const e = email.montar('entrega', { nome: 'Ana', titulo: 'Rumo à posse', link: 'https://x/acesso/abc', data: '13/12' });
  assert.equal(c.assunto, 'Seu código Plannita: 123456');
  assert.equal(e.assunto, 'Seu planner Plannita chegou (pedido de 13/12)');
  for (const m of [c, e]) {
    assert.ok(!/<img/i.test(m.html), 'sem imagem (logo em texto)');
    assert.ok(m.html.includes('>plannita</span>'), 'logo em texto');
    assert.ok(m.texto.length > 40, 'mantém o texto puro');
  }
  assert.ok(e.html.includes('Baixar meu planner') && !e.html.includes('href="https://plannita.com.br"'), 'só o link do planner');
  assert.ok(e.texto.includes('https://x/acesso/abc'));
  assert.equal(email.responderPara(false), process.env.EMAIL_RESPONDER_PARA || 'contato@plannita.com.br');
  assert.equal(email.responderPara(true), null, 'alerta da equipe sem reply-to');
});

async function compraComLink(emailCliente = 'ana@exemplo.com') {
  const p = await comPrevia(emailCliente);
  assert.equal((await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave })).status, 200);
  for (let i = 0; i < 40 && !emails().some((e) => e.modelo === 'entrega'); i++) await espera(50);
  const m = /\/acesso\/([A-Za-z0-9_-]+)/.exec(emails().find((e) => e.modelo === 'entrega').texto);
  return { p, token: m[1] };
}

t2('link "Baixar meu planner": entra direto uma vez; usado, vencido ou inválido vai para entrar com aviso; só o hash no banco', async () => {
  const { token } = await compraComLink();
  const l = await db.um('select token_hash, expira_em - criado_em as validade from links_acesso');
  assert.ok(!l.token_hash.includes(token));
  assert.equal(l.validade.days, 7);
  const r1 = await req('GET', `/acesso/${token}`);
  assert.equal(r1.status, 302); assert.equal(r1.h.get('location'), '/meus-planners');
  const ck = r1.h.get('set-cookie'); assert.match(ck, /plannita_sessao=.+HttpOnly/);
  const eu = await req('GET', '/api/eu', undefined, { cookie: ck.split(';')[0] });
  assert.equal(eu.status, 200);
  const r2 = await req('GET', `/acesso/${token}`);
  assert.equal(r2.status, 302); assert.equal(r2.h.get('location'), '/entrar?aviso=link'); assert.equal(r2.h.get('set-cookie'), null);
  // vencido
  const { token: t2v } = await (async () => { await db.q('truncate links_acesso'); fs.rmSync(process.env.EMAILS_DIR, { recursive: true, force: true });
    return compraComLink('bia@exemplo.com'); })();
  await db.q("update links_acesso set expira_em = now() - interval '1 minute'");
  const r3 = await req('GET', `/acesso/${t2v}`);
  assert.equal(r3.status, 302); assert.equal(r3.h.get('location'), '/entrar?aviso=vencido');
  assert.equal((await req('GET', '/acesso/nao-existe-esse-token-aqui-123')).h.get('location'), '/entrar?aviso=link');
  const pg = await req('GET', '/entrar?aviso=link');
  assert.equal(pg.status, 200);
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'public', 'entrar.js'), 'utf8'), /Esse link já foi usado\. Pede um código/);
});

t2('descadastro: link do rodapé (GET) e um clique (POST) tiram da lista; cabeçalhos List-Unsubscribe; código e entrega continuam', async () => {
  const a1 = await novoPedido('sim@exemplo.com', { lista: true });
  const a2 = await novoPedido('dois@exemplo.com', { lista: true });
  for (const p of [a1, a2]) {
    await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: p.ip });
    await ate(p.id, p.chave, (x) => x.status === 'previa');
  }
  await db.q("update pedidos set gerado_em = now() - interval '25 hours'");
  const rotinas = require('../lib/rotinas');
  assert.equal(await rotinas.lembrarQuemNaoPagou('http://site'), 2);
  const m = emails().filter((e) => e.modelo === 'falta-pagar');
  const sairDe = (para) => {
    const e = m.find((x) => x.para === para);
    assert.match(e.texto, /http:\/\/site\/sair\/\S+/);
    assert.equal(e.cabecalhos['List-Unsubscribe-Post'], 'List-Unsubscribe=One-Click');
    const link = /<(http:\/\/site\/sair\/[^>]+)>/.exec(e.cabecalhos['List-Unsubscribe'])[1];
    return link.replace('http://site', '');
  };
  // "Ver minha prévia": link de acesso que abre direto a prévia daquele pedido
  const ver = /\/acesso\/([A-Za-z0-9_-]+)/.exec(m.find((x) => x.para === 'sim@exemplo.com').texto)[1];
  const rv = await req('GET', `/acesso/${ver}`);
  assert.equal(rv.status, 302); assert.equal(rv.h.get('location'), `/montar?pedido=${a1.id}`);
  const g = await req('GET', sairDe('sim@exemplo.com'));
  assert.equal(g.status, 200); assert.match(g.bytes.toString(), /Pronto, você saiu da lista/);
  const p = await req('POST', sairDe('dois@exemplo.com'), 'List-Unsubscribe=One-Click', { cabecalhos: { 'Content-Type': 'application/x-www-form-urlencoded' } });
  assert.equal(p.status, 200);
  assert.deepEqual((await db.q('select email, lista, saiu_da_lista_em is not null as saiu from contas order by email')),
    [{ email: 'dois@exemplo.com', lista: false, saiu: true }, { email: 'sim@exemplo.com', lista: false, saiu: true }]);
  assert.equal((await req('POST', sairDe('dois@exemplo.com'))).status, 200);          // de novo: continua 200
  const falso = await req('GET', '/sair/abc.def');
  assert.equal(falso.status, 200); assert.match(falso.bytes.toString(), /Não achamos esse link/);
  assert.ok(!/[\[\]]/.test(g.bytes.toString()));                                      // página pública sem colchetes
  // quem saiu não recebe mais "falta pagar", mas o código de acesso continua chegando
  await db.q('update pedidos set lembrete_em = null');
  assert.equal(await rotinas.lembrarQuemNaoPagou('http://site'), 0);
  assert.equal((await req('POST', '/api/entrar', { email: 'sim@exemplo.com' }, { ip: '10.9.9.9' })).status, 200);
  assert.ok(emails().some((e) => e.modelo === 'codigo' && e.para === 'sim@exemplo.com'));
});

// ------------------------------------------------------------------ Meta: Lead = prévia gerada, uma vez por pedido
t2('meta: Lead sai quando a prévia fica pronta (uma vez, id lead_<pedido>), não no e-mail', async () => {
  const meta = require('../lib/meta'); const orig = meta.enviar; const vistos = [];
  meta.enviar = async (nome, d) => { vistos.push([nome, d.eventId]); return 'desligado'; };
  try {
    const p = await novoPedido('lead@exemplo.com');
    assert.deepEqual(vistos, []);                                   // só o e-mail: nada
    const g = await req('POST', `/api/pedido/${p.id}/gerar`, {}, { chave: p.chave, ip: p.ip });
    assert.equal(g.status, 200, JSON.stringify(g.json));
    await ate(p.id, p.chave, (x) => { if (x.status === 'falhou') throw new Error(JSON.stringify(x)); return x.status === 'previa'; });
    assert.deepEqual(vistos, [['Lead', `lead_${p.id}`]]);
    receitaAjuste = null;
    await req('POST', `/api/pedido/${p.id}/ajuste`, { texto: 'quero tons de azul' }, { chave: p.chave });
    await ate(p.id, p.chave, (x) => x.status === 'previa' && x.ajustes_restantes === 2);
    await espera(300);
    assert.equal(vistos.filter((v) => v[0] === 'Lead').length, 1);  // ajuste não repete o Lead
  } finally { meta.enviar = orig; }
});

// ------------------------------------------------------------------ Marco Civil: registros de acesso por 6 meses
t2('registros de acesso: IP, data e hora de páginas e ações; rotina apaga após 6 meses e anonimiza IP de pedido pago', async () => {
  assert.equal((await req('GET', '/montar', undefined, { ip: '203.0.113.7' })).status, 200);
  const p = await comPrevia('ana@exemplo.com');
  assert.equal((await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true }, { chave: p.chave, ip: '203.0.113.9' })).status, 200);
  await req('GET', '/ds/tokens.css');                       // arquivo estático: não registra
  await req('GET', `/api/pedido/${p.id}`, undefined, { chave: p.chave }); // consulta de status: não registra
  await espera(150);
  const rs = await db.q('select ip, ip_hash, acao, caminho, status, conta_id, pedido_id, momento from registros_acesso order by id');
  const seg = require('../lib/seguranca');
  assert.ok(rs.length && rs.every((r) => r.ip === null && /^[0-9a-f]{32}$/.test(r.ip_hash)), 'IP só em hash');
  const acoes = rs.map((r) => r.acao);
  for (const a of ['acesso', 'pedido', 'previa', 'compra']) assert.ok(acoes.includes(a), `faltou ${a}: ${acoes}`);
  assert.ok(!acoes.includes(undefined) && rs.every((r) => r.momento instanceof Date));
  assert.equal(rs.find((r) => r.acao === 'acesso').ip_hash, seg.hashDeIp('203.0.113.7'));   // ordem judicial: hash do IP informado
  const compra = rs.find((r) => r.acao === 'compra');
  assert.equal(compra.ip_hash, seg.hashDeIp('203.0.113.9')); assert.equal(compra.pedido_id, p.id); assert.ok(compra.conta_id);
  assert.ok(rs.every((r) => !r.caminho.includes('?')));
  // tudo "envelhece" 7 meses: a rotina apaga os registros e o IP (hash) do pedido pago
  await db.q("update registros_acesso set momento = now() - interval '7 months'");
  await db.q("insert into registros_acesso (ip, acao, metodo, caminho) values ('::ffff:198.51.100.1', 'acesso', 'GET', '/')"); // recente e antigo (IP em claro, de antes da 005): fica, convertido
  await db.q("update pedidos set criado_em = now() - interval '7 months'");
  const r = await require('../lib/acessos').limpar();
  assert.equal(r.ips_pedidos, 1);
  assert.equal(r.ips_convertidos, 1);
  assert.deepEqual(await db.q('select ip, ip_hash from registros_acesso'), [{ ip: null, ip_hash: seg.hashDeIp('198.51.100.1') }]);
  const ped = await db.um('select ip_hash, visitor_id, status from pedidos');
  assert.deepEqual(ped, { ip_hash: null, visitor_id: null, status: 'pago' });
  // a rotina diária chama a limpeza
  assert.ok('registros' in await require('../lib/rotinas').limpar());
});

// ------------------------------------------------------------------ eventos, páginas e voz
t2('eventos v2: lista branca de propriedades; nunca e-mail, nome ou texto', async () => {
  const eventos = require('../lib/eventos');
  eventos.gravar('planner_ajuste_pedido', { nicho: 'pet', props: { n_ajuste: 2, email: 'a@b.com', nome: 'Ana', texto: 'meu gato', valor: 9 } });
  await espera(50);
  const ev = await db.um("select dados from eventos where nome = 'planner_ajuste_pedido'");
  assert.deepEqual(ev.dados.props, { n_ajuste: '2' });
  assert.equal((await req('POST', '/api/events', { name: 'planner_figurinhas_marcado', props: { tipo: 'sim' } })).status, 200);
  assert.equal((await req('POST', '/api/events', { name: 'planner_previa_gerada' })).status, 400); // só o servidor grava
  const p = await comPrevia('ana@exemplo.com');
  void p;
  const tudo = JSON.stringify(await db.q('select * from eventos'));
  assert.ok(!tudo.includes('ana@exemplo.com')); assert.ok(!tudo.includes('Amo girassol'));
});

t2('página inicial v4: preço de lib/precos.js, links reais, medição de antes, sem colchetes; fluxo antigo leva ao novo', async () => {
  const h = (await req('GET', '/')).bytes.toString();
  assert.match(h, /com a <em>sua cara<\/em>/); assert.match(h, /R\$ 29,90/);
  assert.ok(!/prévia visual|desativad|<dialog/i.test(h), 'a faixa/diálogo do estudo saiu');
  assert.match(h, /Exemplo ilustrativo com personagem fictícia/);
  // os dois "Criar meu planner" levam ao fluxo de hoje, com o mesmo IniciouPlanner e o mesmo planner_quero_clique
  assert.equal((h.match(/<a class="cta" href="\/montar" data-onde="(hero|preco)" data-meta="IniciouPlanner">/g) || []).length, 2);
  for (const l of ['href="/meus-planners"', 'href="/termos"', 'href="/privacidade"', 'data-abrir-cookies', 'src="/comum.js"', 'src="/home/home.js?v=']) assert.ok(h.includes(l), l);
  assert.match(h, /rel="preload" as="image" href="\/home\/semana-julia-440\.webp"/);
  assert.ok(!/base64/.test(h), 'nada embutido em base64');
  const js = (await req('GET', '/home/home.js')).bytes.toString();
  assert.deepEqual([...new Set(js.match(/planner_[a-z_]+/g))].sort(), ['planner_preco_visto', 'planner_quero_clique', 'planner_visita']);
  for (const im of ['/home/semana-julia-440.webp', '/home/capa-julia-560.webp', '/home/ex-julia-leitura-1.webp', '/home/nota-julia.webp']) {
    assert.equal((await req('GET', im)).status, 200, im);
  }
  assert.ok(!/\[[^\]]*\]/.test(h.replace(/<script[\s\S]*?<\/script>/g, '')));
  const r = await req('GET', '/comecar?nicho=pet&utm_source=meta');
  assert.equal(r.status, 302); assert.equal(r.h.get('location'), '/montar?nicho=pet&utm_source=meta');
  for (const pg of ['/montar', '/prontinho', '/entrar', '/meus-planners']) {
    const x = (await req('GET', pg)).bytes.toString();
    assert.ok(!/\[[^\]]*\]/.test(x.replace(/<script[\s\S]*?<\/script>/g, '')), pg);
  }
  assert.equal(require('../lib/precos').figurinhas.centavos, 1990);
});

t2('voz: sem chave da OpenAI fica desligada; formato estranho recusado; nada de áudio salvo', async () => {
  assert.equal((await req('POST', '/api/voz', 'x', { cabecalhos: { 'Content-Type': 'audio/webm' } })).status, 503);
  const voz = require('../lib/voz');
  await assert.rejects(voz.transcrever(Buffer.from('x'), 'video/mp4'), /formato/);
  assert.equal((await db.um('select count(*)::int as n from registros')).n, 0);
});

// ------------------------------------------------------------------ rodada final: "Do que você gosta?"
t2('gostos da tela do visual: vão nas respostas pra IA; o que não é da lista é ignorado', async () => {
  const p = await novoPedido('gostos@exemplo.com');
  chamadas.length = 0;
  const g = await req('POST', `/api/pedido/${p.id}/gerar`, { gostos: ['flores', 'cafe', 'flores', 'carros', 42] }, { chave: p.chave, ip: '10.9.9.9' });
  assert.ok(g.status < 300, `status ${g.status}`);
  await ate(p.id, p.chave, (x) => x.status === 'previa');
  assert.deepEqual(chamadas.find((c) => c.rota === '/receita').corpo.respostas.gostos, ['flores', 'cafe']);
});

t2('gostos novos (13 a 35+): minimalista, música, esportes... passam; o resto continua ignorado', async () => {
  const p = await novoPedido('gostos2@exemplo.com');
  chamadas.length = 0;
  const g = await req('POST', `/api/pedido/${p.id}/gerar`, { gostos: ['minimalista', 'musica', 'academia', 'lacos', 'unicornio'] }, { chave: p.chave, ip: '10.9.9.8' });
  assert.ok(g.status < 300, `status ${g.status}`);
  await ate(p.id, p.chave, (x) => x.status === 'previa');
  assert.deepEqual(chamadas.find((c) => c.rota === '/receita').corpo.respostas.gostos, ['minimalista', 'musica', 'academia', 'lacos']);
});

t2('caderno: o tipo de folha escolhido na compra vai pro gerador; folha estranha fica no padrão', async () => {
  const pedidos = require('../lib/pedidos');
  assert.equal(pedidos.comFolha({ extras: {} }, 'xadrez').extras.caderno, undefined);
  assert.equal(pedidos.comFolha({ extras: { caderno: { materias: ['A'] } } }, 'pontilhada').extras.caderno.estilo, 'pontilhada');
  const p = await comPrevia('caderno@exemplo.com');
  const c = await req('POST', `/api/pedido/${p.id}/comprar`, { aceite: true, caderno: true, caderno_folha: 'quadriculada' }, { chave: p.chave });
  assert.equal(c.status, 200);
  chamadas.length = 0;
  assert.equal((await req('GET', `/api/pedido/${p.id}/baixar/caderno`, undefined, { chave: p.chave })).status, 200);
  const g = chamadas.filter((x) => x.rota === '/gerar' && x.corpo.produto === 'caderno').pop();
  assert.equal(g.corpo.receita.extras.caderno.estilo, 'quadriculada');
});

// ------------------------------------------------------------------ recusa da medição de anúncios (Política, seção 6)
t2('recusar medição: o pedido nasce com sem_medicao e o cookie é lido pelo servidor', async () => {
  const meta = require('../lib/meta');
  assert.equal(meta.recusou({ headers: { cookie: 'a=1; plannita_medicao=recusada' } }), true);
  assert.equal(meta.recusou({ headers: { cookie: 'plannita_medicao=aceita' } }), false);
  assert.equal(meta.recusou({ headers: {} }), false);
  const r = await req('POST', '/api/pedido', { email: 'recusou@exemplo.com', aceite: true, respostas: RESP }, { ip: '10.7.7.7', cookie: 'plannita_medicao=recusada' });
  assert.equal(r.status, 200);
  assert.equal((await db.um('select sem_medicao from pedidos where id = $1', [r.json.id])).sem_medicao, true);
  const s = await novoPedido('aceitou@exemplo.com');
  assert.equal((await db.um('select sem_medicao from pedidos where id = $1', [s.id])).sem_medicao, false);
});

// ------------------------------------------------------------------ protótipo: páginas de dentro do planner dela na prévia
t2('páginas dela na prévia: desligadas nada muda; ligadas vêm com a imagem; no planner padrão não aparecem', async () => {
  const pedidos = () => chamadas.filter((c) => c.rota === '/gerar' && c.corpo.produto === 'planner');
  const ordens = async (id) => (await db.q('select ordem from previa_imagens where pedido_id = $1 and ordem < 100 order by ordem', [id])).map((x) => x.ordem);
  const antes = process.env.PREVIA_PAGINAS_DELA; delete process.env.PREVIA_PAGINAS_DELA;
  chamadas.length = 0;
  const a = await comPrevia('semdela@exemplo.com');
  assert.ok(!('paginas_dela' in pedidos()[0].corpo)); assert.deepEqual(await ordens(a.id), [0, 1]);
  process.env.PREVIA_PAGINAS_DELA = 'true';
  try {
    const b = await comPrevia('comdela@exemplo.com');
    assert.equal(pedidos()[1].corpo.paginas_dela, true); assert.deepEqual(await ordens(b.id), [0, 1, 10, 15]);
    const r = (await req('GET', `/api/pedido/${b.id}`, undefined, { chave: b.chave })).json;
    assert.equal(r.paginas_dela, true); assert.equal(r.n_imagens, 2); assert.deepEqual(r.secoes, [{ rotulo: 'Ano', paginas: 1, previa: 0 }]);
    assert.equal((await req('GET', `/api/pedido/${b.id}/previa/15.png?chave=${encodeURIComponent(b.chave)}`)).status, 200);
    assert.equal((await req('GET', `/api/pedido/${b.id}/previa/15.png?chave=outra`)).status, 404);
    await db.q("update pedidos set origem = 'plano_b' where id = $1", [b.id]);
    await req('POST', `/api/pedido/${b.id}/fonte`, { fonte: 'casinha' }, { chave: b.chave });
    await ate(b.id, b.chave, (x) => x.status === 'previa');
    assert.ok(!('paginas_dela' in pedidos()[2].corpo)); assert.deepEqual(await ordens(b.id), [0, 1]);
    for (falhaDela of ['erro', 'cai']) {                                                            // as páginas falharam: o MESMO planner, com a prévia de hoje
      const f = await comPrevia(`falha-${falhaDela}@exemplo.com`); const x = (await req('GET', `/api/pedido/${f.id}`, undefined, { chave: f.chave })).json;
      assert.equal(x.status, 'previa'); assert.equal(x.titulo, 'Rumo à posse'); assert.equal(x.erro, null); assert.deepEqual(x.secoes, [{ rotulo: 'Ano', paginas: 1 }]);
      assert.deepEqual(await ordens(f.id), [0, 1]); assert.equal((await db.um('select origem from pedidos where id = $1', [f.id])).origem, 'ia');
    }
    falhaDela = false;
    const exs = async () => (await req('GET', `/api/pedido/${b.id}`, undefined, { chave: b.chave })).json.exemplos;      // dois temas: o principal primeiro
    await db.q(`update pedidos set receita = jsonb_set(receita::jsonb, '{nichos_exemplo}', '["empreendedora","estudante"]'), respostas = jsonb_set(respostas::jsonb, '{nichos}', '["faculdade"]') where id = $1`, [b.id]);
    assert.deepEqual(await exs(), ['estudante', 'empreendedora']);
    process.env.PREVIA_PAGINAS_DELA = 'false'; assert.deepEqual(await exs(), ['empreendedora', 'estudante']); process.env.PREVIA_PAGINAS_DELA = 'true';
    const c = await comPrevia('desliga@exemplo.com');
    process.env.PREVIA_PAGINAS_DELA = 'false';                                  // desligou depois: some na hora, sem refazer a prévia
    assert.ok(!('paginas_dela' in (await req('GET', `/api/pedido/${c.id}`, undefined, { chave: c.chave })).json));
    assert.deepEqual((await req('GET', `/api/pedido/${c.id}`, undefined, { chave: c.chave })).json.secoes, [{ rotulo: 'Ano', paginas: 1 }]);
  } finally { falhaDela = false; if (antes === undefined) delete process.env.PREVIA_PAGINAS_DELA; else process.env.PREVIA_PAGINAS_DELA = antes; }
});

test('IP do cliente: usa X-Real-IP da borda do Railway, não o IP do proxy', () => {
  const seg = require('../lib/seguranca');
  const fake = (h, ip) => ({ get: (k) => h[k.toLowerCase()], ip, socket: {} });
  assert.strictEqual(seg.ipCliente(fake({ 'x-real-ip': '200.1.2.3' }, '10.0.0.1')), '200.1.2.3');
  assert.strictEqual(seg.ipCliente(fake({}, '::ffff:189.5.6.7')), '189.5.6.7');
  // duas pessoas atrás do mesmo proxy não dividem o limite de prévias
  assert.notStrictEqual(seg.ipHash(fake({ 'x-real-ip': '200.1.2.3' }, '10.0.0.1')), seg.ipHash(fake({ 'x-real-ip': '177.9.9.9' }, '10.0.0.1')));
});
