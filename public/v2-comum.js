// Utilidades das telas da v2: chaves dos pedidos deste aparelho, chamadas à API e ícones.
(function () {
  const ls = window.localStorage;
  const chaves = {
    todas() { try { return JSON.parse(ls.getItem('plannita_chaves') || '{}'); } catch { return {}; } },
    de(id) { return this.todas()[id] || null; },
    guardar(id, chave) { const t = this.todas(); t[id] = chave; ls.setItem('plannita_chaves', JSON.stringify(t)); },
  };
  async function api(url, dados, { chave, metodo } = {}) {
    const h = { 'Content-Type': 'application/json' };
    if (chave) h['X-Pedido-Chave'] = chave;
    const r = await fetch(url, { method: metodo || (dados ? 'POST' : 'GET'), headers: h, credentials: 'same-origin',
      body: dados ? JSON.stringify(dados) : undefined });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(j.erro || 'Algo deu errado. Tenta de novo?'), { status: r.status, dados: j });
    return j;
  }
  // link para imagem/arquivo de um pedido: com a chave do aparelho, ou só o cookie de quem entrou
  function url(id, caminho, extra) {
    const c = chaves.de(id);
    const q = new URLSearchParams(extra || {});
    if (c) q.set('chave', c);
    const s = q.toString();
    return `/api/pedido/${id}/${caminho}${s ? '?' + s : ''}`;
  }
  const ICONE = {
    voltar: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
    check: '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 7.5 L6 10.5 L11 4" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    mic: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>',
    ok: '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#237A4B" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    carta: '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#C23D67" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg>',
  };
  const formatoTxt = (f) => (f === 'em_pe' ? 'em pé' : 'deitado');
  const data = (iso) => (iso ? new Date(iso).toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo' }) : '');
  window.V2 = { chaves, api, url, ICONE, formatoTxt, data };
})();
