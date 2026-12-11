// Página de venda: visita, preço visto e clique no botão (sem texto da cliente).
(function () {
  PL.visita(true);
  PL.quandoVisivel(document.getElementById('preco'), () => PL.evento('planner_preco_visto', { onde: 'venda' }));
  document.querySelectorAll('[data-onde]').forEach((a) => a.addEventListener('click', () => PL.evento('planner_quero_clique', { onde: a.dataset.onde })));
})();
