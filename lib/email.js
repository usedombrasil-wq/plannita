// E-mails pela Resend (RESEND_API_KEY). Sem a chave (desenvolvimento), o e-mail é salvo em arquivo em EMAILS_DIR
// (padrão data/emails) em vez de ser enviado. Textos em content/emails/*.json (o Theo edita lá).
const fs = require('fs');
const path = require('path');

const PASTA_TEXTOS = path.join(__dirname, '..', 'content', 'emails');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function preencher(t, vars, html) {
  return String(t ?? '').replace(/\{\{(\w+)\}\}/g, (_, k) => (html ? esc(vars[k]) : String(vars[k] ?? '')));
}

// monta {assunto, html, texto} a partir do modelo
function montar(modelo, vars = {}) {
  const m = JSON.parse(fs.readFileSync(path.join(PASTA_TEXTOS, `${modelo}.json`), 'utf8'));
  const ps = (m.paragrafos || []).map((p) => preencher(p, vars, true));
  const botao = m.botao ? { texto: preencher(m.botao.texto, vars, true), link: preencher(m.botao.link, vars, true) } : null;
  const html = `<!doctype html><html lang="pt-BR"><body style="margin:0;background:#FFF4F1;font-family:Helvetica,Arial,sans-serif;color:#3D2B33">
<div style="max-width:520px;margin:0 auto;padding:32px 24px">
<div style="font-size:26px;font-weight:700;color:#D94F7A;margin-bottom:24px">plannita</div>
<div style="background:#fff;border-radius:24px;padding:28px">
<h1 style="margin:0 0 16px;font-size:22px">${preencher(m.titulo, vars, true)}</h1>
${ps.map((p) => `<p style="margin:0 0 14px;font-size:16px;line-height:24px">${p}</p>`).join('\n')}
${botao ? `<p style="margin:24px 0 4px"><a href="${botao.link}" style="display:inline-block;background:#C23D67;color:#fff;text-decoration:none;font-weight:700;padding:14px 24px;border-radius:999px">${botao.texto}</a></p>` : ''}
</div>
<p style="font-size:12px;color:#8A5A6B;margin-top:20px">${preencher(m.rodape, vars, true)}</p>
</div></body></html>`;
  const texto = [preencher(m.titulo, vars), ...(m.paragrafos || []).map((p) => preencher(p, vars).replace(/<[^>]+>/g, '')),
    botao ? `${preencher(m.botao.texto, vars)}: ${preencher(m.botao.link, vars)}` : '', preencher(m.rodape, vars)]
    .filter(Boolean).join('\n\n');
  return { assunto: preencher(m.assunto, vars), html, texto };
}

function pastaSaida() { return process.env.EMAILS_DIR || path.join(__dirname, '..', 'data', 'emails'); }

// para: e-mail; modelo: nome do arquivo; anexos: [{nome, base64}]; equipe: true usa o remetente de alertas
async function enviar(para, modelo, vars = {}, { anexos = [], equipe = false } = {}) {
  const m = montar(modelo, vars);
  const de = equipe
    ? (process.env.EMAIL_ALERTAS_REMETENTE || 'Plannita alertas <alertas@plannita.com.br>')
    : (process.env.EMAIL_REMETENTE || 'Plannita <ola@plannita.com.br>');
  if (!process.env.RESEND_API_KEY) {
    const dir = pastaSaida(); fs.mkdirSync(dir, { recursive: true });
    const arq = path.join(dir, `${Date.now()}-${modelo}-${Math.random().toString(16).slice(2, 8)}.json`);
    fs.writeFileSync(arq, JSON.stringify({ de, para, modelo, assunto: m.assunto, texto: m.texto, anexos: anexos.map((a) => a.nome) }, null, 1));
    fs.writeFileSync(arq.replace(/\.json$/, '.html'), m.html);
    return { ok: true, arquivo: arq };
  }
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: `Bearer ${process.env.RESEND_API_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ from: de, to: [para], subject: m.assunto, html: m.html, text: m.texto,
      attachments: anexos.map((a) => ({ filename: a.nome, content: a.base64 })) }),
    signal: AbortSignal.timeout(20000),
  });
  if (!r.ok) throw new Error(`Resend respondeu ${r.status}`);
  return { ok: true };
}

module.exports = { enviar, montar, pastaSaida };
