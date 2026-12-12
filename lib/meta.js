// Meta: Pixel (navegador) + API de Conversões (servidor), no padrão do Pergunta pro Dom.
// Fase 1 (Raul, 10/12): tudo DESLIGADO. META_PIXEL_ATIVO é a ÚNICA trava, em qualquer ambiente (inclusive produção):
// sem META_PIXEL_ATIVO=true, nenhum script da Meta carrega no navegador, o token nem é lido e nada sai do servidor.
// Liga só com OK do Brenno e do advogado e com verba de tráfego. Nada depende de AMBIENTE.
// Nada aqui pode derrubar a página: todo envio tem tempo limite e erro vira só log (sem token, sem e-mail).
const crypto = require('crypto');

const ATIVO = process.env.META_PIXEL_ATIVO === 'true';
const PIXEL = process.env.META_PIXEL_ID || '3619723811522932'; // id público do pixel (não é segredo)
// Token: META_CAPI_TOKEN ou META_CAPI_TOKEN_FILE (caminho de um arquivo). Nunca é impresso nem gravado.
function lerToken() {
  if (process.env.META_CAPI_TOKEN) return process.env.META_CAPI_TOKEN.trim();
  try { return process.env.META_CAPI_TOKEN_FILE ? require('fs').readFileSync(process.env.META_CAPI_TOKEN_FILE, 'utf8').trim() : ''; } catch { return ''; }
}
const TOKEN = ATIVO ? lerToken() : '';
const TESTE = process.env.META_TEST_EVENT_CODE || '';
const VERSAO = process.env.META_API_VERSION || 'v23.0';
// Com a flag ligada: API envia (com test_event_code quando houver, para testar em "Eventos de teste") e o Pixel carrega.
const PODE_ENVIAR = Boolean(ATIVO && PIXEL && TOKEN);
const PIXEL_NAVEGADOR = ATIVO && PIXEL ? PIXEL : null;

// Eventos (Política final, seção 6, 11/12/2026): PageView, IniciouPlanner (clique em "Criar o meu planner"),
// Lead, InitiateCheckout e Purchase. Nada de ViewContent. Quem recusou no aviso de cookies não manda nenhum.
const EVENTOS = new Set(['PageView', 'IniciouPlanner', 'Lead', 'InitiateCheckout', 'Purchase']);
// Os que o navegador pede para o servidor repetir pela API de Conversões (POST /api/meta). Os outros 3 saem só do servidor.
const DO_NAVEGADOR = new Set(['PageView', 'IniciouPlanner']);
const sha = (s) => crypto.createHash('sha256').update(String(s).trim().toLowerCase()).digest('hex');
const txt = (v, n) => (typeof v === 'string' && v ? v.slice(0, n) : undefined);
const idEvento = (v) => (typeof v === 'string' && /^[\w-]{8,80}$/.test(v) ? v : undefined);

// Monta o corpo do evento. Exportado para teste: nunca leva e-mail em texto, só o hash SHA-256.
// Mínimo combinado com o Jason (10/12): nome, horário, event_id, URL sem parâmetros, e-mail em hash,
// _fbp e _fbc, e valor e moeda só no Purchase. Sem IP, navegador, nome ou respostas.
function montar(nome, { eventId, email, fbp, fbc, url, custom } = {}) {
  return {
    event_name: nome,
    event_time: Math.floor(Date.now() / 1000),
    event_id: idEvento(eventId),
    action_source: 'website',
    event_source_url: txt(String(url || '').split(/[?#]/)[0], 300),
    user_data: {
      em: email ? [sha(email)] : undefined,
      fbp: /^fb\.\d\.\d+\.\d+$/.test(fbp || '') ? fbp : undefined,
      fbc: /^fb\.\d\.\d+\.[\w-]{1,300}$/.test(fbc || '') ? fbc : undefined,
    },
    custom_data: nome === 'Purchase' && custom ? custom : undefined,
  };
}

// Envia para a API de Conversões. Devolve o motivo quando não envia (usado nos testes e no log).
async function enviar(nome, dados = {}, { fetchFn = fetch } = {}) {
  if (!ATIVO) return 'desligado';
  if (!EVENTOS.has(nome)) return 'evento_desconhecido';
  const corpo = { data: [montar(nome, dados)], ...(TESTE ? { test_event_code: TESTE } : {}) };
  // Sem e-mail, _fbp nem _fbc a Meta recusa o evento (erro 2804050, visto no teste de 10/12). O Pixel já cobre esse caso.
  if (!Object.values(corpo.data[0].user_data).some(Boolean)) return 'sem_dados';
  if (!PODE_ENVIAR) {
    console.log(`[meta:local] ${nome}`, JSON.stringify({ event_id: corpo.data[0].event_id, em: !!dados.email }));
    return 'local';
  }
  try {
    const r = await fetchFn(`https://graph.facebook.com/${VERSAO}/${PIXEL}/events?access_token=${encodeURIComponent(TOKEN)}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo), signal: AbortSignal.timeout(8000),
    });
    if (!r.ok) console.warn(`[meta] ${nome}: resposta ${r.status}`);
    return r.ok ? 'enviado' : 'erro';
  } catch (e) {
    console.warn(`[meta] ${nome}: falhou`);
    return 'erro';
  }
}

const valor = (centavos) => ({ currency: 'BRL', value: centavos / 100 });

// Quem clicou em "Recusar" no aviso do rodapé (Política, seção 6) leva o cookie plannita_medicao=recusada.
const recusou = (req) => /(?:^|;\s*)plannita_medicao=recusada(?:;|$)/.test((req && req.headers && req.headers.cookie) || '');

module.exports = { recusou, enviar, montar, valor, sha, idEvento, ATIVO, PIXEL_NAVEGADOR, PODE_ENVIAR, EVENTOS, DO_NAVEGADOR };
