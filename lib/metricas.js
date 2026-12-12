// Métricas do site para o admin (/admin/metricas). Só leitura: tabela eventos (funil) e pedidos (vendas).
// Nada de e-mail, nome ou texto da cliente: só contagens. Dias contados no horário de Brasília.
const db = require('./db');

const TZ = 'America/Sao_Paulo';
const PERIODOS = { hoje: 'Hoje', 7: 'Últimos 7 dias', 30: 'Últimos 30 dias', 90: 'Últimos 90 dias', tudo: 'Desde o começo' };

// etapas do funil, na ordem. Etapa do navegador conta pessoas (visitor_id); as do servidor sem visitante contam vezes.
const FUNIL = [
  ['planner_visita', 'Visitaram o site'],
  ['planner_form_inicio', 'Começaram o formulário'],
  ['planner_form_fim', 'Terminaram o formulário'],
  ['planner_email_ok', 'Deixaram o e-mail'],
  ['planner_previa_gerada', 'Prévias geradas'],
  ['planner_previa_vista', 'Viram a prévia'],
  ['planner_preco_visto', 'Viram o preço'],
  ['planner_quero_clique', 'Clicaram em "Quero"'],
  ['planner_checkout_iniciado', 'Foram para o pagamento'],
  ['planner_pagou', 'Pagaram'],
];
const OUTROS = [
  ['planner_ajuste_pedido', 'Ajustes pedidos'],
  ['planner_voz_usada', 'Usaram a voz'],
  ['planner_plano_b', 'Saiu o planner padrão (IA falhou)'],
  ['planner_previa_falhou', 'Prévias que falharam'],
  ['planner_limite_pessoa', 'Barradas pelo limite de prévias'],
  ['planner_pdf_baixado', 'PDFs baixados'],
  ['planner_login_ok', 'Entraram em Meus planners'],
  ['planner_recompra', 'Compraram extra depois'],
  ['planner_teto_ia', 'Teto diário de IA batido'],
];

function periodo(p) { return Object.prototype.hasOwnProperty.call(PERIODOS, p) ? p : '7'; }

// filtro de data em SQL para a coluna dada (no fuso de Brasília)
function desde(p, col) {
  if (p === 'tudo') return 'true';
  if (p === 'hoje') return `(${col} at time zone '${TZ}')::date = (now() at time zone '${TZ}')::date`;
  return `(${col} at time zone '${TZ}')::date > (now() at time zone '${TZ}')::date - ${Number(p)}`;
}

