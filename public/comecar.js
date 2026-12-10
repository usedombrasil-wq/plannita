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

  function perguntas() { return nicho ? [...P.comuns, ...P.nichos[nicho].perguntas] : []; }
  function total() { return perguntas().length + 1; }

  function render() {
    $('erro').textContent = '';
    $('barra').style.width = `${Math.round((passo / total()) * 100)}%`;
    $('voltar').style.visibility = passo === 0 ? 'hidden' : 'visible';
    const c = $('conteudo');

    if (passo === 0) {
      $('seguir').style.display = 'none';
      c.innerHTML = `<label class="q">Para que é o seu planner?</label>
        <div class="opcoes" id="nichos">${Object.entries(P.nichos).map(([id, n]) =>
          `<button type="button" data-id="${id}" aria-pressed="${id === nicho}">${PL.esc(n.titulo)}</button>`).join('')}</div>`;
      c.querySelectorAll('[data-id]').forEach((b) => b.addEventListener('click', () => {
        if (nicho !== b.dataset.id) respostas = {};
        nicho = b.dataset.id;
        PL.evento('planner_nicho_clique', { onde: 'botao' }, nicho);
        passo = 1; render();
      }));
      return;
    }

    $('seguir').style.display = '';
    const p = perguntas()[passo - 1];
    $('seguir').textContent = passo === perguntas().length ? 'Ver a minha prévia' : 'Continuar';
    const v = respostas[p.id];
    let campo = '';
    if (p.tipo === 'texto' || p.tipo === 'lista') {
      const val = Array.isArray(v) ? v.join(', ') : (v || '');
      campo = `<input type="text" id="campo" maxlength="${p.tipo === 'lista' ? 400 : p.max}" placeholder="${PL.esc(p.placeholder || '')}" value="${PL.esc(val)}" autocomplete="off">`;
    } else {
      const multi = p.tipo === 'multipla';
      const sel = multi ? (v || []) : [v];
      campo = `<div class="opcoes" data-multi="${multi}">${p.opcoes.map((o) =>
        `<button type="button" data-v="${PL.esc(o)}" aria-pressed="${sel.includes(o)}">${PL.esc(o)}</button>`).join('')}</div>`;
    }
    c.innerHTML = `<label class="q" for="campo">${PL.esc(p.rotulo)}</label>${campo}
      ${p.dica ? `<p class="dica">${PL.esc(p.dica)}</p>` : ''}
      ${p.obrigatoria ? '' : '<p class="dica">Opcional: pode deixar em branco.</p>'}`;
    c.querySelectorAll('[data-v]').forEach((b) => b.addEventListener('click', () => {
      const multi = b.parentElement.dataset.multi === 'true';
      if (!multi) c.querySelectorAll('[data-v]').forEach((x) => x.setAttribute('aria-pressed', 'false'));
      b.setAttribute('aria-pressed', String(b.getAttribute('aria-pressed') !== 'true'));
    }));
    if (passo === 1 && !iniciou) { iniciou = true; PL.evento('planner_form_inicio', {}, nicho); }
    const inp = $('campo'); if (inp) inp.focus();
  }

  function lerCampo(p) {
    if (p.tipo === 'texto') return $('campo').value.trim();
    if (p.tipo === 'lista') return $('campo').value.split(',').map((x) => x.trim()).filter(Boolean).slice(0, p.max);
    const sel = [...document.querySelectorAll('[data-v][aria-pressed="true"]')].map((b) => b.dataset.v);
    return p.tipo === 'multipla' ? sel : (sel[0] || '');
  }

  $('form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const lista = perguntas();
    const p = lista[passo - 1];
    const v = lerCampo(p);
    if (p.obrigatoria && (!v || (Array.isArray(v) && !v.length))) { $('erro').textContent = 'Responda para continuar.'; return; }
    respostas[p.id] = v;
    PL.sessao.salvar({ nicho, rascunho: respostas });
    const pulou = !v || (Array.isArray(v) && !v.length);
    PL.evento('planner_pergunta', { etapa: passo, total: lista.length, pergunta_id: p.id, pulou: pulou ? 'sim' : 'nao' }, nicho);
    if (passo < lista.length) { passo++; render(); return; }

    $('seguir').disabled = true;
    try {
      const r = await PL.api('/api/respostas', { nicho, respostas, visitor_id: PL.vid });
      PL.sessao.salvar({ nicho, respostas: r.respostas, respostas_id: r.id });
      PL.evento('planner_form_fim', {}, nicho);
      location.href = '/previa';
    } catch (err) {
      $('erro').textContent = 'Não deu para salvar agora. Tente de novo.';
      $('seguir').disabled = false;
    }
  });

  $('voltar').addEventListener('click', () => {
    if (passo > 0) { passo--; render(); }
  });

  if (nicho) passo = 1;
  render();
})();
