// "Falar em vez de digitar": o áudio chega na memória, vai para a transcrição da OpenAI e é descartado na hora.
// Nada do áudio é salvo (nem em disco, nem no banco). Fica desligado sem OPENAI_API_KEY ou com o teto de IA batido.
const MODELO = () => process.env.OPENAI_MODELO_VOZ || 'gpt-4o-mini-transcribe';
// US$ por minuto de áudio (confira o preço do modelo escolhido e ajuste a variável)
const PRECO_MINUTO = () => { const v = Number(process.env.OPENAI_PRECO_MINUTO_VOZ); return Number.isFinite(v) && v >= 0 ? v : 0.003; };
const MAX_SEGUNDOS = 90;
const MAX_BYTES = 4 * 1024 * 1024;
const TIPOS = { 'audio/webm': 'webm', 'audio/mp4': 'mp4', 'audio/mpeg': 'mp3', 'audio/ogg': 'ogg', 'audio/wav': 'wav', 'audio/x-m4a': 'm4a', 'audio/aac': 'm4a' };

function configurada() { return Boolean(process.env.OPENAI_API_KEY); }

// -> { texto, custo_usd, segundos }
async function transcrever(buffer, tipo, segundosInformados) {
  const base = String(tipo || '').split(';')[0].trim();
  const ext = TIPOS[base];
  if (!ext) { const e = new Error('formato de áudio não aceito'); e.status = 415; throw e; }
  if (!buffer || !buffer.length) { const e = new Error('áudio vazio'); e.status = 400; throw e; }
  if (buffer.length > MAX_BYTES) { const e = new Error('áudio grande demais'); e.status = 413; throw e; }
  const segundos = Math.min(MAX_SEGUNDOS, Math.max(1, Number(segundosInformados) || Math.ceil(buffer.length / 16000)));
  const form = new FormData();
  form.append('file', new Blob([buffer], { type: base }), `fala.${ext}`);
  form.append('model', MODELO());
  form.append('language', 'pt');
  form.append('response_format', 'json');
  const r = await fetch('https://api.openai.com/v1/audio/transcriptions', {
    method: 'POST', headers: { Authorization: `Bearer ${process.env.OPENAI_API_KEY}` }, body: form, signal: AbortSignal.timeout(45000),
  });
  if (!r.ok) { const e = new Error(`OpenAI respondeu ${r.status}`); e.status = 502; throw e; }
  const j = await r.json();
  return { texto: String(j.text || '').trim().slice(0, 600), custo_usd: (segundos / 60) * PRECO_MINUTO(), segundos };
}

module.exports = { transcrever, configurada, MAX_SEGUNDOS, MAX_BYTES, MODELO };
