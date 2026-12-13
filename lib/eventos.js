// Eventos de métrica. Nomes fixos; propriedades numa lista branca. Nunca texto da cliente, nome ou e-mail.
// Nada daqui vai para a Meta (lá só Lead, InitiateCheckout e Purchase, em lib/meta.js).
const store = require('./store');
const PERGUNTAS = require('../content/perguntas.json');

// Fase 1 (plano do Bruno). planner_email_ok, planner_checkout_iniciado e planner_pagou só o servidor grava.
const NAVEGADOR_FASE1 = ['planner_visita', 'planner_nicho_clique', 'planner_form_inicio', 'planner_pergunta', 'planner_form_fim',
  'planner_previa_vista', 'planner_preco_visto', 'planner_quero_clique', 'planner_caderno_opcao'];
const PROPS_FASE1 = ['onde', 'etapa', 'total', 'pergunta_id', 'pulou', 'marcado', 'caderno', 'valor'];

// v2 (aprovados pelo Brenno em 10/12). planner_previa_gerada (servidor) é separado de planner_previa_vista (navegador).
const V2_SERVIDOR = ['planner_previa_gerada', 'planner_ajuste_pedido', 'planner_voz_usada', 'planner_plano_b',
  'planner_previa_falhou', 'planner_limite_pessoa', 'planner_teto_ia', 'planner_pdf_baixado', 'planner_login_codigo',
  'planner_login_ok', 'planner_recompra'];
const V2_NAVEGADOR = ['planner_figurinhas_marcado', 'planner_finalizar_aberto', 'planner_pagamento_erro', 'planner_previa_saiu', 'planner_exemplos_vistos', 'planner_previa_faltou', 'planner_previa_faltou_vista'];
const PROPS_V2 = ['estetica', 'formato', 'n_ajuste', 'segundos', 'modelo', 'motivo', 'tipo'];
// Finalizar aberto, erro ao pagar, saída da prévia e exemplos vistos ficam SÓ no nosso banco: nunca vão para a Meta (Raul, 12/12).
// eventos do navegador com motivo: só estes valores entram (qualquer outra coisa vira "outro"), nunca a mensagem do erro
const MOTIVOS = { planner_pagamento_erro: ['sem_aceite', 'desligado', 'stripe', 'servidor', 'conexao', 'outro'],
  planner_previa_faltou: ['nao_minha_cara', 'caro', 'vou_pensar', 'outro'] };
// pergunta "O que faltou para você levar?" no fim da prévia: desligada por padrão. Desligada, a tela não mostra e o servidor não grava.
// planner_previa_faltou_vista = a pergunta apareceu na tela (para a taxa de resposta): sem nenhuma propriedade.
const PERGUNTA = new Set(['planner_previa_faltou', 'planner_previa_faltou_vista']);
const perguntaLigada = () => process.env.PERGUNTA_PREVIA === 'true';
// alerta para a equipe: gravado, mas fora dos relatórios
const INTERNOS = new Set(['planner_teto_ia']);

const NOMES_NAVEGADOR = new Set([...NAVEGADOR_FASE1, ...V2_NAVEGADOR]);
const V2 = new Set([...V2_SERVIDOR, ...V2_NAVEGADOR]);
const NICHOS_V2 = new Set(['concurso', 'faculdade', 'financas', 'bemestar', 'pet', 'outro']);
const NAVEGADORES = new Set(['instagram', 'facebook', 'tiktok', 'outro']);
const UTM = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'];

function limpo(v, max) { return String(v ?? '').replace(/[\u0000-\u001f]/g, ' ').trim().slice(0, max); }
function utmDe(obj) { const out = {}; for (const k of UTM) if (obj && obj[k]) out[k] = limpo(obj[k], 100); return out; }
function attrDe(a) { return { first: utmDe(a && a.first), last: utmDe(a && a.last) }; }
function visitante(v) { return /^[a-f0-9-]{8,40}$/i.test(String(v || '')) ? v : null; }
function nichoDe(n) { return PERGUNTAS.nichos[n] || NICHOS_V2.has(n) ? n : null; }

function gravar(name, { visitor_id, nicho, attr, navegador, path: p, props } = {}) {
  const v2 = V2.has(name);
  let pr = {};
  for (const k of (v2 ? PROPS_V2 : PROPS_FASE1)) {
    if (props && props[k] !== undefined && props[k] !== null && props[k] !== '') pr[k] = limpo(props[k], 40);
  }
  if (MOTIVOS[name] && !MOTIVOS[name].includes(pr.motivo)) pr.motivo = 'outro';
  if (name === 'planner_previa_faltou_vista') pr = {};
  return store.add('events', {
    name, visitor_id: visitante(visitor_id), nicho: nichoDe(nicho), attr: attrDe(attr),
    navegador: NAVEGADORES.has(navegador) ? navegador : 'outro', path: limpo(p, 60), props: pr,
    ...(INTERNOS.has(name) ? { interno: true } : {}),
  });
}

module.exports = { gravar, perguntaLigada, PERGUNTA, NOMES_NAVEGADOR, V2_SERVIDOR, PROPS_V2, INTERNOS, limpo, attrDe, utmDe, visitante };
