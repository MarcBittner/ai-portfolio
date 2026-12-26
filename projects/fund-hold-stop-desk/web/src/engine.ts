import type { Data, Locks, Pilot, Slot, Work } from "./types";

type ByTeam = Record<string, number>;

export interface Loss { hours: ByTeam; stopped: number }

export interface Model {
  data: Data;
  locks: Locks;
  counted: Record<string, number>;
  /** Lost per quarter and cause, in weeks by team and hours with funding stopped. */
  loss: Record<string, { weeks: ByTeam; stopped: number }>;
  unlimited: boolean;
}

export interface Plan {
  ok: true;
  /** False when the search was cut off, so a better plan may exist. */
  exact: boolean;
  slots: Record<string, Slot>;
  value: number;
  /** Project weeks each team has and uses, this quarter then next. */
  rooms: [ByTeam, ByTeam];
  used: [ByTeam, ByTeam];
}
export interface Short { team: string; quarter: 1 | 2; need: number; have: number }
/** `cut` is set when the search stopped before it had tried everything. */
export type Solved = Plan | { ok: false; cut?: boolean };

const EPS = 1e-6;
const Z = 1.645;
const MOST_STEPS = 100_000;
/** For answers that need many plans at once. */
const FEW_STEPS = 15_000;
export const MIN_FILES = 30;

export function judgePilot(p: Pilot) {
  const a = p.without, b = p.withTool;
  const tooFew = Math.min(a.files, b.files) < MIN_FILES;
  const perMin = p.dollarsHour / 60;
  const ea = a.errors / a.files, eb = b.errors / b.files;
  const perCase = (a.minutes - b.minutes) * perMin - (eb - ea) * p.costError - p.costCase;
  const se = Math.sqrt(
    perMin ** 2 * (a.sd ** 2 / a.files + b.sd ** 2 / b.files) +
    p.costError ** 2 * ((ea * (1 - ea)) / a.files + (eb * (1 - eb)) / b.files),
  );
  const low = perCase - Z * se, high = perCase + Z * se;
  return { tooFew, perCase, se, low, high, counted: tooFew ? 0 : Math.max(0, low * p.casesYear) };
}

/** Files a side at which the low end of the range would clear `target` a year, if the averages stay as they are. */
export function filesNeeded(p: Pilot, target: number): number | null {
  const j = judgePilot(p), gap = j.perCase - target / p.casesYear;
  if (gap <= 0) return null;
  const n = Math.min(p.without.files, p.withTool.files);
  return Math.max(MIN_FILES, Math.ceil(n * ((Z * j.se) / gap) ** 2));
}

export function prepare(data: Data, locks: Locks = {}, over: Record<string, number> = {}, unlimited = false): Model {
  const s = data.settings;
  const counted: Record<string, number> = {};
  for (const w of data.work) {
    const pilot = data.pilots.find((p) => p.work === w.name);
    counted[w.name] = over[w.name] ?? (
      w.evidence === "finance" ? w.claim
        : w.evidence === "pilot" ? (pilot ? judgePilot(pilot).counted : 0)
          : (w.claim * s.estimatePct) / 100);
  }
  const scale = 13 / s.logWeeks;
  const loss: Model["loss"] = {};
  const seen = new Set<string>();
  for (const i of data.incidents) {
    const l = (loss[i.cause] ??= { weeks: {}, stopped: 0 });
    l.weeks[i.team] = (l.weeks[i.team] ?? 0) + (i.hours / 40) * scale;
    // An incident has one row per team that worked on it, but funding stopped only once.
    if (!seen.has(i.id)) l.stopped += i.stopped * scale;
    seen.add(i.id);
  }
  return { data, locks, counted, loss, unlimited };
}

const finish = (s: Slot) => (s === "now" ? 1 : s === "none" ? 9 : 2);
const starts = (s: Slot) => (s === "next" ? 2 : 1);

function options(w: Work, m: Model): Slot[] {
  const lock = m.locks[w.name];
  if (lock === "out") return ["none"];
  if (w.quarters === 2) {
    if (w.mustBy === 1) return [];
    return w.mustBy || lock === "promise" ? ["span"] : ["span", "none"];
  }
  if (w.mustBy === 1 || lock === "promise") return ["now"];
  return w.mustBy === 2 ? ["now", "next"] : ["now", "next", "none"];
}

