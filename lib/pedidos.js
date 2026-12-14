// Pedido = um planner, da tela de e-mail até o PDF baixado.
// Fluxo: criar (tela de e-mail) -> gerar (estética; IA no serviço do gerador, ou planner padrão) -> prévia ->
// ajustes (até 3) / trocar a fonte (sem IA) -> comprar -> baixar. A receita aprovada é salva: o PDF entregue sai dela.
const crypto = require('crypto');
const db = require('./db');
const gerador = require('./gerador');
const teto = require('./teto');
const { explicar } = require('./explicacao');
const eventos = require('./eventos');
const email = require('./email');
const links = require('./links');
const meta = require('./meta');
const precos = require('./precos');
const seg = require('./seguranca');
const { inicioDoDiaBR } = require('./datas');

// prévias por IP: 10/dia em produção; no ambiente de teste (staging, AMBIENTE=teste ou sem a variável) 50/dia, porque
// várias pessoas testam no mesmo Wi-Fi. O teto diário de IA (IA_TETO_DIARIO_USD) vale igual nos dois.
const LIMITES = { previasEmailDia: 3, get previasIpDia() { return (process.env.AMBIENTE || 'teste') === 'teste' ? 50 : 10; }, ajustes: 3 };
const NICHOS = ['concurso', 'faculdade', 'financas', 'bemestar', 'pet', 'outro'];
const ESTETICAS = ['Deixa com a gente', 'Zen', 'Visão', 'Dark Pastel', 'Syllabus', 'Plannita 2027'];
// as 6 combinações de fontes do seletor (guia visual; gerador/plannita/fontes.py: COMBINACOES)
const FONTES = { elegante: 'Elegante', editorial: 'Editorial suave', caderno: 'Caderno', romantica: 'Romântica', fofa: 'Fofa', retro: 'Retrô' };
const PRODUTOS = ['planner', 'caderno', 'figurinhas'];
const MINUTOS_TRAVADO = 4; // "gerando" há mais que isso = o processo caiu no meio: deixa tentar de novo

const limpo = (v, max) => String(v ?? '').replace(/[\u0000-\u0008\u000b-\u001f]/g, ' ').trim().slice(0, max);
const anoPadrao = () => { const d = new Date(); return d.getFullYear() + (d.getMonth() >= 9 ? 1 : 0); };

// respostas das telas 2 a 4 (estética, formato e fonte vêm na hora de gerar)
function validarRespostas(r = {}) {
  const nichos = [...new Set((Array.isArray(r.nichos) ? r.nichos : []).filter((n) => NICHOS.includes(n)))];
  if (!nichos.length) return { erro: 'Escolhe pelo menos uma opção.' };
  const ano = Number(r.ano);
  return {
    respostas: {
      nichos,
      nome: limpo(r.nome, 40).replace(/\s+/g, ' '),
      ano: Number.isInteger(ano) && ano >= 2025 && ano <= 2032 ? ano : anoPadrao(),
      mes_inicio: Math.min(12, Math.max(1, Number(r.mes_inicio) || 1)),
      semana_comeca: r.semana_comeca === 'domingo' ? 'domingo' : 'segunda',
      aparelho: ['ipad', 'android', 'nao_sei'].includes(r.aparelho) ? r.aparelho : 'nao_sei',
      texto: limpo(r.texto, 600),
    },
  };
}

// exemplos preenchidos da prévia (imagens fixas em public/exemplos-preenchidos): a IA escolhe; sem escolha, pelo nicho
const EXEMPLOS = ['estudante', 'concurso', 'mae_casa', 'empreendedora', 'financas', 'bemestar', 'leitura'];
const EXEMPLO_DO_NICHO = { concurso: 'concurso', faculdade: 'estudante', financas: 'financas', bemestar: 'bemestar', pet: 'mae_casa' };
function exemplos(p) {
  const da = ((p.receita && p.receita.nichos_exemplo) || []).filter((n) => EXEMPLOS.includes(n)).slice(0, 2);
  // protótipo: com dois temas, o principal vem primeiro. Só dá para saber qual é quando ela marcou um só; com mais de um, fica a ordem da IA
  // (a tela guarda os temas marcados na ordem dos botões, não na ordem em que ela tocou).
  const marcados = (p.respostas.nichos || []).filter((n) => n !== 'outro');
  if (paginasDelaLigado() && marcados.length === 1) da.sort((a, b) => (b === EXEMPLO_DO_NICHO[marcados[0]]) - (a === EXEMPLO_DO_NICHO[marcados[0]]));
  if (da.length) return da;
  return [EXEMPLO_DO_NICHO[nichoPrincipal(p)] || 'bemestar'];
}
const nichoPrincipal = (p) => (p.respostas.nichos || []).find((n) => n !== 'outro') || p.respostas.nichos[0] || null;

