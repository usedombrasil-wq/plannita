// Datas no fuso de Brasília: o teto de IA e os limites diários viram à meia-noite de Brasília.
const FUSO = 'America/Sao_Paulo';

// 'AAAA-MM-DD' de hoje em Brasília
function hojeBR(d = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: FUSO, year: 'numeric', month: '2-digit', day: '2-digit' }).format(d);
}

// instante (Date) da meia-noite de hoje em Brasília (Brasília não tem horário de verão desde 2019: UTC-3)
function inicioDoDiaBR(d = new Date()) { return new Date(`${hojeBR(d)}T00:00:00-03:00`); }

function mesBR(d = new Date()) { return hojeBR(d).slice(0, 7); }

module.exports = { FUSO, hojeBR, inicioDoDiaBR, mesBR };
