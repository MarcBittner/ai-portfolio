import { findingsOf, type Run } from './run.js';
import { dollars } from './time.js';
import { EXTEND, TELL_WINNER_AFTER, type Afternoon, type Answer, type DoorEntry, type Finding, type House, type Ms } from './types.js';
import { judgeHouse } from './watcher.js';

export type Outcome = 'reopen' | 'stand' | 'person';

export interface SaleFacts {
  house: House;
  entries: DoorEntry[];
  answers: ReadonlyMap<number, Answer>;
  /** The end the system ended up with. */
  end: Ms;
  leadBid?: number | null;
  stoppedAt: Ms | null;
}

export interface SaleDecision {
  house: number;
  address: string;
  outcome: Outcome;
  /** Number of the rule that matched; 0 is "too close to call". */
  rule: number;
  /** The price to open again at. Never a winner. */
  amount: number | null;
  winner: null;
  role: string | null;
  question: string | null;
  reason: string;
  /** Bids refused that should have counted, in the order they came. */
  lost: number[];
}

const DESK = 'Sales desk lead';
const SELLERS = 'Seller services lead';

function ago(ms: Ms): string {
  const s = Math.abs(ms) / 1000;
  const size = s < 1 ? 'less than a second' : s < 90 ? `${Math.round(s)} second${Math.round(s) === 1 ? '' : 's'}` : `${Math.round(s / 60)} minutes`;
  return `${size} ${ms <= 0 ? 'before' : 'after'} the end`;
}

export function decideSale(f: SaleFacts): SaleDecision | null {
  const found: Finding[] = judgeHouse(f.house, f.entries, f.answers);
  if (found.length === 0) return null;
  const kind = new Map(found.map((x) => [x.bid, x.kind]));
  const byId = new Map(f.entries.map((e) => [e.id, e]));
  const taken = f.entries.filter((e) => f.answers.get(e.id)?.accepted);
  const leader = f.leadBid != null ? byId.get(f.leadBid) : [...taken].sort((a, b) => b.amount - a.amount)[0];
  const lost = found.filter((x) => x.kind === 'refused').map((x) => byId.get(x.bid)!);
  const make = (outcome: Outcome, rule: number, reason: string, more: Partial<SaleDecision> = {}): SaleDecision => ({
    house: f.house.id,
    address: f.house.address,
    outcome,
    rule,
    amount: null,
    winner: null,
    role: null,
    question: null,
    reason,
    lost: lost.map((e) => e.id),
    ...more,
  });
  const ask = (rule: number, role: string, reason: string, question: string) => make('person', rule, reason, { role, question });

  const unsure = found.find((x) => x.kind === 'unsure');
  if (unsure) {
    const e = byId.get(unsure.bid)!;
    return ask(
      0,
      'Front door on-call engineer',
      `Bid of ${dollars(e.amount)} is too close to call: the front door clocks cannot settle it.`,
      `Did this bid arrive in time? Compare the clock of front door machine ${e.machine + 1}.`,
    );
  }

  // The end as it stood when a bid arrived, by all bids that count.
  const endAt = (bid: DoorEntry): Ms =>
    f.entries
      .filter((e) => e.stamp < bid.stamp && (kind.get(e.id) === 'refused' || (f.answers.get(e.id)?.accepted === true && !kind.has(e.id))))
      .reduce((end, e) => Math.max(end, e.stamp + EXTEND), f.house.plannedEnd);

  const d = lost[lost.length - 1];
  const leaderKind = leader ? kind.get(leader.id) : undefined;
  if (!d) {
    if (leaderKind === 'taken-late') {
      return ask(
        4,
        DESK,
        `The winning bid of ${dollars(leader!.amount)} came ${ago(leader!.stamp - endAt(leader!))} and was taken by mistake.`,
        'Does the house go to the bidder before, or do we open it again?',
      );
    }
    if (leaderKind === 'taken-low') {
      return ask(7, 'Engineering manager', `The leading bid of ${dollars(leader!.amount)} is below the step and was taken by mistake.`, 'No rule fits. What should happen to this sale?');
    }
    return make('stand', 1, 'A bid was taken that should not have been. A good bid came out on top, so the sale stands.');
  }

  const first = lost[0]!;
  const came = `Bid of ${dollars(first.amount)} came in ${ago(first.stamp - endAt(first))} and was refused.`;
  const opened = f.answers.get(first.id)?.reason === 'ended' ? came.replace('was refused', 'was told the auction was over') : came;
  const told = lost.length === 1 ? opened : `${opened} In all, ${lost.length} bids here were refused that should have counted, the highest ${dollars(d.amount)}.`;
  const later = f.entries.filter((e) => e.stamp > d.stamp);
  const again = later.find((e) => e.bidder === d.bidder && e.amount >= d.amount && f.answers.get(e.id)?.accepted);
  if (again && f.end >= again.stamp + EXTEND) {
    return make('stand', 2, `${told} The same bidder then got ${dollars(again.amount)} in, and everybody had the full 3 minutes to answer.`);
  }
  if (later.some((e) => f.answers.get(e.id)?.accepted) && !later.some((e) => e.bidder === d.bidder)) {
    return ask(3, DESK, `${told} The sale went on and that bidder did not come back.`, 'Does that bidder still want the house, and do we open it again?');
  }
  if (leaderKind === 'taken-late') {
    return ask(4, DESK, `${told} The winning bid itself came too late and was taken by mistake.`, 'Who was ahead at the true end, and do we open it again?');
  }
  if (f.stoppedAt === null || f.end + TELL_WINNER_AFTER < f.stoppedAt) {
    return ask(5, SELLERS, `${told} The winner had already been told.`, 'Will the seller agree to open the sale again?');
  }
  const reached = f.entries.some(
    (e) => e.stamp < d.stamp && e.amount >= f.house.reserve && (kind.get(e.id) === 'refused' || f.answers.get(e.id)?.accepted),
  );
  if (d.amount >= f.house.reserve && !reached) {
    return ask(5, SELLERS, `${told} It is the first to reach the seller's lowest price.`, `Will the seller sell at ${dollars(d.amount)}, and may we open it again?`);
  }
  if (d.amount > (leader?.amount ?? 0)) {
    return make(
      'reopen',
      6,
      `${told} Open again at ${dollars(d.amount)} for 3 minutes, for everybody, once that bidder says the bid still stands. All bidders on the house are told the time beforehand. If the answer is no, the sale stands.`,
      { amount: d.amount },
    );
  }
  return ask(7, 'Engineering manager', `${told} A higher bid was taken anyway.`, 'No rule fits. What should happen to this sale?');
}