// ------------------------------------------------------------------ criar (tela de e-mail)
async function criar({ respostas, email: emailBruto, aceite, lista, visitor_id, origem }, req) {
  if (aceite !== true) return { erro: 'Marca a caixa da Política de Privacidade para continuar.', status: 400 };
  const e = seg.normalizarEmail(emailBruto);
  if (!seg.emailValido(e)) return { erro: 'Confere o e-mail? Parece que faltou alguma coisa.', status: 400 };
  const v = validarRespostas(respostas);
  if (v.erro) return { erro: v.erro, status: 400 };
  const conta = await db.um(`insert into contas (email, lista) values ($1, $2)
    on conflict (email) do update set lista = contas.lista or excluded.lista returning id, (xmax = 0) as nova`, [e, lista === true]);
  const chave = seg.token();
  const ped = await db.um(`insert into pedidos (conta_id, chave_hash, respostas, nicho, ip_hash, visitor_id, origem_pedido, sem_medicao)
    values ($1, $2, $3, $4, $5, $6, $7, $8) returning id`,
  [conta.id, seg.hmac(`pedido:${chave}`), v.respostas, v.respostas.nichos.find((n) => n !== 'outro') || v.respostas.nichos[0],
    seg.ipHash(req), eventos.visitante(visitor_id), /^[0-9a-f-]{36}$/.test(String(origem || '')) ? origem : null, meta.recusou(req)]);
  return { id: ped.id, chave, contaNova: conta.nova, email: e };
}

// ------------------------------------------------------------------ acesso: dona logada ou o navegador que criou
async function acessar(req, id) {
  if (!/^[0-9a-f-]{36}$/.test(String(id || ''))) return null;
  const p = await db.um('select p.*, c.email from pedidos p join contas c on c.id = p.conta_id where p.id = $1', [id]);
  if (!p) return null;
  const chave = req.get('x-pedido-chave') || req.query.chave;
  if (chave && seg.iguais(p.chave_hash, seg.hmac(`pedido:${chave}`))) return p;
  const conta = await require('./auth').contaDaSessao(req);
  return conta && conta.id === p.conta_id ? p : null;
}

function travado(p) {
  return p.status === 'gerando' && Date.now() - new Date(p.atualizado_em).getTime() > MINUTOS_TRAVADO * 60000;
}

// protótipo (desligado por padrão): 1 ou 2 páginas de dentro do PDF dela na prévia. Cada seção escolhida ganha previa = 0 ou 1;
// as imagens ficam em previa_imagens: ordem 10+k = página inteira, 15+k = recorte de perto para o celular.
const paginasDelaLigado = () => process.env.PREVIA_PAGINAS_DELA === 'true';
const secoesPublicas = (ss) => (ss || []).map((s) => (paginasDelaLigado() ? s : { rotulo: s.rotulo, paginas: s.paginas }));

// o que a tela vê (sem respostas, receita ou e-mail)
function publico(p) {
  const st = travado(p) ? 'falhou' : p.status;
  return {
    id: p.id, status: st, etapa: p.etapa, etapas: p.etapas || null, erro: st === 'falhou' ? (p.erro || 'Não deu para montar agora.') : p.erro,
    nome: p.respostas.nome || '', titulo: p.titulo, paginas: p.paginas, secoes: secoesPublicas(p.secoes), observacao: p.observacao, explicacao: explicar(p.observacao),
    estetica: p.estetica, formato: p.formato, fonte: p.fonte_titulo, ano: p.respostas.ano,
    ajustes_restantes: Math.max(0, LIMITES.ajustes - p.ajustes_usados), n_imagens: p.n_imagens ?? null,
    pago: p.status === 'pago', caderno: p.caderno, figurinhas: p.figurinhas, criado_em: p.criado_em, pago_em: p.pago_em,
    nicho: nichoPrincipal(p), exemplos: exemplos(p), ...(paginasDelaLigado() ? { paginas_dela: true } : {}), v: new Date(p.atualizado_em).getTime(),
    ...(capaV3(p) ? { capas_v3: MODELOS_CAPA, capa_modelo: p.receita.modelo_capa } : {}),
  };
}

