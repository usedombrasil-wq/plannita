// Funil por pessoa, da prévia ao pagamento, e linha da página de venda (para /admin/metricas). Só leitura e só contagens.
// Pessoa = navegador (visitor_id). Cada pessoa entra uma vez só, no dia em que viu a prévia pela primeira vez, e as etapas
// seguintes contam mesmo que tenham acontecido depois. Por isso uma etapa nunca fica maior que a anterior.
const db = require('./db');

const TZ = 'America/Sao_Paulo';

// Testes do time: navegadores marcados no botão do painel + quem fez pedido com um e-mail de METRICAS_TIME_EMAILS
// (variável opcional, separada por vírgula). Os e-mails só servem de filtro: nunca saem na página.
const emailsDoTime = () => String(process.env.METRICAS_TIME_EMAILS || '').split(',').map((e) => e.trim().toLowerCase()).filter(Boolean);
const TIME = `time_ids as (
    select dados->>'visitor_id' as v from registros where colecao = 'metricas_time'
    union select p.visitor_id from pedidos p join contas c on c.id = p.conta_id where p.visitor_id is not null and c.email = any($1))`;

// o mesmo evento é usado na página de venda (onde = venda | hero | preco): aqui só vale o que aconteceu na prévia
const NA_PREVIA = "dados->>'path' = '/montar'";

async function daPrevia(filtro) {
  // começo da medição nova: o primeiro registro de qualquer um dos eventos que só existem a partir desta versão
  const desde = await db.um("select min(criado_em) as t from eventos where nome in ('planner_finalizar_aberto', 'planner_pagamento_erro', 'planner_previa_saiu', 'planner_exemplos_vistos')");
  const linhas = await db.q(
    `with ${TIME},
     entrada as (
       select visitor_id as v, min(criado_em) as t from eventos
        where nome = 'planner_previa_vista' and visitor_id is not null and ${NA_PREVIA} group by 1),
     fez as (
       select e.visitor_id as v,
              bool_or(nome = 'planner_preco_visto' and ${NA_PREVIA} and coalesce(dados->'props'->>'onde', '') in ('', 'previa_fixa', 'previa_topo')) as preco,
              bool_or(nome = 'planner_preco_visto' and ${NA_PREVIA} and dados->'props'->>'onde' = 'previa_fixa') as preco_barra,
              bool_or(nome = 'planner_preco_visto' and ${NA_PREVIA} and coalesce(dados->'props'->>'onde', '') = '') as preco_rolou,
              bool_or(nome = 'planner_previa_saiu') as saiu,
              bool_or(nome = 'planner_exemplos_vistos') as exemplos,
              bool_or(nome = 'planner_quero_clique' and dados->'props'->>'onde' in ('previa', 'previa_topo', 'previa_fixa')) as quero,
              bool_or(nome = 'planner_quero_clique' and dados->'props'->>'onde' = 'previa_topo') as quero_topo,
              bool_or(nome = 'planner_quero_clique' and dados->'props'->>'onde' = 'previa') as quero_fim,
              bool_or(nome = 'planner_quero_clique' and dados->'props'->>'onde' = 'previa_fixa') as quero_barra,
              bool_or(nome = 'planner_finalizar_aberto') as finalizar,
              bool_or(nome = 'planner_pagamento_erro' and dados->'props'->>'motivo' <> 'sem_aceite') as erro,
              bool_or(nome = 'planner_pagamento_erro' and dados->'props'->>'motivo' = 'sem_aceite') as sem_aceite,
              bool_or(nome = 'planner_checkout_iniciado' and dados->>'path' = '/api/pedido/comprar') as pagamento
         from eventos e
        where nome in ('planner_preco_visto', 'planner_quero_clique', 'planner_finalizar_aberto', 'planner_pagamento_erro', 'planner_previa_saiu', 'planner_exemplos_vistos', 'planner_checkout_iniciado')
          and visitor_id in (select v from entrada) group by 1),
     pagos as (select distinct visitor_id as v from pedidos where status = 'pago' and visitor_id is not null),
     bruto as (
       select n.v, n.t, coalesce(f.saiu, false) as saiu, coalesce(f.exemplos, false) as exemplos, coalesce(f.preco_rolou, false) as preco_rolou, coalesce(f.preco, false) as preco, coalesce(f.preco_barra, false) as preco_barra, coalesce(f.quero, false) as quero, coalesce(f.quero_topo, false) as quero_topo, coalesce(f.quero_fim, false) as quero_fim, coalesce(f.quero_barra, false) as quero_barra, coalesce(f.finalizar, false) as finalizar,
              coalesce(f.erro, false) as erro, coalesce(f.sem_aceite, false) as sem_aceite, coalesce(f.pagamento, false) as pagamento, g.v is not null as pagou, n.v in (select v from time_ids where v is not null) as do_time
         from entrada n left join fez f on f.v = n.v left join pagos g on g.v = n.v
        where ${filtro('n.t')}),
     -- quem chegou numa etapa passou pelas de cima, mesmo que o aviso do navegador tenha se perdido no caminho
     p as (
       select *, pagamento or pagou as pagamento2, finalizar or pagamento or pagou as finalizar2,
              quero or finalizar or pagamento or pagou as quero2, preco or quero or finalizar or pagamento or pagou as preco2,
              coalesce(t >= $2::timestamptz, false) as medido
         from bruto)
     select do_time, to_char(t at time zone '${TZ}', 'YYYY-MM-DD') as ordem, to_char(t at time zone '${TZ}', 'DD/MM') as dia,
            count(*)::int as previa,
            count(*) filter (where preco2)::int as preco,
            count(*) filter (where quero2)::int as quero,
            count(*) filter (where medido)::int as medidos,
            count(*) filter (where medido and quero2)::int as quero_medido,
            count(*) filter (where medido and finalizar2)::int as finalizar,
            count(*) filter (where pagamento2)::int as pagamento,
            count(*) filter (where medido and preco_barra and not preco_rolou)::int as preco_fixo,
            count(*) filter (where preco and not preco_rolou and not preco_barra)::int as preco_so_topo,
            count(*) filter (where quero_topo)::int as quero_topo,
            count(*) filter (where quero_fim)::int as quero_fim,
            count(*) filter (where quero_barra)::int as quero_barra,
            count(*) filter (where medido and exemplos)::int as exemplos,
            count(*) filter (where medido and exemplos and quero2)::int as exemplos_quero,
            count(*) filter (where saiu and not quero2)::int as saiu,
            count(*) filter (where saiu and not quero2 and preco2)::int as saiu_viu_preco,
            count(*) filter (where erro)::int as erro,
            count(*) filter (where erro and not pagou)::int as erro_sem_pagar,
            count(*) filter (where sem_aceite)::int as sem_aceite,
            count(*) filter (where sem_aceite and not pagamento2)::int as sem_aceite_parou,
            count(*) filter (where pagou)::int as pagou,
            (count(*) filter (where preco2 and not preco) + count(*) filter (where quero2 and not quero)
              + count(*) filter (where medido and finalizar2 and not finalizar) + count(*) filter (where pagamento2 and not pagamento))::int as completadas
       from p group by 1, 2, 3 order by 2 desc`, [emailsDoTime(), desde.t]);

  const CAMPOS = ['previa', 'preco', 'quero', 'medidos', 'quero_medido', 'finalizar', 'pagamento', 'pagou', 'completadas',
    'erro', 'erro_sem_pagar', 'sem_aceite', 'sem_aceite_parou', 'saiu', 'saiu_viu_preco', 'preco_fixo', 'preco_so_topo', 'quero_topo', 'quero_fim', 'quero_barra', 'exemplos', 'exemplos_quero'];
  const somar = (ls) => Object.fromEntries(CAMPOS.map((c) => [c, ls.reduce((s, l) => s + l[c], 0)]));
  const clientes = linhas.filter((l) => !l.do_time);

  // vendas do período que não têm uma prévia ligada à mesma pessoa (para o total bater com o card de vendas)
  const solto = await db.um(
    `with ${TIME} select count(*)::int as n from pedidos p
      where p.status = 'pago' and ${filtro('p.pago_em')}
        and not exists (select 1 from time_ids x where x.v = p.visitor_id)
        and not exists (select 1 from contas c where c.id = p.conta_id and c.email = any($1))
        and not exists (select 1 from eventos e where e.nome = 'planner_previa_vista' and e.visitor_id = p.visitor_id and ${NA_PREVIA})`,
    [emailsDoTime()]);
  return { total: somar(clientes), dias: clientes, time: somar(linhas.filter((l) => l.do_time)), finalizarDesde: desde.t, vendasSemPrevia: solto.n };
}

