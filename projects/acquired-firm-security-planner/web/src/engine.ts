export const SKILLS = ["Identity", "Endpoint/network", "Monitoring/mail"] as const;

export interface Step {
  id: string;
  name: string;
  short: string;
  skill: number;
  base: number;
  perStaff: number;
  floor: boolean;
  inFreeze: boolean;
  needs: string[];
}

export interface Firm {
  id: string;
  name: string;
  staff: number;
  files: number;
  closes: string;
  freezeFrom: string;
  freezeTo: string;
  connectBy: string;
  done: string[];
  failsFirst: string[];
  /** The floor is a closing condition: the seller puts it in place. */
  closing?: boolean;
  /** The start of the season before the firm was asked for a later freeze. */
  freezeWas?: string;
}

export interface Plan {
  start: string;
  hours: number[];
  extra: number[];
  extraWeeks: number;
  steps: Step[];
  firms: Firm[];
}

export interface StepRun { step: string; first: number; last: number; weeks: Record<number, number>; failed: number | null }

export interface FirmResult {
  id: string;
  runs: StepRun[];
  floorWeek: number;
  connectWeek: number;
  seasonWeek: number;
  below: boolean;
  slack: number | null;
  late: boolean;
}

export interface Outcome {
  order: string[];
  firms: FirmResult[];
  belowFirms: string[];
  belowFiles: number;
  fileWeeks: number;
  latePromises: string[];
  usedByWeek: number[][];
}

export const HORIZON = 80;
export const NEVER = HORIZON;
export const EXACT_LIMIT = 7;
const DAY = 86_400_000;
const PLENTY = 1_000_000;
const NO_SEASON = HORIZON * 2;

export const toDay = (iso: string): number => Math.round(Date.parse(`${iso}T00:00:00Z`) / DAY);
export const fromDay = (day: number): string => new Date(day * DAY).toISOString().slice(0, 10);
export const mondayOf = (iso: string): string => {
  const day = toDay(iso);
  return fromDay(day - ((new Date(day * DAY).getUTCDay() + 6) % 7));
};
export const weekDate = (start: string, week: number): string => fromDay(toDay(mondayOf(start)) + week * 7);

export const stepHours = (step: Step, staff: number): number => Math.max(0.5, Math.round((step.base + step.perStaff * staff) * 2) / 2);

interface Prepared {
  start: number;
  skill: number[];
  needs: number[][];
  inFreeze: boolean[];
  connect: number;
  hours: number[][];
  done: boolean[][];
  fails: boolean[][];
  opens: number[];
  freezeA: number[];
  freezeB: number[];
  season: number[];
  files: number[];
  promise: number[];
  floorSteps: number[];
}

function prepare(plan: Plan): Prepared {
  const start = toDay(mondayOf(plan.start));
  const index = new Map(plan.steps.map((s, i) => [s.id, i]));
  const connect = index.get("connect") ?? -1;
  const p: Prepared = {
    start, connect,
    skill: plan.steps.map((s) => s.skill),
    needs: plan.steps.map((s) => s.needs.map((n) => index.get(n)!)),
    inFreeze: plan.steps.map((s) => s.inFreeze),
    floorSteps: plan.steps.flatMap((s, i) => (s.floor ? [i] : [])),
    hours: [], done: [], fails: [], opens: [], freezeA: [], freezeB: [], season: [], files: [], promise: [],
  };
  for (const firm of plan.firms) {
    const opens = Math.max(0, Math.ceil((toDay(firm.closes) - start) / 7));
    let a = NO_SEASON, b = -1;
    // A week is frozen when one of its working days, Monday to Friday, lies in the busy season.
    if (firm.freezeFrom && firm.freezeTo) {
      const from = Math.max(0, Math.ceil((toDay(firm.freezeFrom) - start - 4) / 7));
      const to = Math.floor((toDay(firm.freezeTo) - start) / 7);
      if (to >= from && from < HORIZON) { a = from; b = to; }
    }
    p.hours.push(plan.steps.map((s) => stepHours(s, firm.staff)));
    p.done.push(plan.steps.map((s) => firm.done.includes(s.id)));
    p.fails.push(plan.steps.map((s) => firm.failsFirst.includes(s.id)));
    p.opens.push(opens);
    p.freezeA.push(a);
    p.freezeB.push(b);
    p.season.push(b < 0 || opens > b ? NO_SEASON : Math.max(a, opens));
    p.files.push(firm.files);
    p.promise.push(firm.connectBy ? Math.floor((toDay(firm.connectBy) - start - 4) / 7) : NEVER * 2);
  }
  return p;
}