function use(w: Work, s: Slot, quarter: 1 | 2, team: string): number {
  const n = w.weeks[team] ?? 0;
  if (s === "span") return n / 2;
  return (s === "now" && quarter === 1) || (s === "next" && quarter === 2) ? n : 0;
}

/** Share of a cause still there once every job finished before `quarter` has taken its part away. */
function left(m: Model, slots: Record<string, Slot>, cause: string, quarter: number): number {
  let r = 1;
  for (const w of m.data.work) if (w.fixes === cause && finish(slots[w.name] ?? "none") < quarter) r *= 1 - w.removes / 100;
  return r;
}

function rooms(m: Model, slots: Record<string, Slot>, quarter: 1 | 2): ByTeam {
  const out: ByTeam = {};
  for (const t of m.data.teams) {
    let lost = 0;
    for (const [c, l] of Object.entries(m.loss)) lost += (l.weeks[t.name] ?? 0) * left(m, slots, c, quarter);
    out[t.name] = Math.max(0, t.engineers * m.data.settings.weeksPerEngineer - t.runWeeks - lost);
  }
  return out;
}

const lossPerQuarter = (m: Model, cause: string) => {
  const l = m.loss[cause];
  if (!l) return 0;
  return l.stopped * m.data.settings.stopCost + Object.values(l.weeks).reduce((a, b) => a + b, 0) * m.data.settings.weekCost;
};

export const totalWeeks = (w: Work) => Object.values(w.weeks).reduce((a, b) => a + b, 0);

/** Everything a job earns and costs except what it repairs. */
function direct(w: Work, s: Slot, m: Model): number {
  if (s === "none") return 0;
  const live = m.data.settings.horizon - finish(s);
  return ((m.counted[w.name] - w.cashYear) / 4) * live - w.cashOnce - totalWeeks(w) * m.data.settings.weekCost;
}

export function planValue(m: Model, slots: Record<string, Slot>): number {
  let v = -m.data.settings.contract;
  for (const w of m.data.work) v += direct(w, slots[w.name], m);
  for (const c of Object.keys(m.loss)) {
    const per = lossPerQuarter(m, c);
    v += per * (1 - left(m, slots, c, 2));
    v += per * (1 - left(m, slots, c, 3)) * (m.data.settings.horizon - 2);
  }
  return v;
}

/** What one job is worth if nothing else is done. */
export function alone(w: Work, s: Slot, m: Model): number {
  if (s === "none") return 0;
  return direct(w, s, m) + (w.fixes ? (lossPerQuarter(m, w.fixes) * w.removes) / 100 : 0) * (m.data.settings.horizon - finish(s));
}

const provides = (x: Work, need: string) => x.name === need || (x.optionOf !== "" && x.optionOf === need);

function needsMet(m: Model, slots: Record<string, Slot>, w: Work): boolean {
  if (!w.needs || slots[w.name] === "none") return true;
  return m.data.work.some((x) => provides(x, w.needs) && finish(slots[x.name]) < starts(slots[w.name]));
}

function valid(m: Model, slots: Record<string, Slot>): Plan | null {
  if (!m.data.work.every((w) => needsMet(m, slots, w))) return null;
  const r: [ByTeam, ByTeam] = [rooms(m, slots, 1), rooms(m, slots, 2)];
  const u: [ByTeam, ByTeam] = [{}, {}];
  for (const t of m.data.teams) for (const q of [1, 2] as const) {
    u[q - 1][t.name] = m.data.work.reduce((a, w) => a + use(w, slots[w.name], q, t.name), 0);
    if (!m.unlimited && u[q - 1][t.name] > r[q - 1][t.name] + EPS) return null;
  }
  return { ok: true, exact: true, slots, value: planValue(m, slots), rooms: r, used: u };
}

/**
 * The best plan, by branch and bound. Repairs of one cause overlap, so a job adds less the more is already repaired.
 * What each open job would add to the jobs placed so far is therefore a ceiling on what it can add later. A branch is
 * cut when that ceiling, with a price on every week, is under the best plan. Any prices are valid, good ones cut more.
 */
