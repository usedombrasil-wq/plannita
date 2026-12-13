// E-mails pela Resend (RESEND_API_KEY). Sem a chave (desenvolvimento), o e-mail é salvo em arquivo em EMAILS_DIR
// (padrão data/emails) em vez de ser enviado. Modelos do Theo em content/emails/ (html/, texto/ e assuntos.json).
const fs = require('fs');
const path = require('path');

const PASTA = path.join(__dirname, '..', 'content', 'emails');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function preencher(t, vars, html) {
  return String(t ?? '').replace(/\{\{(\w+)\}\}/g, (_, k) => (html ? esc(vars[k]) : String(vars[k] ?? '')));
}

let assuntos = null;
const ler = (...p) => fs.readFileSync(path.join(PASTA, ...p), 'utf8');

// monta {assunto, html, texto} a partir do modelo
function montar(modelo, vars = {}) {
  if (!assuntos) assuntos = JSON.parse(ler('assuntos.json'));
  const a = assuntos[modelo];
  if (!a) throw new Error(`e-mail sem modelo: ${modelo}`);
  const falta = (a.variaveis || []).filter((k) => vars[k] === undefined || vars[k] === null);
  if (falta.length) throw new Error(`e-mail ${modelo} sem ${falta.join(', ')}`);
  return {
    assunto: preencher(a.assunto, vars, false),
    html: preencher(ler('html', `${modelo}.html`), vars, true),
    texto: preencher(ler('texto', `${modelo}.txt`), vars, false),
  };
}

// pra onde vai a resposta da cliente ("Responde este e-mail que a gente te ajuda"). O plannita.com.br não recebe
// e-mail (sem MX), então EMAIL_RESPONDER_PARA tem que ser uma caixa que existe de verdade.
function responderPara(equipe) { return equipe ? null : (process.env.EMAIL_RESPONDER_PARA || 'contato@plannita.com.br'); }

function pastaSaida() { return process.env.EMAILS_DIR || path.join(__dirname, '..', 'data', 'emails'); }

// para: e-mail; modelo: nome do arquivo; anexos: [{nome, base64}]; equipe: true usa o remetente de alertas;
// cabecalhos: cabeçalhos extras (ex.: List-Unsubscribe)
async function enviar(para, modelo, vars = {}, { anexos = [], equipe = false, cabecalhos = null } = {}) {
  const m = montar(modelo, vars);
  const de = equipe
    ? (process.env.EMAIL_ALERTAS_REMETENTE || 'Plannita alertas <alertas@plannita.com.br>')
    : (process.env.EMAIL_REMETENTE || 'Plannita <ola@plannita.com.br>');
  if (!process.env.RESEND_API_KEY) {
    const dir = pastaSaida(); fs.mkdirSync(dir, { recursive: true });
    const arq = path.join(dir, `${Date.now()}-${modelo}-${Math.random().toString(16).slice(2, 8)}.json`);
    fs.writeFileSync(arq, JSON.stringify({ de, para, responder: responderPara(equipe), modelo, assunto: m.assunto, texto: m.texto, cabecalhos,
      anexos: anexos.map((x) => x.nome) }, null, 1));
    fs.writeFileSync(arq.replace(/\.json$/, '.html'), m.html);
    return { ok: true, arquivo: arq };
  }
  // fora de produção (staging) o assunto ganha [TESTE] pra ninguém confundir com e-mail de verdade
  const assunto = process.env.AMBIENTE === 'producao' ? m.assunto : `[TESTE] ${m.assunto}`;
  const corpo = { from: de, to: [para], subject: assunto, html: m.html, text: m.texto,
    attachments: anexos.map((x) => ({ filename: x.nome, content: x.base64 })) };
  const responder = responderPara(equipe);
  if (responder) corpo.reply_to = responder;
  if (cabecalhos) corpo.headers = cabecalhos;
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: `Bearer ${process.env.RESEND_API_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(corpo),
    signal: AbortSignal.timeout(20000),
  });
  if (!r.ok) throw new Error(`Resend respondeu ${r.status}`);
  return { ok: true };
}

module.exports = { enviar, montar, pastaSaida, responderPara };
