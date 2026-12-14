// Página inicial v4: galeria de exemplos (personagens fictícias) e a mesma medição da página de venda anterior.
// Eventos: planner_visita (PL.visita), planner_preco_visto { onde: 'venda' } e planner_quero_clique { onde: 'hero' | 'preco' }.
// O preço visto é o da seção do fim (#preco), como na página anterior: o do hero aparece pra todo mundo ao abrir e inflaria o funil.
// Nenhum evento novo. O IniciouPlanner da Meta sai do comum.js nos links com data-meta.
(function () {
  PL.visita(true);
  PL.quandoVisivel(document.getElementById('preco'), () => PL.evento('planner_preco_visto', { onde: 'venda' }));
  document.querySelectorAll('[data-onde]').forEach((a) => a.addEventListener('click', () => PL.evento('planner_quero_clique', { onde: a.dataset.onde })));

  const ROTULO = { capa: 'Capa', anatomia: 'Anatomia', metas: 'Metas', revisao: 'Revisão', rotina: 'Rotina', semana: 'Semana', todo: 'Tarefas',
    pedidos: 'Pedidos', cardapio: 'Cardápio', dividas: 'Dívidas', gastos: 'Gastos', gratidao: 'Gratidão' };
  const EXEMPLOS = [
    { id: 'julia-medicina', nome: 'Medicina', titulo: 'A faculdade da Julia', paginas: ['capa', 'anatomia', 'metas', 'revisao', 'rotina', 'semana', 'todo'],
      texto: 'As notas de anatomia ficam perto do roteiro de revisão e das metas do semestre.' },
    { id: 'ana-loja', nome: 'Loja', titulo: 'Os pedidos da Ana', paginas: ['capa', 'pedidos', 'semana'],
      texto: 'Cliente, peça, pagamento e envio na mesma linha. Dá pra ver o que ainda falta entregar.' },
    { id: 'carol-concurso', nome: 'Concurso', titulo: 'Os estudos da Carol', paginas: ['capa', 'semana', 'todo'],
      texto: 'A Carol separa as matérias por dia e marca o que já estudou pra prova do INSS.' },
    { id: 'patricia-casa', nome: 'Casa', titulo: 'A casa da Patrícia', paginas: ['capa', 'cardapio', 'semana'],
      texto: 'Com o cardápio da semana à vista, a Patrícia sabe o que precisa comprar pra casa.' },
    { id: 'julia-leitura', nome: 'Leitura', titulo: 'As leituras da Júlia', paginas: ['capa', 'semana'],
      texto: 'Entre compromissos e tarefas, a Júlia reserva um tempo pra ler e fazer anotações.' },
    { id: 'debora-financas', nome: 'Finanças', titulo: 'As contas da Débora', paginas: ['capa', 'dividas', 'gastos'],
      texto: 'A Débora acompanha cada parcela e vê o que já conseguiu quitar.' },
    { id: 'helena-calma', nome: 'Gratidão', titulo: 'As pausas da Helena', paginas: ['capa', 'gratidao'],
      texto: 'Uma página pra lembrar o que fez o dia valer a pena, mesmo que seja uma coisa pequena.' },
  ];
  const $ = (q) => document.querySelector(q);

  function botoes(sel, opcoes, ativo, acao) {
    $(sel).replaceChildren(...opcoes.map((t, j) => {
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = t; b.setAttribute('aria-pressed', String(ativo === j)); b.onclick = () => acao(j);
      return b;
    }));
  }

  function mostrar(i, j) {
    const e = EXEMPLOS[i];
    const foto = $('#preview');
    foto.src = `/home/ex-${e.id}-${j}.webp`;
    foto.alt = `${e.titulo} · ${ROTULO[e.paginas[j]]}`;
    $('#title').textContent = e.titulo;
    $('#description').textContent = e.texto;
    botoes('.choices', EXEMPLOS.map((x) => x.nome), i, (n) => mostrar(n, 1));
    botoes('.pages', e.paginas.map((k) => ROTULO[k]), j, (n) => mostrar(i, n));
  }

  mostrar(4, 1);   // como no estudo: a semana das leituras da Júlia
})();
