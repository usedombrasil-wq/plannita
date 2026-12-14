// Login de Meus planners por código no e-mail: 6 dígitos, 10 minutos, uso único, até 5 tentativas.
// Limites de envio por e-mail e por IP. Resposta igual para e-mail com ou sem conta.
// Sessão: cookie httpOnly, secure, sameSite=lax, 30 dias; no banco só o hash do token.
const crypto = require('crypto');
const db = require('./db');
const email = require('./email');
const eventos = require('./eventos');
const seg = require('./seguranca');

const COOKIE = 'plannita_sessao';
const DIAS_SESSAO = 30;
const MINUTOS_CODIGO = 10;
const MAX_TENTATIVAS = 5;
const LIMITES = {
  email15min: 3,   // códigos pedidos para o mesmo e-mail em 15 minutos
  emailDia: 10,    // ... em 24 horas
  ipHora: 10,      // pedidos de código do mesmo IP em 1 hora
};

const hashCodigo = (e, c) => seg.hmac(`codigo:${e}:${c}`);
const hashToken = (t) => seg.hmac(`sessao:${t}`);

function lerCookie(req, nome) {
  const m = new RegExp(`(?:^|;\\s*)${nome}=([^;]+)`).exec(req.headers.cookie || '');
  return m ? decodeURIComponent(m[1]) : null;
}

function opcoesCookie(req, maxAge) {
  const seguro = req.secure || process.env.AMBIENTE === 'producao';
  return [`Path=/`, 'HttpOnly', 'SameSite=Lax', seguro ? 'Secure' : null, `Max-Age=${maxAge}`].filter(Boolean).join('; ');
}

// -> { ok: true } sempre que o e-mail for válido (com ou sem conta); { erro, status: 429 } se o IP passar do limite
// ipHashDado: a Plannita Fé (ponte-fe.js) manda o hash do IP de quem pediu; no site, vem da requisição
async function pedirCodigo(emailBruto, req, ipHashDado = null) {
  const e = seg.normalizarEmail(emailBruto);
  if (!seg.emailValido(e)) return { erro: 'Confere o e-mail? Parece que faltou alguma coisa.', status: 400 };
  const ip = ipHashDado || seg.ipHash(req);
  const porIp = await db.um("select count(*)::int as n from codigos_login where ip_hash = $1 and criado_em > now() - interval '1 hour'", [ip]);
  if (porIp.n >= LIMITES.ipHora) {
    eventos.gravar('planner_limite_pessoa', { props: { tipo: 'codigo_ip' } });
    return { erro: 'Muitos pedidos de código seguidos. Tenta de novo daqui a pouco.', status: 429 };
  }
  const porEmail = await db.um(`select count(*) filter (where criado_em > now() - interval '15 minutes')::int as curto,
    count(*)::int as dia from codigos_login where email = $1 and criado_em > now() - interval '24 hours'`, [e]);
  const conta = await db.um('select id from contas where email = $1', [e]);
  const passou = porEmail.curto >= LIMITES.email15min || porEmail.dia >= LIMITES.emailDia;
  // grava o pedido sempre (com ou sem conta), para os limites valerem igual para todo e-mail
  const codigo = String(crypto.randomInt(0, 1000000)).padStart(6, '0');
  const vale = conta && !passou;
  await db.q(`insert into codigos_login (email, codigo_hash, ip_hash, expira_em)
    values ($1, $2, $3, now() + interval '${MINUTOS_CODIGO} minutes')`, [e, vale ? hashCodigo(e, codigo) : '-', ip]);
  if (passou) eventos.gravar('planner_limite_pessoa', { props: { tipo: 'codigo_email' } });
  if (vale) {
    await email.enviar(e, 'codigo', { codigo });
    eventos.gravar('planner_login_codigo', { props: { tipo: 'enviado' } });
  }
  return { ok: true };
}

// -> { conta, token } ou { erro, restantes }
// sessao: false = só confere (a Plannita Fé cria a sessão dela)
async function verificarCodigo(emailBruto, codigoBruto, { sessao = true } = {}) {
  const e = seg.normalizarEmail(emailBruto);
  const codigo = String(codigoBruto ?? '').replace(/\D/g, '');
  const linha = await db.um(`select id, codigo_hash, tentativas from codigos_login
    where email = $1 and usado_em is null and expira_em > now() and codigo_hash <> '-' order by criado_em desc limit 1`, [e]);
  if (!linha) return { erro: 'Esse código expirou ou já foi usado. Pede um novo.', restantes: 0 };
  if (linha.tentativas >= MAX_TENTATIVAS) return { erro: 'Muitas tentativas com esse código. Pede um novo.', restantes: 0 };
  if (codigo.length !== 6 || !seg.iguais(linha.codigo_hash, hashCodigo(e, codigo))) {
    const t = await db.um('update codigos_login set tentativas = tentativas + 1 where id = $1 returning tentativas', [linha.id]);
    const restantes = Math.max(0, MAX_TENTATIVAS - t.tentativas);
    return { erro: restantes ? `Esse código não confere. Você tem mais ${restantes} ${restantes === 1 ? 'tentativa' : 'tentativas'}.`
      : 'Muitas tentativas com esse código. Pede um novo.', restantes };
  }
  // uso único: só um pedido consegue marcar como usado
  const usado = await db.um('update codigos_login set usado_em = now() where id = $1 and usado_em is null returning id', [linha.id]);
  if (!usado) return { erro: 'Esse código já foi usado. Pede um novo.', restantes: 0 };
  const conta = await db.um('update contas set ultimo_login = now() where email = $1 returning id, email', [e]);
  const token = sessao ? await criarSessao(conta.id) : null;
  eventos.gravar('planner_login_ok', sessao ? {} : { props: { tipo: 'fe' } });
  return { conta, token };
}

// sessão nova de 30 dias para a conta; devolve o token (vai só no cookie)
async function criarSessao(contaId) {
  const token = seg.token();
  await db.q(`insert into sessoes (token_hash, conta_id, expira_em) values ($1, $2, now() + interval '${DIAS_SESSAO} days')`,
    [hashToken(token), contaId]);
  return token;
}

function definirCookie(req, res, token) {
  res.setHeader('Set-Cookie', `${COOKIE}=${encodeURIComponent(token)}; ${opcoesCookie(req, DIAS_SESSAO * 86400)}`);
}

async function sair(req, res) {
  const t = lerCookie(req, COOKIE);
  if (t && db.ativo()) await db.q('delete from sessoes where token_hash = $1', [hashToken(t)]);
  res.setHeader('Set-Cookie', `${COOKIE}=; ${opcoesCookie(req, 0)}`);
}

// conta da sessão ({id, email}) ou null
async function contaDaSessao(req) {
  const t = lerCookie(req, COOKIE);
  if (!t || !db.ativo()) return null;
  const c = await db.um(`select c.id, c.email from sessoes s join contas c on c.id = s.conta_id
    where s.token_hash = $1 and s.expira_em > now()`, [hashToken(t)]);
  if (c) req._contaId = c.id; // para o registro de acesso
  return c;
}

module.exports = { pedirCodigo, verificarCodigo, criarSessao, definirCookie, sair, contaDaSessao, COOKIE, LIMITES, MAX_TENTATIVAS };
