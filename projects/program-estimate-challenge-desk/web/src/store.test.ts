import { expect, it } from 'vitest';
import { stamp } from './rules';
import { fresh, restore, save } from './store';

it('a reload brings back figures and decisions', () => {
  const s = fresh();
  const w = s.programs[0]!.work[1]!;
  w.toGo = 6_000_000;
  s.decisions['p1/w2'] = { kind: 'record', on: stamp(w) };
  expect(restore(save(s))).toEqual(s);
});

it('a damaged save falls back to the sample', () => {
  for (const bad of [null, '', '{', '{"csv":"x","date":"2026-12-31"}', '{"csv":null}']) expect(restore(bad)).toEqual(fresh());
});
