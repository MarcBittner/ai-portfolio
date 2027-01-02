import { describe, expect, it } from 'vitest';
import { generate } from '../src/core/generate.js';
import { bidHash, simulate } from '../src/core/run.js';
import { decide } from '../src/core/decide.js';
import { DEMO_SEED } from '../src/core/demo.js';
import { MIN3, T, afternoon, house } from './helpers.js';

const day = generate({ seed: DEMO_SEED });

describe('one afternoon, two choices', () => {
  const bidders = simulate(day, { split: 'bidders', fault: 'late-time', seed: DEMO_SEED });
  const houses = simulate(day, { split: 'houses', fault: 'late-time', seed: DEMO_SEED });

  it('has 160 houses and some thousands of bids', () => {
    expect(day.houses).toHaveLength(160);
    expect(day.bids.length).toBeGreaterThan(2000);
  });

  it('both see exactly the same bids', () => {
    expect(bidHash(bidders)).toBe(bidHash(houses));
  });

  it('split by houses, no house is handled by two versions', () => {
    const seen = new Map<number, Set<number>>();
    const version = new Map(houses.answers.map((a) => [a.id, a.version]));
    for (const e of houses.log) {
      if (houses.stoppedAt !== null && e.stamp >= houses.stoppedAt - 100) continue;
      seen.set(e.house, (seen.get(e.house) ?? new Set()).add(version.get(e.id)!));
    }
    expect([...seen.values()].every((s) => s.size === 1)).toBe(true);
  });

  it('after the stop no new bid goes to version 2', () => {
    for (const run of [bidders, houses]) {
      expect(run.stoppedAt).not.toBeNull();
      const version = new Map(run.answers.map((a) => [a.id, a.version]));
      expect(day.bids.filter((b) => b.arrived >= run.stoppedAt! && version.get(b.id) === 2)).toEqual([]);
    }
  });

  it('stops 20 seconds after the look that saw the fault', () => {
    expect(bidders.stoppedAt! - bidders.seenAt!).toBe(20_000);
  });

  it('does not hide the bids lost between seeing and stopping', () => {
    const late = decide(day, bidders).findings.filter((f) => f.kind === 'refused');
    expect(late.length).toBeGreaterThan(0);
  });
});

describe('a good release', () => {
  it('is not stopped by a storm of bids that really came late', () => {
    const storm = generate({ seed: 7, lateStorm: true, clocks: 'edge', slowPhones: true });
    expect(simulate(storm, { split: 'bidders', fault: 'none', seed: 7 }).stoppedAt).toBeNull();
  });

  it('is not stopped by a bid 80 thousandths from the end, which goes to a person', () => {
    const one = afternoon([house(1)], [{ house: 1, bidder: 1, amount: 100_000, arrived: T + 80 }]);
    const run = simulate(one, { split: 'bidders', fault: 'none', seed: 1 });
    expect(run.stoppedAt).toBeNull();
    expect(decide(one, run).sales.map((s) => s.outcome)).toEqual(['person']);
  });

  it('version 1 keeps the end 3 minutes after the last counting bid', () => {
    const one = afternoon([house(1)], [{ house: 1, bidder: 1, amount: 100_000, arrived: T - 1 }]);
    expect(simulate(one, { split: 'bidders', fault: 'none', seed: 1 }).sales.get(1)?.end).toBe(T - 1 + MIN3);
  });
});