export interface Repairs {
  sales: SaleDecision[];
  findings: Finding[];
  /** Houses whose "you won" message is held back, and those where it had gone out. */
  held: number;
  alreadySent: number;
}

const ORDER: Record<Outcome, number> = { reopen: 0, person: 1, stand: 2 };

export function decide(day: Afternoon, run: Run): Repairs {
  const answers = new Map(run.answers.map((a) => [a.id, a]));
  const entries = new Map<number, DoorEntry[]>();
  for (const e of run.log) {
    if (!entries.has(e.house)) entries.set(e.house, []);
    entries.get(e.house)!.push(e);
  }
  const sales = day.houses.flatMap((house) => {
    // A sale the new version never touched and that nobody answered wrongly is left alone.
    const sale = run.sales.get(house.id)!;
    const d = decideSale({ house, entries: entries.get(house.id) ?? [], answers, end: sale.end, leadBid: sale.leadBid, stoppedAt: run.stoppedAt });
    return d ? [d] : [];
  });
  sales.sort((a, b) => ORDER[a.outcome] - ORDER[b.outcome] || (b.amount ?? 0) - (a.amount ?? 0) || a.house - b.house);
  const touched = [...run.inShare].map((id) => run.sales.get(id)!).filter((s) => s.leader !== null);
  const alreadySent = run.stoppedAt === null ? 0 : touched.filter((s) => s.end + TELL_WINNER_AFTER < run.stoppedAt!).length;
  return { sales, findings: findingsOf(day, run), held: run.stoppedAt === null ? 0 : touched.length - alreadySent, alreadySent };
}
