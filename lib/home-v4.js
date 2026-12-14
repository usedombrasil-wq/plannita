// Página inicial v4 (/), a partir do estudo visual Plannita.html (14/12/2026).
// Preço de lib/precos.js e ano como na página de venda anterior (outubro em diante já vende o ano seguinte).
// Medição igual à de antes: comum.js (visita, UTMs, aviso de cookies, Pixel só com aceite, IniciouPlanner nos links
// data-meta) + home.js (planner_preco_visto e planner_quero_clique, os mesmos eventos e props da página anterior).
// Imagens em public/home/ (WebP): o hero entra com preload, o resto com lazy load.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const precos = require('./precos');

// versão no link do CSS/JS (hash do conteúdo): os arquivos estáticos têm cache de 1 hora, e assim cada mudança chega na hora
const versao = (arq) => {
  try { return crypto.createHash('sha1').update(fs.readFileSync(path.join(__dirname, '..', 'public', arq))).digest('hex').slice(0, 8); } catch (e) { return '1'; }
};
const V = { css: versao('home/home.css'), js: versao('home/home.js') };

const brl = (c) => `R$ ${(c / 100).toFixed(2).replace('.', ',')}`;

function render() {
  const agora = new Date();
  const ano = agora.getFullYear() + (agora.getMonth() >= 9 ? 1 : 0);
  const preco = brl(precos.planner.centavos);
  const seta = '<span aria-hidden="true">→</span>';
  return `<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Plannita · Um planner com a sua cara</title>
<link rel="icon" href="/ds/logos/plannita-coracao.svg" type="image/svg+xml">
<link rel="preload" as="image" href="/home/semana-julia-440.webp" imagesrcset="/home/semana-julia-440.webp 440w, /home/semana-julia-680.webp 680w" imagesizes="(max-width: 760px) 52vw, 330px" fetchpriority="high">
<link rel="preload" as="font" href="/ds/fonts/Fredoka-Variable.ttf" type="font/ttf" crossorigin>
<link rel="preload" as="font" href="/ds/fonts/Quicksand-Variable.ttf" type="font/ttf" crossorigin>
<link rel="stylesheet" href="/home/home.css?v=${V.css}">
</head>
<body>
<header class="wrap"><a href="/"><img class="logo" src="/ds/logos/plannita-wordmark.svg" alt="Plannita" width="137" height="41"></a>
  <nav><a href="#ver">Ver exemplos</a><a href="#como">Como funciona</a><a href="#duvidas">Dúvidas</a><a class="me" href="/meus-planners">Meus planners</a></nav></header>
<main>
<div class="wrap hero">
  <div class="intro">
    <div class="tag">Planner digital ${ano} · iPad e tablet</div>
    <h1>Um planner<br>com a <em>sua cara</em></h1>
    <p class="lead">Conta como é sua rotina e o que você ama. A gente monta a capa, as páginas e as figurinhas. Você vê tudo antes de pagar.</p>
    <div class="price"><strong>${preco}</strong> Pagamento único · Pix ou cartão</div>
    <a class="cta" href="/montar" data-onde="hero" data-meta="IniciouPlanner">Criar meu planner ${seta}</a>
    <small class="fine">Leva uns 3 minutos · Até 3 ajustes na prévia</small>
  </div>
  <a href="#ver" class="art" aria-label="Ver exemplos de planners">
    <img class="book" src="/home/capa-julia-360.webp" srcset="/home/capa-julia-360.webp 360w, /home/capa-julia-560.webp 560w" sizes="(max-width: 760px) 44vw, 273px" width="560" height="802" alt="Capa do planner da Júlia" fetchpriority="high">
    <div class="device"><img src="/home/semana-julia-440.webp" srcset="/home/semana-julia-440.webp 440w, /home/semana-julia-680.webp 680w" sizes="(max-width: 760px) 52vw, 330px" width="680" height="973" alt="Semana do planner da Júlia" fetchpriority="high"></div>
    <div class="pen"></div>
    <img class="bow" src="/home/laco.webp" width="200" height="198" alt="">
    <img class="star" src="/home/estrela.webp" width="200" height="183" alt="">
    <div class="note"><img src="/home/nota-julia.webp" width="393" height="72" alt="a semana da Júlia"><svg viewBox="0 0 72 44" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><path d="M2 15 Q36 53 66 5 M49 10 L66 5 65 23"/></svg></div>
  </a>
</div>
<div class="apps"><span>PDF com abas clicáveis para</span><b>Goodnotes</b><b>Notability</b><b>Noteshelf</b></div>
<section class="wrap" id="ver">
  <h2>Como seria o <em>seu?</em></h2>
  <p class="sub">Escolha uma rotina e folheie o planner por dentro.</p>
  <div class="choices" role="group" aria-label="Rotinas de exemplo"></div>
  <div class="show"><div class="foto"><img id="preview" alt="" loading="lazy" decoding="async"></div>
    <div><h3 id="title"></h3><p id="description"></p><div class="pages" role="group" aria-label="Páginas do exemplo"></div>
      <small>Exemplo ilustrativo com personagem fictícia.</small></div></div>
</section>
<section id="como" class="steps"><div class="wrap">
  <h2>Do seu jeito, em três passos</h2>
  <div class="row">
    <article><img alt="" src="/home/passo-1.webp" width="180" height="137" loading="lazy" decoding="async"><h3>1. Conta como é seu dia</h3><p>O que você quer organizar? Quais cores e detalhes têm a sua cara?</p></article>
    <article><img alt="" src="/home/passo-2.webp" width="180" height="251" loading="lazy" decoding="async"><h3>2. Veja como ficou</h3><p>Confira a prévia e peça até 3 ajustes antes de pagar.</p></article>
    <article><img alt="" src="/home/laco.webp" width="200" height="198" loading="lazy" decoding="async"><h3>3. Abra no seu tablet</h3><p>Depois do pagamento, baixe o PDF pelo site ou pelo link no seu e-mail.</p></article>
  </div>
</div></section>
<section id="duvidas" class="wrap faq">
  <h2>Ficou alguma dúvida?</h2>
  <details><summary>Funciona em quais aplicativos?</summary><p>Goodnotes, Notability, Noteful, Noteshelf e Xodo. No Samsung Notes, use o modo de leitura para navegar pelos links.</p></details>
  <details><summary>O que vem em todos os planners?</summary><p>Calendário de ${ano}, os 12 meses, páginas semanais e abas clicáveis. As outras páginas dependem do que você pedir.</p></details>
  <details><summary>Preciso mandar uma foto?</summary><p>Não. Você pode colar sua foto no espaço do próprio planner, direto no aplicativo.</p></details>
  <details><summary>Posso mudar a prévia?</summary><p>Sim. Você pode pedir até 3 ajustes antes de pagar.</p></details>
  <details><summary>Como baixo de novo?</summary><p>Entre em <a href="/meus-planners">Meus planners</a> com o e-mail da compra. Você recebe um código de acesso por e-mail.</p></details>
</section>
<section class="end" id="preco">   <!-- planner_preco_visto: a seção de preço do fim, como na página anterior -->
  <h2>Vamos montar o seu?</h2>
  <p><strong>${preco}</strong> · Pagamento único · Pix ou cartão</p>
  <a class="cta" href="/montar" data-onde="preco" data-meta="IniciouPlanner">Criar meu planner ${seta}</a>
</section>
</main>
<footer class="wrap"><img class="logo" src="/ds/logos/plannita-wordmark.svg" alt="Plannita" width="137" height="41" loading="lazy">
  <span><a href="/termos">Termos</a><a href="/privacidade">Privacidade</a><a href="#" data-abrir-cookies>Cookies</a></span></footer>
<script src="/comum.js"></script>
<script src="/home/home.js?v=${V.js}"></script>
</body>
</html>`;
}

module.exports = { render };
