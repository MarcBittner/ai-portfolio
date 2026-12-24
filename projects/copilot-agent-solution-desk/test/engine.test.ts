import { test } from 'node:test';
import assert from 'node:assert/strict';
import { AREAS } from '../src/core/data.ts';
import { acceptance, design, parseSolution, promote, reply, review, type Solution } from '../src/core/engine.ts';
import { grounded } from '../src/model.ts';

const gastos = () => design('gastos', AREAS[0].requirement);
const clean = (s: Solution): Solution => ({ ...s, connectors: s.connectors.filter((c) => c !== 'dropbox'), audience: 'equipo' });

test('the expense example mixes DLP groups until Dropbox is removed', () => {
  assert.deepEqual(review(gastos()).map((f) => f.rule), ['DLP']);
  assert.deepEqual(review(clean(gastos())), []);
});

test('a blocked connector and a write without approval are reported', () => {
  const s = design('proveedores', 'Registra cada alta y llama a un webhook por HTTP');
  assert.deepEqual(review(s).map((f) => f.rule), ['DLP', 'Supervisión humana']);
});

test('confidential data shared with the whole company fails RBAC', () => {
  const s = design('fondos', AREAS[2].requirement);
  assert.deepEqual(review(s).map((f) => f.rule), ['RBAC']);
  assert.deepEqual(review({ ...s, audience: 'equipo' }), []);
});

test('every example passes its acceptance tests once designed', () => {
  for (const a of AREAS) assert.deepEqual(acceptance(design(a.id, a.requirement)).filter((t) => !t.ok), [], a.id);
});

test('without SharePoint the agent refuses and the tests fail', () => {
  const s = { ...gastos(), connectors: ['teams'] };
  assert.equal(reply(s, '¿Cuál es el límite de hotel en Madrid?').kind, 'rechazo');
  assert.ok(acceptance(s).some((t) => !t.ok));
});

test('promotion needs a clean review, then a second person for production', () => {
  assert.equal(promote(gastos(), 0, 'autora').ok, false);
  assert.equal(promote(clean(gastos()), 0, 'autora').stage, 1);
  assert.equal(promote(clean(gastos()), 1, 'autora').ok, false);
  assert.equal(promote(clean(gastos()), 1, 'nadie').ok, false);
  assert.equal(promote(clean(gastos()), 1, 'revisor').stage, 2);
  assert.equal(promote(clean(gastos()), 2, 'revisor').ok, false);
});

test('a model figure missing from the source is rejected', () => {
  assert.ok(grounded('Son 180 euros.', 'El límite es de 180 euros.'));
  assert.ok(grounded('Más de 15.000 euros.', 'Superiores a 15000 euros.'));
  assert.equal(grounded('Son 200 euros.', 'El límite es de 180 euros.'), false);
});

test('unknown areas and connectors do not get through parsing', () => {
  assert.throws(() => parseSolution({ areaId: 'x', connectors: [] }));
  assert.deepEqual(parseSolution({ areaId: 'gastos', connectors: ['teams', 'nope'] }).connectors, ['teams']);
});
