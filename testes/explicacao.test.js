// Explicação da prévia: primeiro o que foi montado, depois o que falta contar, sem perder nenhuma palavra do texto.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { explicar } = require('../lib/explicacao');
const palavras = (s) => s.toLowerCase().match(/[\p{L}\d]+/gu).sort().join(' ');

const CASOS = [
  ['falta no fim', 'Montei o horário de aulas e o controle de notas. Como você não disse o nome das 4 matérias, deixei as notas com espaço para você escrever.',
    'Montei o horário de aulas e o controle de notas.', 'Como você não disse o nome das 4 matérias, deixei as notas com espaço para você escrever.'],
  ['falta antes do que montou', 'Como você não citou as matérias do curso, não criei abas por matéria: deixei a grade das aulas à noite e uma seção só da lojinha. Se me contar as matérias, cada uma ganha aba e cor própria.',
    'Deixei a grade das aulas à noite e uma seção só da lojinha.', 'Como você não citou as matérias do curso, não criei abas por matéria: se me contar as matérias, cada uma ganha aba e cor própria.'],
  ['convite', 'Coloquei o horário de aulas e uma seção só do seu crochê. Se quiser, me conta as matérias do curso e crio uma aba para cada uma.',
    'Coloquei o horário de aulas e uma seção só do seu crochê.', 'Se quiser, me conta as matérias do curso e crio uma aba para cada uma.'],
  ['nada falta', 'Montei o edital com 11 matérias típicas. Os tópicos são sugestão: confere no edital da sua prova e ajusta o que precisar.',
    'Montei o edital com 11 matérias típicas. Os tópicos são sugestão: confere no edital da sua prova e ajusta o que precisar.', ''],
  ['frase de saúde não é pergunta', 'Separei o treino. Deixei os espaços de saúde em branco pra você preencher do seu jeito: orientação sobre isso fica com quem cuida de você.',
    'Separei o treino. Deixei os espaços de saúde em branco pra você preencher do seu jeito: orientação sobre isso fica com quem cuida de você.', ''],
  ['só falta', 'Você não contou as matérias.', '', 'Você não contou as matérias.'],
];
for (const [nome, texto, feito, falta] of CASOS) {
  test(`explicação: ${nome}`, () => {
    const e = explicar(texto);
    assert.deepEqual(e, { feito, falta });
    assert.equal(palavras(`${e.feito} ${e.falta}`), palavras(texto));
  });
}
test('explicação: sem texto, sem bloco', () => { assert.equal(explicar(null), null); assert.equal(explicar('  '), null); });
