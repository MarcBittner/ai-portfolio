import { createHash } from 'node:crypto';
import { chance } from './rng.js';
import { newSale } from './sale.js';
import {
  LOOK_EVERY,
  START,
  SWITCH_TAKES,
  type Afternoon,
  type Answer,
  type BidRequest,
  type BidService,
  type DoorEntry,
  type Fault,
  type Finding,
  type House,
  type Ms,
  type SaleState,
  type ScriptBid,
  type Split,
} from './types.js';
import { oldEnd, staleStep } from './versions/others.js';
import { v1 } from './versions/v1.js';
import { v2 } from './versions/v2.js';
import { judgeHouse } from './watcher.js';

export interface Options {
  split: Split;
  /** 'none' is a good release: the new version judges like version 1. */
  fault: Fault;
  seed: number;
  /** Switched off when the team's usual guard is being measured on its own. */
  watch?: boolean;
}

export interface Run {
  split: Split;
  log: DoorEntry[];
  /** In the order the answers were given. */
  answers: Answer[];
  sales: Map<number, SaleState>;
  inShare: Set<number>;
  seenAt: Ms | null;
  stoppedAt: Ms | null;
}

const NEW_VERSION: Record<Fault, BidService> = { none: v1, 'late-time': v2, 'old-end': oldEnd, 'stale-step': staleStep };

/** Bids that the whole system saw in the 10 seconds up to each bid. */
function loads(bids: readonly ScriptBid[]): number[] {
  let from = 0;
  return bids.map((b, i) => {
    while (bids[from]!.arrived < b.arrived - 10_000) from++;
    return i - from + 1;
  });
}

const BUSY = 5;

export function simulate(day: Afternoon, o: Options): Run {
  const houses = new Map<number, House>(day.houses.map((h) => [h.id, h]));
  const sales = new Map(day.houses.map((h) => [h.id, newSale(h)]));
  const entries = new Map<number, DoorEntry[]>();
  const byId = new Map<number, Answer>();
  const log: DoorEntry[] = [];
  const answers: Answer[] = [];
  const inShare = new Set<number>();
  const load = loads(day.bids);
  const queue: { entry: DoorEntry; at: Ms; arrived: Ms }[] = [];
  const toLookAt = new Set<number>();
  let lastPickup = 0;
  let head = 0;
  let next = 0;
  let look = START + LOOK_EVERY;
  let seenAt: Ms | null = null;
  let stoppedAt: Ms | null = null;

  const judge = (entry: DoorEntry, version: 1 | 2, worker: Ms, answeredAt: Ms, latency: Ms) => {
    const sale = sales.get(entry.house)!;
    const request: BidRequest = { amount: entry.amount, door: entry.stamp, worker };
    const verdict = (version === 2 ? NEW_VERSION[o.fault] : v1)(request, sale);
    if (verdict.accepted) {
      sale.end = verdict.end;
      sale.highest = entry.amount;
      sale.leader = entry.bidder;
      sale.leadBid = entry.id;
      sale.history.push({ at: entry.stamp, amount: entry.amount });
    }
    const answer: Answer = {
      id: entry.id,
      accepted: verdict.accepted,
      reason: verdict.accepted ? 'ok' : verdict.reason,
      version,
      answeredAt,
      latency,
      error: chance(o.seed, 3, entry.id) < 0.002,
    };
    answers.push(answer);
    byId.set(entry.id, answer);
    toLookAt.add(entry.house);
  };

  while (next < day.bids.length || head < queue.length) {
    const arrival = day.bids[next]?.arrived ?? Infinity;
    const pickup = queue[head]?.at ?? Infinity;
    if (look < Math.min(arrival, pickup) && stoppedAt === null && o.watch !== false) {
      for (const id of toLookAt) {
        if (judgeHouse(houses.get(id)!, entries.get(id)!, byId).some((f) => f.kind !== 'unsure')) {
          seenAt = look;
          stoppedAt = look + SWITCH_TAKES;
          break;
        }
      }
      toLookAt.clear();
      look += LOOK_EVERY;
      continue;
    }
    if (pickup <= arrival) {
      const job = queue[head++]!;
      const answeredAt = job.at + 15 + day.doorSlow;
      judge(job.entry, 2, job.at + (day.clocks[job.entry.machine] ?? 0), answeredAt, answeredAt - job.arrived);
      continue;
    }
    const bid = day.bids[next]!;
    const busy = load[next]!;
    next++;
    const entry: DoorEntry = {
      id: bid.id,
      house: bid.house,
      bidder: bid.bidder,
      amount: bid.amount,
      stamp: bid.arrived + (day.clocks[bid.machine] ?? 0),
      machine: bid.machine,
    };
    log.push(entry);
    if (!entries.has(entry.house)) entries.set(entry.house, []);
    entries.get(entry.house)!.push(entry);

    const key = o.split === 'bidders' ? bid.bidder : bid.house;
    const isNew = chance(o.seed, o.split === 'bidders' ? 1 : 2, key) < 0.1 && (stoppedAt === null || bid.arrived < stoppedAt);
    if (isNew) inShare.add(bid.house);
    const jitter = Math.floor(chance(o.seed, 4, bid.id) * 40);
    if (isNew && o.fault === 'late-time') {
      const wait = busy > BUSY ? (busy - BUSY) * 500 + jitter * 20 : 20 + jitter;
      lastPickup = Math.max(bid.arrived + wait, lastPickup + 1);
      queue.push({ entry, at: lastPickup, arrived: bid.arrived });
    } else {
      const latency = 30 + jitter + busy * 4 + day.doorSlow;
      judge(entry, isNew ? 2 : 1, entry.stamp, bid.arrived + latency, latency);
    }
  }
  return { split: o.split, log, answers, sales, inShare, seenAt, stoppedAt };
}

/** Everything the front door saw, whatever was answered. */
export function bidHash(run: Run): string {
  const rows = [...run.log].sort((a, b) => a.id - b.id).map((e) => [e.id, e.house, e.bidder, e.amount, e.stamp].join(','));
  return createHash('sha256').update(rows.join('\n')).digest('hex');
}

export function findingsOf(day: Afternoon, run: Run): Finding[] {
  const answers = new Map(run.answers.map((a) => [a.id, a]));
  const entries = new Map<number, DoorEntry[]>();
  for (const e of run.log) {
    if (!entries.has(e.house)) entries.set(e.house, []);
    entries.get(e.house)!.push(e);
  }
  return day.houses.flatMap((h) => judgeHouse(h, entries.get(h.id) ?? [], answers));
}