// ------------------------------------------------------------------ capas v3 (flag CAPAS_V3)
// a prévia guarda a capa dos 3 modelos (ordem 20, 21, 22); trocar é copiar a escolhida para a capa (ordem 0) e gravar
// modelo_capa na receita. Sem IA e sem gerar de novo: o PDF final sai da receita salva, com a mesma capa.
// Vale para toda receita que tem modelo_capa, com a flag ligada ou não (a flag só decide os pedidos novos).
const MODELOS_CAPA = ['inicial', 'estampa', 'ano'];
const ORDEM_CAPA = 20;
const capaV3 = (p) => !!(p.receita && MODELOS_CAPA.includes(p.receita.modelo_capa));

// ------------------------------------------------------------------ gerar (tela "Montando")
// "Do que você gosta?" (tela do visual): viram kits de figurinha no planner (gerador/plannita/biblioteca.py)
const GOSTOS = ['minimalista', 'plantas', 'cafe', 'flores', 'viagem', 'livros', 'musica', 'academia', 'moda', 'estrelas_lua', 'praia', 'cozinha',
  'arte', 'bichinhos', 'lacos', 'doces', 'frutas'];   // tela "Deixa com a sua cara": cada um vira um kit de figurinhas

async function gerar(p, { estetica, formato, fonte, gostos }, req) {
  if (p.status === 'pago') return { erro: 'Esse planner já foi comprado.', status: 409 };
  if (p.status === 'gerando' && !travado(p)) return { ok: true };
  if (p.status === 'previa') return { erro: 'A prévia já está pronta. Para mudar, use um ajuste.', status: 409 };
  const est = ESTETICAS.includes(estetica) ? estetica : 'Deixa com a gente';
  const fmt = formato === 'em_pe' ? 'em_pe' : 'deitado';
  const fnt = Object.prototype.hasOwnProperty.call(FONTES, fonte) ? fonte : null;
  const gst = [...new Set((Array.isArray(gostos) ? gostos : []).filter((g) => GOSTOS.includes(g)))];
  if (!p.gerado_em) { // prévia nova: limites por pessoa
    const desde = inicioDoDiaBR();
    const porEmail = await db.um('select count(*)::int as n from pedidos where conta_id = $1 and gerado_em >= $2', [p.conta_id, desde]);
    if (porEmail.n >= LIMITES.previasEmailDia) {
      eventos.gravar('planner_limite_pessoa', { nicho: nichoPrincipal(p), props: { tipo: 'previas_email' } });
      return { erro: 'Você já montou 3 prévias hoje. Amanhã dá para montar mais, e as de hoje ficam salvas no seu e-mail.', status: 429 };
    }
    const porIp = await db.um('select count(*)::int as n from pedidos where ip_hash = $1 and gerado_em >= $2', [seg.ipHash(req), desde]);
    if (porIp.n >= LIMITES.previasIpDia) {
      eventos.gravar('planner_limite_pessoa', { nicho: nichoPrincipal(p), props: { tipo: 'previas_ip' } });
      return { erro: 'Muitas prévias saindo desta conexão hoje. Tenta de novo amanhã.', status: 429 };
    }
  }
  // o IP que pede a prévia é o que conta no limite (não o de quando o pedido nasceu)
  const ok = await db.um(`update pedidos set status = 'gerando', etapa = 'lendo', erro = null, estetica = $2, formato = $3,
    fonte_titulo = $4, ip_hash = $5, respostas = respostas || jsonb_build_object('gostos', $6::jsonb), atualizado_em = now() where id = $1 and (status <> 'gerando' or atualizado_em < now() - interval '${MINUTOS_TRAVADO} minutes')
    returning id`, [p.id, est, fmt, fnt, seg.ipHash(req), JSON.stringify(gst)]);
  if (!ok) return { ok: true };
  montar(p.id).catch((e) => console.error('montar:', e.message));
  return { ok: true };
}

function respostasParaIA(p) {
  return { pedido_id: p.id.slice(0, 8), ...p.respostas, estetica: p.estetica || 'Deixa com a gente', formato: p.formato || 'deitado' };
}

// tipo de folha do caderno, escolhido na tela de finalizar (fica nas respostas do pedido)
const FOLHAS = ['pautada', 'quadriculada', 'pontilhada'];
function comFolha(receita, folha) {
  if (!FOLHAS.includes(folha)) return receita;
  const r = JSON.parse(JSON.stringify(receita));
  r.extras = r.extras || {}; r.extras.caderno = { ...(r.extras.caderno || {}), estilo: folha };
  return r;
}

