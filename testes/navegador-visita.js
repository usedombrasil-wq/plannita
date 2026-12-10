const { chromium } = require(process.env.PW);
const fs = require('fs');
const B = 'http://localhost:4310';
const F = process.env.HOME + '/Projetos/planner-personalizado/data/events.jsonl';
const evs = () => fs.existsSync(F) ? fs.readFileSync(F, 'utf8').trim().split('\n').filter(Boolean).map(JSON.parse) : [];
const IG = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram 400.0.0.0 (iPhone14,5; iOS 18_7; pt_BR)';
(async () => {
  const br = await chromium.launch(); const res = [];
  async function caso(nome, fn, ua) {
    const ctx = await br.newContext(ua ? { userAgent: ua } : {}); const pg = await ctx.newPage();
    const v0 = evs().length; await fn(pg); await pg.waitForTimeout(400);
    const novos = evs().slice(v0).filter(e => e.name === 'planner_visita');
    res.push([nome, novos.map(e => `${e.path}|${e.nicho}|${e.navegador}|${e.attr.first.utm_campaign || ''}`)]);
    await ctx.close();
  }
  await caso('A anuncio direto /comecar?nicho=pet (Instagram)', async pg => { await pg.goto(B + '/comecar?nicho=pet&utm_source=meta&utm_medium=paid&utm_campaign=planner_f1_pet'); await pg.waitForSelector('.q'); await pg.reload(); await pg.waitForSelector('.q'); }, IG);
  await caso('B inicial -> Montar o meu', async pg => { await pg.goto(B + '/'); await pg.waitForSelector('.aba'); await pg.click('#painel a'); await pg.waitForSelector('.q'); });
  let aba, href;
  await caso('C /?nicho=financas', async pg => { await pg.goto(B + '/?nicho=financas&utm_campaign=planner_f1_financas'); await pg.waitForSelector('.aba');
    aba = await pg.textContent('.aba[aria-selected="true"]'); href = await pg.getAttribute('.hero a.pl-btn', 'href'); });
  await caso('D /?nicho=invalido', async pg => { await pg.goto(B + '/?nicho=xyz'); await pg.waitForSelector('.aba'); aba += ' / inválido→' + await pg.textContent('.aba[aria-selected="true"]'); });
  await br.close();
  res.forEach(r => console.log(r[0], '=>', JSON.stringify(r[1])));
  console.log('aba C:', aba, '| botão topo:', href);
})();