// página de venda (/): pessoas diferentes que fizeram cada coisa no período, sem o time
async function daPaginaDeVenda(filtro) {
  return db.um(
    `with ${TIME},
     e as (select visitor_id as v, nome, dados->>'path' as path, coalesce(dados->'props'->>'onde', '') as onde from eventos
            where nome in ('planner_visita', 'planner_preco_visto', 'planner_quero_clique') and visitor_id is not null and ${filtro('criado_em')}
              and visitor_id not in (select v from time_ids where v is not null))
     select count(distinct v) filter (where nome = 'planner_visita' and path = '/')::int as visitas,
            count(distinct v) filter (where nome = 'planner_preco_visto' and onde = 'venda')::int as preco,
            count(distinct v) filter (where nome = 'planner_quero_clique' and onde in ('hero', 'preco'))::int as clique,
            count(distinct v) filter (where nome = 'planner_quero_clique' and onde = 'hero')::int as clique_topo,
            count(distinct v) filter (where nome = 'planner_quero_clique' and onde = 'preco')::int as clique_preco from e`, [emailsDoTime()]);
}

// marca (ou desmarca) um navegador como sendo do time; "ver" só responde como está
async function marcarTime(visitorId, acao) {
  if (acao === 'desmarcar') await db.q("delete from registros where colecao = 'metricas_time' and dados->>'visitor_id' = $1", [visitorId]);
  if (acao === 'marcar') {
    await db.q(`insert into registros (colecao, dados) select 'metricas_time', jsonb_build_object('visitor_id', $1::text)
      where not exists (select 1 from registros where colecao = 'metricas_time' and dados->>'visitor_id' = $1)`, [visitorId]);
  }
  return Boolean(await db.um("select 1 as x from registros where colecao = 'metricas_time' and dados->>'visitor_id' = $1 limit 1", [visitorId]));
}

module.exports = { daPrevia, daPaginaDeVenda, marcarTime };
