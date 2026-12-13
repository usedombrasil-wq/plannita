// "O que faltou para você levar?" na prévia: desligada por padrão; ligada, só grava um dos 4 motivos e nunca texto.
const { test, after } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'plannita-faltou-'));
delete process.env.DATABASE_URL; delete process.env.PERGUNTA_PREVIA;
const store = require('../lib/store');
const srv = require('../server').app.listen(0);
after(() => { srv.close(); delete process.env.PERGUNTA_PREVIA; });
const url = (r) => `http://127.0.0.1:${srv.address().port}${r}`;
const mandar = (name, props) => fetch(url('/api/events'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name, visitor_id: 'aaaaaaaa-0000', props }) });
const responder = (props) => mandar('planner_previa_faltou', props);
const gravados = () => store.list('events').filter((e) => e.name === 'planner_previa_faltou').map((e) => e.props);

test('pergunta na prévia: desligada não aparece nem grava; ligada grava só o motivo da lista', async () => {
  assert.ok(!('perguntaPrevia' in await (await fetch(url('/api/v2/config'))).json()));
  assert.equal((await responder({ motivo: 'caro' })).status, 200); assert.deepEqual(gravados(), []);
  process.env.PERGUNTA_PREVIA = 'true';
  assert.equal((await (await fetch(url('/api/v2/config'))).json()).perguntaPrevia, true);
  await responder({ motivo: 'caro' });
  await responder({ motivo: 'texto livre com nome e e-mail', texto: 'não pode entrar' });
  assert.deepEqual(gravados(), [{ motivo: 'caro' }, { motivo: 'outro' }]);
});

test('a pergunta apareceu: desligada o servidor não grava; ligada grava sem nenhuma propriedade e nada vai para a Meta', async () => {
  const vistas = () => store.list('events').filter((e) => e.name === 'planner_previa_faltou_vista').map((e) => e.props);
  delete process.env.PERGUNTA_PREVIA;
  assert.equal((await mandar('planner_previa_faltou_vista', {})).status, 200); assert.deepEqual(vistas(), []);
  process.env.PERGUNTA_PREVIA = 'true';
  await mandar('planner_previa_faltou_vista', { motivo: 'texto livre com nome', tipo: 'fulana@exemplo.com' });
  assert.deepEqual(vistas(), [{}]);
  const meta = require('../lib/meta');
  assert.ok(!meta.EVENTOS.has('planner_previa_faltou_vista') && !meta.EVENTOS.has('planner_previa_faltou'));
});
