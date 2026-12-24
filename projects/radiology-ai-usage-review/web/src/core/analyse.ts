import { dayOf, hoursBand } from "./dates";
import type { Cause, Dimension, Onset, Outcome, ReaderRate, Segment, Settings, Step, Study } from "./types";

/** Fewer studies than this say too little to judge a device, a reader or a fix. */
export const ENOUGH = 20;
/** Below this a single week of odd cases moves the percentage by several points. */
export const FEW = 100;

export interface Analysis {
  from: number;
  to: number;
  studies: Study[];
  eligible: number;
  used: number;
  usedShare: number;
  lost: Record<Step, number>;
  received: number;
  returned: number;
  supplierShare: number;
  leftOut: { child: number; notInScope: number; unreported: number };
  causes: Cause[];
  unexplained: Record<Step, number>;
  readers: ReaderRate[];
  /** Late results that the promised turnaround would have saved, and those it would not. */
  late: { slowAi: number; fastReader: number };
}

export function outcome(s: Study): Outcome {
  if (s.sent === null) return "not_sent";
  if (s.result === null) return "no_result";
  if (s.result >= s.signed!) return "late";
  if (s.opened === null || s.opened > s.signed!) return "not_opened";
  return "used";
}

const words = (list: string) => list.split(",").map((w) => w.trim()).filter(Boolean)
  .map((w) => new RegExp(`(?<![a-z0-9])${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![a-z0-9])`, "i"));

export function scope(settings: Settings): (s: Study) => "in" | "child" | "notInScope" {
  const include = words(settings.include), exclude = words(settings.exclude);
  return (s) => {
    if (!include.some((w) => w.test(s.description)) || exclude.some((w) => w.test(s.description))) return "notInScope";
    return s.age < settings.minAge ? "child" : "in";
  };
}

export const valueOf = (s: Study, d: Dimension) => (d === "hours" ? hoursBand(s.acquired) : s[d]);
export const inSegment = (s: Study, seg: Segment) => valueOf(s, seg.dimension) === seg.value;
export const savedByPromise = (s: Study, promised: number) => s.sent! + promised < s.signed!;

const reached: Record<Step, (o: Outcome) => boolean> = {
  not_sent: () => true,
  no_result: (o) => o !== "not_sent",
  late: (o) => o !== "not_sent" && o !== "no_result",
  not_opened: (o) => o === "not_opened" || o === "used",
};

const DIMENSIONS: Dimension[] = ["description", "device", "source", "hours"];

/** The groups that lose far more than the rest at this step, largest first; each is taken out before the next is sought. */
export function findCauses(list: Study[], step: Step): { causes: Omit<Cause, "onset" | "reason">[]; unexplained: number } {
  const causes: Omit<Cause, "onset" | "reason">[] = [];
  let pool = list.filter((s) => reached[step](outcome(s)));
  for (;;) {
    const isLost = (s: Study) => outcome(s) === step;
    const total = pool.length, lost = pool.filter(isLost).length;
    const found: { segment: Segment; n: number; l: number; excess: number }[] = [];
    for (const dimension of DIMENSIONS) {
      const tally = new Map<string, [number, number]>();
      for (const s of pool) {
        const t = tally.get(valueOf(s, dimension)) ?? [0, 0];
        t[0]++;
        if (isLost(s)) t[1]++;
        tally.set(valueOf(s, dimension), t);
      }
      for (const [value, [n, l]] of tally) {
        const rest = total - n, restRate = rest ? (lost - l) / rest : 1, rate = l / n;
        if (n >= ENOUGH && rest > 0 && l >= Math.max(10, lost / 4) && rate >= 0.3 && rate >= 2 * restRate)
          found.push({ segment: { dimension, value }, n, l, excess: l - n * restRate });
      }
    }
    if (!found.length || causes.length === 3) return { causes, unexplained: lost };
    // "Inpatients" can hold nearly as many losses as "mobile units" while being mostly fine: of near equals, take the purest.
    const top = Math.max(...found.map((f) => f.excess));
    const best = found.filter((f) => f.excess >= 0.9 * top).reduce((a, b) => (b.l / b.n > a.l / a.n ? b : a));
    const members = new Set(pool.filter((s) => inSegment(s, best.segment)));
    const sameAs = found.filter((f) => f !== best && f.segment.dimension !== best.segment.dimension).filter((f) => {
      const both = pool.filter((s) => inSegment(s, f.segment) && members.has(s)).length;
      return both >= 0.9 * f.n && both >= 0.9 * best.n;
    }).map((f) => f.segment);
    causes.push({ step, segment: best.segment, total: best.n, lost: best.l, restTotal: total - best.n, restLost: lost - best.l, sameAs });
    pool = pool.filter((s) => !members.has(s));
  }
}

