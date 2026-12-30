import assert from 'node:assert/strict';
import { test } from 'node:test';
import { flush } from '../src/drill_rep_film/static/outbox.mjs';
import { findReps } from '../src/drill_rep_film/static/reps.mjs';

const film = (seconds, bursts, fps = 8) =>
  Array.from({ length: seconds * fps }, (_, i) => (bursts.some(([a, b]) => i / fps >= a && i / fps < b) ? 3 : 0.1));

test('one mark per burst of movement, in the middle of it', () => {
  assert.deepEqual(findReps(film(12, [[1, 3], [5, 7], [9, 11]]), 8), [1.9, 5.9, 9.9]);
});

test('a short pause inside a rep does not split it, and a flicker is not a rep', () => {
  assert.equal(findReps(film(8, [[1, 2], [2.4, 3], [6, 6.1]]), 8).length, 1);
});

test('a still film has no reps', () => {
  assert.deepEqual(findReps(film(8, []), 8), []);
});

test('a session that could not be sent stays, a refused one does not come back', async () => {
  const answers = { a: () => Promise.reject(new Error('offline')), b: () => ({ ok: false, status: 503 }), c: () => ({ ok: false, status: 409 }), d: () => ({ ok: true, json: async () => ({}) }) };
  const out = await flush([{ id: 'a' }, { id: 'b' }, { id: 'c' }, { id: 'd' }], async (i) => answers[i.id]());
  assert.deepEqual(out.waiting.map((i) => i.id), ['a', 'b']);
  assert.deepEqual(out.refused.map((r) => r.item.id), ['c']);
  assert.deepEqual(out.sent.map((s) => s.item.id), ['d']);
});