export function solve(m: Model, most = MOST_STEPS): Solved {
  const teams = m.data.teams.map((t) => t.name), h = m.data.settings.horizon;
  const items = m.data.work.map((w) => {
    const per = w.removes ? (lossPerQuarter(m, w.fixes) * w.removes) / 100 : 0;
    const opts = options(w, m).map((s) => ({
      s, v: alone(w, s, m), base: direct(w, s, m), charge: 0,
      soon: s === "now" ? per : 0, later: s === "none" ? 0 : per * (h - 2),
      use: ([1, 2] as const).flatMap((q) => teams.map((t) => use(w, s, q, t))),
    }));
    return { w, opts, cause: w.removes ? w.fixes : "" };
  });
  if (items.some((i) => !i.opts.length)) return { ok: false };
  const n = items.length;
  const nothing = Object.fromEntries(m.data.work.map((w) => [w.name, "none" as Slot]));
  const room1 = rooms(m, nothing, 1);
  // Next quarter can at best have back every hour the jobs could ever repair.
  const room2 = rooms(m, Object.fromEntries(items.map(({ w, opts }) => [w.name, opts.some((o) => o.s === "now") ? "now" : "none" as Slot])), 2);
  const free = [...teams.map((t) => room1[t]), ...teams.map((t) => room2[t])];
  const price = m.unlimited ? free.map(() => 0) : weekPrices(items.map((i) => i.opts), free);
  for (const i of items) for (const o of i.opts) o.charge = o.use.reduce((a, u, k) => a + u * price[k], 0);

  // Settle the clear cases first and, for each job, try the choice that looks best at these prices.
  const order = items.map((i) => {
    i.opts.sort((x, y) => y.v - y.charge - (x.v - x.charge));
    const [x, y] = i.opts;
    return { ...i, gap: y ? x.v - x.charge - (y.v - y.charge) : 1e15 };
  }).sort((x, y) => y.gap - x.gap);
  // A dependency can be judged as soon as the job and everything that could provide for it are placed.
  const ready: Work[][] = order.map(() => []);
  for (const { w } of order) if (w.needs) {
    ready[order.reduce((last, x, i) => (x.w === w || provides(x.w, w.needs) ? i : last), 0)].push(w);
  }
  const slots: Record<string, Slot> = {};
  const taken = new Set<string>();
  /** Share of each cause still there next quarter, and after it. */
  const next = new Map(order.map((i) => [i.cause, 1])), after = new Map(next);
  let best: Plan | null = null, bar = -Infinity, steps = 0;

  const ceiling = (from: number) => {
    let sum = 0;
    for (let k = 0; k < free.length; k++) sum += free[k] * price[k];
    for (let i = from; i < n; i++) {
      const { opts, cause } = order[i], a = next.get(cause)!, b = after.get(cause)!;
      let top = -Infinity;
      for (const o of opts) top = Math.max(top, o.base + o.soon * a + o.later * b - o.charge);
      sum += top;
    }
    return sum;
  };
  const walk = (i: number, got: number) => {
    if (++steps > most) return;
    if (i === n) {
      const p = valid(m, { ...slots });
      if (p && p.value > bar + EPS) { best = p; bar = p.value; }
      return;
    }
    const { w, opts, cause } = order[i], a = next.get(cause)!, b = after.get(cause)!;
    for (const o of opts) {
      const group = o.s !== "none" && w.optionOf;
      if (group && taken.has(group)) continue;
      if (!m.unlimited && o.use.some((u, k) => u > free[k] + EPS)) continue;
      for (let k = 0; k < free.length; k++) free[k] -= o.use[k];
      slots[w.name] = o.s;
      if (cause && o.s !== "none") {
        after.set(cause, b * (1 - w.removes / 100));
        if (o.s === "now") next.set(cause, a * (1 - w.removes / 100));
      }
      const sum = got + o.base + o.soon * a + o.later * b;
      if (sum + ceiling(i + 1) > bar + EPS && ready[i].every((x) => needsMet(m, slots, x))) {
        if (group) taken.add(group);
        walk(i + 1, sum);
        if (group) taken.delete(group);
      }
      next.set(cause, a);
      after.set(cause, b);
      delete slots[w.name];
      for (let k = 0; k < free.length; k++) free[k] += o.use[k];
    }
  };
  walk(0, -m.data.settings.contract);
  return best ? { ...(best as Plan), exact: steps <= most } : { ok: false, cut: steps > most };
}