/** When the loss in this group began: the day its name first appears, or the day its loss rate jumps by half or more. */
function findOnset(all: Study[], segment: Segment, step: Step): Onset | null {
  const pop = all.filter((s) => inSegment(s, segment) && reached[step](outcome(s))).sort((a, b) => a.acquired - b.acquired);
  if (!pop.length) return null;
  const start = all.reduce((m, s) => Math.min(m, dayOf(s.acquired)), Infinity), first = dayOf(pop[0].acquired);
  if (first >= start + 14) return { kind: "first_seen", day: first };
  const total = pop.filter((s) => outcome(s) === step).length;
  let best: Onset | null = null, bestJump = 0.5, n = 0, l = 0;
  for (let i = 0; i < pop.length; i++) {
    const day = dayOf(pop[i].acquired);
    if (i && day !== dayOf(pop[i - 1].acquired) && n >= ENOUGH && pop.length - n >= ENOUGH) {
      const before = l / n, after = (total - l) / (pop.length - n);
      if (after - before >= bestJump) { bestJump = after - before; best = { kind: "changed", day, before, after }; }
    }
    n++;
    if (outcome(pop[i]) === step) l++;
  }
  return best;
}

export function analyse(all: Study[], settings: Settings, countFrom = -Infinity): Analysis {
  const to = all.reduce((m, s) => Math.max(m, dayOf(s.acquired)), 0);
  const from = Math.max(to - settings.windowDays + 1, countFrom);
  const recent = all.filter((s) => dayOf(s.acquired) >= from);
  const place = scope(settings);
  const leftOut = { child: 0, notInScope: 0, unreported: 0 };
  const list: Study[] = [];
  for (const s of recent) {
    const where = place(s);
    if (where !== "in") leftOut[where]++;
    else if (s.signed === null) leftOut.unreported++;
    else list.push(s);
  }
  const lost = { not_sent: 0, no_result: 0, late: 0, not_opened: 0 };
  const late = { slowAi: 0, fastReader: 0 };
  const readers = new Map<string, ReaderRate>();
  let used = 0;
  for (const s of list) {
    const o = outcome(s);
    if (o === "used") used++;
    else lost[o]++;
    if (o === "late") late[savedByPromise(s, settings.promisedMinutes) ? "slowAi" : "fastReader"]++;
    if (reached.not_opened(o)) {
      const r = readers.get(s.reader) ?? { reader: s.reader, total: 0, opened: 0 };
      r.total++;
      if (o === "used") r.opened++;
      readers.set(s.reader, r);
    }
  }
  const history = all.filter((s) => s.signed !== null && place(s) === "in");
  const causes: Cause[] = [];
  const unexplained = { ...lost };
  for (const step of ["not_sent", "no_result"] as const) {
    const found = findCauses(list, step);
    unexplained[step] = found.unexplained;
    for (const c of found.causes) causes.push({ ...c, reason: step === "no_result" ? commonReason(list, c.segment) : "",
      onset: findOnset(history, c.segment, step) });
  }
  const received = recent.filter((s) => s.sent !== null).length;
  const returned = recent.filter((s) => s.result !== null).length;
  return {
    from, to, studies: list, eligible: list.length, used, usedShare: list.length ? used / list.length : 0, lost, received, returned,
    supplierShare: received ? returned / received : 0, leftOut, causes, unexplained, late,
    readers: [...readers.values()].sort((a, b) => a.opened / a.total - b.opened / b.total || b.total - a.total),
  };
}

function commonReason(list: Study[], segment: Segment): string {
  const tally = new Map<string, number>();
  for (const s of list) if (outcome(s) === "no_result" && inSegment(s, segment)) tally.set(s.status, (tally.get(s.status) ?? 0) + 1);
  return [...tally].sort((a, b) => b[1] - a[1])[0]?.[0] || "no status given";
}
