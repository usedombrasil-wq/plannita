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

  const config = api('/api/config').catch(() => ({ ambiente: '', checkoutAtivo: false })); // sem resposta: sem faixa de teste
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
  // Trava única: META_PIXEL_ATIVO (servidor manda meta.ativo/pixel no /api/config). Nada aqui olha o ambiente.
  // Política final, seção 6 (11/12/2026): PageView em todas as páginas, IniciouPlanner no clique em "Criar o meu planner",
  // Lead, InitiateCheckout e Purchase. Pixel e servidor usam o mesmo event_id (a Meta deduplica).
  // Recusou no aviso de cookies: o Pixel não carrega e nada vai ao servidor. Aceitou ou não escolheu: manda tudo.
  const cookie = (n) => (document.cookie.match('(?:^|; )' + n + '=([^;]*)') || [])[1] || null;
  let carregou = null;
  const recusou = () => cookie('plannita_medicao') === 'recusada';
  const guardarEscolha = (v) => { document.cookie = `plannita_medicao=${v}; Max-Age=${365 * 86400}; Path=/; SameSite=Lax${location.protocol === 'https:' ? '; Secure' : ''}`; };

  // Aviso de cookies (especificação do Theo, aviso-cookies-spec.md): painel fixo no rodapé, sem overlay,
  // Aceitar e Recusar com o mesmo estilo. Enquanto aparece, o corpo ganha espaço embaixo (altura + 24px)
  // para o botão principal nunca ficar atrás dele. Aparece na primeira visita até a pessoa escolher, com o Pixel ligado ou não.
  const ESTILO_AVISO = `
#aviso-cookies { position: fixed; bottom: 12px; left: 12px; right: 12px; z-index: 50; box-sizing: border-box; padding: 16px;
  background: #ffffff; color: #3d2b33; border: 1px solid #f0d6dd; border-radius: 24px; box-shadow: 0 2px 8px rgba(61,43,51,.08);
  font: 500 14px/20px Quicksand, system-ui, sans-serif; }
#aviso-cookies p { margin: 0 0 4px; }
#aviso-cookies a { color: #a8335a; text-decoration: underline; font-weight: 700; }
#aviso-cookies .ac-botoes { display: flex; gap: 8px; margin-top: 12px; }
#aviso-cookies button { flex: 1 1 0; min-height: 48px; padding: 0 24px; border-radius: 999px; border: 2px solid #c23d67;
  background: #ffffff; color: #a8335a; font: 700 15px/1 Quicksand, system-ui, sans-serif; cursor: pointer; }
#aviso-cookies button:hover { background: #ffe3ea; }
#aviso-cookies button:active { transform: translateY(1px); }
#aviso-cookies button:focus-visible { outline: 3px solid #ff9db5; outline-offset: 2px; }
/* celular: mesmo texto e mesmos dois botões, só que mais baixo, para não cobrir as opções nem o botão da página */
@media (max-width: 767px) {
  #aviso-cookies { bottom: 8px; left: 8px; right: 8px; padding: 10px 12px; border-radius: 20px; font-size: 13px; line-height: 17px; }
  #aviso-cookies p { display: inline; }
  #aviso-cookies a { padding: 12px 4px 8px 0; }
  #aviso-cookies .ac-botoes { margin-top: 10px; }
  #aviso-cookies button { min-height: 44px; }
}
@media (min-width: 768px) {
  #aviso-cookies { left: 50%; right: auto; bottom: 24px; transform: translateX(-50%); width: calc(100% - 48px); max-width: 720px;
    display: flex; align-items: flex-end; gap: 16px; }
  #aviso-cookies .ac-texto { flex: 1 1 auto; }
  #aviso-cookies .ac-botoes { flex: 0 0 auto; margin-top: 0; }
  #aviso-cookies button { flex: 0 0 auto; }
}
/* /montar (decisão do Theo, opção a): enquanto o aviso está aberto, a barra do "Continuar" fica fixa no rodapé
   e o aviso empilha logo acima dela, sem sobrepor. Depois da escolha, tudo volta ao normal. */
body.aviso-sobre-barra .rodape-botoes { position: fixed; left: 0; right: 0; bottom: 0; z-index: 49; box-sizing: border-box;
  max-width: 480px; margin: 0 auto; padding: 12px 20px; background: var(--bg, #fff4f1); }`;
  const BARRA_FIXA = location.pathname === '/montar';
  function fecharAviso(d) {
    d.remove(); document.body.style.removeProperty('padding-bottom'); document.body.classList.remove('aviso-sobre-barra');
  }
  function avisoCookies(forcar) {
    if ((!forcar && cookie('plannita_medicao')) || document.getElementById('aviso-cookies')) return;
    if (!document.getElementById('estilo-aviso-cookies')) {
      const st = document.createElement('style'); st.id = 'estilo-aviso-cookies'; st.textContent = ESTILO_AVISO; document.head.appendChild(st);
    }
    const d = document.createElement('div'); d.id = 'aviso-cookies'; d.setAttribute('role', 'region'); d.setAttribute('aria-label', 'Aviso de cookies');
    d.innerHTML = '<div class="ac-texto"><p>Usamos o Pixel da Meta para medir visitas e compras nos nossos anúncios. Você escolhe. '
      + 'Se recusar, o Pixel não carrega no seu navegador.</p> <a href="/privacidade">Política de Privacidade</a></div>'
      + '<div class="ac-botoes"><button type="button" data-v="recusada">Recusar</button><button type="button" data-v="aceita">Aceitar</button></div>';
    d.addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      escolher(b.dataset.v);
      fecharAviso(d);
    });
    document.body.appendChild(d);
    // Fora do /montar: corpo ganha altura do aviso + 24px. No /montar: aviso + barra do "Continuar" + 12px,
    // e o aviso sobe para ficar logo acima da barra (que muda de altura a cada passo, por isso o observador).
    const ajustar = () => {
      if (!d.isConnected) return;
      const barra = BARRA_FIXA && document.querySelector('.rodape-botoes');
      document.body.classList.toggle('aviso-sobre-barra', !!barra);
      const hBarra = barra ? barra.offsetHeight : 0;
      d.style.bottom = barra ? `${hBarra + 8}px` : '';
      document.body.style.paddingBottom = `${d.offsetHeight + (barra ? hBarra + 12 : 24)}px`;
    };
    ajustar(); window.addEventListener('resize', ajustar);
    if (BARRA_FIXA && window.MutationObserver) {
      const app = document.getElementById('app') || document.body;
      const obs = new MutationObserver(() => { if (!d.isConnected) obs.disconnect(); else ajustar(); });
      obs.observe(app, { childList: true, subtree: true });
    }
  }
  function escolher(v) {
    const antes = recusou();
    guardarEscolha(v);
    if (v === 'recusada') { if (window.fbq) window.fbq('consent', 'revoke'); return; }
    if (window.fbq) window.fbq('consent', 'grant');
    if (antes) pageView(); // voltou a aceitar: a medição volta a partir daqui
  }

  function metaCarregar() {
    if (recusou()) return Promise.resolve(null); // vale também para quem recusou depois de a página abrir
    carregou = carregou || config.then((c) => {
      if (!(c.meta && c.meta.ativo)) return null; // META_PIXEL_ATIVO desligada: nada da Meta, nem chamada ao servidor
      if (recusou()) return null;
      const pixel = c.meta.pixel;
      if (!pixel) return false;
      // _fbp e _fbc são gravados pelo próprio Pixel (inclusive o _fbc a partir do fbclid). A Plannita não cria cookies de anúncio.
      /* eslint-disable */
      !function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');
      /* eslint-enable */
      window.fbq('set', 'autoConfig', false, pixel); // sem eventos automáticos de clique
      window.fbq('init', pixel);
      return true;
    }).catch(() => null);
    return carregou.then((ok) => (recusou() ? null : ok));
  }
  const novoId = (nome) => `${nome.toLowerCase()}_${crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2)}`;
  const metaIds = () => ({ fbp: cookie('_fbp'), fbc: cookie('_fbc') });
  // O _fbp só existe depois que o fbevents.js roda: espera até 2 s antes de pedir a cópia ao servidor.
  function esperarFbp() {
    return new Promise((ok) => { let n = 0; const t = setInterval(() => { if (cookie('_fbp') || ++n > 20) { clearInterval(t); ok(); } }, 100); });
  }
  // Pede ao servidor a cópia na API de Conversões (só PageView e IniciouPlanner; os outros 3 já saem do servidor).
  function espelhar(evento, eventId) {
    if (recusou()) return;
    try {
      const body = JSON.stringify({ evento, eventId, ...metaIds(), path: location.pathname });
      if (navigator.sendBeacon) navigator.sendBeacon('/api/meta', new Blob([body], { type: 'application/json' }));
      else fetch('/api/meta', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive: true });
    } catch (e) { /* medição nunca quebra a página */ }
  }
  // Dispara no Pixel e devolve o event_id para o servidor repetir na API de Conversões.
  const PERMITIDOS = ['PageView', 'IniciouPlanner', 'Lead', 'InitiateCheckout', 'Purchase'];
  const PADRAO = ['PageView', 'Lead', 'InitiateCheckout', 'Purchase']; // IniciouPlanner é evento personalizado (trackCustom)
  async function meta(nome, idFixo) {
    if (!PERMITIDOS.includes(nome)) return null;
    const ok = await metaCarregar();
    if (ok === null) return null;
    const id = idFixo || novoId(nome);
    if (ok && window.fbq) window.fbq(PADRAO.includes(nome) ? 'track' : 'trackCustom', nome, {}, { eventID: id });
    return id;
  }
  async function pageView() {
    const id = await meta('PageView');
    if (!id) return;
    await esperarFbp();
    espelhar('PageView', id);
  }
  // "Criar o meu planner" (links com data-meta="IniciouPlanner"): dispara e segura a navegação no máximo 300 ms para o Pixel sair.
  document.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('a[data-meta="IniciouPlanner"]');
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || recusou()) return;
    e.preventDefault();
    let foi = false; const ir = () => { if (!foi) { foi = true; location.href = a.href; } };
    setTimeout(ir, 300);
    meta('IniciouPlanner').then((id) => { if (!id) return ir(); espelhar('IniciouPlanner', id); setTimeout(ir, 120); }).catch(ir);
  });

  const quandoPronto = (f) => (document.body ? f() : document.addEventListener('DOMContentLoaded', f));
  // O aviso aparece sempre na primeira visita (Pixel ligado ou não); o PageView só sai com META_PIXEL_ATIVO e sem recusa.
  quandoPronto(() => avisoCookies(false));
  config.then((c) => { if (c.meta && c.meta.ativo) pageView(); }).catch(() => {});
  // Para mudar a escolha depois (link "Cookies" no rodapé): reabre o aviso.
  document.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('[data-abrir-cookies]');
    if (!a) return;
    e.preventDefault(); avisoCookies(true);
  });

  window.PL = { vid, attr, navegador, evento, visita, quandoVisivel, api, sessao, brl, esc, config, COR_NICHO, ESTETICAS, arteEstetica, meta, metaIds };
})();
