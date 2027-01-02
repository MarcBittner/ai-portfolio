import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { judgeHouse } from '../src/core/watcher.js';
import type { Answer, DoorEntry } from '../src/core/types.js';
import { MIN3, T, house } from './helpers.js';

const entry = (id: number, stamp: number, amount: number): DoorEntry => ({ id, house: 1, bidder: id, amount, stamp, machine: 0 });
const answer = (id: number, accepted: boolean, reason: Answer['reason'] = accepted ? 'ok' : 'ended'): Answer => ({
  id,
  accepted,
  reason,
  version: 2,
  answeredAt: T,
  latency: 40,
  error: false,
});
const judge = (entries: DoorEntry[], answers: Answer[]) => judgeHouse(house(1), entries, new Map(answers.map((a) => [a.id, a])));

describe('the watcher', () => {
  it('sees a bid refused wrongly', () => {
    expect(judge([entry(1, T - 2000, 100_000)], [answer(1, false)])).toEqual([{ bid: 1, house: 1, kind: 'refused' }]);
  });

  it('sees a late bid taken wrongly', () => {
    expect(judge([entry(1, T + 2000, 100_000)], [answer(1, true)])).toEqual([{ bid: 1, house: 1, kind: 'taken-late' }]);
  });

  it('moves the end by all bids that counted before, not by what was answered', () => {
    const found = judge(
      [entry(1, T - 2000, 100_000), entry(2, T + 60_000, 105_000)],
      [answer(1, false), answer(2, false)],
    );
    expect(found.map((f) => f.kind)).toEqual(['refused', 'refused']);
    expect(judge([entry(1, T - 2000, 100_000), entry(2, T - 2000 + MIN3 + 500, 105_000)], [answer(1, true), answer(2, false)])).toEqual([]);
  });

  it('cannot settle a bid 80 thousandths from the end', () => {
    expect(judge([entry(1, T + 80, 100_000)], [answer(1, true)])).toEqual([{ bid: 1, house: 1, kind: 'unsure' }]);
    expect(judge([entry(1, T - 80, 100_000)], [answer(1, false)])).toEqual([{ bid: 1, house: 1, kind: 'unsure' }]);
  });

  it('is quiet about a bid that truly came late', () => {
    expect(judge([entry(1, T + 900, 100_000)], [answer(1, false)])).toEqual([]);
  });

  it('shares no code with the versions and never reads the truth', () => {
    const source = readFileSync(new URL('../src/core/watcher.ts', import.meta.url), 'utf8');
    expect([...source.matchAll(/from '([^']+)'/g)].map((m) => m[1])).toEqual(['./types.js']);
    expect(source).not.toMatch(/truth|arrived|readFile/);
  });
});
