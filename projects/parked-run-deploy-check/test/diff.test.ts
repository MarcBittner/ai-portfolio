import { test } from 'node:test';
import assert from 'node:assert/strict';
import { diffLines, shorten } from '../web/diff';

test('a changed line shows as one out, one in, and the rest is counted', () => {
  const d = shorten(diffLines('a\nb\nc\nd\ne\nf', 'a\nb\nc\nX\ne\nf'));
  assert.deepEqual(d.map((l) => `${l.kind}:${l.text}`), ['gap:2 lines the same', 'same:c', 'del:d', 'add:X', 'same:e', 'gap:1 line the same']);
  assert.deepEqual(shorten(diffLines('a\nb', 'a\nb')).map((l) => l.kind), ['gap']);
});