const round = (n: number): number => Math.round(n * 100) / 100;

interface Log { firm: number; step: number; week: number; hours: number; failed: boolean; finished: boolean }

/** Week by week: each skill's hours go to the firms in priority order, to the steps whose needs were finished in an earlier week. */
function simulate(p: Prepared, hours: number[], extra: number[], extraUntil: number, order: number[], until: number, end: Int16Array, log?: Log[]): void {
  const n = p.skill.length;
  const left = new Float64Array(p.files.length * n);
  const tries = new Uint8Array(p.files.length * n);
  let open = 0;
  for (const f of order) for (let s = 0; s < n; s++) {
    const k = f * n + s;
    end[k] = p.done[f][s] ? -1 : NEVER;
    if (!p.done[f][s]) { left[k] = p.hours[f][s]; open++; }
  }
  for (let w = 0; w < until && open > 0; w++) {
    const cap = [0, 1, 2].map((k) => hours[k] + (w < extraUntil ? extra[k] : 0));
    for (const f of order) {
      if (w < p.opens[f]) continue;
      const frozen = w >= p.freezeA[f] && w <= p.freezeB[f];
      for (let s = 0; s < n; s++) {
        const k = f * n + s, skill = p.skill[s];
        if (end[k] < NEVER || cap[skill] <= 0 || (frozen && !p.inFreeze[s])) continue;
        let ready = true;
        for (const need of p.needs[s]) if (end[f * n + need] >= w) { ready = false; break; }
        if (!ready || left[k] <= 0) continue;
        const take = Math.min(left[k], cap[skill]);
        left[k] = round(left[k] - take);
        cap[skill] = round(cap[skill] - take);
        const finished = left[k] <= 0;
        const failed = finished && p.fails[f][s] && tries[k] === 0;
        if (failed) { tries[k] = 1; left[k] = -p.hours[f][s]; } else if (finished) { end[k] = w; open--; }
        log?.push({ firm: f, step: s, week: w, hours: take, failed, finished: finished && !failed });
      }
    }
    // A failed try is rolled back; its second try starts the week after.
    for (let k = 0; k < left.length; k++) if (left[k] < 0) left[k] = -left[k];
  }
}

const floorEnd = (p: Prepared, end: Int16Array, f: number): number => {
  let last = -1;
  for (const s of p.floorSteps) last = Math.max(last, end[f * p.skill.length + s]);
  return last;
};

