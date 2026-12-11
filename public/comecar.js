(async function () {
  PL.visita(false);
  const P = await PL.api('/api/perguntas');
  const $ = (id) => document.getElementById(id);
  const salvo = PL.sessao.ler();
  const q = new URLSearchParams(location.search).get('nicho');
  let nicho = P.nichos[q] ? q : (P.nichos[salvo.nicho] ? salvo.nicho : null);
  let respostas = (salvo.nicho === nicho && salvo.rascunho) || {};
  let passo = 0; // 0 = escolher nicho (pulado se já veio pela URL)
  let iniciou = false;
  let aceite = false; // caixa da Política de Privacidade: sempre começa desmarcada

  // Botões oficiais do design system.
  const voltar = Plannita.Button({ label: 'Voltar', variant: 'ghost', onClick: () => { if (passo > 0) { passo--; render(); } } });
  const seguir = Plannita.Button({ label: 'Continuar', variant: 'primary', type: 'submit' });
  voltar.id = 'voltar'; seguir.id = 'seguir';
  $('acoes').append(voltar, seguir);

  const DICA_NICHO = { concurso: 'a partir do edital', faculdade: 'matérias e provas', financas: 'metas e gastos', bemestar: 'hábitos da semana', pet: 'rotina e vacinas' };

  function perguntas() { return nicho ? [...P.comuns, ...P.nichos[nicho].perguntas] : []; }

  function card(props, valor, grupo, multi) {
    const c = Plannita.ChoiceCard({
      ...props,
      onChange: (on) => {
        if (on && !multi) grupo.querySelectorAll('.pl-choice').forEach((x) => { if (x !== c) x.setAttribute('aria-pressed', 'false'); });
        if (props.aoEscolher && on) props.aoEscolher();
      },
    });
    c.dataset.v = valor;
    return c;
  }

  function render() {
    $('erro').textContent = '';
    const lista = perguntas();
    $('barra').style.width = passo === 0 ? '0%' : `${Math.round((passo / lista.length) * 100)}%`;
    $('contador').textContent = passo === 0 ? '' : `Pergunta ${passo} de ${lista.length}`;
    voltar.style.visibility = passo === 0 ? 'hidden' : 'visible';
    const c = $('conteudo');

    if (passo === 0) {
      seguir.style.display = 'none';
      c.innerHTML = '<label class="q">Pra que é o seu planner?</label>';
      const g = document.createElement('div'); g.className = 'escolhas'; g.id = 'nichos';
      Object.entries(P.nichos).forEach(([id, n]) => {
        const k = card({
          title: n.titulo, hint: DICA_NICHO[id], selected: id === nicho,
          color: PL.COR_NICHO[id] || 'var(--bg)',
          art: Plannita.heart(28, PL.COR_NICHO[id] ? 'var(--surface)' : 'var(--brand)'),
          aoEscolher: () => {
            if (nicho !== id) respostas = {};
            nicho = id;
            PL.evento('planner_nicho_clique', { onde: 'botao' }, nicho);
            setTimeout(() => { passo = 1; render(); }, 180);
          },
        }, id, g, false);
        k.dataset.id = id;
        g.appendChild(k);
      });
      c.appendChild(g);
      return;
    }

    seguir.style.display = '';
    const p = lista[passo - 1];
    seguir.textContent = passo === lista.length ? 'Ver a minha prévia' : 'Continuar';
    const v = respostas[p.id];
    c.innerHTML = `<label class="q" for="campo">${PL.esc(p.rotulo)}</label>`;

    if (p.tipo === 'texto' || p.tipo === 'lista') {
      const inp = document.createElement('input');
      inp.type = 'text'; inp.id = 'campo'; inp.autocomplete = 'off';
      inp.maxLength = p.tipo === 'lista' ? 400 : p.max;
      inp.placeholder = p.placeholder || '';
      inp.value = Array.isArray(v) ? v.join(', ') : (v || '');
      c.appendChild(inp);
    } else {
      const multi = p.tipo === 'multipla';
      const sel = multi ? (v || []) : [v];
      const g = document.createElement('div');
      g.dataset.multi = String(multi);
      if (p.id === 'estetica') {
        g.className = 'escolhas';
        PL.ESTETICAS.forEach((e) => g.appendChild(card({ title: e.nome, hint: e.dica, color: 'transparent', art: PL.arteEstetica(e), selected: sel.includes(e.nome) }, e.nome, g, false)));
      } else {
        // Até 4 opções: cards grandes. Mais que isso (dias da semana, 1 a 7): pílulas.
        g.className = p.opcoes.length > 4 ? 'pilulas' : 'escolhas escolhas--sem-arte';
        p.opcoes.forEach((o) => g.appendChild(card({ title: o, selected: sel.includes(o) }, o, g, multi)));
      }
      c.appendChild(g);
    }
    if (p.dica) c.insertAdjacentHTML('beforeend', `<p class="dica">${PL.esc(p.dica)}</p>`);
    if (!p.obrigatoria) c.insertAdjacentHTML('beforeend', '<p class="dica">Opcional: pode deixar em branco.</p>');
    if (passo === lista.length) {
      // Texto A do jurídico -final (03-consentimento, 10/12), sem idade. Obrigatório, começa desmarcado.
      c.insertAdjacentHTML('beforeend', `<label class="check"><input type="checkbox" id="aceite"${aceite ? ' checked' : ''}><span>Concordo que a Plannita use minhas respostas e meu e-mail para montar e entregar o meu planner, inclusive enviando as respostas aos serviços de IA da Anthropic e da OpenAI, nos Estados Unidos, conforme a <a href="/privacidade" target="_blank">Política de Privacidade</a>.</span></label>`);
      $('aceite').addEventListener('change', (e) => { aceite = e.target.checked; });
    }
    if (passo === 1 && !iniciou) { iniciou = true; PL.evento('planner_form_inicio', {}, nicho); }
    const inp = $('campo'); if (inp) inp.focus();
  }

  function lerCampo(p) {
    if (p.tipo === 'texto') return $('campo').value.trim();
    if (p.tipo === 'lista') return $('campo').value.split(',').map((x) => x.trim()).filter(Boolean).slice(0, p.max);
    const sel = [...document.querySelectorAll('#conteudo [data-v][aria-pressed="true"]')].map((b) => b.dataset.v);
    return p.tipo === 'multipla' ? sel : (sel[0] || '');
  }

  $('form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const lista = perguntas();
    const p = lista[passo - 1];
    if (!p) return;
    const v = lerCampo(p);
    if (p.obrigatoria && (!v || (Array.isArray(v) && !v.length))) { $('erro').textContent = 'Responde essa pra continuar.'; return; }
    respostas[p.id] = v;
    PL.sessao.salvar({ nicho, rascunho: respostas });
    const pulou = !v || (Array.isArray(v) && !v.length);
    PL.evento('planner_pergunta', { etapa: passo, total: lista.length, pergunta_id: p.id, pulou: pulou ? 'sim' : 'nao' }, nicho);
    if (passo < lista.length) { passo++; render(); return; }
    if (!aceite) { $('erro').textContent = 'Marque a caixa da Política de Privacidade para ver a sua prévia.'; return; }

    seguir.disabled = true;
    try {
      const r = await PL.api('/api/respostas', { nicho, respostas, visitor_id: PL.vid, aceite: true });
      PL.sessao.salvar({ nicho, respostas: r.respostas, respostas_id: r.id });
      PL.evento('planner_form_fim', {}, nicho);
      location.href = '/previa';
    } catch (err) {
      $('erro').textContent = 'Não conseguimos enviar agora. Tenta de novo em instantes?';
      seguir.disabled = false;
    }
  });

  if (nicho) passo = 1;
  render();
})();
