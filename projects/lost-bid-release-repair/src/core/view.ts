// Turns a run into the words and the drawing data the page shows.
import { decide, type Repairs, type SaleDecision } from './decide.js';
import { DEMO_SEED } from './demo.js';
import { generate } from './generate.js';
import { simulate, type Run } from './run.js';
import { clock, dollars, plural } from './time.js';
import { EXTEND, type Afternoon, type Ms, type Point, type Split } from './types.js';

export interface SaleView extends SaleDecision {
  word: string;
  timeline: Point[];
}

export interface AfternoonView {
  split: Split;
  houses: number;
  bids: number;
  stoppedAt: Ms | null;
  headline: string;
  held: string;
  after: string;
  lostBids: number;
  lostHouses: number;
  sales: SaleView[];
}

export const WORD = { reopen: 'Open again', stand: 'Stands', person: 'A person decides' } as const;

const MARK = { refused: 'wrongly refused', 'taken-late': 'wrongly taken, it was late', 'taken-low': 'wrongly taken, below the step', unsure: 'too close to call' } as const;

const ofKind = (r: Repairs, kind: keyof typeof MARK) => r.findings.filter((f) => f.kind === kind);

export function headline(stoppedAt: Ms | null, r: Repairs): string {
  const n = (outcome: SaleDecision['outcome']) => r.sales.filter((s) => s.outcome === outcome).length;
  const plan = `${plural(n('reopen'), 'sale')} must open again, ${n('stand')} can stand, ${n('person')} ${n('person') === 1 ? 'needs' : 'need'} a person.`;
  if (stoppedAt === null) {
    return `Nothing was stopped: no answer could be shown to be wrong.${r.sales.length ? ` ${plan}` : ''}`;
  }
  const lost = ofKind(r, 'refused');
  const lostHouses = new Set(lost.map((f) => f.house)).size;
  const late = ofKind(r, 'taken-late').length;
  const parts = [`Stopped at ${clock(stoppedAt)}.`];
  if (lost.length) {
    parts.push(
      `Because of the new version, ${plural(lost.length, 'bid')} on ${plural(lostHouses, 'house')} ${lost.length === 1 ? 'was' : 'were'} wrongly turned away${late ? ` and ${late} wrongly taken` : ''}.`,
    );
  } else {
    parts.push(`The new version gave wrong answers on ${plural(new Set(r.findings.map((f) => f.house)).size, 'house')}.`);
  }
  parts.push(r.sales.length === lostHouses ? plan : `Of ${r.sales.length} sales to look at, ${plan}`);
  return parts.join(' ');
}

function timeline(day: Afternoon, run: Run, r: Repairs, house: number): Point[] {
  const planned = day.houses.find((h) => h.id === house)!.plannedEnd;
  const answers = new Map(run.answers.map((a) => [a.id, a]));
  const marks = new Map(r.findings.filter((f) => f.house === house).map((f) => [f.bid, f.kind]));
  let end = planned;
  const points = run.log
    .filter((e) => e.house === house)
    .sort((a, b) => a.stamp - b.stamp)
    .map((e): Point => {
      const accepted = answers.get(e.id)!.accepted;
      const mark = marks.get(e.id);
      if (mark === 'refused' || (accepted && mark === undefined)) end = Math.max(end, e.stamp + EXTEND);
      return {
        at: clock(e.stamp, true),
        time: e.stamp,
        bidder: e.bidder,
        amount: e.amount,
        money: dollars(e.amount),
        accepted,
        mark: mark ? MARK[mark] : null,
        end,
        endText: clock(end, true),
      };
    });
  // The last minutes: from a little before the first wrong answer on.
  const firstWrong = points.find((p) => p.mark)?.time ?? points[points.length - 1]!.time;
  const from = points.findIndex((p) => p.time >= firstWrong - EXTEND);
  return points.slice(Math.max(0, from), from + 12);
}

/** The wrong refusals that the stop did not prevent. */
export function afterSeen(run: Run, r: Repairs): string {
  if (run.seenAt === null) return '';
  const lost = new Set(ofKind(r, 'refused').map((f) => f.bid));
  const wrong = run.answers.filter((a) => lost.has(a.id));
  const later = wrong.filter((a) => a.answeredAt > run.seenAt!).length;
  const old = wrong.filter((a) => a.version === 1).length;
  return `Not hidden: ${later} of these wrong answers came after the fault was seen. The old version gave ${old} of them, because the new one had left those auctions ending too early.`;
}

export interface Played {
  day: Afternoon;
  run: Run;
  repairs: Repairs;
  view: AfternoonView;
}

const done = new Map<Split, Played>();

/** The same seed gives the same run, so each choice is played once and kept. */
export function play(split: Split): Played {
  const known = done.get(split);
  if (known) return known;
  const day = generate({ seed: DEMO_SEED });
  const run = simulate(day, { split, fault: 'late-time', seed: DEMO_SEED });
  const repairs = decide(day, run);
  const lost = ofKind(repairs, 'refused');
  const view: AfternoonView = {
    split,
    houses: day.houses.length,
    bids: day.bids.length,
    stoppedAt: run.stoppedAt,
    headline: headline(run.stoppedAt, repairs),
    held:
      run.stoppedAt === null
        ? 'No winner message had to be held.'
        : `First, before any repair: the “you won” messages of ${plural(repairs.held, 'house')} the new version handled are held. ${repairs.alreadySent === 0 ? 'None had gone out yet.' : `${repairs.alreadySent} had already gone out.`}`,
    after: afterSeen(run, repairs),
    lostBids: lost.length,
    lostHouses: new Set(lost.map((f) => f.house)).size,
    sales: repairs.sales.map((s) => ({ ...s, word: WORD[s.outcome], timeline: timeline(day, run, repairs, s.house) })),
  };
  const played = { day, run, repairs, view };
  done.set(split, played);
  return played;
}
