import { expect, it } from 'vitest';
import { stamp } from './rules';
import { editFault, parse, toCsv } from './csv';
import { SAMPLE_CSV } from './sample';
import { fresh, restore, save } from './store';

it('a reload brings back figures and decisions', () => {
  const s = fresh();
  const w = s.programs[0]!.work[1]!;
  w.toGo = 6_000_000;
  s.decisions['p1/w2'] = { kind: 'record', on: stamp(w) };
  expect(restore(save(s))).toEqual(s);
});

it('a damaged save falls back to the sample', () => {
  for (const bad of [null, '', '{', '{"csv":"x","date":"2026-12-31"}', '{"csv":null}', save({ ...fresh(), date: '2026-99-99' })]) expect(restore(bad)).toEqual(fresh());
});

it('an edit that a reload could not read back is refused', () => {
  const [tower, , , , console] = fresh().programs;
  const training = console!.work[2]!;
  expect(editFault(console!, training, 'units', '0')).toBe('Must be above zero');
  expect(editFault(tower!, tower!.work[1]!, 'toGo', '1e5')).toBe('Not a number');
  expect(editFault(tower!, tower!.work[1]!, 'accepted', '40')).toBe('More than planned');
  expect(editFault(tower!, tower!.work[1]!, 'spent', '100')).toBe('$3.24M was spent by last close');
  expect(editFault(tower!, tower!.work[1]!, 'toGo', '$6,160,000')).toBe('');
  // a T&M program that has not billed yet cannot have cost
  const p = { ...fresh().programs[2]!, billed: 0 };
  const w = { ...p.work[0]!, spent: 0, spentLast: 0 };
  expect(editFault({ ...p, work: [w] }, w, 'spent', '5000')).toContain('billed');
});

it('very small and very large numbers survive a reload or are refused', () => {
  const small = parse(SAMPLE_CSV.replace(',4400000,', ',0.0000001,'));
  expect(small.ok && parse(toCsv(small.programs)).ok).toBe(true);
  expect(parse(SAMPLE_CSV.replace(',4400000,', ',9999999999999999999999999,'))).toEqual({ ok: false, errors: ['Line 3: to_go is too large.'] });
});

it('remembers that the figures are the visitor\'s own', () => {
  expect(fresh().own).toBe(false);
  expect(restore(save({ ...fresh(), own: true })).own).toBe(true);
});
