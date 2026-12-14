// Tela 9: depois do pagamento. Mostra os arquivos e como abrir no app.
(function () {
  const { api, url, ICONE } = window.V2;
  const esc = PL.esc;
  const app = document.getElementById('app');
  const id = new URLSearchParams(location.search).get('pedido');
  let est = {}; try { est = JSON.parse(localStorage.getItem('plannita_montar') || '{}'); } catch (e) { /* nada */ }
  const ch = id ? window.V2.chaves.de(id) : null;
  let tentativas = 0;

  function linha(produto, nome, det) {
    return `<div class="linha-arquivo"><img src="${url(id, `previa/${produto}.png`)}" alt="">
      <div class="txt"><div class="nome">${nome}</div><div class="det">${det}</div></div>
      <a class="pl-btn pl-btn--secondary" href="${url(id, `baixar/${produto}`)}">Baixar</a></div>`;
  }

  async function carregar() {
    if (!id) { location.href = '/meus-planners'; return; }
    let p;
    try { p = await api(`/api/pedido/${id}`, null, { chave: ch }); } catch (e) {
      app.innerHTML = `<section class="tela"><h1 class="t1">Seu planner está em Meus planners</h1>
        <p class="sub">Entra com o seu e-mail para baixar.</p><div class="rodape-botoes"><a class="pl-btn pl-btn--primary" href="/entrar">Entrar</a></div></section>`;
      return;
    }
    if (!p.pago) {
      app.innerHTML = `<section class="tela montando"><div class="circulo"><img src="/ds/logos/plannita-coracao.svg" alt=""></div>
        <h1 class="t1">Confirmando o pagamento…</h1><p class="sub">Leva só uns segundos.</p></section>`;
      if (++tentativas < 40) setTimeout(carregar, 3000);
      return;
    }
    const aparelho = (est.respostas && est.respostas.aparelho) || 'ipad';
    const passos = aparelho === 'android'
      ? ['Toca em Baixar PDF e abre no Samsung Notes, Noteshelf ou Xodo.', 'Importa como documento novo.', 'Usa no modo leitura pra tocar nas abas e nos links.',
        'Precisa de mais folhas de tópicos ou anotações? Duplica a página no próprio app e escreve à vontade.']
      : ['Toca em Baixar PDF e escolhe "Abrir no GoodNotes".', 'Importa como documento novo.', 'Usa no modo leitura pra tocar nas abas e nos links.',
        'Precisa de mais folhas de tópicos ou anotações? No GoodNotes, toca e segura a miniatura da página e escolhe "Duplicar".'];
    app.innerHTML = `<section class="tela">
      <div class="icone-ok">${ICONE.ok}</div>
      <h1 class="t1" style="text-align:center">Prontinho${p.nome ? ', ' + esc(p.nome) : ''}!</h1>
      <p class="sub" style="text-align:center">Seu planner está te esperando. Também mandamos pro ${est.email ? esc(est.email) : 'seu e-mail'}.</p>
      <p class="nota" style="text-align:center">Se não achar o e-mail, olha em Promoções ou no spam. Seu planner também fica salvo em Meus planners.</p>
      <div class="cartao">
        <div class="linha-arquivo"><img src="${url(id, 'previa/0.png', { v: p.v })}" alt="">
          <div class="txt"><div class="nome">${esc(p.titulo || 'Seu planner')} ${p.ano || ''}</div><div class="det">PDF com links clicáveis</div></div></div>
        <a class="pl-btn pl-btn--primary" href="${url(id, 'baixar/planner')}" id="baixar">Baixar PDF</a>
        ${p.caderno ? linha('caderno', 'Caderno combinando', 'PDF · pronto') : ''}
        ${p.figurinhas ? linha('figurinhas', 'Figurinhas digitais', 'Arquivo ZIP · pronto') : ''}
      </div>
      <h2 class="t2">Como abrir no ${aparelho === 'android' ? 'tablet' : 'iPad'}</h2>
      <ol class="passos">${passos.map((t, i) => `<li><span>${i + 1}</span>${esc(t)}</li>`).join('')}</ol>
      <div class="rodape-botoes"><a class="pl-btn pl-btn--ghost" href="/meus-planners">Ir para Meus planners</a></div></section>`;
  }
  carregar();
})();
