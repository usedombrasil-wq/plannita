// Registros de acesso (Marco Civil, art. 15): guarda o hash do IP (nunca o IP em claro), data e hora de cada acesso e
// ação relevante por 6 meses.
// Grava depois da resposta (não atrasa a página) e nunca derruba a requisição se o banco falhar.
const db = require('./db');

const MESES = 6;

// [método, padrão do caminho, ação]. O id do pedido, quando há, é o 1º grupo.
const ACOES = [
  ['POST', /^\/api\/pedido$/, 'pedido'],
  ['POST', /^\/api\/pedido\/([0-9a-f-]{36})\/gerar$/, 'previa'],
  ['POST', /^\/api\/pedido\/([0-9a-f-]{36})\/ajuste$/, 'ajuste'],
  ['POST', /^\/api\/pedido\/([0-9a-f-]{36})\/fonte$/, 'fonte'],
  ['POST', /^\/api\/pedido\/([0-9a-f-]{36})\/comprar$/, 'compra'],
  ['GET', /^\/api\/pedido\/([0-9a-f-]{36})\/baixar\/\w+$/, 'download'],
  ['POST', /^\/api\/entrar$/, 'pedir_codigo'],
  ['POST', /^\/api\/entrar\/codigo$/, 'login'],
  ['GET', /^\/acesso\/[^/]+$/, 'login_link'],
  ['POST', /^\/api\/sair$/, 'logout'],
  ['POST', /^\/api\/voz$/, 'voz'],
  ['GET', /^\/sair(\/[^/]+)?$/, 'saiu_lista'],
  ['POST', /^\/sair\/[^/]+$/, 'saiu_lista'],
  ['POST', /^\/api\/eu\/novo$/, 'novo_planner'],
  ['POST', /^\/api\/stripe\/webhook$/, null],   // IP do Stripe, não da cliente: não registra
];
const PAGINAS = new Set(['/', '/montar', '/prontinho', '/entrar', '/meus-planners', '/privacidade', '/termos', '/comecar', '/previa', '/checkout']);

function classificar(metodo, caminho) {
  for (const [m, re, acao] of ACOES) {
    if (m !== metodo) continue;
    const x = re.exec(caminho);
    if (x) return acao ? { acao, pedido: x[1] && x[1].length === 36 ? x[1] : null } : null;
  }
  if (metodo === 'GET' && PAGINAS.has(caminho)) return { acao: 'acesso', pedido: null };
  return null;
}

function middleware(req, res, next) {
  if (!db.ativo()) return next();
  const c = classificar(req.method, req.path);
  if (!c) return next();
  res.on('finish', () => {
    const seg = require('./seguranca');
    if (!seg.ipCliente(req)) return;
    const conta = req._contaId || null;
    db.q(`insert into registros_acesso (ip_hash, acao, metodo, caminho, status, conta_id, pedido_id)
      values ($1, $2, $3, $4, $5, coalesce($6::uuid, (select conta_id from pedidos where id = $7::uuid)), $7::uuid)`, [seg.ipHash(req), c.acao, req.method, req.path.slice(0, 200), res.statusCode, conta, c.pedido])
      .catch((e) => console.error('registro de acesso:', e.message));
  });
  next();
}

// registros antigos, de antes da migração 005: troca o IP em claro pelo hash, em lotes
async function converterAntigos(lote = 2000) {
  const seg = require('./seguranca');
  let total = 0;
  for (;;) {
    const rs = await db.q('select id, host(ip) as ip from registros_acesso where ip is not null limit $1', [lote]);
    if (!rs.length) return total;
    for (const x of rs) await db.q('update registros_acesso set ip_hash = $2, ip = null where id = $1', [x.id, seg.hashDeIp(x.ip)]);
    total += rs.length;
  }
}

// rotina diária: apaga registros com mais de 6 meses e o hash de IP dos pedidos pagos há mais de 6 meses
async function limpar() {
  const convertidos = await converterAntigos();
  const r = await db.q(`delete from registros_acesso where momento < now() - interval '${MESES} months' returning id`);
  const p = await db.q(`update pedidos set ip_hash = null, visitor_id = null
    where status = 'pago' and ip_hash is not null and criado_em < now() - interval '${MESES} months' returning id`);
  return { registros: r.length, ips_pedidos: p.length, ips_convertidos: convertidos };
}

module.exports = { middleware, limpar, converterAntigos, classificar, MESES };
