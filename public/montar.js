// Fluxo "Montar o meu planner": pra que é -> sobre você -> conta do seu jeito -> visual -> sua cara -> e-mail -> montando -> prévia -> finalizar.
(function () {
  const { api, url, chaves, ICONE, formatoTxt } = window.V2;
  const $ = (id) => document.getElementById(id);
  const esc = PL.esc;
  const app = $('app');
  const LS = 'plannita_montar';

  const NICHOS = [
    { id: 'faculdade', t: 'Faculdade', h: 'matérias, provas', cor: 'var(--lilac)', svg: '<path d="M3 7l9-4 9 4-9 4z"/><path d="M7 9v5c2 2 8 2 10 0V9"/>' },
    { id: 'concurso', t: 'Concurso', h: 'edital, questões', cor: 'var(--sky)', svg: '<path d="M6 3h9l3 3v15H6z"/><path d="M9 10h6M9 14h6M9 18h3"/>' },
    { id: 'financas', t: 'Metas e grana', h: 'orçamento, sonhos', cor: 'var(--mint)', svg: '<circle cx="12" cy="12" r="8"/><path d="M12 7v10M9.5 9.5c0-1 1-1.5 2.5-1.5s2.5.7 2.5 1.8-1 1.5-2.5 1.7-2.5.7-2.5 1.8 1 1.7 2.5 1.7 2.5-.5 2.5-1.5"/>' },
    { id: 'bemestar', t: 'Bem-estar', h: 'hábitos, humor', cor: 'var(--peach)', svg: '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>' },
    { id: 'pet', t: 'Pet', h: 'vacinas, rotina', cor: 'var(--butter)', svg: '<circle cx="7" cy="9" r="2"/><circle cx="12" cy="6" r="2"/><circle cx="17" cy="9" r="2"/><path d="M8 17c0-3 2-5 4-5s4 2 4 5c0 2-8 2-8 0z"/>' },
    { id: 'outro', t: 'Outra coisa', h: 'conta no passo 3', cor: 'var(--brand-tint)', svg: '<path d="M4 20l4-1 11-11-3-3L5 16z"/><path d="M14 6l3 3"/>' },
  ];
  // só a essência de cada estética, desenhada em CSS (sem texto dentro)
  const CORACAO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-8-5.2-8-11.2A4.6 4.6 0 0 1 12 7a4.6 4.6 0 0 1 8 2.8C20 15.8 12 21 12 21z"/></svg>';
  const ESTETICAS = [
    { nome: 'Zen', base: 'zen', cls: 'q-zen', miolo: '<i class="enso"></i>' },
    { nome: 'Visão', base: 'visao', cls: 'q-visao', miolo: '' },
    { nome: 'Dark Pastel', base: 'dark_pastel', cls: 'q-dark', miolo: '<i class="bolinhas"><b></b><b></b><b></b><b></b></i>' },
    { nome: 'Syllabus', base: 'syllabus', cls: 'q-syllabus', miolo: '' },
    { nome: 'Plannita 2027', base: 'plannita_2027', cls: 'q-plannita', miolo: CORACAO },
  ];
  // "Deixa com a gente": cores e temas tirados do texto dela, sem IA (só palavras conhecidas; o resto a IA decide depois)
  const PALAVRAS = [
    ['girassol', '#E8B93A', '#7FA35A'], ['margarida', '#FBF3DC', '#E8B93A'], ['flor', '#F4A6B8', '#9ED9C7'], ['lua', '#2E2B45', '#F1E3A6'],
    ['estrela', '#2E2B45', '#F9D77E'], ['praia', '#7EC8D8', '#F3DFB8'], ['café', '#6B4A2E', '#E9D8C4'], ['cachorr', '#C08A55', '#FBEBD8'],
    ['gat', '#8C8C99', '#F6D6DC'], ['morango', '#E0566B', '#7FA35A'], ['nuvem', '#BFD9F2', '#FFFFFF'], ['borboleta', '#B9A6E8', '#F4A6B8'],
    ['verde-folha', '#7FA35A'], ['verde folha', '#7FA35A'], ['amarelo', '#E8B93A'], ['rosa', '#F4A6B8'], ['lilás', '#B9A6E8'],
    ['lilas', '#B9A6E8'], ['roxo', '#8E6CC8'], ['azul', '#7FA6D9'], ['verde', '#8CC9A0'], ['laranja', '#F2A25C'], ['vermelho', '#D9534F'],
    ['vinho', '#7A1C2C'], ['bege', '#E6D5BE'], ['marrom', '#6B4A2E'], ['preto', '#2B2B2B'], ['branco', '#FFFFFF'], ['dourado', '#C9A24A'],
    ['coral', '#F08A7A'], ['menta', '#9ED9C7'], ['pêssego', '#F7C59F'], ['cinza', '#A6A6B0'], ['terracota', '#C4693D'], ['nude', '#E8C9B5'],
  ];
  const NEGA = /\b(nada|sem|não|nao|odeio|menos)\b[^.,;!?]{0,18}$/;
  function doTexto(texto) {
    const t = (texto || '').toLowerCase(); const achou = [];
    for (const [p, ...cores] of PALAVRAS) {
      const i = t.indexOf(p); if (i < 0) continue;
      if (NEGA.test(t.slice(Math.max(0, i - 24), i))) continue;                // "nada muito rosa" não conta
      if (achou.some((a) => a.p.includes(p) || p.includes(a.p.split(' ')[0]))) continue;
      achou.push({ p: p === 'cachorr' ? 'cachorro' : p === 'gat' ? 'gato' : p === 'flor' ? 'flores' : p, cores });
      if (achou.length === 3) break;
    }
    const cores = [...new Set(achou.flatMap((a) => a.cores))];
    for (const c of ['#FBF3DC', '#6B4A2E', '#F4A6B8', '#9ED9C7']) if (cores.length < 4 && !cores.includes(c)) cores.push(c);
    const nomes = achou.map((a) => a.p);
    const lista = nomes.length > 1 ? `${nomes.slice(0, -1).join(', ')} e ${nomes[nomes.length - 1]}` : nomes[0];
    return { cores: cores.slice(0, 4), frase: nomes.length ? `Pelo que você contou: ${lista}` : 'Cores e enfeites saem do que você contou', achou: nomes.length > 0 };
  }
  const FONTES = [
    { id: '', nome: 'Automática', amostra: 'A gente escolhe', cls: 'f-auto' },
    { id: 'elegante', nome: 'Elegante', amostra: 'Meu planner', cls: 'f-elegante' },
    { id: 'editorial', nome: 'Editorial suave', amostra: 'Meu planner', cls: 'f-editorial' },
    { id: 'caderno', nome: 'Caderno', amostra: 'Meu planner', cls: 'f-caderno' },
    { id: 'romantica', nome: 'Romântica', amostra: 'Meu planner', cls: 'f-romantica' },
    { id: 'fofa', nome: 'Fofa', amostra: 'Meu planner', cls: 'f-fofa' },
    { id: 'retro', nome: 'Retrô', amostra: 'Meu planner', cls: 'f-retro' },
  ];
  const FOLHAS = [['pautada', 'Pautado'], ['quadriculada', 'Quadriculado'], ['pontilhada', 'Pontilhado']];
  const MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'];
  const ATALHOS = [
    ['+ minha rotina de trabalho', 'Minha rotina: '], ['+ o que eu estudo', 'Eu estudo: '], ['+ cores que eu gosto', 'Cores que eu amo: '],
    ['+ hábitos', 'Hábitos que quero acompanhar: '], ['+ meu pet', 'Meu pet: '],
  ];
  const COR_SECAO = ['var(--butter)', 'var(--mint)', 'var(--lilac)', 'var(--sky)', 'var(--peach)', 'var(--heart)'];
  const hoje = new Date();
  const ANO = hoje.getFullYear() + (hoje.getMonth() >= 9 ? 1 : 0);

  // ------------------------------------------------------------------ estado (fica no aparelho)
  let est = (() => { try { return JSON.parse(localStorage.getItem(LS) || '{}'); } catch { return {}; } })();
  est.respostas = Object.assign({ nichos: [], nome: '', ano: ANO, mes_inicio: 1, semana_comeca: 'segunda', aparelho: 'nao_sei', texto: '' }, est.respostas || {});
  est.estetica = est.estetica || 'Deixa com a gente';
  est.formato = est.formato || 'deitado';
  if (est.fonte === undefined) est.fonte = '';
  const salvar = () => localStorage.setItem(LS, JSON.stringify(est));
  let config = { precos: { planner: { centavos: 2990 }, caderno: { centavos: 990 }, figurinhas: { centavos: 1990 } }, voz: false, limites: { ajustes: 3 } };
  let pedido = null; // o que /api/pedido/:id devolve
  let timer = null;

  const preco = (k) => PL.brl(config.precos[k].centavos);
  const chave = () => (est.pedido ? chaves.de(est.pedido) : null);
  const img = (n, v) => url(est.pedido, `previa/${n}.png`, v ? { v } : null);

  function topo(n, voltar) {
    return `<div class="topo-passo"><button class="voltar" type="button" aria-label="Voltar" data-voltar="${voltar}">${ICONE.voltar}</button>
      <div class="progresso"><div style="width:${Math.round(n * 100 / 6)}%"></div></div><span class="passo-n">${n} de 6</span></div>`;
  }
  function mostrar(html, tela) {
    clearTimeout(timer);
    app.innerHTML = `<section class="tela" data-tela="${tela}">${html}</section>`;
    window.scrollTo(0, 0);
    app.querySelectorAll('[data-voltar]').forEach((b) => b.addEventListener('click', () => ir(b.dataset.voltar)));
    const h1 = app.querySelector('h1'); if (h1) { h1.tabIndex = -1; h1.focus({ preventScroll: true }); }
  }

  // Erro sempre à vista. O aviso de cookies e a barra do botão (presa no rodapé enquanto ele está aberto) tapam a parte de baixo.
  function trazer(el) {
    const aviso = document.getElementById('aviso-cookies');
    const livre = (aviso ? aviso.getBoundingClientRect().top : window.innerHeight) - 12;
    const r = el.getBoundingClientRect();
    if (r.top < 12 || r.bottom > livre) window.scrollBy(0, r.height > livre - 12 ? r.top - 12 : r.top < 12 ? r.top - 12 : r.bottom - livre);
  }
  // falta: o campo que ela precisa preencher; sem ele, mostra a própria mensagem
  function avisarErro(texto, falta) {
    const e = $('erro'); e.textContent = texto;
    const barra = e.closest('.rodape-botoes');
    requestAnimationFrame(() => {                                              // depois que o aviso subir: a mensagem aumenta a barra
      if (!e.isConnected) return;
      if (falta && document.getElementById('aviso-cookies')) trazer(falta);     // aviso aberto: barra e erro já estão presos à vista
      else if (barra) barra.scrollIntoView({ block: 'nearest' });
      else trazer(e);
    });
  }

  function ir(tela, empurrar = true) {
    if (empurrar && history.state?.tela !== tela) history.pushState({ tela }, '', location.pathname + location.search);
    if (tela === 'sair') { location.href = '/'; return; }
    ({ pra, sobre, conta, visual, cara, email, montando, previa, finalizar }[tela] || pra)();
  }
  window.addEventListener('popstate', (e) => ir((e.state && e.state.tela) || 'pra', false));

  // ------------------------------------------------------------------ 1 de 6: pra que é
  function pra() {
    mostrar(`${topo(1, 'sair')}
      <h1 class="t1">Pra que é o seu planner?</h1>
      <p class="sub">Pode marcar mais de um. Isso só dá o ponto de partida.</p>
      <div class="escolhas">${NICHOS.map((n) => `<button type="button" class="pl-choice" data-n="${n.id}" aria-pressed="${est.respostas.nichos.includes(n.id)}">
        <span class="pl-choice__check">${ICONE.check}</span>
        <span class="pl-choice__art" style="background:${n.cor}"><svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#3D2B33" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${n.svg}</svg></span>
        <span class="pl-choice__title">${n.t}</span><span class="pl-choice__hint">${n.h}</span></button>`).join('')}</div>
      <div class="rodape-botoes"><p class="erro" id="erro" role="alert"></p>
        <button class="pl-btn pl-btn--primary" id="seguir" type="button">Continuar</button></div>`, 'pra');
    app.querySelector('[data-voltar]').onclick = () => { location.href = '/'; };
    app.querySelectorAll('[data-n]').forEach((b) => b.addEventListener('click', () => {
      const on = b.getAttribute('aria-pressed') !== 'true';
      b.setAttribute('aria-pressed', on);
      est.respostas.nichos = [...app.querySelectorAll('[data-n][aria-pressed="true"]')].map((x) => x.dataset.n);
      salvar(); $('erro').textContent = '';
    }));
    $('seguir').onclick = () => {
      if (!est.respostas.nichos.length) { $('erro').textContent = 'Escolhe pelo menos uma opção.'; return; }
      PL.evento('planner_form_inicio', {}, est.respostas.nichos[0]);
      ir('sobre');
    };
  }

  // de qual mês a qual mês o planner vai (muda na hora ao tocar no ano ou no mês)
  function periodoTxt(r) {
    const m = r.mes_inicio; const fim = (m + 10) % 12; const anoFim = r.ano + (m > 1 ? 1 : 0);
    return `Seu planner vai de <b>${MESES[m - 1].toLowerCase()} de ${r.ano}</b> até <b>${MESES[fim].toLowerCase()} de ${anoFim}</b>. `
      + 'Nas semanas da virada, os dias de fora ficam apagadinhos.';
  }

  // ------------------------------------------------------------------ 2 de 6: sobre você
  function sobre() {
    const r = est.respostas;
    const escolar = r.mes_inicio === 8 && r.ano === ANO - 1;
    mostrar(`${topo(2, 'pra')}
      <h1 class="t1">Agora um pouquinho sobre você</h1>
      <p class="sub">O nome vai na capa. O resto arruma o calendário.</p>
      <div class="campo"><label for="nome">Como você quer ser chamada?</label>
        <input class="entrada" id="nome" maxlength="40" autocomplete="given-name" value="${esc(r.nome)}" placeholder="Seu nome ou apelido"></div>
      <div class="campo"><span class="rot">Qual ano o planner cobre?</span><div class="anos" data-grupo="ano">
        <button type="button" class="opcao-ano" data-v="normal" aria-pressed="${!escolar}"><b>Ano normal</b><span>janeiro a dezembro de ${ANO}</span></button>
        <button type="button" class="opcao-ano" data-v="escolar" aria-pressed="${escolar}"><b>Ano letivo</b><span>agosto de ${ANO - 1} a julho de ${ANO}</span>
          <small>pra quem segue o calendário da escola ou da faculdade</small></button></div>
        <p class="ajuda-ano" id="periodo">${periodoTxt(r)}</p></div>
      <div class="campo"><label for="mes">Começa em qual mês?</label>
        <select class="entrada" id="mes">${MESES.map((m, i) => `<option value="${i + 1}"${r.mes_inicio === i + 1 ? ' selected' : ''}>${m}</option>`).join('')}</select></div>
      <div class="campo"><span class="rot">Sua semana começa…</span><div class="pilulas" data-grupo="semana">
        <button type="button" class="pilula" data-v="segunda" aria-pressed="${r.semana_comeca === 'segunda'}">na segunda</button>
        <button type="button" class="pilula" data-v="domingo" aria-pressed="${r.semana_comeca === 'domingo'}">no domingo</button></div></div>
      <div class="campo"><span class="rot">Onde você vai usar?</span><div class="pilulas" data-grupo="aparelho">
        <button type="button" class="pilula" data-v="ipad" aria-pressed="${r.aparelho === 'ipad'}">iPad</button>
        <button type="button" class="pilula" data-v="android" aria-pressed="${r.aparelho === 'android'}">Tablet Android</button>
        <button type="button" class="pilula" data-v="nao_sei" aria-pressed="${r.aparelho === 'nao_sei'}">Ainda não sei</button></div></div>
      <div class="rodape-botoes"><button class="pl-btn pl-btn--primary" id="seguir" type="button">Continuar</button></div>`, 'sobre');
    app.querySelectorAll('[data-grupo]').forEach((g) => g.addEventListener('click', (e) => {
      const b = e.target.closest('.pilula, .opcao-ano'); if (!b) return;
      g.querySelectorAll('.pilula, .opcao-ano').forEach((x) => x.setAttribute('aria-pressed', x === b));
      const v = b.dataset.v;
      if (g.dataset.grupo === 'ano') {
        if (v === 'escolar') { r.ano = ANO - 1; r.mes_inicio = 8; } else { r.ano = ANO; if (r.mes_inicio === 8) r.mes_inicio = 1; }
        $('mes').value = r.mes_inicio; $('periodo').innerHTML = periodoTxt(r);
      } else if (g.dataset.grupo === 'semana') r.semana_comeca = v; else r.aparelho = v;
      salvar();
    }));
    $('mes').onchange = (e) => { r.mes_inicio = Number(e.target.value); salvar(); $('periodo').innerHTML = periodoTxt(r); };
    $('nome').oninput = (e) => { r.nome = e.target.value; salvar(); };
    $('seguir').onclick = () => { r.nome = $('nome').value.trim(); salvar(); ir('conta'); };
  }

  // ------------------------------------------------------------------ 3 de 6: conta do seu jeito (com voz)
  const NAVEGADOR_APP = /Instagram|FBAN|FBAV|FB_IAB|TikTok|musical_ly|BytedanceWebview|trill/i.test(navigator.userAgent || '');
  const podeGravar = () => config.voz && !NAVEGADOR_APP && !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);

  function conta() {
    const r = est.respostas;
    mostrar(`${topo(3, 'sobre')}
      <h1 class="t1">Conta como você quer o seu planner</h1>
      <p class="sub">Escreve do seu jeito: sua rotina, o que quer controlar, cores e coisas que você ama.</p>
      <label for="pedido" class="rot" style="font-size:14px;font-weight:700;margin-bottom:8px">Seu pedido</label>
      <div class="caixa-texto"><textarea id="pedido" maxlength="600" placeholder="Ex.: Trabalho de manhã e estudo à noite pra prova da OAB. Quero controlar as matérias e a água. Amo lilás e flores.">${esc(r.texto)}</textarea>
        <span class="contador" id="contador">${r.texto.length} / 600</span></div>
      <div><button type="button" class="voz" id="voz" hidden>${ICONE.mic}<span id="voz-txt">Falar em vez de digitar</span></button></div>
      <p class="erro" id="erro" role="alert"></p>
      <span class="atalhos-rot">Sem ideia? Toca pra adicionar</span>
      <div class="atalhos">${ATALHOS.map(([t], i) => `<button type="button" class="atalho" data-a="${i}">${t}</button>`).join('')}</div>
      <div class="rodape-botoes"><button class="pl-btn pl-btn--primary" id="seguir" type="button">Continuar</button>
        <button class="pl-btn pl-btn--ghost" id="pular" type="button">Pular, quero o básico</button></div>`, 'conta');
    const ta = $('pedido');
    const atualizar = () => { r.texto = ta.value.slice(0, 600); $('contador').textContent = `${r.texto.length} / 600`; salvar(); };
    ta.oninput = atualizar;
    app.querySelectorAll('[data-a]').forEach((b) => b.addEventListener('click', () => {
      const t = ATALHOS[b.dataset.a][1];
      ta.value = (ta.value.trim() ? ta.value.trim() + '\n' : '') + t;
      atualizar(); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length);
    }));
    $('seguir').onclick = () => { atualizar(); ir('visual'); };
    $('pular').onclick = () => { ta.value = ''; atualizar(); ir('visual'); };
    if (podeGravar()) { $('voz').hidden = false; $('voz').onclick = () => gravar(ta, atualizar); }
  }

  let gravador = null;
  async function gravar(ta, atualizar) {
    const bt = $('voz'); const txt = $('voz-txt');
    if (gravador) { gravador.stop(); return; }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch (e) {
      bt.hidden = true; avisarErro('O navegador não deixou gravar. Pode digitar?'); return;
    }
    const tipo = ['audio/webm', 'audio/mp4', 'audio/ogg'].find((t) => MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t)) || '';
    const partes = []; const t0 = Date.now();
    gravador = new MediaRecorder(stream, tipo ? { mimeType: tipo } : undefined);
    gravador.ondataavailable = (e) => e.data.size && partes.push(e.data);
    const relogio = setInterval(() => {
      const s = Math.floor((Date.now() - t0) / 1000);
      txt.textContent = `Gravando ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')} · toque pra parar`;
      if (s >= 90) gravador && gravador.stop();
    }, 250);
    gravador.onstop = async () => {
      clearInterval(relogio); stream.getTracks().forEach((t) => t.stop());
      const segundos = Math.round((Date.now() - t0) / 1000);
      const blob = new Blob(partes, { type: (gravador.mimeType || tipo || 'audio/webm').split(';')[0] });
      gravador = null; partes.length = 0;
      bt.dataset.gravando = 'false'; txt.textContent = 'Entendendo o que você falou…'; bt.disabled = true;
      try {
        const r = await fetch('/api/voz', { method: 'POST', headers: { 'Content-Type': blob.type, 'X-Segundos': String(segundos) }, body: blob });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(j.erro);
        if (j.texto) { ta.value = (ta.value.trim() ? ta.value.trim() + ' ' : '') + j.texto; atualizar(); }
        if (r.status === 503) bt.hidden = true;
      } catch (e) { avisarErro(e.message || 'Não deu para entender o áudio. Tenta de novo ou digita?'); }
      bt.disabled = false; txt.textContent = 'Falar em vez de digitar';
    };
    gravador.start(1000);
    bt.dataset.gravando = 'true';
  }

  // capas v3 (flag CAPAS_V3 no servidor): os 3 modelos já vêm desenhados; trocar é na hora, sem IA e sem gastar ajuste
  const NOME_CAPA = { inicial: 'Inicial', estampa: 'Estampa', ano: 'Ano' };
  function blocoCapas(p) {
    if (!p.capas_v3 || p.pago) return '';
    return `<div class="capas-modelos" id="capas" role="group" aria-label="Modelo da capa">${p.capas_v3.map((m, k) => `<button type="button" class="capa-modelo" data-m="${esc(m)}" data-n="${20 + k}" aria-pressed="${p.capa_modelo === m}">
        <img src="${img(20 + k, p.v)}" alt="" loading="lazy"><span>${esc(NOME_CAPA[m] || m)}</span></button>`).join('')}</div>
      <p class="nota capas-nota">Trocar a capa é na hora e não gasta ajuste.</p>`;
  }

  // ------------------------------------------------------------------ 4 de 6: visual (estética com prévia ao vivo, formato e letra)
  function blocoFontes(atual) {
    return `<div class="fontes" id="fontes">${FONTES.map((f) => `<button type="button" class="fonte ${f.cls}" data-f="${f.id}" aria-pressed="${(atual || '') === f.id}">
      <span class="amostra">${f.amostra}</span><span class="nome">${f.nome}</span></button>`).join('')}</div>`;
  }
  // "Deixa com a gente": capa e semana em miniatura, desenhadas em CSS com as cores tiradas do texto dela
  function miniDeixa(cores, fmt) {
    const [a, b, c, d] = cores;
    const linhas = Array.from({ length: 7 }, () => '<i></i>').join('');
    return `<div class="mini-deixa ${fmt}" aria-label="Capa e semana com as cores do que você contou" role="img">
      <div class="mini-capa" style="background:${a}"><span style="background:${b}"></span><span style="background:${c}"></span><span style="background:${d}"></span></div>
      <div class="mini-semana"><div class="faixa" style="background:${b}"></div><div class="dias">${linhas}</div>
        <div class="lado"><b style="background:${c}"></b><b style="background:${d}"></b><b style="background:${a}"></b></div></div></div>`;
  }
  function visual() {
    const dt = doTexto(est.respostas.texto);
    const coresDeixa = dt.achou ? dt.cores : ['#F4A6B8', '#9ED9C7', '#F9D77E', '#B9A6E8'];
    const fmt = () => (est.formato === 'em_pe' ? 'em_pe' : 'deitado');
    mostrar(`${topo(4, 'conta')}
      <h1 class="t1">E o visual?</h1>
      <p class="sub">Toca numa estética e vê na hora como fica a capa e a semana.</p>
      <figure class="previa-est" id="previa-est"></figure>
      <button type="button" class="deixa" data-e="Deixa com a gente" aria-pressed="${est.estetica === 'Deixa com a gente'}">
        <span class="cores">${coresDeixa.map((c) => `<span style="background:${c}"></span>`).join('')}</span>
        <span><b>Deixa com a gente</b><small>${esc(dt.frase)}</small></span>
        <span class="pl-choice__check" style="display:${est.estetica === 'Deixa com a gente' ? 'flex' : 'none'}">${ICONE.check}</span></button>
      <span class="ou">ou começa de uma destas</span>
      <div class="esteticas">${ESTETICAS.map((e) => `<button type="button" class="est" data-e="${e.nome}" aria-pressed="${est.estetica === e.nome}">
        <span class="quadro ${e.cls}" aria-hidden="true">${e.miolo}</span><span class="nome-est">${e.nome}</span></button>`).join('')}</div>
      <div class="campo" style="margin-top:16px"><span class="rot">Formato da página</span><div class="pilulas" id="formato">
        <button type="button" class="pilula" data-v="deitado" aria-pressed="${est.formato === 'deitado'}">Deitado</button>
        <button type="button" class="pilula" data-v="em_pe" aria-pressed="${est.formato === 'em_pe'}">Em pé</button></div></div>
      <div class="campo"><span class="rot">Letra dos títulos</span>${blocoFontes(est.fonte)}</div>
      <div class="rodape-botoes"><p class="erro" id="erro" role="alert"></p><button class="pl-btn pl-btn--primary" id="seguir" type="button">Continuar</button></div>`, 'visual');
    // imagens prontas (feitas pelo gerador, sem IA): carrega todas do formato pra troca ser instantânea
    const src = (e, parte) => `/esteticas/${e.base}-${fmt()}-${parte}.png`;
    const carregar = () => ESTETICAS.forEach((e) => ['capa', 'semana'].forEach((p) => { const im = new Image(); im.src = src(e, p); }));
    function desenhar() {
      const e = ESTETICAS.find((x) => x.nome === est.estetica);
      $('previa-est').innerHTML = e
        ? `<img class="capa-est" src="${src(e, 'capa')}" alt="Capa na estética ${esc(e.nome)}">
           <img class="semana-est" src="${src(e, 'semana')}" alt="Começo de uma semana na estética ${esc(e.nome)}">
           <figcaption>${esc(e.nome)} · capa e começo da semana</figcaption>`
        : `${miniDeixa(coresDeixa, fmt())}<figcaption>Deixa com a gente · ${dt.achou ? 'cores do que você contou' : 'cores e enfeites saem do que você contar'}</figcaption>`;
    }
    carregar(); desenhar();
    app.querySelectorAll('[data-e]').forEach((b) => b.addEventListener('click', () => {
      est.estetica = b.dataset.e; salvar();
      app.querySelectorAll('[data-e]').forEach((x) => x.setAttribute('aria-pressed', x === b));
      app.querySelector('.deixa .pl-choice__check').style.display = est.estetica === 'Deixa com a gente' ? 'flex' : 'none';
      desenhar();
    }));
    $('formato').addEventListener('click', (e) => {
      const b = e.target.closest('.pilula'); if (!b) return;
      est.formato = b.dataset.v; salvar();
      $('formato').querySelectorAll('.pilula').forEach((x) => x.setAttribute('aria-pressed', x === b));
      carregar(); desenhar();
    });
    $('fontes').addEventListener('click', (e) => {
      const b = e.target.closest('.fonte'); if (!b) return;
      est.fonte = b.dataset.f; salvar();
      $('fontes').querySelectorAll('.fonte').forEach((x) => x.setAttribute('aria-pressed', x === b));
    });
    $('seguir').onclick = () => ir('cara');
  }

  // ------------------------------------------------------------------ 5 de 6: sua cara (gostos, opcional)
  // servem de 13 a 35+; os mais fofos ficam embaixo
  const GOSTOS = [['minimalista', 'Minimalista'], ['plantas', 'Natureza e plantas'], ['cafe', 'Café'], ['flores', 'Flores'], ['viagem', 'Viagem'],
    ['livros', 'Livros'], ['musica', 'Música'], ['academia', 'Esportes e academia'], ['moda', 'Moda'], ['estrelas_lua', 'Céu e estrelas'],
    ['praia', 'Praia'], ['cozinha', 'Cozinha'], ['arte', 'Arte']];
  const GOSTOS_MAIS = [['bichinhos', 'Bichinhos'], ['lacos', 'Laços'], ['doces', 'Doces'], ['frutas', 'Frutas']];
  function cara() {
    const chips = (l) => l.map(([v, n]) => `<button type="button" class="chip-gosto" data-g="${v}" aria-pressed="${(est.gostos || []).includes(v)}">${n}</button>`).join('');
    mostrar(`${topo(5, 'visual')}
      <h1 class="t1">Deixa com a sua cara <span class="opcional">(opcional)</span></h1>
      <p class="sub">A gente usa isso pra escolher as cores e as figurinhas do seu planner. Não muda a organização.</p>
      <div class="campo"><span class="rot">Do que você gosta?</span>
        <div class="chips-gosto" id="gostos">${chips(GOSTOS)}</div>
        <span class="ou">mais opções</span>
        <div class="chips-gosto" id="gostos-mais">${chips(GOSTOS_MAIS)}</div>
        <p class="nota" style="text-align:left;margin:10px 0 0">Pode marcar quantos quiser, ou nenhum.</p></div>
      <div class="rodape-botoes"><p class="erro" id="erro" role="alert"></p>
        <button class="pl-btn pl-btn--primary" id="seguir" type="button">Continuar</button>
        <button class="pl-btn pl-btn--ghost" id="pular" type="button">Pular</button></div>`, 'cara');
    app.querySelectorAll('.chips-gosto').forEach((caixa) => caixa.addEventListener('click', (e) => {
      const b = e.target.closest('.chip-gosto'); if (!b) return;
      const g = b.dataset.g; const l = new Set(est.gostos || []);
      if (l.has(g)) l.delete(g); else l.add(g);
      est.gostos = [...l]; salvar(); b.setAttribute('aria-pressed', l.has(g));
    }));
    const seguir = () => (est.logada ? criarPedido() : ir('email'));
    $('seguir').onclick = seguir;
    $('pular').onclick = () => { est.gostos = []; salvar(); seguir(); };
  }

  // ------------------------------------------------------------------ 6 de 6: e-mail (antes da prévia)
  function email() {
    mostrar(`${topo(6, 'cara')}
      <h1 class="t1">Pra onde a gente manda?</h1>
      <p class="sub">Sua prévia fica salva nesse e-mail. Depois é só entrar com ele, sem senha.</p>
      <div class="campo"><label for="email">Seu e-mail</label>
        <input class="entrada" id="email" type="email" inputmode="email" autocomplete="email" maxlength="120" value="${esc(est.email || '')}" placeholder="voce@email.com"></div>
      <label class="check"><input type="checkbox" id="aceite"><span>Concordo que a Plannita use minhas respostas e meu e-mail para montar e entregar o meu planner, inclusive enviando as respostas aos serviços de IA da Anthropic e da OpenAI, nos Estados Unidos, conforme a <a href="/privacidade" target="_blank">Política de Privacidade</a>.</span></label>
      <label class="check"><input type="checkbox" id="lista"><span>Quero receber e-mails sobre o lançamento e novidades da Plannita. Posso cancelar a qualquer momento pelo link no e-mail. <a href="/privacidade" target="_blank">Política de Privacidade</a></span></label>
      <div class="rodape-botoes"><p class="erro" id="erro" role="alert"></p>
        <button class="pl-btn pl-btn--primary" id="seguir" type="button">Montar o meu planner</button>
        <span class="nota">Ver a prévia não custa nada. Você só paga se gostar.</span></div>`, 'email');
    $('seguir').onclick = async () => {
      const e = $('email').value.trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(e)) { avisarErro('Confere o e-mail? Parece que faltou alguma coisa.', $('email')); return; }
      if (!$('aceite').checked) { avisarErro('Marca a caixa da Política de Privacidade para continuar.', $('aceite').closest('label')); return; }
      est.email = e; salvar();
      await criarPedido({ email: e, aceite: true, lista: $('lista').checked });
    };
  }

  async function criarPedido(extra) {
    const bt = $('seguir'); bt.disabled = true; $('erro') && ($('erro').textContent = '');
    try {
      PL.evento('planner_form_fim', {}, est.respostas.nichos[0]);
      let ped;
      if (est.logada) ped = await api('/api/eu/novo', { respostas: est.respostas, visitor_id: PL.vid }).catch((e) => {
        if (e.status === 401) { est.logada = false; salvar(); ir('email'); return null; }
        throw e;
      });
      else {
        ped = await api('/api/pedido', { ...extra, respostas: est.respostas, visitor_id: PL.vid, attr: PL.attr, navegador: PL.navegador });
      }
      if (!ped) return;
      chaves.guardar(ped.id, ped.chave);
      est.pedido = ped.id; salvar();
      history.replaceState(history.state, '', `/montar?pedido=${ped.id}`);
      await api(`/api/pedido/${ped.id}/gerar`, { estetica: est.estetica, formato: est.formato, fonte: est.fonte || null, gostos: est.gostos || [] }, { chave: ped.chave });
      ir('montando');
    } catch (e) {
      bt.disabled = false;
      const sub = app.querySelector('.sub');
      if ($('erro')) avisarErro(e.message); else if (sub) { sub.textContent = e.message; trazer(sub); }   // quem já entrou cria o pedido na tela do visual
    }
  }

  // ------------------------------------------------------------------ montando
  const ORDEM = ['lendo', 'cores', 'paginas', 'enfeites'];
  async function buscar() { pedido = await api(`/api/pedido/${est.pedido}`, null, { chave: chave() }); return pedido; }

  function montando() {
    const nome = est.respostas.nome;
    mostrar(`<div class="tela montando" style="padding:0;min-height:auto;flex:1">
      <div class="circulo"><img src="/ds/logos/plannita-coracao.svg" alt=""></div>
      <h1 class="t1" style="margin:32px 0 8px;font-size:28px;line-height:34px">Montando o seu planner${nome ? ', ' + esc(nome) : ''}</h1>
      <p class="sub" style="margin:0">Leva menos de um minuto. Pode deixar essa tela aberta.</p>
      <div class="barra-larga"><div id="barra" style="width:8%"></div></div>
      <ul class="etapas" id="etapas"></ul>
      <p class="erro" id="erro" role="alert"></p>
      <div id="acoes" style="width:100%"></div></div>`, 'montando');
    const t0 = Date.now();
    const passo = async () => {
      let p;
      try { p = await buscar(); } catch (e) { timer = setTimeout(passo, 2500); return; }
      if (p.status === 'previa' || p.status === 'pago') { ir('previa'); return; }
      const textos = Object.assign({ lendo: 'Lendo o que você contou', cores: 'Escolhendo as cores', paginas: 'Criando as páginas', enfeites: 'Colando os enfeites' }, p.etapas || {});
      const i = Math.max(0, ORDEM.indexOf(p.etapa));
      $('etapas').innerHTML = ORDEM.map((k, j) => `<li class="${j < i ? 'feita' : j === i && p.status === 'gerando' ? 'agora' : ''}">
        <span class="bola">${j < i ? ICONE.check : ''}</span>${esc(textos[k])}</li>`).join('');
      const s = (Date.now() - t0) / 1000;
      $('barra').style.width = `${Math.min(95, Math.max((i + 1) * 22, s * 1.6))}%`;
      if (p.status === 'falhou' || p.status === 'rascunho') {
        $('erro').textContent = p.erro || 'Não deu para montar agora.';
        $('acoes').innerHTML = '<button class="pl-btn pl-btn--primary" id="denovo" type="button" style="margin-top:20px">Tentar de novo</button>';
        $('denovo').onclick = async () => {
          try { await api(`/api/pedido/${est.pedido}/gerar`, { estetica: est.estetica, formato: est.formato, fonte: est.fonte || null, gostos: est.gostos || [] }, { chave: chave() }); montando(); }
          catch (e) { $('erro').textContent = e.message; }
        };
        return;
      }
      timer = setTimeout(passo, 1500);
    };
    passo();
  }

  // ------------------------------------------------------------------ prévia
  // exemplos preenchidos (imagens fixas, iguais para todo mundo do mesmo nicho): 4 páginas, ou 2 de cada se forem 2
  const NOME_EXEMPLO = { estudante: 'estudante', concurso: 'concurso', mae_casa: 'mãe e casa', empreendedora: 'empreendedora',
    financas: 'finanças', bemestar: 'bem-estar e rotina', leitura: 'leitura' };
  const PAGINAS_EXEMPLO = [['semana', 'Semana'], ['todo', 'To-do'], ['rotina', 'Rotina'], ['nicho', 'Página do tema']];
  // protótipo (PREVIA_PAGINAS_DELA): cada página de dentro do planner dela entra no lugar de um exemplo, para a prévia não crescer.
  // Sai primeiro o exemplo da mesma página que ela já viu na versão dela; depois To-do e Rotina, que dizem menos sobre o tema.
  function trocarExemplos(pags, dela) {
    const fica = pags.slice();
    for (const r of [...dela.map((s) => s.rotulo), 'To-do', 'Rotina', 'Semana']) {
      const i = fica.findIndex((pg) => pg[2] === r);
      if (i >= 0 && pags.length - fica.length < dela.length) fica.splice(i, 1);
    }
    return fica;
  }
  // protótipo, dois temas: sempre pelo menos um exemplo de cada, o tema principal primeiro. Começa pela "Página do tema" de cada um, que é
  // a que mais mostra o tema; as vagas que sobram vão para a Semana, o To-do e a Rotina, de preferência as que ela não viu na versão dela.
  function exemplosDeDois(lista, dela) {
    const [A, B] = lista; const vistas = dela.map((s) => s.rotulo); const [sem, todo, rot, nic] = PAGINAS_EXEMPLO;
    const resto = [[A, ...sem], [B, ...todo], [A, ...rot]].sort((x, y) => vistas.includes(x[2]) - vistas.includes(y[2]));
    const fica = [[A, ...nic], [B, ...nic], ...resto].slice(0, 4 - dela.length);
    return [...fica.filter((x) => x[0] === A), ...fica.filter((x) => x[0] === B)];
  }
  const secoesDela = (p) => (p.secoes || []).filter((s) => Number.isInteger(s.previa)).sort((a, b) => a.previa - b.previa);
  function blocoExemplos(p) {
    const lista = p.exemplos || []; const dela = secoesDela(p);
    if (!lista.length) return '';
    const todos = lista.length > 1
      ? lista.flatMap((n, k) => (k ? [PAGINAS_EXEMPLO[3], PAGINAS_EXEMPLO[1]] : [PAGINAS_EXEMPLO[0], PAGINAS_EXEMPLO[2]]).map((pg) => [n, ...pg]))
      : PAGINAS_EXEMPLO.map((pg) => [lista[0], ...pg]);
    const pags = dela.length && lista.length > 1 ? exemplosDeDois(lista, dela) : trocarExemplos(todos, dela);
    return `<h2 class="t2">Veja como fica preenchido</h2>
      <p class="etiqueta-exemplo">${p.paginas_dela ? 'Exemplos de uso, pra você ver o estilo. O que está escrito à mão neles não vem no seu planner.' : 'Exemplo de uso. Seu planner chega em branco, pronto pra você preencher.'}</p>
      <div class="exemplos">${pags.map(([n, arq, rot]) => `<figure class="pag-previa">
        <figcaption>${esc(rot)} <span>· exemplo ${esc(NOME_EXEMPLO[n] || '')}</span></figcaption>
        <a href="/exemplos-preenchidos/${n}/${arq}.png" target="_blank" rel="noopener"><picture>
          <source media="(max-width: 640px)" srcset="/exemplos-preenchidos/${n}/${arq}-zoom.png">
          <img src="/exemplos-preenchidos/${n}/${arq}.png" alt="${esc(rot)} preenchida, exemplo de uso" loading="lazy"></picture></a></figure>`).join('')}</div>`;
  }

  // protótipo: páginas de dentro do PDF dela, logo depois da capa e do índice (só vêm com PREVIA_PAGINAS_DELA ligada no servidor)
  function paginasDela(p) {
    const ss = secoesDela(p);
    return ss.map((s) => `<figure class="pag-previa pag-dela"><figcaption>${esc(s.rotulo)} <span>· página do seu planner</span></figcaption>
        <a href="${img(10 + s.previa, p.v)}" target="_blank" rel="noopener"><picture>
          <source media="(max-width: 640px)" srcset="${img(15 + s.previa, p.v)}">
          <img src="${img(10 + s.previa, p.v)}" alt="Página ${esc(s.rotulo)} do seu planner" loading="lazy"></picture></a></figure>`).join('')
      + (ss.length ? '<p class="etiqueta-exemplo">O que já está escrito vem pronto no seu planner. As linhas em branco são pra você preencher.</p>' : '');
  }

  const textoQuero = (p) => (p.pago ? 'Ver meus arquivos' : `Quero o meu planner · ${preco('planner')}`);
  // logo depois do título: o que foi montado para ela e, se faltou contar alguma coisa, a frase e o caminho até o campo de ajuste
  function blocoExplicacao(p, podeAjustar) {
    const e = p.explicacao || (p.observacao ? { feito: p.observacao, falta: '' } : null);
    if (!e) return '';
    return `<div class="observacao">${e.feito ? `<p>${esc(e.feito)}</p>` : ''}${e.falta ? `<p>${esc(e.falta)}</p>` : ''}
      ${e.falta && podeAjustar ? '<button type="button" class="pl-btn pl-btn--secondary" id="contar">Contar agora</button>' : ''}</div>`;
  }

  let previaVista = false;
  // saída da prévia sem clicar em "Quero" (fechou, trocou de app ou voltou): uma vez por visita, só no nosso banco.
  // sendBeacon no visibilitychange é o que o iPhone ainda entrega quando a pessoa fecha o app.
  let previaDesde = 0; let previaSaiu = false; let precoNaPrevia = false; let exemplosVistos = false; let abriuImagem = 0;
  function saiuDaPrevia() {
    if (previaSaiu || !pedido || pedido.pago || !app.querySelector('[data-tela="previa"]')) return;
    if (Date.now() - abriuImagem < 3000) return;                              // só foi ver a página ampliada em outra aba
    previaSaiu = true;
    PL.evento('planner_previa_saiu', { tipo: precoNaPrevia ? 'viu_preco' : 'nao_viu_preco', segundos: Math.round((Date.now() - previaDesde) / 1000) }, pedido.nicho);
  }
  app.addEventListener('click', (e) => { if (e.target.closest('a[target="_blank"]')) abriuImagem = Date.now(); });
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') saiuDaPrevia(); });
  window.addEventListener('pagehide', saiuDaPrevia);

  // "O que faltou para você levar?" (PERGUNTA_PREVIA, desligada por padrão): embaixo do botão de comprar, para quem chegou ao botão
  // com o preço e ficou 5 s sem clicar. O lugar já nasce reservado: nada se mexe quando ela aparece. Opcional, sem texto livre, uma vez por planner.
  const FALTOU = [['nao_minha_cara', 'Não ficou a minha cara'], ['caro', 'Achei caro'], ['vou_pensar', 'Vou pensar'], ['outro', 'Outro']];
  let clicouQuero = false;
  const chaveFaltou = () => `plannita_faltou_${est.pedido}`;
  function perguntar(p) {
    try { return !!config.perguntaPrevia && !p.pago && !clicouQuero && !localStorage.getItem(chaveFaltou()); } catch (e) { return false; }
  }
  const blocoFaltou = () => `<div class="faltou" id="faltou" role="group" aria-labelledby="faltou-t"><p id="faltou-t">O que faltou para você levar? <small>(opcional)</small></p>
      <div>${FALTOU.map(([k, t]) => `<button type="button" data-m="${k}">${t}</button>`).join('')}</div></div>`;
  function ligarFaltou(p) {
    const el = $('faltou'); let t = null;
    // olha o lugar da pergunta, não o botão: com o aviso de cookies aberto o botão fica preso no rodapé, e a pergunta ficaria acima
    // dele. Por isso, com o aviso aberto ela não aparece (v2.css); respondido o aviso, o botão volta ao lugar e ela pode aparecer.
    if (!('IntersectionObserver' in window)) return;
    const aparecer = () => {
      if (!el.isConnected) return;
      // aviso de cookies aberto ou aba escondida: ela ainda não veria a pergunta. Espera, e só conta quando aparece de verdade
      if (document.hidden || document.body.classList.contains('aviso-sobre-barra')) { t = setTimeout(aparecer, 500); return; }
      io.disconnect(); el.classList.add('aparece');
      const k = chaveFaltou() + '_vista';                                        // uma vez por planner, só no nosso banco
      try { if (localStorage.getItem(k)) return; localStorage.setItem(k, '1'); } catch (er) { return; }
      PL.evento('planner_previa_faltou_vista', {}, p.nicho);
    };
    const io = new IntersectionObserver((es) => {
      clearTimeout(t);
      if (es[es.length - 1].isIntersecting) t = setTimeout(aparecer, 5000);
    }, { threshold: 0.3 });
    io.observe(el);
    el.addEventListener('click', (e) => {
      const b = e.target.closest('button'); if (!b) return;
      try { localStorage.setItem(chaveFaltou(), '1'); } catch (er) { /* sem armazenamento: pode perguntar de novo */ }
      PL.evento('planner_previa_faltou', { motivo: b.dataset.m }, p.nicho);
      el.innerHTML = '<p role="status">Obrigada por contar.</p>';
    });
  }

  function previa() {
    // Lead = prévia gerada: uma vez por pedido, com o mesmo id que o servidor manda à API de Conversões
    try { const k = `plannita_lead_${est.pedido}`; if (est.pedido && !localStorage.getItem(k)) { localStorage.setItem(k, '1'); PL.meta('Lead', `lead_${est.pedido}`); } } catch (e) { /* medição nunca quebra a página */ }
    const p = pedido;
    if (!p) { buscar().then(previa).catch(() => ir('pra')); return; }
    if (p.status === 'gerando') { ir('montando', false); return; }
    const n = Math.max(1, p.n_imagens || 4);
    const nome = p.nome || est.respostas.nome;
    const restam = p.ajustes_restantes;
    mostrar(`<div class="topo-passo" style="justify-content:space-between"><button class="voltar" type="button" aria-label="Voltar" data-voltar="sair">${ICONE.voltar}</button>
        <span class="selo">Feito só pra você</span></div>
      <h1 class="t1 menor">Olha o seu planner${nome ? ', ' + esc(nome) : ''}</h1>
      ${blocoExplicacao(p, restam > 0 && !p.pago)}
      <div class="previa-dela">${Array.from({ length: Math.min(n, 2) }, (_, i) => `<figure class="pag-previa">
        <figcaption>${['A sua capa', 'O seu índice'][i] || 'Página ' + (i + 1)}</figcaption>
        <a href="${img(i, p.v)}" target="_blank" rel="noopener"><img src="${img(i, p.v)}" alt="${['Capa', 'Índice'][i] || 'Página'} do seu planner" ${i ? 'loading="lazy"' : ''}></a></figure>${i ? '' : `${blocoCapas(p)}<button class="pl-btn pl-btn--primary" id="quero-topo" type="button">${textoQuero(p)}</button>`}`).join('')}${paginasDela(p)}</div>
      ${blocoExemplos(p)}
      <h2 class="t2">O que vem dentro</h2>
      <ul class="lista-secoes">${(p.secoes || []).map((s, i) => `<li><span><span class="bolinha" style="background:${COR_SECAO[i % COR_SECAO.length]}"></span>${esc(s.rotulo)}</span>
        <span class="pg">${s.paginas} ${s.paginas === 1 ? 'página' : 'páginas'}</span></li>`).join('')}
        <li class="sempre"><span>${p.paginas || ''} páginas no total, com abas e links</span><span>${formatoTxt(p.formato)}</span></li></ul>
      <h2 class="t2">Letra dos títulos</h2>
      ${blocoFontes(p.fonte)}
      <p class="nota" style="text-align:left;margin:6px 0 0">Trocar a letra é na hora e não gasta ajuste.</p>
      <h2 class="t2" id="titulo-ajuste" style="margin-bottom:6px;scroll-margin-top:16px">Quer mudar alguma coisa?</h2>
      <p class="sub" style="font-size:14px;line-height:20px;margin-bottom:10px">${restam > 0 ? `Escreve aqui e a gente refaz a prévia. Você ainda tem ${restam} ${restam === 1 ? 'ajuste' : 'ajustes'}.` : 'Você já usou os 3 ajustes deste planner.'}</p>
      ${restam > 0 ? `<div class="ajuste"><label for="ajuste" style="position:absolute;width:1px;height:1px;overflow:hidden">Seu ajuste</label>
        <input class="entrada" id="ajuste" maxlength="400" placeholder="Ex.: tira a água e põe treino">
        <button type="button" class="pl-btn pl-btn--secondary" id="ajustar">Ajustar</button></div>` : ''}
      <p class="erro" id="erro" role="alert">${p.erro ? esc(p.erro) : ''}</p>
      <div class="rodape-botoes">
        <button class="pl-btn pl-btn--primary" id="quero" type="button">${textoQuero(p)}</button>
        <span class="nota">O PDF final é igualzinho a esta prévia.</span></div>${perguntar(p) ? blocoFaltou() : ''}`, 'previa');
    if ($('faltou')) ligarFaltou(p);
    if (!previaVista) { previaVista = true; previaDesde = Date.now(); PL.evento('planner_previa_vista', {}, p.nicho); }
    if (!p.pago && !exemplosVistos) contarExemplos(p.nicho);
    // com o aviso de cookies aberto, a barra do botão fica presa no rodapé: o preço aparece sem a pessoa rolar a prévia
    if (!p.pago) PL.quandoVisivel($('quero'), () => {
      precoNaPrevia = true;
      PL.evento('planner_preco_visto', document.body.classList.contains('aviso-sobre-barra') ? { onde: 'previa_fixa' } : {}, p.nicho);
    });
    // o botão de cima também mostra o preço: registro separado, para "chegou ao botão do fim" continuar comparável com antes
    if (!p.pago) PL.quandoVisivel($('quero-topo'), () => { precoNaPrevia = true; PL.evento('planner_preco_visto', { onde: 'previa_topo' }, p.nicho); });
    if ($('contar')) $('contar').onclick = () => {
      $('ajuste').focus({ preventScroll: true });                               // dentro do toque: é o que abre o teclado no iPhone
      $('titulo-ajuste').scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    };
    $('fontes').addEventListener('click', async (e) => {
      const b = e.target.closest('.fonte'); if (!b || b.getAttribute('aria-pressed') === 'true' || p.pago) return;
      est.fonte = b.dataset.f; salvar();
      try { await api(`/api/pedido/${est.pedido}/fonte`, { fonte: est.fonte || null }, { chave: chave() }); esperarRefazer('Trocando a letra…'); }
      catch (er) { avisarErro(er.message); }
    });
    if ($('capas')) $('capas').addEventListener('click', async (e) => {
      const b = e.target.closest('.capa-modelo'); if (!b || b.getAttribute('aria-pressed') === 'true' || p.pago) return;
      const capa = app.querySelector('.previa-dela .pag-previa'); const foto = capa.querySelector('img'); const link = capa.querySelector('a');
      const antes = { m: p.capa_modelo, src: foto.src, href: link.href };
      const marcar = (m) => $('capas').querySelectorAll('.capa-modelo').forEach((x) => x.setAttribute('aria-pressed', x.dataset.m === m));
      marcar(b.dataset.m); foto.src = link.href = img(Number(b.dataset.n), p.v);   // a imagem já está pronta: troca na hora
      try {
        const x = await api(`/api/pedido/${est.pedido}/capa`, { modelo: b.dataset.m }, { chave: chave() });
        p.capa_modelo = b.dataset.m;
        if (x && x.refazendo) esperarRefazer('Trocando a capa…');
      } catch (er) { marcar(antes.m); foto.src = antes.src; link.href = antes.href; avisarErro(er.message); }
    });
    if ($('ajustar')) $('ajustar').onclick = async () => {
      const texto = $('ajuste').value.trim();
      if (texto.length < 3) { avisarErro('Conta o que você quer mudar.'); return; }
      try { await api(`/api/pedido/${est.pedido}/ajuste`, { texto }, { chave: chave() }); esperarRefazer('Refazendo a sua prévia…'); }
      catch (er) { avisarErro(er.message); }
    };
    const quero = (onde) => () => {
      if (p.pago) { location.href = `/prontinho?pedido=${est.pedido}`; return; }
      PL.evento('planner_quero_clique', { onde }, p.nicho);
      clicouQuero = true;
      ir('finalizar');
    };
    // preso no rodapé pelo aviso de cookies, o toque não é de quem chegou ao fim da página
    $('quero').onclick = () => quero(document.body.classList.contains('aviso-sobre-barra') ? 'previa_fixa' : 'previa')();
    $('quero-topo').onclick = quero('previa_topo');
  }

  // exemplos vistos: só depois que a capa e o índice carregaram (antes disso os exemplos sobem sozinhos na tela) e com 1 s à vista
  async function contarExemplos(nicho) {
    const alvo = app.querySelector('.exemplos .pag-previa');
    if (!alvo || !('IntersectionObserver' in window)) return;
    await Promise.all([...app.querySelectorAll('.previa-dela img')].map((i) => { i.loading = 'eager'; return i.complete ? null : new Promise((r) => { i.onload = i.onerror = r; }); }));
    let t = null;
    const io = new IntersectionObserver((es) => {
      clearTimeout(t);
      if (es[es.length - 1].isIntersecting) t = setTimeout(() => { io.disconnect(); if (!exemplosVistos && alvo.isConnected) { exemplosVistos = true; PL.evento('planner_exemplos_vistos', {}, nicho); } }, 1000);
    }, { threshold: 0.6 });
    io.observe(alvo);
  }

  function esperarRefazer(msg) {
    app.querySelectorAll('button, input').forEach((x) => { x.disabled = true; });
    $('erro').outerHTML = `<p class="refazendo" id="erro">${msg}</p>`;
    const passo = async () => {
      try { const p = await buscar(); if (p.status !== 'gerando') { previa(); return; } } catch (e) { /* tenta de novo */ }
      timer = setTimeout(passo, 1500);
    };
    timer = setTimeout(passo, 1200);
  }

  // ------------------------------------------------------------------ finalizar (extras nunca vêm marcados)
  function finalizar() {
    const p = pedido;
    if (!p) { ir('pra'); return; }
    PL.evento('planner_finalizar_aberto', {}, p.nicho);
    const marcados = { caderno: false, figurinhas: false };
    const bump = (k, nome, desc) => `<div class="pl-bump" data-checked="false" data-k="${k}">
      <div class="pl-bump__body"><div class="pl-bump__thumb"><img src="${img(k)}" alt="" loading="lazy"></div><div>
        <div class="pl-bump__name">${nome}</div><div class="pl-bump__prices"><span class="pl-bump__new">${preco(k)}</span></div>
        <div class="pl-bump__desc">${desc}</div></div></div>
      <label class="pl-bump__toggle"><input type="checkbox" data-k="${k}"><span>Quero adicionar</span></label></div>`;
    mostrar(`<div class="topo-passo" style="gap:8px"><button class="voltar" type="button" aria-label="Voltar" data-voltar="previa">${ICONE.voltar}</button>
        <h1 style="margin:0;font-family:var(--font-display);font-weight:600;font-size:24px">Finalizar pedido</h1></div>
      <div class="pilha" style="margin-top:12px">
      <div class="resumo-planner"><img src="${img(0, p.v)}" alt="">
        <div style="flex:1"><div class="nome">Planner personalizado ${p.ano || ''}</div><div class="det">${esc(p.nome || 'Seu planner')} · ${formatoTxt(p.formato)} · PDF com links</div></div>
        <b>${preco('planner')}</b></div>
      <div style="display:flex;flex-direction:column;gap:10px"><span style="font-family:var(--font-display);font-weight:600;font-size:18px">Combina com o seu planner</span>
        ${bump('caderno', 'Caderno digital combinando', 'Mesmas cores e abas, pra anotar aulas, ideias e o que mais precisar.')}
        <div class="campo" id="folha" style="margin:0" hidden><span class="rot">Folha do caderno</span><div class="pilulas">
          ${FOLHAS.map(([v, n]) => `<button type="button" class="pilula" data-folha="${v}" aria-pressed="${(est.caderno_folha || 'pautada') === v}">${n}</button>`).join('')}</div></div>
        ${bump('figurinhas', 'Figurinhas digitais', 'Pacote de figurinhas pra colar no app, no estilo do seu planner.')}</div>
      ${est.email ? `<div class="campo" style="margin:0"><span class="rot">O PDF chega no e-mail</span><span style="font-weight:600">${esc(est.email)}</span></div>` : ''}
      <div class="totais" id="totais"></div>
      <label class="check" style="margin:0"><input type="checkbox" id="aceite"><span>Li e aceito os <a href="/termos" target="_blank">Termos</a> e a <a href="/privacidade" target="_blank">Política de Privacidade</a>.</span></label>
      </div>
      <div class="rodape-botoes"><p class="erro" id="erro" role="alert"></p>
        <button class="pl-btn pl-btn--primary" id="pagar" type="button">Ir para o pagamento</button>
        <span class="nota">Pagamento seguro · Pix ou cartão · PDF no e-mail assim que aprovar</span></div>`, 'finalizar');
    const totais = () => {
      const itens = ['planner', ...Object.keys(marcados).filter((k) => marcados[k])];
      const nomes = { planner: 'Planner personalizado', caderno: 'Caderno combinando', figurinhas: 'Figurinhas digitais' };
      $('totais').innerHTML = itens.map((k) => `<div><span>${nomes[k]}</span><span>${preco(k)}</span></div>`).join('')
        + `<div class="total"><span>Total</span><span>${PL.brl(itens.reduce((t, k) => t + config.precos[k].centavos, 0))}</span></div>`;
    };
    totais();
    app.querySelectorAll('input[data-k]').forEach((c) => c.addEventListener('change', () => {
      const k = c.dataset.k; marcados[k] = c.checked;
      c.closest('.pl-bump').dataset.checked = c.checked;
      if (k === 'caderno') $('folha').hidden = !c.checked;
      if (k === 'figurinhas') PL.evento('planner_figurinhas_marcado', { tipo: c.checked ? 'sim' : 'nao' }, p.nicho);
      else PL.evento('planner_caderno_opcao', { marcado: c.checked ? 'sim' : 'nao' }, p.nicho);
      totais();
    }));
    $('folha').addEventListener('click', (e) => {
      const b = e.target.closest('[data-folha]'); if (!b) return;
      est.caderno_folha = b.dataset.folha; salvar();
      $('folha').querySelectorAll('[data-folha]').forEach((x) => x.setAttribute('aria-pressed', x === b));
    });
    $('pagar').onclick = async () => {
      if (!$('aceite').checked) { avisarErro('Marca a caixa dos Termos e da Política para continuar.', $('aceite').closest('label')); PL.evento('planner_pagamento_erro', { motivo: 'sem_aceite' }, p.nicho); return; }
      $('pagar').disabled = true; $('erro').textContent = '';
      try {
        const eventId = await PL.meta('InitiateCheckout');
        const r = await api(`/api/pedido/${est.pedido}/comprar`, { aceite: true, caderno: marcados.caderno, caderno_folha: est.caderno_folha || 'pautada', figurinhas: marcados.figurinhas,
          visitor_id: PL.vid, attr: PL.attr, navegador: PL.navegador, eventId, ...PL.metaIds() }, { chave: chave() });
        location.href = r.url;
      } catch (e) {
        $('pagar').disabled = false;
        // só o tipo do erro, nunca a mensagem. Cartão recusado acontece dentro do Stripe e não passa por aqui.
        PL.evento('planner_pagamento_erro', { motivo: !e.status ? 'conexao' : e.status === 403 ? 'desligado' : e.status === 502 ? 'stripe' : e.status >= 500 ? 'servidor' : 'outro' }, p.nicho);
        avisarErro(e.status === 403 ? 'As vendas abrem em breve. Sua prévia fica salva em Meus planners, com este e-mail.' : e.message);
      }
    };
  }

  // ------------------------------------------------------------------ início
  (async () => {
    try { config = Object.assign(config, await api('/api/v2/config')); } catch (e) { /* segue com o padrão */ }
    const q = new URLSearchParams(location.search);
    const id = q.get('pedido');
    if (id) {
      est.pedido = id; salvar();
      try {
        const p = await buscar();
        if (p.nome && !est.respostas.nome) est.respostas.nome = p.nome;
        history.replaceState({ tela: p.status === 'gerando' ? 'montando' : 'previa' }, '');
        if (p.status === 'gerando') return montando();
        if (p.status === 'previa' || p.status === 'pago') return previa();
      } catch (e) { /* pedido de outro aparelho sem login: começa de novo */ }
      est.pedido = null; salvar();
      history.replaceState(null, '', '/montar');
    }
    const n = q.get('nicho');
    if (n && NICHOS.some((x) => x.id === n) && !est.respostas.nichos.length) { est.respostas.nichos = [n]; salvar(); }
    history.replaceState({ tela: 'pra' }, '');
    pra();
  })();
})();