export function run(plan: Plan, order: string[]): Outcome {
  const p = prepare(plan);
  const at = new Map(plan.firms.map((f, i) => [f.id, i]));
  const idx = order.map((id) => at.get(id)!);
  const n = plan.steps.length;
  const end = new Int16Array(plan.firms.length * n);
  const log: Log[] = [];
  simulate(p, plan.hours, plan.extra, plan.extraWeeks, idx, HORIZON, end, log);
  const runs = plan.firms.map(() => new Map<number, StepRun>());
  const usedByWeek: number[][] = [];
  for (const e of log) {
    const r = runs[e.firm].get(e.step) ?? { step: plan.steps[e.step].id, first: e.week, last: NEVER, weeks: {}, failed: null };
    r.weeks[e.week] = (r.weeks[e.week] ?? 0) + e.hours;
    r.weeks[e.week] = round(r.weeks[e.week]);
    if (e.failed) r.failed = e.week;
    if (e.finished) r.last = e.week;
    runs[e.firm].set(e.step, r);
    const used = (usedByWeek[e.week] ??= [0, 0, 0]);
    used[p.skill[e.step]] = round(used[p.skill[e.step]] + e.hours);
  }
  const firms = idx.map((f): FirmResult => {
    const floorWeek = floorEnd(p, end, f);
    const connectWeek = p.connect < 0 ? NEVER : end[f * n + p.connect];
    const season = p.season[f];
    return {
      id: plan.firms[f].id,
      runs: [...runs[f].entries()].sort((a, b) => a[0] - b[0]).map((x) => x[1]),
      floorWeek, connectWeek, seasonWeek: season,
      below: season < NO_SEASON && floorWeek >= season,
      slack: season < NO_SEASON && floorWeek < season ? season - 1 - floorWeek : null,
      late: connectWeek >= 0 && connectWeek > p.promise[f],
    };
  });
  const score = scoreOf(p, idx, end);
  return {
    order, firms, usedByWeek,
    belowFirms: firms.filter((f) => f.below).map((f) => f.id),
    belowFiles: score[0], fileWeeks: score[1],
    latePromises: firms.filter((f) => f.late).map((f) => f.id),
  };
}

/** What a better order means, first number first: files at firms below the floor in season, file-weeks below the floor, late connections. */
function scoreOf(p: Prepared, order: number[], end: Int16Array): [number, number, number] {
  let files = 0, weeks = 0, late = 0;
  for (const f of order) {
    const done = floorEnd(p, end, f);
    if (p.season[f] < NO_SEASON && done >= p.season[f]) files += p.files[f];
    weeks += p.files[f] * Math.max(0, done + 1 - p.opens[f]);
    const connected = p.connect < 0 ? -1 : end[f * p.skill.length + p.connect];
    if (connected >= 0 && connected > p.promise[f]) late++;
  }
  return [files, weeks, late];
}

const less = (a: number[], b: number[]): boolean => {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i];
  return false;
};

/** Every order of the list, the given one first; stops when visit returns true. Orders whose start does not fit are left out. */
function permute(list: number[], visit: (order: number[]) => boolean, fits: (start: number[]) => boolean = () => true): boolean {
  const order: number[] = [], used = list.map(() => false);
  const go = (): boolean => {
    if (order.length === list.length) return visit(order);
    for (let i = 0; i < list.length; i++) {
      if (used[i]) continue;
      used[i] = true;
      order.push(list[i]);
      if (fits(order) && go()) return true;
      order.pop();
      used[i] = false;
    }
    return false;
  };
  return go();
}

export interface Best { order: string[]; tried: number; all: boolean }

export function bestOrder(plan: Plan, current: string[]): Best {
  const p = prepare(plan);
  const at = new Map(plan.firms.map((f, i) => [f.id, i]));
  const start = current.map((id) => at.get(id)!);
  const end = new Int16Array(plan.firms.length * plan.steps.length);
  let tried = 0;
  const score = (order: number[]): number[] => {
    tried++;
    simulate(p, plan.hours, plan.extra, plan.extraWeeks, order, HORIZON, end);
    return scoreOf(p, order, end);
  };
  let best = [...start], bestScore = score(best);
  const all = start.length <= EXACT_LIMIT;
  if (all) {
    tried = 0;
    permute(start, (order) => {
      const s = score(order);
      if (less(s, bestScore)) { best = [...order]; bestScore = s; }
      return false;
    });
  } else {
    const work = (f: number) => p.hours[f].reduce((sum, h, s) => sum + (p.done[f][s] ? 0 : h), 0);
    const seeds = [start, [...start].sort((a, b) => p.files[b] - p.files[a]), [...start].sort((a, b) => work(a) - work(b)),
      [...start].sort((a, b) => p.files[b] / (work(b) + 1) - p.files[a] / (work(a) + 1))];
    for (const seed of seeds) {
      let here = seed, hereScore = score(seed), moved = true;
      while (moved) {
        moved = false;
        for (let i = 0; i < here.length && !moved; i++) for (let j = 0; j < here.length; j++) {
          if (i === j) continue;
          const next = [...here];
          next.splice(j, 0, next.splice(i, 1)[0]);
          const s = score(next);
          if (less(s, hereScore)) { here = next; hereScore = s; moved = true; break; }
        }
      }
      if (less(hereScore, bestScore)) { best = here; bestScore = hereScore; }
    }
  }
  return { order: best.map((i) => plan.firms[i].id), tried, all };
}

