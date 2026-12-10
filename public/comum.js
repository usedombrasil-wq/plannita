// Utilidades comuns: id do visitante, utm (primeiro toque), eventos, faixa de teste.
(function () {
  const ls = window.localStorage;
  let vid = ls.getItem('pl_vid');
  if (!vid) { vid = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2)); ls.setItem('pl_vid', vid); }

  const q = new URLSearchParams(location.search);
  const utmAgora = {};
  ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'].forEach((k) => { if (q.get(k)) utmAgora[k] = q.get(k); });
  if (Object.keys(utmAgora).length && !ls.getItem('pl_utm')) ls.setItem('pl_utm', JSON.stringify(utmAgora));
  const utm = JSON.parse(ls.getItem('pl_utm') || '{}');

  function evento(name, props) {
    try {
      const body = JSON.stringify({ name, visitor_id: vid, props: props || {}, utm, path: location.pathname });
      if (navigator.sendBeacon) navigator.sendBeacon('/api/events', new Blob([body], { type: 'application/json' }));
      else fetch('/api/events', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive: true });
    } catch (e) { /* medição nunca quebra a página */ }
  }

  async function api(url, dados) {
    const r = await fetch(url, { method: dados ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json' }, body: dados ? JSON.stringify(dados) : undefined });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(j.erro || 'erro'), { status: r.status, dados: j });
    return j;
  }

  const sessao = {
    ler() { try { return JSON.parse(ls.getItem('pl_sessao') || '{}'); } catch { return {}; } },
    salvar(obj) { ls.setItem('pl_sessao', JSON.stringify({ ...sessao.ler(), ...obj })); },
  };

  function brl(c) { return (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }); }
  function esc(s) { return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

  const config = api('/api/config').catch(() => ({ ambiente: 'teste', checkoutAtivo: false }));
  config.then((c) => {
    if (c.ambiente === 'teste') {
      const f = document.createElement('div');
      f.className = 'faixa-teste';
      f.textContent = 'Ambiente de teste · nome e textos provisórios · nada é cobrado';
      document.body.prepend(f);
    }
  });

  window.PL = { vid, utm, evento, api, sessao, brl, esc, config };
})();
