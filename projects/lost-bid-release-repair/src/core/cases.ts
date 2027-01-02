// 120 single sales with a lost or wrongly taken bid. Each is built so that we know what it really needed.
import type { SaleFacts } from './decide.js';
import { rng } from './rng.js';
import { EXTEND, START, type Answer, type DoorEntry, type House, type Reason } from './types.js';

export interface Case {
  id: number;
  kind: string;
  facts: SaleFacts;
}
export type Needed = 'open' | 'stand';

interface Row {
  bidder: number;
  steps: number;
  /** Relative to the planned end. */
  at: number;
  took: boolean;
}

const KINDS = [
  'a lost bid that would have won',
  'the same bidder got in afterwards',
  'the sale went on without that bidder',
  'a late bid taken as the winner',
  'the winner was already told',
  'the first bid to reach the lowest price',
  'a rightly refused bid in the last seconds',
  'two lost bids in a row',
  'a lost bid too close to the end to settle',
  'a bid below the step taken, then outbid fairly',
  'a lost bid, and another try that was refused too',
  'the sale went on past what that bidder would pay',
];

export function cases(): { list: Case[]; truth: Record<number, Needed> } {
  const random = rng(4711);
  const int = (low: number, high: number) => low + Math.floor(random() * (high - low + 1));
  const truth: Record<number, Needed> = {};
  const list = Array.from({ length: 120 }, (_, i): Case => {
    const id = i + 1;
    const kind = KINDS[i % KINDS.length]!;
    const end = START + int(20, 150) * 60_000;
    const step = 5_000;
    const first: Row = { bidder: 1, steps: 0, at: -int(200_000, 400_000), took: true };
    const lost: Row = { bidder: 2, steps: 1, at: -int(300, 8_000), took: false };
    let rows: Row[] = [first, lost];
    let needed: Needed = 'open';
    let reserve = 0;
    let stopped = end - 60_000;
    switch (kind) {
      case KINDS[1]:
        rows = [first, { ...lost, at: -int(5_000, 9_000) }, { bidder: 2, steps: 2, at: -int(500, 3_000), took: true }];
        needed = 'stand';
        break;
      case KINDS[2]:
        rows = [first, { ...lost, at: -int(4_000, 8_000) }, { bidder: 3, steps: 2, at: -int(300, 3_000), took: true }];
        needed = random() < 0.5 ? 'open' : 'stand';
        break;
      case KINDS[3]:
        rows = [first, { bidder: 3, steps: 1, at: int(300, 4_000), took: true }];
        needed = 'stand';
        break;
      case KINDS[4]:
        stopped = end + int(6, 40) * 60_000;
        break;
      case KINDS[5]:
        reserve = 1;
        break;
      case KINDS[6]:
        rows = [first, random() < 0.5 ? { ...lost, steps: 0 } : { ...lost, at: int(300, 8_000) }];
        needed = 'stand';
        break;
      case KINDS[7]:
        rows = [first, lost, { bidder: 3, steps: 2, at: int(20_000, 120_000), took: false }];
        break;
      case KINDS[8]:
        rows = [first, { ...lost, at: -int(20, 90) }];
        break;
      case KINDS[9]:
        rows = [first, { bidder: 3, steps: 0, at: -int(100_000, 150_000), took: true }, { bidder: 1, steps: 2, at: -int(1_000, 50_000), took: true }];
        needed = 'stand';
        break;
      case KINDS[10]:
        rows = [first, { ...lost, at: -int(4_000, 9_000) }, { ...lost, at: -int(200, 2_000) }];
        break;
      case KINDS[11]:
        rows = [first, { ...lost, at: -int(4_000, 8_000) }, { bidder: 3, steps: 6, at: -int(300, 3_000), took: true }];
        needed = 'stand';
        break;
    }
    const opening = int(20, 80) * 5_000;
    const house: House = { id, address: `${id} Sample Street`, opening, step, reserve: reserve ? opening + step : 0, plannedEnd: end };
    const entries: DoorEntry[] = rows.map((r, n) => ({
      id: n + 1,
      house: id,
      bidder: r.bidder,
      amount: opening + r.steps * step,
      stamp: end + r.at,
      machine: 0,
    }));
    const answers = new Map<number, Answer>(
      rows.map((r, n) => {
        const reason: Reason = r.took ? 'ok' : kind === KINDS[6] && r.steps === 0 ? 'low' : 'ended';
        return [n + 1, { id: n + 1, accepted: r.took, reason, version: 2, answeredAt: end + r.at + 2_000, latency: 2_000, error: false }];
      }),
    );
    const systemEnd = rows.filter((r) => r.took).reduce((e, r) => Math.max(e, end + r.at + EXTEND), end);
    truth[id] = needed;
    return { id, kind, facts: { house, entries, answers, end: systemEnd, stoppedAt: stopped } };
  });
  return { list, truth };
}

/** The hurried rule: open every house again that refused a bid in its last 10 seconds. */
export const hurried = (f: SaleFacts): boolean =>
  f.entries.some((e) => f.answers.get(e.id)?.accepted === false && e.stamp >= f.end - 10_000 && e.stamp <= f.end);