function comFonte(receita, fonte) {
  const r = JSON.parse(JSON.stringify(receita));
  r.tema = r.tema || {};
  if (fonte) { r.tema.fontes = fonte; delete r.tema.fonte_titulo; delete r.tema.fonte_texto; }
  return r;
}

async function etapa(id, nome, etapas) {
  await db.q('update pedidos set etapa = $2, etapas = coalesce($3, etapas), atualizado_em = now() where id = $1', [id, nome, etapas || null]);
}

// textos da tela "Montando", feitos da receita (nada de texto livre da cliente além do que a IA já filtrou)
function textosDasEtapas(receita) {
  const enf = ((receita.tema && receita.tema.enfeites_pedidos) || []).slice(0, 2).map((x) => String(x).toLowerCase());
  const titulo = receita.capa && receita.capa.titulo;
  return {
    lendo: 'Lendo o que você contou',
    cores: 'Escolhendo as cores',
    paginas: titulo ? `Criando as páginas de "${String(titulo).slice(0, 40)}"` : 'Criando as páginas',
    enfeites: enf.length ? `Colando os enfeites: ${enf.join(' e ')}` : 'Colando os enfeites',
  };
}

async function receitaPadrao(p) {
  const r = await gerador.padrao({ nicho: nichoPrincipal(p) || 'bemestar', estetica: p.estetica || 'Deixa com a gente',
    nome: p.respostas.nome || '', ano: p.respostas.ano, formato: p.formato || 'deitado',
    ...(gerador.capasV3() ? { gostos: p.respostas.gostos || [] } : {}) });   // capas v3: figurinhas da capa
  if (r.status !== 200) throw new Error(`padrão: ${r.status}`);
  const rec = r.json.receita;
  rec.mes_inicio = p.respostas.mes_inicio; rec.semana_comeca = p.respostas.semana_comeca;
  return rec;
}

// renderiza a prévia (PDF real -> imagens) e salva. Devolve info do gerador.
async function salvarPrevia(id, receita, { registrar = false } = {}) {
  await etapa(id, 'enfeites');
  // planner padrão (plano B) não tem nada escrito por ela: nesse caso a prévia fica como é hoje
  const querDela = paginasDelaLigado() && (await db.um('select origem from pedidos where id = $1', [id]))?.origem !== 'plano_b';
  const pedir = (paginasDela) => gerador.gerar(receita, { produto: 'planner', previa: true, registrarEnfeites: registrar, paginasDela });
  let g = querDela ? await pedir(true).catch(() => null) : null;
  if (querDela && g?.status !== 200) console.error('páginas dela: falhou, prévia sem elas');   // a mesma receita, com a prévia de hoje
  if (g?.status !== 200) g = await pedir(false);
  if (g.status !== 200) { const e = new Error(`gerar: ${g.status} ${JSON.stringify(g.json.problemas || '').slice(0, 200)}`); e.gerar = true; throw e; }
  const pngs = (g.json.previa_png_base64 || []).map((b) => Buffer.from(b, 'base64'));
  const info = g.json.info || {};
  const secoes = (info.secoes_detalhe || []).map((s) => ({ rotulo: s.rotulo, paginas: s.paginas }));
  const dela = (g.json.paginas_dela || []).slice(0, 2).filter((d) => secoes[d.secao] && d.png_base64 && d.perto_base64);
  dela.forEach((d, k) => { secoes[d.secao].previa = k; });
  const cliente = await db.pool().connect();
  try {
    await cliente.query('begin');
    await cliente.query('delete from previa_imagens where pedido_id = $1', [id]); // as prévias dos extras mudam junto
    for (let i = 0; i < pngs.length; i++) await cliente.query('insert into previa_imagens (pedido_id, ordem, png) values ($1, $2, $3)', [id, i, pngs[i]]);
    const capas = (g.json.capas_v3 && g.json.capas_v3.modelos) || {};
    for (let k = 0; k < MODELOS_CAPA.length; k++) {
      const b64 = capas[MODELOS_CAPA[k]];
      if (b64) await cliente.query('insert into previa_imagens (pedido_id, ordem, png) values ($1, $2, $3)', [id, ORDEM_CAPA + k, Buffer.from(b64, 'base64')]);
    }
    for (let k = 0; k < dela.length; k++) {
      await cliente.query('insert into previa_imagens (pedido_id, ordem, png) values ($1, $2, $3), ($1, $4, $5)',
        [id, 10 + k, Buffer.from(dela[k].png_base64, 'base64'), 15 + k, Buffer.from(dela[k].perto_base64, 'base64')]);
    }
    const upd = await cliente.query(`update pedidos set receita = $2, paginas = $3, secoes = $4, titulo = $5, observacao = $6, versao_gerador = $7,
      status = 'previa', etapa = null, erro = null, gerado_em = coalesce(gerado_em, now()), atualizado_em = now() where id = $1
      returning gerado_em = now() as primeira, sem_medicao, (select email from contas where id = conta_id) as email`,
    [id, receita, g.json.paginas, JSON.stringify(secoes), (receita.capa && receita.capa.titulo) || 'Meu planner',
      receita.observacoes_para_a_cliente || null, g.json.versao || null]);
    await cliente.query('commit');
    // Lead na Meta = prévia gerada, uma vez por pedido (mesmo event_id do Pixel na tela da prévia; e-mail só em hash)
    const linha = upd.rows[0];
    if (linha && linha.primeira && !linha.sem_medicao) meta.enviar('Lead', { eventId: `lead_${id}`, email: linha.email, url: `${process.env.BASE_URL || ''}/montar` });
  } catch (e) { await cliente.query('rollback'); throw e; } finally { cliente.release(); }
  // miniaturas do caderno e das figurinhas já ficam prontas para a tela de finalizar (sem IA, só desenho)
  if (process.env.EXTRAS_ANTECIPADOS !== 'false') {
    const ped = { id, receita, fonte_titulo: null };
    setImmediate(() => Promise.all(['caderno', 'figurinhas'].map((x) => imagemExtra(ped, x))).catch(() => {}));
  }
  return { paginas: g.json.paginas };
}