async function resumo(pBruto) {
  const p = periodo(String(pBruto || '7'));
  const ev = desde(p, 'criado_em');
  const nomes = [...FUNIL, ...OUTROS].map(([n]) => n);
  const contagem = await db.q(
    `select nome, count(*)::int as vezes, count(distinct coalesce(visitor_id, 'e' || id))::int as pessoas
       from eventos where ${ev} and nome = any($1) group by nome`, [nomes]);
  const por = Object.fromEntries(contagem.map((r) => [r.nome, r]));
  const valorDe = (n) => { const r = por[n]; if (!r) return 0; return r.pessoas; };

  const funil = FUNIL.map(([n, rotulo], i) => {
    const v = valorDe(n);
    const ant = i ? valorDe(FUNIL[i - 1][0]) : null;
    const topo = valorDe(FUNIL[0][0]);
    return { nome: n, rotulo, valor: v, daAnterior: ant ? v / ant : null, doTopo: i && topo ? v / topo : null };
  });
  const outros = OUTROS.map(([n, rotulo]) => ({ nome: n, rotulo, valor: por[n] ? por[n].vezes : 0 }));

  const vendas = await db.um(
    `select count(*)::int as vendas,
            coalesce(sum((dados->'props'->>'valor')::numeric), 0)::float as receita,
            count(*) filter (where dados->'props'->>'caderno' = 'sim')::int as com_caderno
       from eventos where nome = 'planner_pagou' and ${ev}`);
  const ped = await db.um(
    `select count(*)::int as criados,
            count(*) filter (where gerado_em is not null)::int as com_previa,
            count(*) filter (where status = 'falhou')::int as falharam,
            count(*) filter (where origem = 'plano_b')::int as plano_b,
            count(*) filter (where figurinhas)::int as figurinhas,
            count(*) filter (where caderno)::int as caderno,
            coalesce(avg(ajustes_usados) filter (where gerado_em is not null), 0)::float as ajustes_medio
       from pedidos where ${desde(p, 'criado_em')}`);
  const pagos = await db.um(`select count(*)::int as n, count(*) filter (where caderno)::int as caderno,
       count(*) filter (where figurinhas)::int as figurinhas from pedidos where status = 'pago' and ${desde(p, 'pago_em')}`);

  // por nicho, estética e formato: pedidos com prévia x pagos (pedidos criados no período)
  const grupo = (col) => db.q(
    `select coalesce(nullif(${col}, ''), '(sem)') as chave,
            count(*) filter (where gerado_em is not null)::int as previas,
            count(*) filter (where status = 'pago')::int as pagos
       from pedidos where ${desde(p, 'criado_em')} group by 1 order by 2 desc, 1 limit 20`);
  const [porNicho, porEstetica, porFormato] = await Promise.all([grupo('nicho'), grupo('estetica'), grupo('formato')]);

  // por campanha (última UTM) e por navegador do app: pessoas em cada etapa
  const origem = (expr) => db.q(
    `select ${expr} as chave,
            count(distinct visitor_id) filter (where nome = 'planner_visita')::int as visitas,
            count(distinct visitor_id) filter (where nome = 'planner_form_inicio')::int as form,
            count(distinct visitor_id) filter (where nome = 'planner_email_ok')::int as email,
            count(distinct visitor_id) filter (where nome = 'planner_checkout_iniciado')::int as checkout
       from eventos where ${ev} and visitor_id is not null group by 1 order by 2 desc limit 20`);
  const [porCampanha, porFonte, porNavegador] = await Promise.all([
    origem(`coalesce(nullif(dados->'attr'->'last'->>'utm_campaign', ''), '(sem campanha)')`),
    origem(`coalesce(nullif(dados->'attr'->'last'->>'utm_source', ''), '(direto)')`),
    origem(`coalesce(dados->>'navegador', 'outro')`),
  ]);

  // dia a dia (até 30 dias; "hoje" mostra só hoje)
  const nDias = p === 'hoje' ? 1 : p === 'tudo' ? 30 : Math.min(Number(p), 30);
  const dias = await db.q(
    `with d as (select ((now() at time zone '${TZ}')::date - g)::date as dia from generate_series(0, ${nDias - 1}) g)
     select to_char(d.dia, 'DD/MM') as dia,
            (select count(distinct visitor_id) from eventos e where e.nome = 'planner_visita' and (e.criado_em at time zone '${TZ}')::date = d.dia)::int as visitas,
            (select count(*) from eventos e where e.nome = 'planner_previa_gerada' and (e.criado_em at time zone '${TZ}')::date = d.dia)::int as previas,
            (select count(*) from eventos e where e.nome = 'planner_pagou' and (e.criado_em at time zone '${TZ}')::date = d.dia)::int as vendas,
            (select coalesce(sum((dados->'props'->>'valor')::numeric), 0) from eventos e where e.nome = 'planner_pagou' and (e.criado_em at time zone '${TZ}')::date = d.dia)::float as receita
       from d order by d.dia desc`);

  return { periodo: p, rotulo: PERIODOS[p], funil, outros, vendas, pedidos: ped, pagos, porNicho, porEstetica, porFormato,
    porCampanha, porFonte, porNavegador, dias };
}

