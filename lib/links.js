// Links dos e-mails.
// - Acesso (botão "Baixar meu planner" da entrega e "Ver minha prévia" do falta pagar): token aleatório, uso único, vence em 7 dias, entra direto em
//   Meus planners criando a mesma sessão do login por código. No banco fica só o hash; o token nunca vai para log.
// - Sair da lista (rodapé do "falta pagar" e List-Unsubscribe): token assinado com o segredo do site, não vence,
//   um clique tira da lista. Quem sai continua recebendo código e entrega (e-mails de serviço).
const db = require('./db');
const seg = require('./seguranca');
const auth = require('./auth');
const eventos = require('./eventos');

const DIAS_ACESSO = 7;
const hashAcesso = (t) => seg.hmac(`acesso:${t}`);

async function criarAcesso(contaId, pedidoId = null) {
  const token = seg.token();
  await db.q(`insert into links_acesso (token_hash, conta_id, pedido_id, expira_em) values ($1, $2, $3, now() + interval '${DIAS_ACESSO} days')`,
    [hashAcesso(token), contaId, pedidoId]);
  return token;
}

// -> { token de sessão } ou { motivo: 'usado' | 'vencido' | 'invalido' }
async function usarAcesso(token) {
  const t = String(token || '');
  if (!/^[A-Za-z0-9_-]{20,100}$/.test(t)) return { motivo: 'invalido' };
  const h = hashAcesso(t);
  // uso único: só um clique consegue marcar como usado
  const ok = await db.um(`update links_acesso set usado_em = now() where token_hash = $1 and usado_em is null and expira_em > now()
    returning conta_id, pedido_id`, [h]);
  if (!ok) {
    const l = await db.um('select usado_em, expira_em < now() as vencido from links_acesso where token_hash = $1', [h]);
    return { motivo: !l ? 'invalido' : l.usado_em ? 'usado' : 'vencido' };
  }
  await db.q('update contas set ultimo_login = now() where id = $1', [ok.conta_id]);
  const sessao = await auth.criarSessao(ok.conta_id);
  eventos.gravar('planner_login_ok', { props: { tipo: 'link' } });
  // pedido ainda não pago (e-mail "falta pagar"): abre direto a prévia dele
  const p = ok.pedido_id ? await db.um("select id from pedidos where id = $1 and status = 'previa'", [ok.pedido_id]) : null;
  return { sessao, contaId: ok.conta_id, destino: p ? `/montar?pedido=${p.id}` : '/meus-planners' };
}

const assinaturaSair = (contaId) => seg.hmac(`sair:${contaId}`).slice(0, 32);
const tokenSair = (contaId) => `${Buffer.from(String(contaId)).toString('base64url')}.${assinaturaSair(contaId)}`;

// tira da lista; devolve true se o token é válido (mesmo que já estivesse fora)
async function sairDaLista(token) {
  const [a, b] = String(token || '').split('.');
  if (!a || !b) return false;
  let contaId;
  try { contaId = Buffer.from(a, 'base64url').toString(); } catch { return false; }
  if (!/^[0-9a-f-]{36}$/.test(contaId) || !seg.iguais(b, assinaturaSair(contaId))) return false;
  // sem evento novo de métrica (nomes fixos): a data fica em contas.saiu_da_lista_em
  await db.q('update contas set lista = false, saiu_da_lista_em = now() where id = $1 and lista', [contaId]);
  return true;
}

function cabecalhosSair(link) {
  return { 'List-Unsubscribe': `<${link}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' };
}

module.exports = { criarAcesso, usarAcesso, tokenSair, sairDaLista, cabecalhosSair, DIAS_ACESSO };