/** Prices per team week, found by subgradient steps, that bring the priced ceiling down. */
function weekPrices(items: { v: number; use: number[] }[][], free: number[]): number[] {
  let price = free.map(() => 0), best = price, low = Infinity, step = 1;
  for (let round = 0; round < 300; round++) {
    let ceiling = price.reduce((a, p, k) => a + p * free[k], 0);
    const slack = [...free];
    for (const opts of items) {
      let top = -Infinity, pick = opts[0];
      for (const o of opts) {
        const v = o.v - o.use.reduce((a, u, k) => a + u * price[k], 0);
        if (v > top) { top = v; pick = o; }
      }
      ceiling += top;
      pick.use.forEach((u, k) => (slack[k] -= u));
    }
    if (ceiling < low - EPS) { low = ceiling; best = price; } else step *= 0.95;
    const size = slack.reduce((a, s) => a + s * s, 0);
    if (size < EPS) break;
    const move = (step * Math.max(1, Math.abs(ceiling) * 0.1)) / size;
    price = price.map((p, k) => Math.max(0, p - move * slack[k]));
  }
  return best;
}

/** Tries every combination. Only the tests use it, to check `solve`. */
export function solveBySearch(m: Model): Solved {
  let best: Plan | null = null;
  const go = (i: number, slots: Record<string, Slot>) => {
    if (i === m.data.work.length) {
      const groups = m.data.work.filter((w) => w.optionOf && slots[w.name] !== "none").map((w) => w.optionOf);
      if (new Set(groups).size < groups.length) return;
      const p = valid(m, slots);
      if (p && (!best || p.value > best.value)) best = p;
      return;
    }
    const w = m.data.work[i];
    for (const s of options(w, m)) go(i + 1, { ...slots, [w.name]: s });
  };
  go(0, {});
  return best ?? { ok: false };
}

/** The smallest overbooking the fixed jobs can be arranged to, team by team. */
export function shortage(m: Model): Short[] {
  const fixed = m.data.work.filter((w) => !options(w, m).includes("none"));
  let best: Short[] | null = null, least = Infinity;
  const go = (i: number, slots: Record<string, Slot>) => {
    if (i < fixed.length) {
      const opts = options(fixed[i], m);
      for (const s of opts.length ? opts : (["span"] as Slot[])) go(i + 1, { ...slots, [fixed[i].name]: s });
      return;
    }
    const short: Short[] = [];
    for (const q of [1, 2] as const) {
      const have = rooms(m, slots, q);
      for (const t of m.data.teams) {
        const need = fixed.reduce((a, w) => a + use(w, slots[w.name], q, t.name), 0);
        if (need > have[t.name] + EPS) short.push({ team: t.name, quarter: q, need, have: have[t.name] });
      }
    }
    const sum = short.reduce((a, s) => a + s.need - s.have, 0);
    if (sum < least) { least = sum; best = short; }
  };
  go(0, Object.fromEntries(m.data.work.map((w) => [w.name, "none" as Slot])));
  return best ?? [];
}

export type CallKind = "fund" | "next" | "span" | "hold" | "other" | "stop" | "out" | "nofit";
export interface Call {
  name: string;
  call: CallKind;
  /** The job or option group it waits for, or the option chosen instead. */
  ref?: string;
  /** Set when a job pays for itself alone but adds nothing on top of the plan. */
  overlap?: boolean;
}
export interface Move { name: string; from: Slot; to: Slot }

export interface Decision {
  model: Model;
  plan: Solved;
  /** The plan on screen: `plan`, or the best one without the jobs that do not fit. */
  shown: Plan;
  short: Short[];
  calls: Call[];
}

export function decide(data: Data, locks: Locks): Decision {
  const model = prepare(data, locks);
  const plan = solve(model);
  const fixed = data.work.filter((w) => w.mustBy || locks[w.name] === "promise");
  let shown = plan;
  if (!shown.ok) {
    const loose = { ...data, work: data.work.map((w) => ({ ...w, mustBy: 0 as const })) };
    shown = solve(prepare(loose, Object.fromEntries(Object.entries(locks).filter(([, l]) => l === "out"))));
  }
  // With nothing fixed, doing no work at all is always possible.
  const seen = shown as Plan;
  const ideal = solve(prepare(data, Object.fromEntries(Object.entries(locks).filter(([, l]) => l === "out")), {}, true));
  const calls = data.work.map((w): Call => {
    const s = seen.slots[w.name];
    const name = w.name;
    if (s === "now") return { name, call: "fund" };
    if (s === "next") return { name, call: plan.ok || !fixed.includes(w) || w.mustBy === 2 ? "next" : "nofit" };
    if (s === "span") return { name, call: "span" };
    if (locks[name] === "out") return { name, call: "out" };
    if (!plan.ok && fixed.includes(w)) return { name, call: "nofit" };
    const other = w.optionOf ? data.work.find((x) => x !== w && x.optionOf === w.optionOf && seen.slots[x.name] !== "none") : undefined;
    if (other) return { name, call: "other", ref: other.name };
    const early: Slot = w.quarters === 2 ? "span" : w.needs ? "next" : "now";
    const pays = alone(w, early, model) > EPS;
    const ready = !w.needs || data.work.some((x) => provides(x, w.needs) && finish(seen.slots[x.name]) < (w.quarters === 2 ? 1 : 2));
    if (pays && !ready) return { name, call: "hold", ref: w.needs };
    if (ideal.ok && ideal.slots[name] !== "none") return { name, call: "hold" };
    return pays ? { name, call: "stop", overlap: true } : { name, call: "stop" };
  });
  return { model, plan, shown: seen, short: plan.ok ? [] : shortage(model), calls };
}

