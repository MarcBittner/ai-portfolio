import { test } from 'node:test';
import assert from 'node:assert/strict';
import { newWorld, submit, attempt, runAll, repair, validate, UTILITIES, type Tenant } from '../web/engine.ts';

const t: Tenant = { name: 'Sam Rivera', email: 'sam@example.com', address: '14 Larkspur Way', unit: '2B', date: '2027-01-15', services: [...UTILITIES] };
const job = (w: ReturnType<typeof newWorld>, u: string) => w.jobs.find((j) => j.utility === u)!;

test('a lost reply does not send a second order', () => {
  let w = submit(newWorld(), t);
  const id = job(w, 'electric').id;
  w = attempt(w, id);
  assert.equal(job(w, 'electric').status, 'retrying');
  const sent = { ...w.orders };
  w = attempt(w, id);
  assert.equal(job(w, 'electric').status, 'done');
  assert.deepEqual(w.orders, sent);
  assert.match(job(w, 'electric').log.at(-1)!, /Not sent twice/);
});

test('sending the form again keeps one job and one order per utility', () => {
  let w = runAll(submit(newWorld(), t));
  const before = Object.keys(w.orders).length;
  w = runAll(submit(w, { ...t, address: '14  larkspur way' }));
  assert.equal(w.jobs.length, 4);
  assert.equal(Object.keys(w.orders).length, before);
});

test('a renamed field stops the job until operations repairs it', () => {
  let w = runAll(submit(newWorld(), t));
  assert.equal(job(w, 'gas').status, 'broken');
  assert.ok(repair(w, 'gas', 'activation_date', 'tenant').error);
  assert.ok(repair(w, 'gas', 'promo_code', 'operations').error);
  w = runAll(repair(w, 'gas', 'activation_date', 'operations').world);
  assert.equal(job(w, 'gas').status, 'done');
});

test('an outage ends with a person after three tries, a bad address with the tenant', () => {
  const w = runAll(submit(newWorld({ water: 'bad-address' }), t));
  assert.equal(job(w, 'internet').status, 'needs-person');
  assert.equal(job(w, 'internet').tries, 3);
  assert.equal(job(w, 'water').status, 'needs-tenant');
  assert.equal(job(w, 'water').tries, 1);
});

test('the form names each wrong field', () => {
  const e = validate({ name: '', email: 'x', address: 'main', unit: '', date: '2026-01-01', services: [] }, '2026-12-30');
  assert.deepEqual(Object.keys(e).sort(), ['address', 'date', 'email', 'name', 'services']);
  assert.deepEqual(validate(t, '2026-12-30'), {});
});