async function montar(id) {
  const t0 = Date.now();
  const p = await db.um('select * from pedidos where id = $1', [id]);
  const nicho = nichoPrincipal(p);
  const base = { nicho, props: { estetica: p.estetica, formato: p.formato } };
  let receita; let origem = 'plano_b'; let modelo = null; let motivo = null;
  try {
    if (await teto.liberado()) {
      const r = await gerador.receita({ respostas: respostasParaIA(p), desenhar_enfeites: true });
      if (r.status === 200) {
        receita = r.json.receita; origem = r.json.origem; modelo = r.json.modelo;
        await teto.registrar('anthropic', 'receita', r.json.custo_usd, id);
        await teto.registrar('anthropic', 'enfeite', r.json.custo_enfeites_usd, id);
        if (origem === 'plano_b') motivo = 'ia';
      } else motivo = 'erro';
    } else motivo = 'teto';
    if (!receita) receita = await receitaPadrao(p);
    await db.q('update pedidos set origem = $2 where id = $1', [id, origem]);
    await etapa(id, 'cores', textosDasEtapas(receita));
    await etapa(id, 'paginas');
    try {
      await salvarPrevia(id, comFonte(receita, p.fonte_titulo), { registrar: origem !== 'plano_b' });
    } catch (e) {
      if (!e.gerar || origem === 'plano_b') throw e;
      // receita da IA não desenhou (não devia acontecer: passou na checagem): planner padrão, sem ela perceber
      receita = await receitaPadrao(p); origem = 'plano_b'; motivo = 'erro';
      await db.q('update pedidos set origem = $2 where id = $1', [id, origem]);
      await salvarPrevia(id, comFonte(receita, p.fonte_titulo));
    }
    if (motivo) eventos.gravar('planner_plano_b', { nicho, props: { motivo } });
    eventos.gravar('planner_previa_gerada', { ...base, props: { ...base.props, segundos: Math.round((Date.now() - t0) / 1000), modelo: modelo || 'padrao', tipo: origem } });
  } catch (e) {
    console.error('prévia falhou:', e.message);
    await db.q(`update pedidos set status = case when receita is null then 'falhou' else 'previa' end, etapa = null,
      erro = 'Não deu para montar agora. Tenta de novo em instantes?', atualizado_em = now() where id = $1`, [id]);
    eventos.gravar('planner_previa_falhou', { ...base, props: { ...base.props, motivo: 'erro' } });
  }
}

