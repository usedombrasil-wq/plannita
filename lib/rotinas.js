// Rotina diária: apaga prévias não compradas com mais de 30 dias (respostas, receita e imagens), códigos e sessões
// vencidos, registros de acesso com mais de 6 meses, e manda o "falta pagar" (1 dia depois da prévia, só para quem aceitou a lista). Roda sozinha uma vez por
// dia (o site confere de hora em hora) e também com `npm run rotinas`.
const db = require('./db');
const email = require('./email');
const links = require('./links');
const acessos = require('./acessos');
const { hojeBR, inicioDoDiaBR } = require('./datas');

const DIAS_PREVIA = 30;

async function limpar() {
  const previas = await db.q(`delete from pedidos where status <> 'pago' and criado_em < now() - interval '${DIAS_PREVIA} days' returning id`);
  const codigos = await db.q("delete from codigos_login where criado_em < now() - interval '2 days' returning id");
  const sessoes = await db.q('delete from sessoes where expira_em < now() returning token_hash');
  const marco = await acessos.limpar(); // registros de acesso e IP de pedidos pagos: 6 meses
  return { previas: previas.length, codigos: codigos.length, sessoes: sessoes.length, ...marco };
}

async function lembrarQuemNaoPagou(base) {
  const ps = await db.q(`select p.id, p.titulo, p.respostas, c.email, c.id as conta_id from pedidos p join contas c on c.id = p.conta_id
    where p.status = 'previa' and c.lista and p.lembrete_em is null
      and p.gerado_em < now() - interval '1 day' and p.gerado_em > now() - interval '${DIAS_PREVIA - 2} days'
      and not exists (select 1 from pedidos x where x.conta_id = p.conta_id and x.status = 'pago' and x.pago_em > p.gerado_em)
    limit 200`);
  let n = 0;
  for (const p of ps) {
    const marcado = await db.um('update pedidos set lembrete_em = now() where id = $1 and lembrete_em is null returning id', [p.id]);
    if (!marcado) continue;
    const raiz = base || process.env.BASE_URL || '';
    const linkSair = `${raiz}/sair/${links.tokenSair(p.conta_id)}`;
    await email.enviar(p.email, 'falta-pagar', { nome: p.respostas.nome || 'oi', titulo: p.titulo || 'seu planner',
      link: `${raiz}/acesso/${await links.criarAcesso(p.conta_id, p.id)}`, link_sair: linkSair }, { cabecalhos: links.cabecalhosSair(linkSair) })
      .catch((e) => console.error('falta pagar:', e.message));
    n++;
  }
  return n;
}

// roda se ainda não rodou hoje (Brasília). Duas instâncias ao mesmo tempo: só uma ganha a vez.
async function diaria({ forcar = false, base } = {}) {
  if (!db.ativo()) return null;
  const hoje = inicioDoDiaBR();
  const vez = forcar
    ? await db.um("insert into rotinas (nome, ultima_vez) values ('diaria', now()) on conflict (nome) do update set ultima_vez = now() returning nome")
    : await db.um(`insert into rotinas (nome, ultima_vez) values ('diaria', now())
      on conflict (nome) do update set ultima_vez = now() where rotinas.ultima_vez < $1 returning nome`, [hoje]);
  if (!vez) return null;
  const r = await limpar();
  r.lembretes = await lembrarQuemNaoPagou(base);
  console.log(`rotina diária ${hojeBR()}: ${JSON.stringify(r)}`);
  return r;
}

function agendar() {
  if (!db.ativo() || process.env.ROTINAS_DESLIGADAS === 'true') return null;
  const rodar = () => diaria().catch((e) => console.error('rotina diária:', e.message));
  setTimeout(rodar, 30000).unref();
  return setInterval(rodar, 60 * 60 * 1000).unref();
}

if (require.main === module) {
  diaria({ forcar: true }).then((r) => { console.log(r); return db.fechar(); }).catch((e) => { console.error(e.message); process.exit(1); });
}

module.exports = { limpar, lembrarQuemNaoPagou, diaria, agendar, DIAS_PREVIA };
