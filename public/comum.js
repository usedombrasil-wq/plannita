// Utilidades comuns: id do visitante, utm (primeiro toque), eventos, faixa de teste.
(function () {
  // Nomes próprios do Plannita (nunca os do Dom): planner_vid, planner_attr, planner_sessao.
  const ls = window.localStorage;
  let vid = ls.getItem('planner_vid');
  if (!vid) { vid = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2)); ls.setItem('planner_vid', vid); }

  // Origem: primeiro e último clique com utm.
  const q = new URLSearchParams(location.search);
  const utmAgora = {};
  ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'].forEach((k) => { if (q.get(k)) utmAgora[k] = q.get(k); });
  let attr = {};
  try { attr = JSON.parse(ls.getItem('planner_attr') || '{}'); } catch { attr = {}; }
  if (Object.keys(utmAgora).length) {
    attr = { first: attr.first || utmAgora, last: utmAgora };
    ls.setItem('planner_attr', JSON.stringify(attr));
  }

  const ua = navigator.userAgent || '';
  const navegador = /Instagram/i.test(ua) ? 'instagram' : (/FBAN|FBAV|FB_IAB/i.test(ua) ? 'facebook' : 'outro');

  function nichoAtual() {
    const n = q.get('nicho');
    if (n) return n;
    try { return JSON.parse(ls.getItem('planner_sessao') || '{}').nicho || ''; } catch { return ''; }
  }

  // Nunca mandar resposta, nome ou e-mail em evento: o servidor também filtra.
  function evento(name, props, nicho) {
    try {
      const body = JSON.stringify({ name, visitor_id: vid, nicho: nicho || nichoAtual(), attr, navegador, props: props || {}, path: location.pathname });
      if (navigator.sendBeacon) navigator.sendBeacon('/api/events', new Blob([body], { type: 'application/json' }));
      else fetch('/api/events', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive: true });
    } catch (e) { /* medição nunca quebra a página */ }
  }

  // planner_visita: a página inicial grava sempre; outra página só grava quando é a porta de entrada
  // da aba (ex.: anúncio direto em /comecar?nicho=...). Sem contar duas vezes quem veio da inicial.
  function visita(sempre) {
    let ja = false;
    try { ja = sessionStorage.getItem('planner_entrou') === '1'; sessionStorage.setItem('planner_entrou', '1'); } catch (e) { /* sem sessionStorage */ }
    if (sempre || !ja) evento('planner_visita');
  }

  // Dispara uma vez quando o elemento aparece na tela (ex.: preço visto).
  function quandoVisivel(el, fn) {
    if (!el) return;
    if (!('IntersectionObserver' in window)) { fn(); return; }
    const io = new IntersectionObserver((es) => { if (es.some((x) => x.isIntersecting)) { io.disconnect(); fn(); } }, { threshold: 0.6 });
    io.observe(el);
  }

  async function api(url, dados) {
    const r = await fetch(url, { method: dados ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json' }, body: dados ? JSON.stringify(dados) : undefined });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(new Error(j.erro || 'erro'), { status: r.status, dados: j });
    return j;
  }

  const sessao = {
    ler() { try { return JSON.parse(ls.getItem('planner_sessao') || '{}'); } catch { return {}; } },
    salvar(obj) { ls.setItem('planner_sessao', JSON.stringify({ ...sessao.ler(), ...obj })); },
  };

  function brl(c) { return (c / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }); }
  function esc(s) { return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

  const config = api('/api/config').catch(() => ({ ambiente: 'teste', checkoutAtivo: false }));
  config.then((c) => {
    if (c.ambiente === 'teste') {
      const f = document.createElement('div');
      f.className = 'faixa-teste';
      f.textContent = 'Ambiente de teste · textos provisórios · nada é cobrado';
      document.body.prepend(f);
    }
  });

  // Design system: no máximo 3 cores de apoio por tela, texto ink por cima.
  // Abas e cards de área: só as três primeiras áreas têm cor; bem-estar e pet ficam neutras.
  const COR_NICHO = { concurso: 'var(--butter)', faculdade: 'var(--mint)', financas: 'var(--lilac)' };
  // Estéticas = os 5 modelos de exemplo (mapa aprovado pelo Raul). A arte do card é um recorte da capa.
  const ESTETICAS = [
    { nome: 'Zen', dica: 'minimalista e creme', img: 'zen' },
    { nome: 'Visão', dica: 'zebra e vinho', img: 'visao' },
    { nome: 'Dark Pastel', dica: 'fundo escuro e pastel', img: 'dark-pastel' },
    { nome: 'Syllabus', dica: 'xadrez azul', img: 'syllabus' },
    { nome: 'Plannita 2027', dica: 'chocolate e rosa', img: 'plannita-2027' },
  ];
  function arteEstetica(e) {
    const i = document.createElement('img');
    i.src = `/exemplos/v4/estetica-${e.img}.jpg`; i.alt = ''; i.width = 56; i.height = 56; i.className = 'arte-estetica';
    return i;
  }

  // ---------- Meta (Pixel + API de Conversões), como no Dom ----------
  // Fase 1: desligado pela flag META_PIXEL_ATIVO (servidor), a única trava. O mesmo event_id vai para o Pixel e para o servidor (a Meta deduplica).
  // O servidor só manda ativo/pixel com META_PIXEL_ATIVO=true; nada aqui olha o ambiente.
  const cookie = (n) => (document.cookie.match('(?:^|; )' + n + '=([^;]*)') || [])[1] || null;
  let carregou = null;
  function metaCarregar() {
    carregou = carregou || config.then((c) => {
      if (!(c.meta && c.meta.ativo)) return null; // META_PIXEL_ATIVO desligada: nada da Meta, nem chamada ao servidor
      const pixel = c.meta.pixel;
      if (!pixel) return false;
      // _fbc a partir do fbclid do anúncio (formato da Meta: fb.1.<ms>.<fbclid>)
      const fbclid = q.get('fbclid');
      if (/^[\w-]{1,300}$/.test(fbclid || '') && !(cookie('_fbc') || '').endsWith('.' + fbclid)) {
        document.cookie = `_fbc=fb.1.${Date.now()}.${fbclid}; Max-Age=7776000; Path=/; SameSite=Lax${location.protocol === 'https:' ? '; Secure' : ''}`;
      }
      /* eslint-disable */
      !function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');
      /* eslint-enable */
      window.fbq('set', 'autoConfig', false, pixel); // sem eventos automáticos de clique
      window.fbq('init', pixel);
      return true;
    });
    return carregou;
  }
  const novoId = (nome) => `${nome.toLowerCase()}_${crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2)}`;
  const metaIds = () => ({ fbp: cookie('_fbp'), fbc: cookie('_fbc') });
  // Dispara no Pixel e devolve o event_id para o servidor repetir na API de Conversões.
  // PageView e ViewContent o próprio navegador pede ao servidor; Lead e InitiateCheckout vão junto da chamada da página.
  async function meta(nome) {
    const ok = await metaCarregar();
    if (ok === null) return null;
    const id = novoId(nome);
    if (ok && window.fbq) window.fbq('track', nome, {}, { eventID: id });
    if (nome === 'PageView' || nome === 'ViewContent') {
      try { fetch('/api/meta', { method: 'POST', headers: { 'Content-Type': 'application/json' }, keepalive: true,
        body: JSON.stringify({ evento: nome, eventId: id, path: location.pathname, ...metaIds() }) }).catch(() => {}); } catch (e) { /* medição nunca quebra a página */ }
    }
    return id;
  }
  meta('PageView'); // toda página carregada

  window.PL = { vid, attr, navegador, evento, visita, quandoVisivel, api, sessao, brl, esc, config, COR_NICHO, ESTETICAS, arteEstetica, meta, metaIds };
})();