export type Reason =
  | { kind: "sequence"; needWeeks: number; haveWeeks: number; closesInSeason: boolean }
  | { kind: "skill"; skills: number[]; alone: boolean }
  | { kind: "shared" };

const withHours = (plan: Plan, skills: number[]): Plan => ({ ...plan, hours: plan.hours.map((h, k) => (skills.includes(k) ? PLENTY : h)) });

/** Why a firm misses the floor: the steps in a row take too long, or a skill runs out. */
export function reasonFor(plan: Plan, order: string[], id: string): Reason {
  const firm = plan.firms.find((f) => f.id === id)!;
  const alone = run(withHours({ ...plan, firms: [firm] }, [0, 1, 2]), [id]).firms[0];
  if (alone.below) {
    const free = run(withHours({ ...plan, firms: [{ ...firm, freezeFrom: "", freezeTo: "" }] }, [0, 1, 2]), [id]).firms[0];
    const opens = Math.max(0, Math.ceil((toDay(firm.closes) - toDay(mondayOf(plan.start))) / 7));
    return { kind: "sequence", needWeeks: free.floorWeek + 1 - opens, haveWeeks: Math.max(0, alone.seasonWeek - opens), closesInSeason: alone.seasonWeek === opens && toDay(firm.closes) >= toDay(firm.freezeFrom) };
  }
  // Would the firm still miss the floor with the whole team's hours to itself?
  const starved = run({ ...plan, firms: [firm] }, [id]).firms[0].below;
  for (const skills of [[0], [1], [2], [0, 1], [0, 2], [1, 2], [0, 1, 2]]) {
    if (!run(withHours(plan, skills), order).firms.find((f) => f.id === id)!.below) return { kind: "skill", skills, alone: starved };
  }
  return { kind: "shared" };
}

/** Can the firm reach the floor before its season when hours are no limit? */
function inTimeWithPlenty(p: Prepared, f: number, end: Int16Array): boolean {
  if (p.season[f] >= NO_SEASON) return false;
  simulate(p, [PLENTY, PLENTY, PLENTY], [0, 0, 0], 0, [f], p.season[f], end);
  return floorEnd(p, end, f) < p.season[f];
}

export interface Hours { extra: number[]; weeks: number; total: number; order: string[] }
export const BLOCK = 8;
export const MAX_BLOCKS = 5;

/** The least extra time, in blocks of 8 hours a week per skill, that gets files below the floor down to the target. It replaces extra time already in the plan. */
export function leastHours(plan: Plan, current: string[], target: number): Hours | null {
  const p = prepare(plan);
  const at = new Map(plan.firms.map((f, i) => [f.id, i]));
  const n = plan.steps.length;
  const end = new Int16Array(plan.firms.length * n);
  const start = current.map((id) => at.get(id)!);
  const savable = start.filter((f) => inTimeWithPlenty(p, f, end));
  const weeks = Math.max(0, ...savable.map((f) => p.season[f]));
  const rest = start.filter((f) => !savable.includes(f));
  const lost = rest.reduce((sum, f) => sum + (p.season[f] < NO_SEASON ? p.files[f] : 0), 0);
  if (!weeks || lost > target || savable.length > EXACT_LIMIT) return null;
  const combos: number[][] = [];
  for (let a = 0; a <= MAX_BLOCKS; a++) for (let b = 0; b <= MAX_BLOCKS; b++) for (let c = 0; c <= MAX_BLOCKS; c++) if (a + b + c) combos.push([a, b, c]);
  combos.sort((x, y) => x[0] + x[1] + x[2] - (y[0] + y[1] + y[2]) || Math.max(...x) - Math.max(...y));
  for (const blocks of combos) {
    const extra = blocks.map((b) => b * BLOCK);
    let found: number[] | null = null;
    // A firm lower in the order never takes hours from one above it, so a start of an order that loses too much rules out each order with that start.
    const fits = (order: number[]): boolean => {
      simulate(p, plan.hours, extra, weeks, order, weeks, end);
      let files = lost;
      for (const f of order) if (floorEnd(p, end, f) >= p.season[f]) files += p.files[f];
      return files <= target;
    };
    permute(savable, (order) => { found = [...order]; return true; }, fits);
    if (found) {
      return { extra, weeks, total: extra.reduce((a, b) => a + b, 0) * weeks, order: [...(found as number[]), ...rest].map((i) => plan.firms[i].id) };
    }
  }
  return null;
}

