// Gera public/privacidade.html e public/termos.html a partir dos textos "-final" da Sofia (aprovados pelo Raul).
// Uso: node scripts/juridico.js <pasta-juridico>
// Os marcadores [CONFIRMAR ...] e [DATA DE PUBLICAÇÃO] ficam visíveis de propósito até alguém decidir.
const fs = require('fs');
const path = require('path');
const dir = process.argv[2];
if (!dir) { console.error('informe a pasta do jurídico'); process.exit(1); }
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const LINKS = { '01-politica-de-privacidade-final.md': '/privacidade' };
function inline(s) {
  return esc(s)
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, (m, t, u) => `<a href="${LINKS[u] || u}">${t}</a>`)
    // Texto final cita "Política de Privacidade, em /privacidade" sem link: vira link clicável, sem mudar palavra.
    .replace(/Política de Privacidade, em \/privacidade/g, '<a href="/privacidade">Política de Privacidade</a>, em /privacidade')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\[((?:CONFIRMAR|DATA DE PUBLICAÇÃO|BASE LEGAL)[^\]]*)\]/g, '<mark class="pendente">[$1]</mark>')
    .replace(/([\w.+-]+@[\w-]+(?:\.[\w-]+)+)/g, '<a href="mailto:$1">$1</a>');
}
function md(txt) {
  const out = []; const L = txt.split('\n'); let i = 0;
  while (i < L.length) {
    const l = L[i];
    if (!l.trim()) { i++; continue; }
    if (l.startsWith('# ')) { out.push(`<h1>${inline(l.slice(2))}</h1>`); i++; continue; }
    if (l.startsWith('## ')) { out.push(`<h2>${inline(l.slice(3))}</h2>`); i++; continue; }
    if (l.startsWith('- ')) {
      const it = []; while (i < L.length && L[i].startsWith('- ')) it.push(`<li>${inline(L[i++].slice(2))}</li>`);
      out.push(`<ul>${it.join('')}</ul>`); continue;
    }
    if (l.startsWith('|')) {
      const rows = []; while (i < L.length && L[i].startsWith('|')) rows.push(L[i++]);
      const cel = (r) => r.split('|').slice(1, -1).map((c) => inline(c.trim()));
      const [h, , ...b] = rows;
      out.push(`<div class="tabela-rolagem"><table><thead><tr>${cel(h).map((c) => `<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${b.map((r) => `<tr>${cel(r).map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);
      continue;
    }
    const p = []; while (i < L.length && L[i].trim() && !/^(#|- |\|)/.test(L[i])) p.push(L[i++]);
    out.push(`<p>${inline(p.join(' '))}</p>`);
  }
  return out.join('\n');
}
function pagina(titulo, corpo) {
  return `<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Plannita · ${titulo}</title>
<link rel="icon" href="/ds/logos/plannita-coracao.svg" type="image/svg+xml">
<link rel="stylesheet" href="/ds/tokens.css">
<link rel="stylesheet" href="/ds/bundle.css">
<link rel="stylesheet" href="/style.css">
</head>
<body class="pl-root">
<div class="wrap topo"><a class="marca" href="/"><img src="/ds/logos/plannita-wordmark.svg" alt="Plannita" width="160" height="48"></a></div>
<!-- Gerado por scripts/juridico.js a partir dos textos -final. Não edite à mão. -->
<main class="wrap juridico">
${corpo}
<p class="juridico__rodape"><a href="/privacidade">Política de Privacidade</a> · <a href="/termos">Termos de Uso e Condições de Compra</a></p>
</main>
<script src="/ds/bundle.js"></script>
<script src="/comum.js"></script>
</body>
</html>
`;
}
const pub = path.join(__dirname, '..', 'public');
// O que vem depois de uma linha "---" é bloco interno (ex.: o da Meta, "NÃO PUBLICAR NA FASE 1") e não vai para a página.
// Notas internas [PARA A ADVOGADA ...], [PENDENTE ...] e [LINKS ...] viram um aviso curto e visível de revisão pendente.
const ler = (f) => fs.readFileSync(path.join(dir, f), 'utf8').split(/\n---\n/)[0]
  .replace(/^\[STATUS JURÍDICO[^\]]*\]\s*$/m, '') // nota interna da Sofia: nunca vai para a página
  .replace(/\[(?:PARA A ADVOGADA|PENDENTE|LINKS|NOTA TÉCNICA)[^\]]*\]/g, '[CONFIRMAR: revisão pendente]');
fs.writeFileSync(path.join(pub, 'privacidade.html'), pagina('Privacidade', md(ler('01-politica-de-privacidade-final.md'))));
fs.writeFileSync(path.join(pub, 'termos.html'), pagina('Termos', md(ler('02-termos-de-uso-condicoes-de-compra-final.md'))));
console.log('ok');