export const movesBetween = (data: Data, a: Record<string, Slot>, b: Record<string, Slot>): Move[] =>
  data.work.filter((w) => (a[w.name] ?? "none") !== (b[w.name] ?? "none"))
    .map((w) => ({ name: w.name, from: a[w.name] ?? "none", to: b[w.name] ?? "none" }));

export type Price =
  | { ok: true; cost: number; moves: Move[]; exact: boolean }
  | { ok: false; why: "room"; short: Short[] }
  | { ok: false; why: "needs"; needs: string }
  | { ok: false; why: "clash" };

/** What it costs to say yes to one job this quarter: the best plan there is, less the best plan that includes it. */
export function priceOfPromise(data: Data, locks: Locks, name: string, now: Solved = solve(prepare(data, locks))): Price {
  const m = prepare(data, { ...locks, [name]: "promise" });
  const w = data.work.find((x) => x.name === name)!;
  if (w.needs) return { ok: false, why: "needs", needs: w.needs };
  const then = solve(m);
  if (then.ok && now.ok) return { ok: true, cost: Math.max(0, now.value - then.value), exact: now.exact && then.exact, moves: movesBetween(data, now.slots, then.slots) };
  const short = shortage(m);
  return short.length ? { ok: false, why: "room", short } : { ok: false, why: "clash" };
}

/** What the rest of the plan would be worth without this job. */
export function lostWithout(data: Data, locks: Locks, name: string, now: Solved = solve(prepare(data, locks))): { worth: number; exact: boolean } | null {
  const { [name]: _, ...others } = locks;
  const loose = { ...data, work: data.work.map((w) => (w.name === name ? { ...w, mustBy: 0 as const } : w)) };
  const then = solve(prepare(loose, { ...others, [name]: "out" }));
  if (!now.ok || !then.ok) return null;
  const free = !locks[name] && !data.work.find((w) => w.name === name)!.mustBy, worth = now.value - then.value;
  // Only a fixed or promised job can cost the plan money. Anything else below zero is a search that was cut off.
  return { worth: free ? Math.max(0, worth) : worth, exact: now.exact && then.exact };
}

const CEILING = 1e8;
/** The smallest value a year at which the plan would take this job on, null when no value would do it, NaN when the search is cut off. */
export function needToFund(data: Data, locks: Locks, name: string): number | null {
  let sure = true;
  const taken = (v: number) => {
    const p = solve(prepare(data, locks, { [name]: v }));
    if (p.ok && !p.exact) sure = false;
    return p.ok && p.slots[name] !== "none";
  };
  if (!taken(CEILING)) return sure ? null : NaN;
  let lo = 0, hi = CEILING;
  while (hi - lo > 100) {
    const mid = (lo + hi) / 2;
    if (taken(mid)) hi = mid; else lo = mid;
    if (!sure) return NaN;
  }
  return hi;
}

/** The team where two missing engineers hurt the plan most. A plan that breaks hurts more than any that only shrinks. */
export function thinnest(data: Data, locks: Locks): string | null {
  let worst: string | null = null, least = Infinity;
  for (const t of data.teams) if (t.engineers >= 2) {
    const p = solve(prepare({ ...data, teams: data.teams.map((x) => (x === t ? { ...t, engineers: t.engineers - 2 } : x)) }, locks), FEW_STEPS);
    const v = p.ok ? p.value : -Infinity;
    if (worst === null || v < least) { worst = t.name; least = v; }
  }
  return worst;
}

