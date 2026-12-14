// Tela 11: os planners da conta. Baixa de novo, compra caderno e figurinhas de um planner que já existe, monta outro.
(function () {
  const { api, url, formatoTxt, data } = window.V2;
  const esc = PL.esc;
  const app = document.getElementById('app');
  let config = { precos: { caderno: { centavos: 990 }, figurinhas: { centavos: 1990 } } };

  function extra(p, k, nome) {
    if (p[k]) return `<a class="pl-btn pl-btn--secondary" href="${url(p.id, `baixar/${k}`)}">Baixar ${nome.toLowerCase()}</a>`;
    return `<button class="pl-btn pl-btn--secondary" type="button" data-comprar="${k}" data-id="${p.id}">+ ${nome} ${PL.brl(config.precos[k].centavos)}</button>`;
  }

  function card(p) {
    const capa = `<img class="capa" src="${url(p.id, 'previa/0.png', { v: p.v })}" alt="" loading="lazy">`;
    if (p.pago) {
      return `<div class="card-planner"><div class="cab">${capa}<div><div class="nome">${esc(p.titulo || 'Meu planner')} ${p.ano || ''}</div>
        <div class="det">Comprado em ${data(p.pago_em)} · ${formatoTxt(p.formato)}</div></div></div>
        <a class="pl-btn pl-btn--primary" href="${url(p.id, 'baixar/planner')}">Baixar planner</a>
        <div class="extras">${extra(p, 'caderno', 'Caderno')}${extra(p, 'figurinhas', 'Figurinhas')}</div></div>`;
    }
    const ate = new Date(new Date(p.criado_em).getTime() + 30 * 86400000);
    return `<div class="card-planner"><div class="cab">${capa}<div><div class="nome">${esc(p.titulo || 'Meu planner')}</div>
      <div class="det">${p.status === 'gerando' ? 'Sendo montado agora' : `Prévia pronta · ainda não comprado · fica salva até ${data(ate)}`}</div>
      <a class="link" href="/montar?pedido=${p.id}" style="display:inline-block;margin-top:6px">Ver prévia e comprar</a></div></div></div>`;
  }

  // Plannita Fé (mesma conta): só aparece se a ponte estiver ligada e a pessoa tiver Bíblia
  function cardBiblia(b) {
    return `<div class="card-planner"><div class="cab"><img class="capa capa-biblia" src="${esc(b.capa)}" alt="" loading="lazy"><div>
      <div class="nome">${esc(b.titulo)}</div><div class="det">${b.pago ? `Plannita Fé${b.criado_em ? ' · desde ' + data(b.criado_em) : ''}` : 'Prévia da Plannita Fé · ainda não comprada'}</div></div></div>
      <a class="pl-btn pl-btn--primary" href="${esc(b.abrir)}">${b.pago ? 'Abrir minha Bíblia' : 'Ver prévia'}</a></div>`;
  }

  async function carregar() {
    let eu;
    try { eu = await api('/api/eu'); } catch (e) { if (e.status === 401) { location.replace('/entrar'); return; } throw e; }
    try { config = Object.assign(config, await api('/api/v2/config')); } catch (e) { /* padrão */ }
    const nome = eu.respostas && eu.respostas.nome;
    app.innerHTML = `<section class="tela">
      <div class="marca-topo"><a href="/"><img src="/ds/logos/plannita-wordmark.svg" alt="Plannita"></a><button class="link" id="sair" type="button">Sair</button></div>
      <h1 class="t1">Oi${nome ? ', ' + esc(nome) : ''}!</h1>
      <p class="sub">Seus planners ficam salvos aqui. Baixa de novo quando quiser.</p>
      ${eu.planners.map(card).join('') + (eu.biblias || []).map(cardBiblia).join('') || '<p class="vazio">Você ainda não tem planners por aqui.</p>'}
      <p class="erro" id="erro" role="alert"></p>
      <div class="rodape-botoes"><button class="pl-btn pl-btn--ghost" id="outro" type="button">Montar outro planner</button>
        <span class="nota">Precisa de ajuda? Responde o e-mail da compra que a gente te ajuda.</span></div></section>`;
    document.getElementById('sair').onclick = async () => { await api('/api/sair', {}).catch(() => {}); location.replace('/'); };
    document.getElementById('outro').onclick = () => {
      // respostas anteriores já preenchidas; o e-mail é o da conta
      const r = eu.respostas || {};
      localStorage.setItem('plannita_montar', JSON.stringify({ respostas: { nichos: r.nichos || [], nome: r.nome || '', ano: r.ano, mes_inicio: r.mes_inicio,
        semana_comeca: r.semana_comeca, aparelho: r.aparelho, texto: r.texto || '' }, email: eu.email, logada: true }));
      location.href = '/montar';
    };
    app.querySelectorAll('[data-comprar]').forEach((b) => b.addEventListener('click', async () => {
      b.disabled = true;
      try {
        const r = await api(`/api/pedido/${b.dataset.id}/comprar`, { [b.dataset.comprar]: true, visitor_id: PL.vid });
        if (r.teste) carregar(); else location.href = r.url;
      } catch (e) {
        b.disabled = false;
        document.getElementById('erro').textContent = e.status === 403 ? 'As vendas abrem em breve.' : e.message;
      }
    }));
  }
  carregar().catch(() => { app.innerHTML = '<section class="tela"><p class="sub">Não deu para carregar agora. Tenta de novo em instantes?</p></section>'; });
})();
