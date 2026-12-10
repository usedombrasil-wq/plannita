(async function () {
  PL.evento('visita', { ref: document.referrer ? new URL(document.referrer).hostname : '' });
  document.querySelectorAll('a[href="/comecar"]').forEach((a) => {
    a.addEventListener('click', () => PL.evento('cta_lista', { onde: a.dataset.onde || '' }));
  });

  const P = await PL.api('/api/perguntas');
  const abas = document.getElementById('abas');
  const painel = document.getElementById('painel');

  function mostrar(id) {
    const n = P.nichos[id];
    abas.querySelectorAll('.aba').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.nicho === id)));
    const imgs = n.imagens.length
      ? n.imagens.map((i) => `<img src="/exemplos/${i}.jpg" alt="Exemplo ilustrativo de ${PL.esc(n.titulo)}" loading="lazy">`).join('')
      : '<div class="reservado">[imagem reservada: ainda não existe]</div>';
    painel.innerHTML = `<div>${imgs}<p class="rotulo">Exemplo ilustrativo.</p></div>
      <div><h3>${PL.esc(n.titulo)}</h3><p>${PL.esc(n.frase)}</p>
      <a class="btn" href="/comecar?nicho=${id}" data-nicho="${id}">Montar o meu</a></div>`;
    painel.querySelector('a').addEventListener('click', () => PL.evento('nicho_clicado', { nicho: id, onde: 'abas' }));
  }

  Object.entries(P.nichos).forEach(([id, n], i) => {
    const b = document.createElement('button');
    b.className = 'aba'; b.type = 'button'; b.role = 'tab'; b.dataset.nicho = id; b.textContent = n.titulo;
    b.addEventListener('click', () => mostrar(id));
    abas.appendChild(b);
    if (i === 0) mostrar(id);
  });
})();