// ------------------------------------------------------------------ página
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const pct = (x) => (x === null || x === undefined || !Number.isFinite(x) ? '—' : `${(x * 100).toFixed(x < 0.1 && x > 0 ? 1 : 0).replace('.', ',')}%`);
const NOMES = { em_pe: 'em pé', deitado: 'deitado', bemestar: 'bem-estar', financas: 'finanças' };
const reais = (v) => `R$ ${Number(v || 0).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const num = (v) => Number(v || 0).toLocaleString('pt-BR');

function tabela(cab, linhas, vazio = 'Nada no período.') {
  return `<table><thead><tr>${cab.map((c, i) => `<th${i ? ' class=n' : ''}>${esc(c)}</th>`).join('')}</tr></thead><tbody>${
    linhas.length ? linhas.map((l) => `<tr>${l.map((c, i) => `<td${i ? ' class=n' : ''}>${c}</td>`).join('')}</tr>`).join('')
      : `<tr><td colspan="${cab.length}">${vazio}</td></tr>`}</tbody></table>`;
}

function pagina(m) {
  const topo = m.funil[0].valor || 0;
  const barras = m.funil.map((f) => {
    const w = topo ? Math.max(0.5, (f.valor / topo) * 100) : 0;
    return `<div class=et><div class=rot>${esc(f.rotulo)}</div><div class=bar><span style="width:${w}%"></span></div>
      <div class=v>${num(f.valor)}</div><div class=p>${f.daAnterior === null ? '' : pct(f.daAnterior)}</div></div>`;
  }).join('');
  const ticket = m.vendas.vendas ? m.vendas.receita / m.vendas.vendas : 0;
  const conv = topo ? m.vendas.vendas / topo : null;
  const abas = ['hoje', '7', '30', '90', 'tudo'].map((k) => [k, PERIODOS[k]]).map(([k, r]) =>
    `<a href="?periodo=${k}"${k === m.periodo ? ' class=on' : ''}>${esc(r)}</a>`).join('');
  const conversao = (l) => [esc(NOMES[l.chave] || l.chave), num(l.previas), num(l.pagos), pct(l.previas ? l.pagos / l.previas : null)];
  const origem = (l) => [esc(l.chave), num(l.visitas), num(l.form), num(l.email), num(l.checkout), pct(l.visitas ? l.form / l.visitas : null)];
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Métricas · Plannita</title>
<style>body{font-family:system-ui,sans-serif;max-width:980px;margin:32px auto;padding:0 16px;color:#3D2B33;background:#FFFCFB}
h1{margin:0 0 4px}h2{margin:32px 0 8px;font-size:19px}.sub{color:#8a7a80;margin:0 0 16px;font-size:14px}
.abas a{display:inline-block;padding:6px 12px;margin:0 6px 6px 0;border-radius:999px;border:1px solid #F0D6DD;color:#3D2B33;text-decoration:none;font-size:14px}
.abas a.on{background:#C23D67;border-color:#C23D67;color:#fff}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:16px 0}
.card{background:#fff;border:1px solid #F0D6DD;border-radius:14px;padding:14px}.card b{display:block;font-size:26px;margin-top:4px}
.card small{color:#8a7a80;font-size:13px}
.et{display:grid;grid-template-columns:220px 1fr 80px 60px;gap:10px;align-items:center;margin:6px 0;font-size:14px}
.bar{height:18px;background:#F7EAEE;border-radius:9px;overflow:hidden}.bar span{display:block;height:18px;background:#D94F7A;border-radius:9px}
.v{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}.p{text-align:right;color:#8a7a80;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;margin:8px 0;font-size:14px;background:#fff}td,th{padding:7px 8px;border-bottom:1px solid #f1e4e8;text-align:left}
th{font-size:12px;color:#8a7a80;font-weight:600}.n{text-align:right;font-variant-numeric:tabular-nums}
.dois{display:grid;grid-template-columns:1fr 1fr;gap:20px}@media(max-width:720px){.dois{grid-template-columns:1fr}.et{grid-template-columns:130px 1fr 54px 44px}}
.nota{color:#8a7a80;font-size:13px}</style></head><body>
<h1>Métricas</h1><p class=sub>${esc(m.rotulo)} · horário de Brasília · atualizado agora</p>
<div class=abas>${abas}</div>
<div class=cards>
 <div class=card><small>Visitantes</small><b>${num(topo)}</b></div>
 <div class=card><small>Prévias geradas</small><b>${num(m.funil[4].valor)}</b></div>
 <div class=card><small>Vendas</small><b>${num(m.vendas.vendas)}</b></div>
 <div class=card><small>Receita</small><b>${reais(m.vendas.receita)}</b></div>
 <div class=card><small>Ticket médio</small><b>${reais(ticket)}</b></div>
 <div class=card><small>Visita → venda</small><b>${pct(conv)}</b></div>
</div>
<h2>Funil</h2>
<p class=nota>Pessoas diferentes em cada etapa. A % ao lado é em relação à etapa de cima.</p>
${barras}
<h2>Pedidos</h2>
<div class=dois><div>${tabela(['Pedidos criados no período', ''], [
    ['Pedidos criados', num(m.pedidos.criados)], ['Com prévia pronta', num(m.pedidos.com_previa)],
    ['Saíram no planner padrão', num(m.pedidos.plano_b)], ['Falharam', num(m.pedidos.falharam)],
    ['Ajustes por prévia (média)', m.pedidos.ajustes_medio.toFixed(1).replace('.', ',')]])}</div>
<div>${tabela(['Pagos no período', ''], [
    ['Planners pagos', num(m.pagos.n)], ['Com caderno', `${num(m.pagos.caderno)} (${pct(m.pagos.n ? m.pagos.caderno / m.pagos.n : null)})`],
    ['Com figurinhas', `${num(m.pagos.figurinhas)} (${pct(m.pagos.n ? m.pagos.figurinhas / m.pagos.n : null)})`]])}</div></div>
<h2>Dia a dia</h2>
${tabela(['Dia', 'Visitantes', 'Prévias', 'Vendas', 'Receita'], m.dias.map((d) => [esc(d.dia), num(d.visitas), num(d.previas), num(d.vendas), reais(d.receita)]))}
<h2>Por nicho</h2><p class=nota>Pedidos criados no período: quantos tiveram prévia e quantos pagaram.</p>
${tabela(['Nicho', 'Prévias', 'Pagos', 'Conversão'], m.porNicho.map(conversao))}
<div class=dois><div><h2>Por estética</h2>${tabela(['Estética', 'Prévias', 'Pagos', 'Conversão'], m.porEstetica.map(conversao))}</div>
<div><h2>Por formato</h2>${tabela(['Formato', 'Prévias', 'Pagos', 'Conversão'], m.porFormato.map(conversao))}</div></div>
<h2>Por campanha (utm_campaign)</h2>
${tabela(['Campanha', 'Visitas', 'Começaram', 'E-mail', 'Pagamento', 'Visita → começo'], m.porCampanha.map(origem))}
<div class=dois><div><h2>Por origem (utm_source)</h2>${tabela(['Origem', 'Visitas', 'Começaram', 'E-mail', 'Pagamento', '%'], m.porFonte.map(origem))}</div>
<div><h2>Por app</h2>${tabela(['Navegador', 'Visitas', 'Começaram', 'E-mail', 'Pagamento', '%'], m.porNavegador.map(origem))}</div></div>
<h2>Outros eventos</h2>
${tabela(['Evento', 'Vezes'], m.outros.map((o) => [esc(o.rotulo), num(o.valor)]))}
<p class=nota>Quem recusou a medição da Meta continua contado aqui (são só contagens, sem dados pessoais).</p>
<p><a href="/admin/gastos">Gastos de IA</a> · <a href="/admin/enfeites">Palavras pedidas</a> · <a href="/admin/enfeites/novos">Enfeites novos</a></p>
</body></html>`;
}

module.exports = { resumo, pagina, periodo, PERIODOS };