// ------------------------------------------------------------------ ajuste (até 3, com IA)
async function ajustar(p, texto) {
  const pedido = limpo(texto, 400);
  if (p.status === 'pago') return { erro: 'Esse planner já foi comprado.', status: 409 };
  if (p.status !== 'previa' || !p.receita) return { erro: 'A prévia ainda não está pronta.', status: 409 };
  if (pedido.length < 3) return { erro: 'Conta o que você quer mudar.', status: 400 };
  if (p.ajustes_usados >= LIMITES.ajustes) {
    eventos.gravar('planner_limite_pessoa', { nicho: nichoPrincipal(p), props: { tipo: 'ajustes' } });
    return { erro: 'Você já usou os 3 ajustes deste planner.', status: 429 };
  }
  if (!(await teto.liberado())) return { erro: 'Os ajustes estão pausados até amanhã. Sua prévia continua salva.', status: 503 };
  const ok = await db.um(`update pedidos set status = 'gerando', etapa = 'lendo', erro = null, atualizado_em = now()
    where id = $1 and status = 'previa' returning id`, [p.id]);
  if (!ok) return { ok: true };
  refazer(p, pedido).catch((e) => console.error('ajuste:', e.message));
  return { ok: true };
}

// texto estável (chaves em ordem): o jsonb do Postgres não guarda a ordem das chaves
function canonico(v) {
  if (Array.isArray(v)) return `[${v.map(canonico).join(',')}]`;
  if (v && typeof v === 'object') {
    return `{${Object.keys(v).filter((k) => v[k] !== undefined).sort().map((k) => `${JSON.stringify(k)}:${canonico(v[k])}`).join(',')}}`;
  }
  return JSON.stringify(v === undefined ? null : v);
}

function semMudanca(antes, depois) {
  // a fonte do título é escolha dela fora da IA (trocarFonte): não entra na comparação
  const tira = (r) => canonico({ ...(r || {}), observacoes_para_a_cliente: undefined, pedido_id: undefined,
    tema: { ...((r && r.tema) || {}), fontes: undefined } });
  return tira(antes) === tira(depois);
}

async function refazer(p, pedido) {
  const n = p.ajustes_usados + 1;
  try {
    const r = await gerador.receita({ respostas: respostasParaIA(p), receita_anterior: p.receita, ajuste: pedido, desenhar_enfeites: false });
    if (r.status === 200) await teto.registrar('anthropic', 'ajuste', r.json.custo_usd, p.id);
    if (r.status !== 200 || r.json.origem === 'ajuste_recusado') {
      await db.q(`update pedidos set status = 'previa', etapa = null, atualizado_em = now(),
        erro = 'Não deu para fazer esse ajuste. Tenta escrever de outro jeito? Ele não foi descontado.' where id = $1`, [p.id]);
      return;
    }
    // a IA não conseguiu mudar nada (ex.: passaria do limite de páginas): não conta como ajuste
    if (semMudanca(p.receita, r.json.receita)) {
      const motivo = r.json.receita.observacoes_para_a_cliente;
      await db.q(`update pedidos set status = 'previa', etapa = null, atualizado_em = now(), erro = $2 where id = $1`,
        [p.id, `${motivo ? `${motivo} ` : ''}Esse ajuste não foi descontado.`.slice(0, 500)]);
      return;
    }
    await etapa(p.id, 'paginas');
    await salvarPrevia(p.id, comFonte(r.json.receita, p.fonte_titulo));
    await db.q('update pedidos set ajustes_usados = $2 where id = $1', [p.id, n]);
    eventos.gravar('planner_ajuste_pedido', { nicho: nichoPrincipal(p), props: { n_ajuste: n, estetica: p.estetica, formato: p.formato } });
  } catch (e) {
    await db.q(`update pedidos set status = 'previa', etapa = null, atualizado_em = now(),
      erro = 'Não deu para fazer esse ajuste agora. Tenta de novo em instantes? Ele não foi descontado.' where id = $1`, [p.id]);
  }
}

// ------------------------------------------------------------------ trocar a fonte (sem IA, não conta como ajuste)
async function trocarFonte(p, fonte) {
  const fnt = Object.prototype.hasOwnProperty.call(FONTES, fonte) ? fonte : null;
  if (p.status !== 'previa' && p.status !== 'pago') return { erro: 'A prévia ainda não está pronta.', status: 409 };
  if (p.status === 'pago') return { erro: 'Esse planner já foi comprado.', status: 409 };
  await db.q(`update pedidos set fonte_titulo = $2, status = 'gerando', etapa = 'paginas', atualizado_em = now() where id = $1`, [p.id, fnt]);
  salvarPrevia(p.id, comFonte(p.receita, fnt)).catch(async (e) => {
    console.error('fonte:', e.message);
    await db.q("update pedidos set status = 'previa', etapa = null, erro = 'Não deu para trocar a letra agora.' where id = $1", [p.id]);
  });
  return { ok: true };
}

