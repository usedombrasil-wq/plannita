// Explicação da prévia (observacao, escrita pela IA ao montar): primeiro o que foi montado, depois o que falta ela contar.
// Nenhuma palavra do texto se perde: ele só é reordenado. Se não der para separar, vai inteiro como "feito".
const FALTA = /\bvocê (ainda )?não (me )?(cont|cit|diss|fal|inform|mencion|escrev|pass)|\bme (conta|diz|fala|manda|passa)\b|\b(se|quando)\b[^.]*\bme (cont|diss|fal|mand|pass)/i;
const FEITO = /: (?=(deixei|montei|coloquei|separei|criei|fiz|incluí|preparei)\b)/i;
const maiuscula = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const minuscula = (s) => s.charAt(0).toLowerCase() + s.slice(1);

function explicar(texto) {
  const t = String(texto || '').trim();
  if (!t) return null;
  const feito = []; let falta = [];
  for (const f of t.split(/(?<=[.!?])\s+(?=[A-ZÀ-Ú])/)) (FALTA.test(f) ? falta : feito).push(f);
  if (!falta.length) return { feito: t, falta: '' };
  if (!feito.length) { // "Como você não citou as matérias, não criei abas: deixei a grade..." vira o que montou + o que falta
    const i = falta.findIndex((f) => FEITO.test(f));
    if (i < 0) return { feito: '', falta: t };
    const [antes] = falta[i].split(FEITO); feito.push(maiuscula(falta[i].slice(antes.length + 2)));
    falta[i] = `${antes}.`;
  }
  // uma frase só: "Como você não citou X, não criei Y: se me contar X, ..."
  if (falta.length === 2 && /^como /i.test(falta[0]) && /^(se|quando) /i.test(falta[1])) falta = [`${falta[0].replace(/\.$/, '')}: ${minuscula(falta[1])}`];
  return { feito: feito.join(' '), falta: falta.join(' ') };
}

module.exports = { explicar };
