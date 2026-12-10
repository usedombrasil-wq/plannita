(async function () {
  PL.visita(true);
  PL.quandoVisivel(document.getElementById('preco'), () => PL.evento('planner_preco_visto', { onde: 'oferta' }));

  // Coração da marca (componente oficial) nos chips e cards marcados.
  document.querySelectorAll('[data-coracao]').forEach((el) => el.prepend(Plannita.heart(el.classList.contains('card') ? 26 : 14, 'var(--brand)')));

  // Estéticas: ChoiceCard oficial, só para mostrar (a escolha acontece no formulário).
  const cores = document.getElementById('cores');
  PL.ESTETICAS.forEach((e) => {
    const c = Plannita.ChoiceCard({ title: e.nome, hint: e.dica, color: 'transparent', art: PL.arteEstetica(e) });
    const copia = c.cloneNode(true); // cópia sem o clique de seleção: aqui é só vitrine
    copia.tabIndex = -1; copia.setAttribute('aria-disabled', 'true');
    cores.appendChild(copia);
  });

  const P = await PL.api('/api/perguntas');
  const abas = document.getElementById('abas');
  const painel = document.getElementById('painel');

  function mostrar(id) {
    const n = P.nichos[id];
    abas.querySelectorAll('.aba').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.nicho === id)));
    const imgs = n.imagens.length
      ? n.imagens.map((i) => `<img src="/exemplos/${i}.jpg" alt="Exemplo ilustrativo de ${PL.esc(n.titulo)}" loading="lazy">`).join('')
      : '<div class="reservado">[exemplo a criar]</div>';
    painel.innerHTML = `<div>${imgs}${n.imagens.length ? '<p class="rotulo">Exemplo ilustrativo.</p>' : ''}</div>
      <div><h3>${PL.esc(n.titulo)}</h3><p>${PL.esc(n.frase)}</p>
      <a class="pl-btn pl-btn--primary" href="/comecar?nicho=${id}" data-nicho="${id}">Montar o meu</a></div>`;
    painel.querySelector('a').addEventListener('click', () => PL.evento('planner_nicho_clique', { onde: 'botao' }, id));
  }

  // ?nicho= no link (anúncio por nicho) abre a aba certa e segue para o formulário.
  const pedido = new URLSearchParams(location.search).get('nicho');
  const inicial = P.nichos[pedido] ? pedido : Object.keys(P.nichos)[0];
  if (P.nichos[pedido]) {
    document.querySelectorAll('a[href="/comecar"]').forEach((a) => { a.href = `/comecar?nicho=${pedido}`; });
  }

  Object.entries(P.nichos).forEach(([id, n]) => {
    const b = document.createElement('button');
    b.className = 'aba'; b.type = 'button'; b.role = 'tab'; b.dataset.nicho = id; b.textContent = n.titulo;
    const cor = PL.COR_NICHO[id];
    if (cor) { b.dataset.cor = ''; b.style.setProperty('--cor-aba', cor); }
    b.addEventListener('click', () => { mostrar(id); PL.evento('planner_nicho_clique', { onde: 'exemplo' }, id); });
    abas.appendChild(b);
  });
  mostrar(inicial);
})();