// ------------------------------------------------------------------ trocar o modelo da capa (sem IA, não conta como ajuste)
async function trocarCapa(p, modelo) {
  if (!capaV3(p)) return { erro: 'Não achamos esse planner.', status: 404 };
  if (!MODELOS_CAPA.includes(modelo)) return { erro: 'Escolhe um dos modelos de capa.', status: 400 };
  if (p.status === 'pago') return { erro: 'Esse planner já foi comprado.', status: 409 };
  if (p.status !== 'previa') return { erro: 'A prévia ainda não está pronta.', status: 409 };
  if (p.receita.modelo_capa === modelo) return { ok: true, modelo };
  const ordem = ORDEM_CAPA + MODELOS_CAPA.indexOf(modelo);
  const cliente = await db.pool().connect();
  try {
    await cliente.query('begin');
    const capa = await cliente.query('select png from previa_imagens where pedido_id = $1 and ordem = $2', [p.id, ordem]);
    if (capa.rows.length) {
      const up = await cliente.query(`update pedidos set receita = jsonb_set(receita, '{modelo_capa}', to_jsonb($2::text)), atualizado_em = now()
        where id = $1 and status = 'previa' returning id`, [p.id, modelo]);
      if (!up.rows.length) { await cliente.query('rollback'); return { erro: 'A prévia ainda não está pronta.', status: 409 }; }
      await cliente.query('update previa_imagens set png = $3 where pedido_id = $1 and ordem = $2', [p.id, 0, capa.rows[0].png]);
      await cliente.query('commit');
      return { ok: true, modelo };
    }
    await cliente.query('rollback');
  } catch (e) { await cliente.query('rollback').catch(() => {}); throw e; } finally { cliente.release(); }
  // sem as imagens prontas (prévia antiga): refaz só o desenho, como na troca de letra
  const receita = { ...p.receita, modelo_capa: modelo };
  await db.q(`update pedidos set status = 'gerando', etapa = 'paginas', atualizado_em = now() where id = $1`, [p.id]);
  salvarPrevia(p.id, comFonte(receita, p.fonte_titulo)).catch(async (e) => {
    console.error('capa:', e.message);
    await db.q("update pedidos set status = 'previa', etapa = null, erro = 'Não deu para trocar a capa agora.' where id = $1", [p.id]);
  });
  return { ok: true, modelo, refazendo: true };
}

// ------------------------------------------------------------------ imagens
async function imagem(id, ordem) {
  const r = await db.um('select png from previa_imagens where pedido_id = $1 and ordem = $2', [id, ordem]);
  return r && r.png;
}

async function nImagens(id) {
  return (await db.um('select count(*)::int as n from previa_imagens where pedido_id = $1 and ordem < 10', [id])).n;
}

// prévia personalizada do caderno (ordem 100) e das figurinhas (200), feita na primeira vez que alguém olha
async function imagemExtra(p, produto) {
  const ordem = produto === 'caderno' ? 100 : 200;
  const ja = await imagem(p.id, ordem);
  if (ja) return ja;
  if (!p.receita) return null;
  const g = await gerador.gerar(comFonte(p.receita, p.fonte_titulo), { produto, previa: true });
  const b64 = g.status === 200 && (g.json.previa_png_base64 || [])[0];
  if (!b64) return null;
  const png = Buffer.from(b64, 'base64');
  // só guarda se a prévia ainda é a mesma (a fonte ou um ajuste podem ter mudado no meio do desenho)
  await db.q(`insert into previa_imagens (pedido_id, ordem, png) select $1, $2, $3
    where exists (select 1 from pedidos where id = $1 and receita = $4::jsonb) on conflict do nothing`, [p.id, ordem, png, JSON.stringify(p.receita)]);
  return png;
}

// ------------------------------------------------------------------ compra
function itensDaCompra(p, { caderno, figurinhas }) {
  const itens = [];
  if (p.status !== 'pago') itens.push('planner');
  if (caderno === true && !p.caderno) itens.push('caderno');
  if (figurinhas === true && !p.figurinhas) itens.push('figurinhas');
  return itens;
}
const totalCentavos = (itens) => itens.reduce((t, k) => t + precos[k].centavos, 0);

