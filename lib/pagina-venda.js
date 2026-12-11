// Página de venda (/): textos em content/pagina-de-venda.json (o Theo edita lá), preço de lib/precos.js.
const fs = require('fs');
const path = require('path');
const precos = require('./precos');

const ARQ = path.join(__dirname, '..', 'content', 'pagina-de-venda.json');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const brl = (c) => `R$ ${(c / 100).toFixed(2).replace('.', ',')}`;
// artes das capas de exemplo (as mesmas da tela aprovada)
const ARTES = {"girassol": "<svg width=\"72\" height=\"72\" viewBox=\"0 0 72 72\" aria-hidden=\"true\"><g fill=\"#E8B83A\"><ellipse cx=\"36\" cy=\"12\" rx=\"7\" ry=\"12\"/><ellipse cx=\"36\" cy=\"60\" rx=\"7\" ry=\"12\"/><ellipse cx=\"12\" cy=\"36\" rx=\"12\" ry=\"7\"/><ellipse cx=\"60\" cy=\"36\" rx=\"12\" ry=\"7\"/><ellipse cx=\"19\" cy=\"19\" rx=\"7\" ry=\"12\" transform=\"rotate(-45 19 19)\"/><ellipse cx=\"53\" cy=\"53\" rx=\"7\" ry=\"12\" transform=\"rotate(-45 53 53)\"/><ellipse cx=\"53\" cy=\"19\" rx=\"7\" ry=\"12\" transform=\"rotate(45 53 19)\"/><ellipse cx=\"19\" cy=\"53\" rx=\"7\" ry=\"12\" transform=\"rotate(45 19 53)\"/></g><circle cx=\"36\" cy=\"36\" r=\"13\" fill=\"#6B4A2B\"/></svg>", "estrela": "<svg width=\"80\" height=\"64\" viewBox=\"0 0 80 64\" aria-hidden=\"true\"><path d=\"M40 4 L44 22 L62 26 L44 30 L40 48 L36 30 L18 26 L36 22 Z\" fill=\"#F9D77E\"/><circle cx=\"12\" cy=\"50\" r=\"3\" fill=\"#B9A6E8\"/><circle cx=\"70\" cy=\"10\" r=\"3\" fill=\"#A9CFE8\"/><circle cx=\"66\" cy=\"54\" r=\"2\" fill=\"#FF9DB5\"/></svg>"};
const cor = (c) => (/^#[0-9a-f]{3,8}$/i.test(String(c)) ? c : '#FFFFFF');

function render() {
  const t = JSON.parse(fs.readFileSync(ARQ, 'utf8'));
  const agora = new Date();
  const vars = { ano: agora.getFullYear() + (agora.getMonth() >= 9 ? 1 : 0), ano_atual: agora.getFullYear(), preco_planner: brl(precos.planner.centavos) };
  const x = (s) => esc(String(s ?? '').replace(/\{\{(\w+)\}\}/g, (_, k) => (k in vars ? vars[k] : '')));
  const coresPassos = ['var(--butter)', 'var(--mint)', 'var(--lilac)', 'var(--sky)'];
  const coresItens = ['var(--butter)', 'var(--mint)', 'var(--lilac)', 'var(--sky)', 'var(--peach)', 'var(--brand-tint)'];
  return `<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>${x(t.titulo_aba)}</title>
<link rel="icon" href="/ds/logos/plannita-coracao.svg" type="image/svg+xml">
<link rel="stylesheet" href="/ds/tokens.css">
<link rel="stylesheet" href="/ds/bundle.css">
<link rel="stylesheet" href="/v2.css">
<link rel="stylesheet" href="/venda.css">
</head>
<body class="pl-root">
<div class="venda">
<header class="v-topo"><a href="/"><img src="/ds/logos/plannita-wordmark.svg" alt="Plannita" width="112" height="34"></a>
  <a href="/meus-planners" class="pl-btn pl-btn--ghost">Meus planners</a></header>
<section class="v-hero">
  <span class="v-selo">${x(t.selo)}</span>
  <h1>${x(t.titulo)}</h1>
  <p>${x(t.subtitulo)}</p>
  <a href="/montar" class="pl-btn pl-btn--primary" data-onde="hero" data-meta="IniciouPlanner">${x(t.botao)}</a>
  <span class="v-nota">${x(t.nota_botao)}</span>
</section>
<section class="v-exemplos">
  <div class="v-grade">${(t.exemplos || []).slice(0, 2).map((e) => `<div class="v-ex">
    <div class="v-capa" style="background:${cor(e.fundo)}">
      ${ARTES[e.arte] ? `<span class="v-arte">${ARTES[e.arte]}</span>` : ''}
      <div class="v-abas">${(e.abas || []).slice(0, 6).map((a) => `<span style="background:${cor(a)}"></span>`).join('')}</div>
      <div class="v-capa-txt"><div style="color:${cor(e.cor_titulo)}">${x(e.titulo)}</div><small style="color:${cor(e.cor_nome)}">${x(e.nome)}</small></div>
    </div>
    <span class="v-pedido">“${x(e.pedido)}”</span></div>`).join('')}</div>
  <p class="v-legenda">${x(t.exemplos_legenda)}</p>
</section>
<section class="v-como">
  <h2>${x(t.como_funciona.titulo)}</h2>
  ${t.como_funciona.passos.map((p, i) => `<div class="v-passo"><span style="background:${coresPassos[i % 4]}">${i + 1}</span>
    <div><b>${x(p.titulo)}</b><div>${x(p.texto)}</div></div></div>`).join('')}
</section>
<section class="v-vem">
  <h2>${x(t.o_que_vem.titulo)}</h2>
  <div class="v-chips">${t.o_que_vem.itens.map((it, i) => `<span style="background:${coresItens[i % 6]}">${x(it)}</span>`).join('')}
    ${t.o_que_vem.ultimo ? `<span class="v-chip-borda">${x(t.o_que_vem.ultimo)}</span>` : ''}</div>
  <p>${x(t.o_que_vem.rodape)}</p>
</section>
<section class="v-preco" id="preco">
  <span class="v-rot">${x(t.preco.rotulo)}</span>
  <span class="v-valor">${x(t.preco.valor)}</span>
  <span class="v-rot2">${x(t.preco.nota)}</span>
  <a href="/montar" class="pl-btn pl-btn--primary" data-onde="preco" data-meta="IniciouPlanner">${x(t.botao)}</a>
</section>
<section class="v-duvidas">
  <h2>${x(t.duvidas.titulo)}</h2>
  ${t.duvidas.itens.map((d) => `<div><b>${x(d.pergunta)}</b><div>${x(d.resposta)}</div></div>`).join('')}
</section>
<footer class="v-rodape"><span>${x(t.rodape)}</span><span><a href="/termos">Termos</a> · <a href="/privacidade">Privacidade</a> · <a href="#" data-abrir-cookies>Cookies</a></span></footer>
</div>
<script src="/comum.js"></script>
<script src="/venda.js"></script>
</body>
</html>`;
}

module.exports = { render };
