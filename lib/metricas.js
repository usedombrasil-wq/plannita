// Métricas do site para o admin (/admin/metricas). Só leitura: tabela eventos (funil) e pedidos (vendas).
// Nada de e-mail, nome ou texto da cliente: só contagens. Dias contados no horário de Brasília.
const db = require('./db');
const funilPrevia = require('./funil-previa');

const TZ = 'America/Sao_Paulo';
const PERIODOS = { hoje: 'Hoje', 7: 'Últimos 7 dias', 30: 'Últimos 30 dias', 90: 'Últimos 90 dias', tudo: 'Desde o começo' };

// etapas do site até a prévia, na ordem (da prévia ao pagamento: lib/funil-previa.js). Etapa do navegador conta pessoas (visitor_id); as do servidor sem visitante contam vezes.
const FUNIL = [
  ['planner_visita', 'Visitaram o site'],
  ['planner_form_inicio', 'Começaram o formulário'],
  ['planner_form_fim', 'Terminaram o formulário'],
  ['planner_email_ok', 'Deixaram o e-mail'],
  ['planner_previa_gerada', 'Prévias geradas'],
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
            count(distinct visitor_id) filter (where nome = 'planner_checkout_iniciado')::int as checkout,
            count(distinct visitor_id) filter (where nome = 'planner_previa_vista')::int as previas
       from eventos where ${ev} and visitor_id is not null group by 1 order by 2 desc limit 20`);
  // Pagaram: pedidos pagos no período (status 'pago', pelo pago_em), ligados pelo visitor_id à última visita
  // antes do pagamento. Pedido sem visitante ou sem visita registrada entra como direto / sem campanha / outro.
  const pagaram = (expr) => db.q(
    `select ${expr} as chave, count(*)::int as pagaram
       from pedidos p left join lateral (select e.dados from eventos e where p.visitor_id is not null and e.visitor_id = p.visitor_id
            and e.nome = 'planner_visita' and e.criado_em <= p.pago_em order by e.criado_em desc limit 1) v on true
      where p.status = 'pago' and ${desde(p, 'p.pago_em')} group by 1`);
  const comPagos = async (expr) => {
    const [linhas, pagos] = await Promise.all([origem(expr), pagaram(expr)]);
    const pg = Object.fromEntries(pagos.map((r) => [r.chave, r.pagaram]));
    const out = linhas.map((l) => ({ ...l, pagaram: pg[l.chave] || 0 }));
    for (const r of pagos) if (!linhas.some((l) => l.chave === r.chave)) out.push({ chave: r.chave, visitas: 0, form: 0, email: 0, checkout: 0, previas: 0, pagaram: r.pagaram });
    return out;
  };
  const [porCampanha, porFonte, porNavegador] = await Promise.all([
    comPagos(`coalesce(nullif(dados->'attr'->'last'->>'utm_campaign', ''), '(sem campanha)')`),
    comPagos(`coalesce(nullif(dados->'attr'->'last'->>'utm_source', ''), '(direto)')`),
    comPagos(`coalesce(dados->>'navegador', 'outro')`),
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

  const filtro = (col) => desde(p, col);
  const [previa, venda] = await Promise.all([funilPrevia.daPrevia(filtro), funilPrevia.daPaginaDeVenda(filtro)]);

  return { periodo: p, rotulo: PERIODOS[p], previa, venda, funil, outros, vendas, pedidos: ped, pagos, porNicho, porEstetica, porFormato,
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

const dataHora = (d) => new Date(d).toLocaleString('pt-BR', { timeZone: TZ, day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });

// funil por pessoa, da prévia ao pagamento
function blocoPrevia(m) {
  const { total: t, dias, time, finalizarDesde, vendasSemPrevia } = m.previa;
  const etapas = [
    ['Viram a prévia', t.previa, null],
    ['Chegaram ao botão com preço', t.preco, t.previa],
    ['Clicaram em "Quero" na prévia', t.quero, t.preco],
    ['Abriram o Finalizar', finalizarDesde && t.medidos ? t.finalizar : null, t.quero_medido],
    ['Foram ao pagamento', t.pagamento, t.quero],
    ['Pagaram', t.pagou, t.pagamento],
  ];
  const parcial = finalizarDesde && t.medidos < t.previa;
  const linhas = etapas.map(([rotulo, v, ant], i) => {
    if (v === null) return `<div class="et semdado"><div class=rot>${esc(rotulo)}</div><div class=bar></div><div class=v>sem dado</div><div class=p></div></div>`;
    const w = t.previa ? (v / t.previa) * 100 : 0;
    const aviso = i === 3 && parcial ? `<small>só desde ${dataHora(finalizarDesde)}</small>` : '';
    return `<div class=et><div class=rot>${esc(rotulo)}${aviso}</div><div class=bar><span style="width:${w}%"></span></div>
      <div class=v>${i === 3 && parcial ? `${num(v)} de ${num(ant)}` : num(v)}</div><div class=p>${ant === null ? '' : pct(ant ? v / ant : null)}</div></div>`;
  }).join('');
  const notas = [
    'Pessoa = um navegador. Quem viu a prévia no Instagram e voltou pelo Safari conta como duas.',
    'Cada pessoa entra no dia em que viu a prévia pela primeira vez. A % é em relação à etapa de cima; "Foram ao pagamento" compara com o clique em "Quero".',
    finalizarDesde ? `A abertura do Finalizar, os erros ao pagar, a saída da prévia e os exemplos vistos só são medidos desde ${dataHora(finalizarDesde)}.` : 'A abertura do Finalizar, os erros ao pagar, a saída da prévia e os exemplos vistos ainda não têm dado: só aparecem a partir da publicação desta versão.',
    'Com o aviso de cookies aberto, o botão com preço fica preso no rodapé da prévia e conta como visto sem a pessoa rolar a página.'
      + (finalizarDesde ? ` Desde ${dataHora(finalizarDesde)}, ${num(t.preco_fixo)} ${t.preco_fixo === 1 ? 'pessoa viu' : 'pessoas viram'} o preço só assim.` : ' Antes desta versão não dá para separar esses casos.'),
    `A prévia tem o botão com preço logo abaixo da capa e no fim. Clicaram no de cima: ${num(t.quero_topo)}. Clicaram no do fim: ${num(t.quero_fim)}. Clicaram no que fica preso no rodapé com o aviso de cookies aberto: ${num(t.quero_barra)}. Quem clicou em mais de um conta em cada um. Viram o preço só no botão de cima: ${num(t.preco_so_topo)}.`,
    '"Foram ao pagamento" é o toque em "Ir para o pagamento", antes de a página do Stripe abrir. Cartão recusado acontece dentro do Stripe e não aparece aqui.',
    t.completadas ? `${num(t.completadas)} ${t.completadas === 1 ? 'etapa foi completada' : 'etapas foram completadas'} porque a pessoa chegou mais adiante sem o registro da etapa anterior.` : '',
    vendasSemPrevia ? `${num(vendasSemPrevia)} ${vendasSemPrevia === 1 ? 'venda do período não tem' : 'vendas do período não têm'} prévia ligada ao mesmo navegador e fica fora deste funil.` : '',
  ].filter(Boolean);
  return `<h2>Da prévia ao pagamento</h2>
<p class=nota>Pessoas diferentes, sem os testes marcados como do time.</p>
${linhas}
<div class=erros><b>Viram os exemplos preenchidos:</b> ${finalizarDesde
    ? `${num(t.exemplos)} de ${num(t.medidos)} pessoas (${pct(t.medidos ? t.exemplos / t.medidos : null)}). Clicaram em "Quero": ${num(t.exemplos_quero)} das que viram os exemplos e ${num(t.quero_medido - t.exemplos_quero)} das ${num(t.medidos - t.exemplos)} que não viram.`
    : 'sem dado ainda, só a partir da publicação desta versão.'}</div>
<div class=erros><b>Saíram da prévia sem clicar em "Quero":</b> ${finalizarDesde
    ? `${num(t.saiu)} ${t.saiu === 1 ? 'pessoa' : 'pessoas'}: ${num(t.saiu_viu_preco)} depois de ver o preço e ${num(t.saiu - t.saiu_viu_preco)} antes de chegar nele.`
    : 'sem dado ainda, só a partir da publicação desta versão.'}</div>
<div class=erros><b>Travou na hora de pagar?</b> ${finalizarDesde
    ? `${num(t.erro)} ${t.erro === 1 ? 'pessoa teve' : 'pessoas tiveram'} erro ao tentar pagar (${num(t.erro_sem_pagar)} não ${t.erro_sem_pagar === 1 ? 'pagou' : 'pagaram'} depois). ${num(t.sem_aceite)} ${t.sem_aceite === 1 ? 'tocou' : 'tocaram'} no botão sem marcar a caixa dos Termos (${num(t.sem_aceite_parou)} ${t.sem_aceite_parou === 1 ? 'parou' : 'pararam'} aí).`
    : 'Sem dado ainda: os erros só são registrados a partir da publicação desta versão.'}</div>
<div class=rola>${tabela(['Dia da prévia', 'Viram a prévia', 'Botão com preço', 'Quero', 'Finalizar', 'Pagamento', 'Pagaram'], dias.slice(0, 30).map((d) => [esc(d.dia), num(d.previa), num(d.preco), num(d.quero),
    !d.medidos ? 'sem dado' : `${num(d.finalizar)}${d.medidos < d.previa ? '*' : ''}`, num(d.pagamento), num(d.pagou)]), 'Ninguém viu a prévia no período.')}</div>
${dias.some((d) => d.medidos && d.medidos < d.previa) ? '<p class=nota>* Dia medido só em parte: a contagem do Finalizar começou no meio dele.</p>' : ''}
<ul class=nota>${notas.map((n) => `<li>${esc(n)}</li>`).join('')}</ul>
<p class=time><b>Testes do time (fora da conta acima):</b> ${num(time.previa)} viram a prévia, ${num(time.quero)} clicaram em "Quero", ${num(time.pagamento)} foram ao pagamento, ${num(time.pagou)} pagaram.
<button type=button id=time hidden></button></p>`;
}

function blocoVenda(v) {
  return `<h2>Página de venda</h2>
<p class=nota>Separada do funil acima: aqui o botão leva para montar o planner, não para comprar. Pessoas diferentes, sem o time.</p>
<div class=rola>${tabela(['Visitaram a página', 'Viram o preço', 'Clicaram no botão', 'No botão do topo', 'No botão do preço'],
    [[num(v.visitas), `${num(v.preco)} (${pct(v.visitas ? v.preco / v.visitas : null)})`, `${num(v.clique)} (${pct(v.visitas ? v.clique / v.visitas : null)})`, num(v.clique_topo), num(v.clique_preco)]])}</div>`;
}

// botão "este navegador é do time": o código do navegador (planner_vid) fica no aparelho, por isso precisa de script
const SCRIPT_TIME = `<script>(function () {
  var b = document.getElementById('time'), v = null;
  try { v = localStorage.getItem('planner_vid'); } catch (e) {}
  if (!b || !v) return;
  function pedir(acao) {
    return fetch('/admin/metricas/time', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ visitor_id: v, acao: acao }) })
      .then(function (r) { if (!r.ok) throw new Error(); return r.json(); });
  }
  pedir('ver').then(function (r) {
    b.textContent = r.marcado ? 'Este navegador é do time (desfazer)' : 'Marcar este navegador como do time';
    b.hidden = false;
    b.onclick = function () { b.disabled = true; pedir(r.marcado ? 'desmarcar' : 'marcar').then(function () { location.reload(); }, function () { b.disabled = false; b.textContent = 'Não deu certo. Tentar de novo'; }); };
  }, function () {});
})();</script>`;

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
  const origem = (l) => [esc(l.chave), num(l.visitas), num(l.form), num(l.email), num(l.previas), num(l.checkout), num(l.pagaram), pct(l.visitas ? l.form / l.visitas : null)];
  const colOrigem = (primeira, ultima) => [primeira, 'Visitas', 'Começaram', 'E-mail', 'Prévias', 'Pagamento', 'Pagaram', ultima];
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
.nota{color:#8a7a80;font-size:13px}ul.nota{padding-left:18px}.rot small{display:block;color:#8a7a80;font-size:12px}.semdado{color:#8a7a80}.semdado .v{font-weight:400;font-size:12px}
.semdado .bar{background:repeating-linear-gradient(45deg,#F7EAEE 0 6px,#fff 6px 12px)}.rola{overflow-x:auto}.erros{margin:10px 0}.erros,.time{font-size:14px;background:#fff;border:1px solid #F0D6DD;border-radius:14px;padding:12px 14px}
.time button{font:inherit;font-size:13px;margin-left:6px;padding:4px 10px;border:1px solid #C23D67;border-radius:999px;background:#fff;color:#C23D67;cursor:pointer}</style></head><body>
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
<p class=nota>Os cartões mostram tudo o que foi registrado no período, com os testes do time.</p>
${blocoPrevia(m)}
${blocoVenda(m.venda)}
<h2>Funil do site até a prévia</h2>
<p class=nota>Pessoas diferentes em cada etapa, com os testes do time; "Prévias geradas" conta prévias. A % ao lado é em relação à etapa de cima.</p>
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
<p class=nota>Pessoas em cada etapa pela última UTM. Prévias = viram a prévia na tela. Pagaram = pedidos pagos no período, pela última visita antes do pagamento (sem visita registrada: direto).</p>
<div class=rola>${tabela(colOrigem('Campanha', 'Visita → começo'), m.porCampanha.map(origem))}</div>
<h2>Por origem (utm_source)</h2><div class=rola>${tabela(colOrigem('Origem', '%'), m.porFonte.map(origem))}</div>
<h2>Por app</h2><div class=rola>${tabela(colOrigem('Navegador', '%'), m.porNavegador.map(origem))}</div>
<h2>Outros eventos</h2>
${tabela(['Evento', 'Vezes'], m.outros.map((o) => [esc(o.rotulo), num(o.valor)]))}
<p class=nota>Quem recusou a medição da Meta continua contado aqui (são só contagens, sem dados pessoais).</p>
<p><a href="/admin/gastos">Gastos de IA</a> · <a href="/admin/enfeites">Palavras pedidas</a> · <a href="/admin/enfeites/novos">Enfeites novos</a></p>
${SCRIPT_TIME}</body></html>`;
}

module.exports = { resumo, pagina, periodo, PERIODOS };