export interface Way { label: string; data: Data; locks: Locks; value: number; exact: boolean }

/** Single changes after which every promise and date fits again. Each is solved before it is offered. */
export function waysOut(data: Data, locks: Locks): Way[] {
  const out: Way[] = [];
  const offer = (label: string, d: Data, l: Locks) => {
    let p = solve(prepare(d, l), FEW_STEPS);
    if (!p.ok && p.cut) p = solve(prepare(d, l));
    if (p.ok) out.push({ label, data: d, locks: l, value: p.value, exact: p.exact });
    return p.ok;
  };
  const shift = (from: string | null, to: string, n: number): Data => ({
    ...data,
    teams: data.teams.map((t) =>
      t.name === to ? { ...t, engineers: t.engineers + n } : t.name === from ? { ...t, engineers: t.engineers - n } : t),
  });
  for (const [name, l] of Object.entries(locks)) if (l === "promise") {
    const { [name]: _, ...others } = locks;
    offer(`Release the promise on "${name}"`, data, others);
  }
  for (const w of data.work) if (w.mustBy === 1) {
    offer(`Move the date of "${w.name}" to next quarter`, { ...data, work: data.work.map((x) => (x === w ? { ...w, mustBy: 2 } : x)) }, locks);
  }
  const teams = [...new Set(shortage(prepare(data, locks)).map((s) => s.team))];
  const people = (n: number) => `${n} engineer${n > 1 ? "s" : ""}`;
  for (const to of teams) {
    for (const from of data.teams) {
      if (from.name === to) continue;
      for (let n = 1; n <= Math.min(5, from.engineers); n++) if (offer(`Move ${people(n)} from ${from.name} to ${to}`, shift(from.name, to, n), locks)) break;
    }
    const s = data.settings;
    const hire = (n: number): Data => ({ ...shift(null, to, n), settings: { ...s, contract: s.contract + 2 * n * s.weeksPerEngineer * s.weekCost } });
    for (let n = 1; n <= 10; n++) if (offer(`Add ${people(n)} on contract to ${to}`, hire(n), locks)) break;
  }
  return out.sort((x, y) => y.value - x.value);
}

export function burden(data: Data) {
  const group = (key: "cause" | "showedIn") => {
    const g: Record<string, { name: string; hours: number; stopped: number; ids: Set<string> }> = {};
    const seen = new Set<string>();
    for (const i of data.incidents) {
      const r = (g[i[key]] ??= { name: i[key], hours: 0, stopped: 0, ids: new Set() });
      r.hours += i.hours;
      if (!seen.has(i.id)) r.stopped += i.stopped;
      seen.add(i.id);
      r.ids.add(i.id);
    }
    return Object.values(g).map(({ ids, ...r }) => ({ ...r, incidents: ids.size })).sort((a, b) => b.hours - a.hours);
  };
  const cells: Record<string, Record<string, number>> = {};
  for (const i of data.incidents) {
    const row = (cells[i.showedIn] ??= {});
    row[i.cause] = (row[i.cause] ?? 0) + i.hours;
  }
  const causes = group("cause"), screens = group("showedIn");
  const loud = [...screens].sort((a, b) => b.incidents - a.incidents)[0];
  let loudest = null;
  if (loud) {
    const [topCause, h] = Object.entries(cells[loud.name]).sort((a, b) => b[1] - a[1])[0];
    loudest = { name: loud.name, incidents: loud.incidents, topCause, topShare: loud.hours ? h / loud.hours : 0 };
  }
  return { causes, screens, cells, loudest, incidents: new Set(data.incidents.map((i) => i.id)).size, hours: data.incidents.reduce((a, i) => a + i.hours, 0) };
}

/** Weeks per team if every request started this quarter, counting only the lighter of two designs for one problem. */
export function asked(data: Data): ByTeam {
  const list: Work[] = [];
  for (const w of data.work) {
    const twin = w.optionOf ? list.findIndex((x) => x.optionOf === w.optionOf) : -1;
    if (twin < 0) list.push(w);
    else if (totalWeeks(w) / w.quarters < totalWeeks(list[twin]) / list[twin].quarters) list[twin] = w;
  }
  return Object.fromEntries(data.teams.map((t) => [t.name, list.reduce((a, w) => a + (w.weeks[t.name] ?? 0) / w.quarters, 0)]));
}