export interface Remedy { id: string; kind: "closing" | "hours" | "later"; firm?: string; hours?: Hours; plan: Plan; order: string[]; outcome: Outcome; exact: boolean }

const changed = (plan: Plan, id: string, change: Partial<Firm>): Plan => ({ ...plan, firms: plan.firms.map((f) => (f.id === id ? { ...f, ...change } : f)) });

/** What else could be done about the firms below the floor. Each answer is the whole plan worked out again, with its own best order. */
export function remedies(plan: Plan, order: string[]): Remedy[] {
  const now = run(plan, order);
  const out: Remedy[] = [];
  const add = (kind: Remedy["kind"], next: Plan, from: string[], firm?: string, hours?: Hours) => {
    const best = bestOrder(next, from);
    const outcome = run(next, best.order);
    if (outcome.belowFiles < now.belowFiles) out.push({ id: `${kind}-${firm ?? ""}`, kind, firm, hours, plan: next, order: best.order, outcome, exact: best.all });
  };
  const start = toDay(mondayOf(plan.start));
  const floor = plan.steps.filter((s) => s.floor).map((s) => s.id);
  const stuck = now.belowFirms.filter((id) => reasonFor(plan, order, id).kind === "sequence");
  for (const id of now.belowFirms) {
    const firm = plan.firms.find((f) => f.id === id)!;
    if (toDay(firm.closes) > start) add("closing", changed(plan, id, { done: [...new Set([...firm.done, ...floor])], failsFirst: firm.failsFirst.filter((s) => !floor.includes(s)), closing: true }), order, id);
  }
  const lost = stuck.reduce((sum, id) => sum + plan.firms.find((f) => f.id === id)!.files, 0);
  if (stuck.length < now.belowFirms.length) {
    const hours = leastHours(plan, order, lost);
    if (hours) add("hours", { ...plan, extra: hours.extra, extraWeeks: hours.weeks }, hours.order, undefined, hours);
  }
  for (const id of now.belowFirms) {
    const firm = plan.firms.find((f) => f.id === id)!;
    if (toDay(firm.freezeFrom) > start && toDay(firm.closes) < toDay(firm.freezeFrom))
      add("later", changed(plan, id, { freezeFrom: fromDay(toDay(firm.freezeFrom) + 7), freezeWas: firm.freezeWas ?? firm.freezeFrom }), order, id);
  }
  return out;
}

/** Why extra hours are not among the remedies: no firm lacks hours, the list is too long to try them, or none of the blocks tried is enough. */
export function hoursAnswer(plan: Plan, order: string[]): "useless" | "untried" | "short" {
  const lacking = run(plan, order).belowFirms.filter((id) => reasonFor(plan, order, id).kind !== "sequence");
  if (!lacking.length) return "useless";
  const p = prepare(plan), end = new Int16Array(plan.firms.length * plan.steps.length);
  return plan.firms.filter((_, f) => inTimeWithPlenty(p, f, end)).length > EXACT_LIMIT ? "untried" : "short";
}
