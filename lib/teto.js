// Teto diário de IA (IA_TETO_DIARIO_USD, padrão 20): Anthropic + OpenAI, inclusive enfeites.
// Alertas por e-mail em 50, 80 e 100% (um de cada por dia). Ao bater: prévias novas usam o planner padrão,
// voz e enfeite desenhado ficam desligados. Pedidos pagos não usam IA, então não são afetados.
// Volta à meia-noite de Brasília (o "dia" do gasto é a data em Brasília).
const db = require('./db');
const email = require('./email');
const eventos = require('./eventos');
const { hojeBR, mesBR } = require('./datas');

const NIVEIS = [50, 80, 100];

function teto() { const v = Number(process.env.IA_TETO_DIARIO_USD); return Number.isFinite(v) && v > 0 ? v : 20; }

async function gastoDoDia(dia = hojeBR()) {
  return (await db.um('select coalesce(sum(custo_usd), 0) as total from gasto_ia where dia = $1', [dia])).total;
}

async function liberado() { return (await gastoDoDia()) < teto(); }

// servico: anthropic | openai; tipo: receita | ajuste | enfeite | voz
async function registrar(servico, tipo, custo, pedidoId = null) {
  const valor = Math.max(0, Number(custo) || 0);
  if (!valor) return;
  const dia = hojeBR();
  await db.q('insert into gasto_ia (dia, servico, tipo, custo_usd, pedido_id) values ($1, $2, $3, $4, $5)',
    [dia, servico, tipo, valor, pedidoId]);
  await conferirAlertas(dia);
}

async function conferirAlertas(dia = hojeBR()) {
  const gasto = await gastoDoDia(dia);
  const pct = (gasto / teto()) * 100;
  for (const nivel of NIVEIS) {
    if (pct < nivel) continue;
    const novo = await db.um('insert into alertas_teto (dia, nivel) values ($1, $2) on conflict do nothing returning nivel', [dia, nivel]);
    if (!novo) continue;
    if (nivel === 100) eventos.gravar('planner_teto_ia', { props: { tipo: 'bateu' } });
    const para = process.env.ALERTAS_EMAIL;
    if (para) {
      email.enviar(para, 'alerta-teto', { nivel, gasto: gasto.toFixed(2), teto: teto().toFixed(2), dia }, { equipe: true })
        .catch((e) => console.error('alerta do teto:', e.message));
    }
  }
}

async function resumo() {
  const dia = hojeBR(); const mes = mesBR();
  const porTipoDia = await db.q('select servico, tipo, sum(custo_usd) as total, count(*)::int as chamadas from gasto_ia where dia = $1 group by 1, 2 order by 3 desc', [dia]);
  const porDiaMes = await db.q("select dia, sum(custo_usd) as total from gasto_ia where to_char(dia, 'YYYY-MM') = $1 group by 1 order by 1", [mes]);
  const hoje = await gastoDoDia(dia);
  return { dia, mes, teto: teto(), hoje, liberado: hoje < teto(), porTipoDia, porDiaMes,
    mesTotal: porDiaMes.reduce((t, r) => t + r.total, 0) };
}

module.exports = { teto, gastoDoDia, liberado, registrar, conferirAlertas, resumo, NIVEIS };
