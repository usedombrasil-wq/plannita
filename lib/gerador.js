// Cliente do serviço Python do gerador (rede privada do Railway). O navegador nunca fala com ele.
// Variáveis: GERADOR_URL (ex.: http://gerador.railway.internal:8000) e GERADOR_TOKEN (segredo compartilhado).
// CAPAS_V3=true (desligada por padrão): pedidos NOVOS ganham os 3 modelos de capa (a IA e o plano B escrevem modelo_capa e
// figurinhas_capa na receita). Quem decide a capa é a receita: com modelo_capa, a capa nova sai na prévia, na troca e no
// PDF mesmo com a flag desligada depois; sem ele, a de antes. Por isso a flag só vai em /receita e /padrao.
const capasV3 = () => process.env.CAPAS_V3 === 'true';
function base() { return (process.env.GERADOR_URL || 'http://127.0.0.1:8000').replace(/\/+$/, ''); }

async function chamar(caminho, { metodo = 'GET', corpo, tempo = 60000 } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (process.env.GERADOR_TOKEN) headers['X-Gerador-Token'] = process.env.GERADOR_TOKEN;
  const r = await fetch(base() + caminho, {
    method: metodo, headers, body: corpo ? JSON.stringify(corpo) : undefined, signal: AbortSignal.timeout(tempo),
  });
  const json = await r.json().catch(() => ({}));
  return { status: r.status, json };
}

module.exports = {
  capasV3,
  gerar: (receita, { produto = 'planner', previa = false, registrarEnfeites = false, paginasDela = false } = {}) =>
    chamar('/gerar', { metodo: 'POST', corpo: { receita, produto, previa, registrar_enfeites: registrarEnfeites, ...(paginasDela ? { paginas_dela: true } : {}) }, tempo: 90000 }),
  // IA da receita (prazo de 30 s + enfeites desenhados em paralelo, até 60 s): espera até 2 minutos
  receita: (corpo) => chamar('/receita', { metodo: 'POST', corpo: { ...corpo, ...(capasV3() ? { capas_v3: true } : {}) }, tempo: 120000 }),
  checar: (receita) => chamar('/checar', { metodo: 'POST', corpo: { receita } }),
  padrao: (dados) => chamar('/padrao', { metodo: 'POST', corpo: { ...dados, ...(capasV3() ? { capas_v3: true } : {}) }, tempo: 20000 }),
  saude: () => chamar('/saude', { tempo: 5000 }),
  enfeitesIa: (status = 'pendentes') => chamar(`/enfeites/ia?status=${encodeURIComponent(status)}`, { tempo: 10000 }),
  decidirEnfeite: (id, aprovar) => chamar(`/enfeites/ia/${encodeURIComponent(id)}`, { metodo: 'POST', corpo: { aprovar: !!aprovar }, tempo: 10000 }),
  relatorioEnfeites: (dias = 7, top = 50) => chamar(`/relatorio/enfeites?dias=${Number(dias) || 7}&top=${Number(top) || 50}`, { tempo: 10000 }),
};
