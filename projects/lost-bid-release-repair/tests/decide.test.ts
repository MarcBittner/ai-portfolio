import { describe, expect, it } from 'vitest';
import { decideSale, type SaleFacts } from '../src/core/decide.js';
import type { Answer, DoorEntry } from '../src/core/types.js';
import { MIN3, T, house } from './helpers.js';

interface Row {
  bidder: number;
  amount: number;
  at: number;
  took: boolean;
}

function facts(rows: Row[], over: Partial<SaleFacts> = {}): SaleFacts {
  const entries: DoorEntry[] = rows.map((r, i) => ({ id: i + 1, house: 1, bidder: r.bidder, amount: r.amount, stamp: r.at, machine: 0 }));
  const answers = new Map<number, Answer>(
    rows.map((r, i) => [i + 1, { id: i + 1, accepted: r.took, reason: r.took ? 'ok' : 'ended', version: 2, answeredAt: r.at + 2500, latency: 2500, error: false }]),
  );
  const taken = rows.filter((r) => r.took);
  const end = taken.reduce((e, r) => Math.max(e, r.at + MIN3), T);
  return { house: house(1), entries, answers, end, stoppedAt: T - 60_000, ...over };
}

const first = { bidder: 1, amount: 300_000, at: T - 300_000, took: true };
const lost = { bidder: 2, amount: 305_000, at: T - 2000, took: false };

describe('what each sale needs', () => {
  it('a lost bid that would have been highest: open again once the bidder confirms, never a winner', () => {
    const s = decideSale(facts([first, lost]))!;
    expect(s).toMatchObject({ outcome: 'reopen', rule: 6, amount: 305_000, winner: null });
    expect(s.reason).toContain('says the bid still stands');
  });

  it('a bid that truly came late leaves the sale standing', () => {
    expect(decideSale(facts([first, { ...lost, at: T + 5000 }]))).toBeNull();
  });

  it('the bidder got a higher bid in afterwards: stands', () => {
    const again = { bidder: 2, amount: 310_000, at: T - 500, took: true };
    expect(decideSale(facts([first, lost, again]))).toMatchObject({ outcome: 'stand', rule: 2 });
  });

  it('the sale went on and the bidder did not come back: a person', () => {
    const other = { bidder: 3, amount: 310_000, at: T - 500, took: true };
    expect(decideSale(facts([first, lost, other]))).toMatchObject({ outcome: 'person', rule: 3 });
  });

  it('the winning bid came late and was taken: a person', () => {
    const late = { bidder: 3, amount: 305_000, at: T + 1500, took: true };
    expect(decideSale(facts([first, late]))).toMatchObject({ outcome: 'person', rule: 4 });
  });

  it('the winner was already told: a person who asks the seller', () => {
    expect(decideSale(facts([first, lost], { stoppedAt: T + 600_000 }))).toMatchObject({ outcome: 'person', rule: 5, role: 'Seller services lead' });
  });

  it('the first bid to reach the lowest price: a person who asks the seller', () => {
    expect(decideSale(facts([first, lost], { house: house(1, { reserve: 302_000 }) }))).toMatchObject({ outcome: 'person', rule: 5 });
  });

  it('two lost bids on one house are played in order', () => {
    const second = { bidder: 3, amount: 310_000, at: T + 60_000, took: false };
    const s = decideSale(facts([first, lost, second]))!;
    expect(s).toMatchObject({ outcome: 'reopen', amount: 310_000, lost: [2, 3] });
  });
});
