// Hash de códigos, tokens e IP com o segredo do site (SEGREDO_SESSAO). Nada disso é guardado em claro.
const crypto = require('crypto');

function segredo() {
  const s = process.env.SEGREDO_SESSAO;
  if (s) return s;
  if (process.env.AMBIENTE === 'producao') throw new Error('falta SEGREDO_SESSAO');
  return 'segredo-de-desenvolvimento-nao-usar-em-producao';
}

const hmac = (txt) => crypto.createHmac('sha256', segredo()).update(String(txt)).digest('hex');
// IP de quem acessa. No Railway o req.ip pode ser o do proxy da borda (igual para todo mundo);
// a borda grava o IP real em X-Real-IP, sobrescrevendo o que vier do navegador.
function ipCliente(req) {
  const real = String(req.get?.('x-real-ip') || '').split(',')[0].trim();
  const ip = real || req.ip || req.socket?.remoteAddress || '';
  return ip.replace(/^::ffff:/, '');
}
// hash do IP (HMAC com SEGREDO_SESSAO): o mesmo em pedidos, códigos e registros de acesso
const hashDeIp = (ip) => hmac(`ip:${String(ip).replace(/^::ffff:/, '')}`).slice(0, 32);
const ipHash = (req) => hashDeIp(ipCliente(req));
const token = () => crypto.randomBytes(32).toString('base64url');
const iguais = (a, b) => {
  const x = Buffer.from(String(a)); const y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
};
const emailValido = (e) => /^[^\s@]{1,64}@[^\s@]+\.[^\s@]{2,}$/.test(e) && e.length <= 120;
const normalizarEmail = (e) => String(e ?? '').trim().toLowerCase().slice(0, 120);

module.exports = { hmac, ipCliente, ipHash, hashDeIp, token, iguais, emailValido, normalizarEmail };
