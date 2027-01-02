import { describe, expect, it } from 'vitest';
import { newSale } from '../src/core/sale.js';
import { simulate } from '../src/core/run.js';
import { v1 } from '../src/core/versions/v1.js';
import { v2 } from '../src/core/versions/v2.js';
import { MIN3, T, afternoon, house } from './helpers.js';

const bid = { amount: 100_000, door: T - 1000, worker: T + 2000 };

describe('the two versions', () => {
  it('a bid 1 second before the end counts with version 1', () => {
    expect(v1(bid, newSale(house(1)))).toEqual({ accepted: true, end: T - 1000 + MIN3 });
  });

  it('version 2 with a queue of 3 seconds refuses it', () => {
    expect(v2(bid, newSale(house(1)))).toEqual({ accepted: false, reason: 'ended' });
  });

  it.fails('the test that fails on version 2: a bid is judged by the time it reached the front door', () => {
    expect(v2(bid, newSale(house(1))).accepted).toBe(true);
  });
});

describe('the extension', () => {
  it('a bid in the last 3 minutes moves the end for everybody', () => {
    const run = simulate(
      afternoon([house(1)], [
        { house: 1, bidder: 1, amount: 100_000, arrived: T - 60_000 },
        { house: 1, bidder: 2, amount: 105_000, arrived: T + 60_000 },
      ]),
      { split: 'bidders', fault: 'none', seed: 1 },
    );
    expect(run.answers.map((a) => a.accepted)).toEqual([true, true]);
    expect(run.sales.get(1)?.end).toBe(T + 60_000 + MIN3);
  });

  it('a bid before the last 3 minutes does not', () => {
    const run = simulate(afternoon([house(1)], [{ house: 1, bidder: 1, amount: 100_000, arrived: T - 200_000 }]), {
      split: 'bidders',
      fault: 'none',
      seed: 1,
    });
    expect(run.sales.get(1)?.end).toBe(T);
  });
});
