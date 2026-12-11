// Telas 10 e 10b: entrar em Meus planners com um código no e-mail (sem senha).
(function () {
  const { api, ICONE } = window.V2;
  const esc = PL.esc;
  const app = document.getElementById('app');
  const $ = (i) => document.getElementById(i);
  let email = '';
  let espera = null;
  // vindo de um link de e-mail já usado ou vencido: aviso gentil, nunca página de erro
  const AVISOS = {
    link: 'Esse link já foi usado. Pede um código que a gente te manda.',
    vencido: 'Esse link venceu (ele vale 7 dias). Pede um código que a gente te manda.',
  };
  let aviso = AVISOS[new URLSearchParams(location.search).get('aviso')] || '';
  if (aviso) history.replaceState(null, '', '/entrar');

  function telaEmail(erro) {
    app.innerHTML = `<section class="tela">
      <div class="marca-topo"><a href="/"><img src="/ds/logos/plannita-wordmark.svg" alt="Plannita"></a></div>
      <h1 class="t1">Meus planners</h1>
      ${aviso ? `<p class="aviso-link" role="status" style="background:var(--brand-tint);border-radius:16px;padding:12px 16px;margin:0 0 16px;font-weight:600">${esc(aviso)}</p>` : ''}
      <p class="sub">Coloca o e-mail que você usou no seu planner. A gente manda um código pra você entrar, sem senha.</p>
      <div class="campo"><label for="email">Seu e-mail</label>
        <input class="entrada" id="email" type="email" autocomplete="email" inputmode="email" maxlength="120" value="${esc(email)}" placeholder="voce@email.com"></div>
      <p class="erro" id="erro" role="alert">${erro ? esc(erro) : ''}</p>
      <button class="pl-btn pl-btn--primary" id="enviar" type="button">Receber o código</button>
      <p class="sub" style="font-size:13px;margin-top:14px">Se esse e-mail tiver planners com a gente, o código chega em instantes. Olha também o spam.</p>
      <div class="rodape-botoes" style="text-align:center;font-size:15px"><span><b>Ainda não tem um planner?</b><br><a class="link" href="/montar">Monta o seu agora</a></span></div></section>`;
    $('email').addEventListener('keydown', (e) => { if (e.key === 'Enter') enviar(); });
    $('enviar').onclick = enviar;
  }

  async function enviar() {
    const e = $('email').value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(e)) { $('erro').textContent = 'Confere o e-mail? Parece que faltou alguma coisa.'; return; }
    $('enviar').disabled = true;
    try { await api('/api/entrar', { email: e }); email = e; telaCodigo(); } catch (er) { $('enviar').disabled = false; $('erro').textContent = er.message; }
  }

  function telaCodigo(erro) {
    app.innerHTML = `<section class="tela">
      <div class="marca-topo"><button class="link" id="trocar" type="button">‹ Trocar e-mail</button></div>
      <div class="icone-ok" style="background:var(--brand-tint);margin-top:24px">${ICONE.carta}</div>
      <h1 class="t1" style="text-align:center">Confere o seu e-mail</h1>
      <p class="sub" style="text-align:center">Mandamos um código de 6 números pra <b>${esc(email)}</b>. Ele vale por 10 minutos.</p>
      <div class="campo"><label for="cod">Código</label>
        <input class="entrada codigo" id="cod" inputmode="numeric" autocomplete="one-time-code" maxlength="7" placeholder="000000"></div>
      <p class="erro" id="erro" role="alert">${erro ? esc(erro) : ''}</p>
      <button class="pl-btn pl-btn--primary" id="entrar" type="button">Entrar</button>
      <p class="sub" style="text-align:center;font-size:14px;margin-top:14px">Não chegou? <button class="link" id="reenviar" type="button" disabled>Mandar de novo</button> <span id="seg"></span></p>
      <p class="nota" style="margin-top:auto">Seu acesso fica salvo neste aparelho por 30 dias.</p></section>`;
    $('trocar').onclick = () => telaEmail();
    $('cod').addEventListener('input', (e) => { e.target.value = e.target.value.replace(/\D/g, '').slice(0, 6); if (e.target.value.length === 6) entrar(); });
    $('entrar').onclick = entrar;
    $('reenviar').onclick = async () => {
      try { await api('/api/entrar', { email }); $('erro').textContent = ''; contar(); } catch (er) { $('erro').textContent = er.message; }
    };
    contar();
    $('cod').focus();
  }

  function contar() {
    clearInterval(espera);
    let s = 45; $('reenviar').disabled = true; $('seg').textContent = `(em ${s} s)`;
    espera = setInterval(() => {
      s -= 1;
      if (!$('seg')) return clearInterval(espera);
      if (s <= 0) { clearInterval(espera); $('seg').textContent = ''; $('reenviar').disabled = false; return; }
      $('seg').textContent = `(em ${s} s)`;
    }, 1000);
  }

  async function entrar() {
    const c = $('cod').value.replace(/\D/g, '');
    if (c.length !== 6) { $('erro').textContent = 'O código tem 6 números.'; return; }
    $('entrar').disabled = true;
    try { await api('/api/entrar/codigo', { email, codigo: c }); location.href = '/meus-planners'; }
    catch (er) { $('entrar').disabled = false; $('erro').textContent = er.message; $('cod').select(); }
  }

  // quem já entrou vai direto
  fetch('/api/eu', { credentials: 'same-origin' }).then((r) => { if (r.ok) location.replace('/meus-planners'); else telaEmail(); }).catch(() => telaEmail());
})();
