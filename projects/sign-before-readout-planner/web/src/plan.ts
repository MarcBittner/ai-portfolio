import { daysBetween, topological, type Choice, type Inputs, type System } from "./model";

/** Weeks count from the Monday of this week; every step starts on a Monday. */
export interface Steps { choose: number; sign: number; build: number; validate: number; train: number; live: number }
export type Why = { kind: "date" } | { kind: "seat" | "after"; name: string } | { kind: "late"; name?: string };
export interface Option { cost: number; row: Row }
export interface Row extends Steps {
  name: string;
  need: number;
  late: number;
  choice: Choice | "after" | "regardless";
  why: Why;
  lossIfFail: number;
  /** Average cost of this system under the choice made. */
  cost: number;
  spentByResult: number;
  /** Cost of the whole plan when this system is forced to one choice and the others adapt. */
  options: Partial<Record<Choice, Option>>;
}
export interface Plan { cost: number; freeCost: number; readout: number; rows: Row[]; lossIfFail: number; complete: boolean }

const EPS = 1e-6;
const MAX_LEAVES = 400_000;

const lateCost = (s: System, weeks: number) =>
  Math.min(weeks, s.stopgapWeeks) * s.stopgapCost + Math.max(0, weeks - s.stopgapWeeks) * s.loss;

/** Share of the build, validate and train weeks that lie before the trial result. */
function paidShare(s: System, t: Steps, readout: number) {
  const before = (from: number, weeks: number) => Math.min(weeks, Math.max(0, readout - from));
  return (before(t.build, s.build) + before(t.validate, s.validate) + before(t.train, s.train)) / (s.build + s.validate + s.train);
}

interface Best { cost: number; tie: number; steps: Steps[]; order: number[]; seat: number[] }

/** The page asks for the same plan more than once, so the last few answers are kept. */
const known = new Map<string, Plan>();
export function solve(x: Inputs, monday: string): Plan {
  const key = JSON.stringify([monday, x]);
  const plan = known.get(key) ?? compute(x, monday);
  known.delete(key);
  known.set(key, plan);
  if (known.size > 8) known.delete(known.keys().next().value!);
  return plan;
}

