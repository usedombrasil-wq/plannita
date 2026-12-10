// Prévia com modelo FIXO: só encaixa as respostas em tabelas prontas. Sem IA.
(function () {
  const s = PL.sessao.ler();
  if (!s.nicho || !s.respostas) { location.href = '/comecar'; return; }
  const r = s.respostas;
  const e = PL.esc;
  document.documentElement.dataset.estetica = r.estetica || 'Zen';

  const DIAS = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];
  const lista = (v) => (Array.isArray(v) ? v : []);
  const vazio = (n) => Array.from({ length: n }, () => '');
  function tabela(cab, linhas) {
    return `<table class="t"><tr>${cab.map((c) => `<th>${e(c)}</th>`).join('')}</tr>${
      linhas.map((l) => `<tr>${l.map((c) => `<td>${c ? e(c) : '&nbsp;'}</td>`).join('')}</tr>`).join('')}</table>`;
  }
  const caixas = (itens) => itens.map((i) => `<div class="box">${e(i)}</div>`).join('');
  const folha = (titulo, selo, corpo) => `<div class="folha"><h2>${e(titulo)}</h2>${selo ? `<span class="selo">${e(selo)}</span>` : ''}${corpo}</div>`;

  const SUB = {
    concurso: r.alvo, faculdade: r.curso, financas: r.objetivo,
    bemestar: r.habito, pet: r.nome_pet ? `Pet: ${r.nome_pet}` : '',
  };
  // Capa no padrão do componente Cover: placa rosa com bolinhas, pílula coração, tint e manteiga.
  const COVER = `<svg viewBox="500 0 460 288" width="460" height="288" aria-hidden="true">
    <rect x="520" y="24" width="208" height="240" rx="24" fill="var(--brand)"/>
    <rect x="744" y="24" width="192" height="112" rx="56" fill="var(--heart)"/>
    <rect x="744" y="152" width="96" height="112" rx="24" fill="var(--brand-tint)"/>
    <rect x="856" y="152" width="80" height="112" rx="40" fill="var(--butter)"/>
    <g fill="var(--surface)">${[576, 608, 640, 672].map((x) => [152, 184, 216].map((y) => `<circle cx="${x}" cy="${y}" r="8"/>`).join('')).join('')}</g></svg>`;
  let html = `<div class="folha capa">${COVER}<div class="capa-texto"><p class="capa-de">Planner de</p><h2 class="capa-nome">${e(r.nome)}</h2><p class="capa-tag">${e(SUB[s.nicho] || '')}</p></div></div>`;

  if (s.nicho === 'concurso') {
    const dias = DIAS.filter((d) => lista(r.dias).includes(d));
    const n = Math.min(parseInt(r.horas, 10) || 1, 4);
    const mats = lista(r.materias);
    
    const linhas = Array.from({ length: n }, (_, h) => [`${String(8 + h).padStart(2, '0')}:00`, ...dias.map((_, d) => mats[(d + h) % mats.length])]);
    html += folha('Cronograma de estudos', r.data_prova ? `Prova: ${r.data_prova}` : 'Preparação para concurso', tabela(['Horário', ...dias], linhas));
    html += folha('Simulados e revisões', '', tabela(['Matéria', 'Data', 'Resultado', 'Revisar'], mats.slice(0, 6).map((m) => [m, '', '', ''])));
  }

  if (s.nicho === 'faculdade') {
    const mats = lista(r.materias);
    if (r.organizacao === 'Por semana') {
      const dias = DIAS.filter((d) => lista(r.dias).includes(d));
      html += folha('Minha semana', r.curso, tabela(['', ...dias], [['Estudar', ...dias.map((_, i) => mats[i % mats.length])], ['Revisar', ...vazio(dias.length)]]));
    } else {
      html += folha('Minhas disciplinas', r.curso, tabela(['Disciplina', 'Prova', 'Entrega', 'Revisar'], mats.map((m) => [m, '', '', ''])));
    }
    html += folha('Semana de provas', '', caixas(lista(r.provas).length ? lista(r.provas) : ['Próxima prova', 'Próxima entrega']));
  }

  if (s.nicho === 'financas') {
    html += folha('Metas do mês', r.frequencia ? `Recebo: ${r.frequencia.toLowerCase()}` : '', tabela(['Meta', 'Primeiro passo', 'Prazo'], [[r.objetivo, '', ''], ['', '', '']]));
    html += folha('Gastos por categoria', '', tabela(['Categoria', 'Semana 1', 'Semana 2', 'Semana 3', 'Semana 4'], lista(r.categorias).map((c) => [c, '', '', '', ''])));
    if (lista(r.compromissos).length) html += folha('Compromissos fixos', r.dia_contas ? `Contas: ${r.dia_contas}` : '', caixas(lista(r.compromissos)));
  }

  if (s.nicho === 'bemestar') {
    const n = parseInt(r.dias_semana, 10) || 7;
    html += folha('Meu hábito', `${r.horario || ''} · ${n}x por semana`, tabela(['Hábito', ...DIAS], [[r.habito, ...vazio(7)]]));
    if (lista(r.atividades).length) html += folha('O que me faz bem', '', caixas(lista(r.atividades)));
    html += folha(r.formato === 'Um desafio por mês' ? 'Desafio do mês' : 'Metas da semana', '', caixas(['', '', '']));
  }

  if (s.nicho === 'pet') {
    html += folha('Rotina diária', r.especie_idade, caixas(lista(r.tarefas)));
    html += folha('Registro de vacinas e consultas', '', tabela(['Vacina ou consulta', 'Data', 'Anotações'], (lista(r.vacinas).length ? lista(r.vacinas) : ['', '', '']).map((v) => [v, '', ''])));
    if (r.anotacoes === 'Sim') html += folha('Anotações', '', caixas(['', '', '', '']));
  }

  document.getElementById('folhas').innerHTML = html;
  PL.evento('planner_previa_vista', {}, s.nicho);
  PL.meta('ViewContent');

  const $ = (id) => document.getElementById(id);
  const entrar = Plannita.Button({ label: 'Quero entrar na lista de espera', variant: 'primary', type: 'submit' });
  entrar.id = 'entrar'; entrar.classList.add('pl-btn--largo');
  $('botao-lista').appendChild(entrar);
  $('form-lista').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    $('erro').textContent = '';
    const email = $('email').value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) { $('erro').textContent = 'Confere o e-mail?'; return; }
    if (!$('consentimento').checked) { $('erro').textContent = 'Marque a caixa para receber o aviso do lançamento.'; return; }
    entrar.disabled = true;
    try {
      const eventId = await PL.meta('Lead'); // mesmo id no Pixel e na API de Conversões
      await PL.api('/api/lista', { email, nicho: s.nicho, consentimento: true, visitor_id: PL.vid, respostas_id: s.respostas_id, attr: PL.attr, navegador: PL.navegador, eventId, ...PL.metaIds() });
      // planner_email_ok é gravado pelo servidor quando salva o e-mail.
      PL.sessao.salvar({ na_lista: true });
      $('form-lista').hidden = true; $('ok').hidden = false;
    } catch {
      $('erro').textContent = 'Não conseguimos enviar agora. Tenta de novo em instantes?';
      entrar.disabled = false;
    }
  });
  if (s.na_lista) { $('form-lista').hidden = true; $('ok').hidden = false; }
})();