async function confirmarPagamento(id, itens, { base, eventId, valorCentavos } = {}) {
  const p = await db.um('select p.*, c.email from pedidos p join contas c on c.id = p.conta_id where p.id = $1', [id]);
  if (!p) return null;
  const recompra = p.status === 'pago';
  await db.q(`update pedidos set status = 'pago', pago_em = coalesce(pago_em, now()), caderno = caderno or $2, figurinhas = figurinhas or $3,
    atualizado_em = now() where id = $1`, [id, itens.includes('caderno'), itens.includes('figurinhas')]);
  const valor = Number.isInteger(valorCentavos) ? valorCentavos : totalCentavos(itens);   // o que foi pago de fato (cupom incluso)
  if (recompra) eventos.gravar('planner_recompra', { nicho: nichoPrincipal(p), props: { tipo: itens.join('+') } });
  else eventos.gravar('planner_pagou', { nicho: nichoPrincipal(p), props: { valor: (valor / 100).toFixed(2), caderno: itens.includes('caderno') ? 'sim' : 'nao' } });
  if (!p.sem_medicao) meta.enviar('Purchase', { eventId, email: p.email, url: `${base || ''}/prontinho`, custom: meta.valor(valor) });
  enviarEntrega({ ...p, status: 'pago' }, { comPdf: !recompra, base })
    .catch((e) => console.error(`e-mail de entrega (pedido ${p.id}):`, e.message));
  return { ok: true };
}

// entrega: e-mail com o PDF do planner anexo (na primeira compra) e o link para Meus planners
async function enviarEntrega(p, { comPdf, base } = {}) {
  const anexos = [];
  if (comPdf) {
    const a = await arquivo(p, 'planner').catch(() => null);
    if (a && a.bytes.length < 30 * 1024 * 1024) anexos.push({ nome: a.nome, base64: a.bytes.toString('base64') });
  }
  const acesso = await links.criarAcesso(p.conta_id, p.id);   // "Baixar meu planner": entra sem pedir código
  // dia do pedido no horário de Brasília, pro assunto "Seu planner Plannita chegou (pedido de 13/12)"
  const data = new Date(p.pago_em || p.criado_em || Date.now())
    .toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit' });
  await email.enviar(p.email, 'entrega', { nome: p.respostas.nome || 'oi', titulo: p.titulo || 'seu planner',
    link: `${base || process.env.BASE_URL || ''}/acesso/${acesso}`, data }, { anexos });
}

// reenvio manual (admin), ex.: o e-mail falhou na hora da compra. Só para pedido pago; erro sobe para quem chamou.
async function reenviarEntrega(id, { base } = {}) {
  const p = await db.um('select p.*, c.email from pedidos p join contas c on c.id = p.conta_id where p.id = $1', [id]);
  if (!p) return { erro: 'Pedido não encontrado', status: 404 };
  if (p.status !== 'pago') return { erro: 'Pedido ainda não está pago', status: 409 };
  await enviarEntrega(p, { comPdf: true, base });
  return { ok: true };
}

// PDF (planner, caderno) ou ZIP (figurinhas), feito da receita salva. Só depois de pago.
async function arquivo(p, produto) {
  if (!PRODUTOS.includes(produto)) return null;
  if (p.status !== 'pago' || (produto !== 'planner' && !p[produto])) return null;
  let rec = comFonte(p.receita, p.fonte_titulo);
  if (produto === 'caderno') rec = comFolha(rec, (p.respostas || {}).caderno_folha);
  const g = await gerador.gerar(rec, { produto });
  if (g.status !== 200) throw new Error(`arquivo: ${g.status}`);
  return { nome: g.json.arquivo || `plannita-${produto}.pdf`, bytes: Buffer.from(g.json.arquivo_base64, 'base64') };
}

// ------------------------------------------------------------------ Meus planners
async function daConta(contaId) {
  const ps = await db.q(`select p.*, (select count(*)::int from previa_imagens i where i.pedido_id = p.id and i.ordem = 0) as tem_capa
    from pedidos p where conta_id = $1 and status in ('previa', 'pago', 'gerando') order by (status = 'pago') desc, criado_em desc`, [contaId]);
  return ps.map((p) => ({ ...publico(p), tem_capa: p.tem_capa > 0 }));
}

module.exports = { semMudanca, FOLHAS, comFolha, LIMITES, ESTETICAS, FONTES, NICHOS, PRODUTOS, validarRespostas, criar, acessar, publico, gerar, ajustar,
  trocarFonte, trocarCapa, MODELOS_CAPA, imagem, nImagens, imagemExtra, itensDaCompra, totalCentavos, confirmarPagamento, reenviarEntrega, arquivo, daConta, montar, travado };