function compute(x: Inputs, monday: string): Plan {
  const { systems } = x;
  const n = systems.length;
  const week = (d: string) => daysBetween(monday, d) / 7;
  // A date inside a week: live by the Monday before it, and the result is known from the Monday after it.
  const need = systems.map((s) => Math.floor(week(x.dates[s.need])) - s.lead);
  const readout = Math.max(0, Math.ceil(week(x.dates.readout)));
  // Once the result is in, the plan is the one for a trial that succeeded.
  const p = readout > 0 ? x.chance : 1;
  const index = new Map(systems.map((s, i) => [s.name, i]));
  const before = systems.map((s) => s.after.map((a) => index.get(a)!));
  const behind = systems.map((_, i) => systems.flatMap((_, j) => (before[j].includes(i) ? [j] : [])));
  const topo = topological(systems)!;
  const chanceOf = systems.map((s) => (s.gated ? p : 1));
  const size = systems.map((s) => s.license + s.services + 1);
  const validated = topo.filter((i) => systems[i].validate > 0).sort((a, b) => need[a] - need[b]);
  const gated = topo.filter((i) => systems[i].gated && readout > 0);

  const early = (i: number, s: Steps): { choice: Choice; loss: number; cost: number } => {
    const sys = systems[i];
    const spent = paidShare(sys, s, readout) * sys.services;
    const plain = { choice: "sign" as const, loss: sys.license + spent, cost: (1 - p) * (sys.license + spent) };
    if (sys.exitFee === null) return plain;
    const clause = { choice: "exit" as const, loss: sys.exitFee + spent, cost: sys.exitFee + (1 - p) * spent };
    const forced = x.forced[sys.name];
    if (forced === "sign") return plain;
    if (forced === "exit") return clause;
    return clause.cost < plain.cost - EPS ? clause : plain;
  };

  let leaves = 0;
  const budget = Math.max(1, Math.floor(MAX_LEAVES / 2 ** gated.length));
  let complete = true;

  /** Cheapest plan in which exactly the systems in `wait` are signed after the result. */
  function search(wait: Set<number>): Best | null {
    let best: Best | null = null;
    let tried = 0;
    const t: Steps[] = systems.map(() => ({ choose: 0, sign: 0, build: 0, validate: 0, train: 0, live: 0 }));
    const placed = new Array<boolean>(n).fill(false);
    const seatOf = new Array<number>(n).fill(-1);
    const free = new Array<number>(x.seats).fill(0);
    const order: number[] = [];

    const place = (i: number): boolean => {
      for (const b of before[i]) {
        if (placed[b]) continue;
        if (systems[b].validate > 0 || !place(b)) return false;
      }
      const s = systems[i];
      const sign = Math.max(s.choose, wait.has(i) ? readout : 0);
      const build = Math.max(sign, ...before[i].map((b) => t[b].live));
      let validate = build + s.build;
      if (s.validate > 0) {
        const seat = free.indexOf(Math.min(...free));
        validate = Math.max(validate, free[seat]);
        free[seat] = validate + s.validate;
        seatOf[i] = seat;
      }
      const train = validate + s.validate;
      t[i] = { choose: 0, sign, build, validate, train, live: train + s.train };
      placed[i] = true;
      order.push(i);
      return true;
    };
    const lateSoFar = () => order.reduce((sum, i) => sum + chanceOf[i] * lateCost(systems[i], Math.max(0, t[i].live - need[i])), 0);

    const leaf = () => {
      tried++;
      leaves++;
      const late = lateSoFar();
      if (best && late > best.cost + EPS) return;
      const steps = settle(t, order, seatOf);
      let cost = late;
      let tie = 0;
      for (let i = 0; i < n; i++) {
        if (systems[i].gated && steps[i].sign < readout) cost += early(i, steps[i]).cost;
        tie += steps[i].sign * size[i];
      }
      if (!best || cost < best.cost - EPS || (cost < best.cost + EPS && tie > best.tie))
        best = { cost, tie, steps, order: [...order], seat: [...seatOf] };
    };

    const undo = (mark: number, seats: number[]) => {
      while (order.length > mark) placed[order.pop()!] = false;
      seats.forEach((v, i) => (free[i] = v));
    };
    const walk = (left: number[]) => {
      if (tried >= budget) { complete = false; return; }
      const mark = order.length;
      const seats = [...free];
      if (!left.length) {
        for (const i of topo) if (!placed[i]) place(i);
        leaf();
        undo(mark, seats);
        return;
      }
      if (best && lateSoFar() > (best as Best).cost + EPS) return;
      for (const i of left) {
        if (place(i)) walk(left.filter((j) => j !== i));
        undo(mark, seats);
      }
    };
    walk(validated);
    return best;
  }

  /** Moves each step as late as it can go without making any system later than it already is. */
  function settle(t: Steps[], order: number[], seatOf: number[]): Steps[] {
    const out = new Array<Steps>(n);
    const seatFree = new Array<number>(x.seats).fill(Infinity);
    for (let k = order.length - 1; k >= 0; k--) {
      const i = order[k];
      const s = systems[i];
      let live = Math.max(need[i], t[i].live);
      for (const j of behind[i]) live = Math.min(live, out[j].build);
      const train = live - s.train;
      let end = train;
      if (s.validate > 0) end = Math.min(end, seatFree[seatOf[i]]);
      const validate = end - s.validate;
      if (s.validate > 0) seatFree[seatOf[i]] = validate;
      const build = validate - s.build;
      out[i] = { choose: build - s.choose, sign: build, build, validate, train, live };
    }
    return out;
  }

  const all: { wait: Set<number>; best: Best }[] = [];
  for (let mask = 0; mask < 2 ** gated.length; mask++) {
    const wait = new Set(gated.filter((_, k) => mask & (1 << k)));
    const best = search(wait);
    if (best) all.push({ wait, best });
  }
  const pick = (ok: (w: Set<number>) => boolean) =>
    all.filter((a) => ok(a.wait)).reduce<(typeof all)[number] | null>((m, a) => (!m || a.best.cost < m.best.cost - EPS ? a : m), null);
  const allowed = (i: number, w: Set<number>) => {
    const f = x.forced[systems[i].name];
    return !f || !systems[i].gated || (f === "wait") === w.has(i);
  };
  const chosen = pick((w) => gated.every((i) => allowed(i, w)))!;

  const describe = (i: number, a: (typeof all)[number], force?: Choice): Row => {
    const s = systems[i];
    const t = a.best.steps[i];
    const late = Math.max(0, t.live - need[i]);
    const lateBill = chanceOf[i] * lateCost(s, late);
    let choice: Row["choice"] = s.gated ? "after" : "regardless";
    let loss = 0;
    let cost = lateBill;
    if (s.gated && t.sign < readout) {
      const e = early(i, t);
      choice = force ?? e.choice;
      const spent = paidShare(s, t, readout) * s.services;
      loss = choice === "exit" ? s.exitFee! + spent : s.license + spent;
      cost += choice === "exit" ? s.exitFee! + (1 - p) * spent : (1 - p) * loss;
    } else if (a.wait.has(i) && late > 0) choice = "wait";
    return { ...t, name: s.name, need: need[i], late, choice, why: why(i, a.best, late), lossIfFail: loss, cost, options: {},
      spentByResult: s.gated ? paidShare(s, t, readout) * s.services : 0 };
  };
  const why = (i: number, b: Best, late: number): Why => {
    const t = b.steps[i];
    const k = b.order.indexOf(i);
    const next = b.order.slice(k + 1).find((j) => systems[i].validate > 0 && b.seat[j] === b.seat[i] && systems[j].validate > 0);
    if (systems[i].validate > 0 && next !== undefined && t.train - 0 > t.validate + systems[i].validate) return { kind: "seat", name: systems[next].name };
    const top = behind[i].find((j) => b.steps[j].build === t.live && t.live < need[i]);
    if (top !== undefined) return { kind: "after", name: systems[top].name };
    if (late === 0) return { kind: "date" };
    // Signed later than it could be: the seat was taken, if the one before it ends where this one starts.
    const last = b.order.slice(0, k).reverse().find((j) => systems[i].validate > 0 && b.seat[j] === b.seat[i] && systems[j].validate > 0);
    const slack = t.sign > Math.max(systems[i].choose, systems[i].gated && t.sign >= readout ? readout : 0);
    return slack && last !== undefined && b.steps[last].validate + systems[last].validate === t.validate ? { kind: "late", name: systems[last].name } : { kind: "late" };
  };

  const rows = systems.map((s, i) => {
    const row = describe(i, chosen);
    if (!s.gated || row.choice === "after") return row;
    const others = (w: Set<number>) => gated.every((j) => j === i || allowed(j, w));
    const meet = pick((w) => !w.has(i) && others(w));
    const wait = pick((w) => w.has(i) && others(w));
    if (meet && meet.best.steps[i].sign < readout) {
      const mine = early(i, meet.best.steps[i]).cost;
      for (const c of ["sign", "exit"] as const) {
        if (c === "exit" && s.exitFee === null) continue;
        const r = describe(i, meet, c);
        const late = chanceOf[i] * lateCost(s, r.late);
        row.options[c] = { cost: meet.best.cost - mine + r.cost - late, row: r };
      }
    }
    if (wait) row.options.wait = { cost: wait.best.cost, row: describe(i, wait) };
    return row;
  });
  const free = Object.keys(x.forced).length ? solve({ ...x, forced: {} }, monday).cost : chosen.best.cost;
  return { cost: chosen.best.cost, freeCost: free, readout, rows, complete,
    lossIfFail: rows.reduce((sum, r) => sum + r.lossIfFail, 0) };
}
