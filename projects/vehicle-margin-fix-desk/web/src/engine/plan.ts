import { check, dryMass, inputs, ispOf, kwhOf, measured, type Est, type Fix, type InputKey, type Inputs, type Req, type ReqKey, type Test, type Vehicle } from "./model";

export type Slot = { fix: string; buildFrom: number; buildTo: number; standFrom: number; standTo: number };
export type Schedule = { finish: number; slots: Slot[] };

/** Each team builds one fix at a time, then the fixes take turns on the one test stand. Tries each order, so the finish is the earliest there is. */
export function schedule(fixes: Fix[], closeout: number): Schedule {
  if (!fixes.length) return { finish: 0, slots: [] };
  let best: Schedule = { finish: Infinity, slots: [] };
  const used = fixes.map(() => false);
  const team = new Map<string, number>();
  const walk = (slots: Slot[], stand: number, end: number) => {
    if (end + closeout >= best.finish) return;
    if (slots.length === fixes.length) { best = { finish: end + closeout, slots: [...slots] }; return; }
    fixes.forEach((f, i) => {
      if (used[i]) return;
      const from = team.get(f.team) ?? 0;
      const to = from + f.build;
      const standFrom = f.stand > 0 ? Math.max(to, stand) : to;
      const standTo = standFrom + f.stand;
      used[i] = true; team.set(f.team, to);
      slots.push({ fix: f.fix, buildFrom: from, buildTo: to, standFrom, standTo });
      walk(slots, f.stand > 0 ? standTo : stand, Math.max(end, standTo));
      slots.pop(); used[i] = false; team.set(f.team, from);
    });
  };
  walk([], 0, 0);
  return best;
}

export type Plan = { ids: number[]; fixes: Fix[]; reqs: Req[]; closes: boolean; finish: number; inTime: boolean; worst: number };

export function look(v: Vehicle, ids: number[], inp: Inputs = inputs(v)): Plan {
  const fixes = ids.map((i) => v.fixes[i]);
  const reqs = check(v, fixes, inp);
  const finish = schedule(fixes, v.rules.closeout).finish;
  return { ids, fixes, reqs, closes: reqs.every((r) => r.ok), finish, inTime: finish <= v.rules.shipDays, worst: Math.min(...reqs.map((r) => r.chance)) };
}

export function allPlans(v: Vehicle): Plan[] {
  const inp = inputs(v);
  return Array.from({ length: 2 ** v.fixes.length }, (_, m) => look(v, v.fixes.map((_, i) => i).filter((i) => m & (1 << i)), inp));
}

const sooner = (a: Plan, b: Plan) => a.finish - b.finish || a.ids.length - b.ids.length || b.worst - a.worst;

const missed = (p: Plan) => p.reqs.filter((r) => !r.ok).length;

export type Found =
  | { kind: "ships"; plan: Plan }
  | { kind: "late"; plan: Plan }
  | { kind: "none"; plan: Plan };

export function findPlan(plans: Plan[]): Found {
  const closing = plans.filter((p) => p.closes).sort(sooner);
  if (closing[0]?.inTime) return { kind: "ships", plan: closing[0] };
  if (closing[0]) return { kind: "late", plan: closing[0] };
  return { kind: "none", plan: [...plans].sort((a, b) => missed(a) - missed(b) || b.worst - a.worst || sooner(a, b))[0] };
}

export type Reason = { fix: Fix; inPlan: boolean; breaks: Req[]; cures: Req[]; days: number };

/** Takes each fix out of the plan, or puts it in, and reports what then falls below the bar or gets above it. */
export function reasons(v: Vehicle, plan: Plan): Reason[] {
  const had = new Set(plan.reqs.filter((r) => !r.ok).map((r) => r.key));
  return v.fixes.map((fix, i) => {
    const inPlan = plan.ids.includes(i);
    const other = look(v, inPlan ? plan.ids.filter((x) => x !== i) : [...plan.ids, i].sort((a, b) => a - b));
    return { fix, inPlan, breaks: other.reqs.filter((r) => !r.ok && !had.has(r.key)), cures: other.reqs.filter((r) => r.ok && had.has(r.key)), days: other.finish - plan.finish };
  });
}

export function after(v: Vehicle, t: Test, now: Inputs): Est {
  if (t.measures === "dry") return { mean: now.dry.mean, sd: Math.min(now.dry.sd, dryMass(v.masses, true).sd) };
  const xs = t.measures === "isp" ? v.runs.filter((r) => r.counted).map(ispOf) : v.cells.filter((r) => r.counted).map(kwhOf);
  const cal = t.measures === "isp" ? v.rules.thrustCal : v.rules.cellCal;
  return measured(xs, Math.min(cal, t.cal), t.runs);
}

const STEPS = 200;

/** Chances of what a test will say: the smaller plan is enough, only the full plan closes, or neither does. */
export function outlook(v: Vehicle, t: Test, small: Fix[], full: Fix[]): { small: number; full: number; neither: number } {
  const now = inputs(v);
  const x = now[t.measures];
  const next = after(v, t, now);
  const shift = Math.sqrt(Math.max(0, x.sd ** 2 - next.sd ** 2));
  const out = { small: 0, full: 0, neither: 0 };
  let total = 0;
  for (let i = 0; i <= STEPS; i++) {
    const z = -5 + (10 * i) / STEPS;
    const w = Math.exp((-z * z) / 2);
    const inp: Inputs = { ...now, [t.measures]: { mean: x.mean + z * shift, sd: next.sd } };
    const go = (f: Fix[]) => check(v, f, inp).every((r) => r.ok);
    out[go(small) ? "small" : go(full) ? "full" : "neither"] += w;
    total += w;
  }
  return { small: out.small / total, full: out.full / total, neither: out.neither / total };
}

export type TestFirst = { test: Test; small: Plan; odds: ReturnType<typeof outlook>; saves: number; latest: number };

/** Is there a test that is likely to spare enough work to pay for its own days, and still leaves time for the full plan? */
export function testFirst(v: Vehicle, plans: Plan[], full: Plan): TestFirst[] {
  const smaller = plans.filter((p) => p.finish < full.finish && !p.closes).sort(sooner);
  const out: TestFirst[] = [];
  for (const test of v.tests) {
    const latest = test.days + full.finish;
    if (latest > v.rules.shipDays) continue;
    let best: TestFirst | undefined;
    for (const small of smaller) {
      // Even a certain yes could not pay for the test.
      if (full.finish - small.finish - test.days <= (best?.saves ?? 0)) continue;
      const odds = outlook(v, test, small.fixes, full.fixes);
      const saves = odds.small * (full.finish - small.finish) - test.days;
      if (saves > (best?.saves ?? 0)) best = { test, small, odds, saves, latest };
    }
    if (best) out.push(best);
  }
  return out.sort((a, b) => b.saves - a.saves);
}

export type Edge = { input: InputKey; now: number; low?: number; high?: number; lowBreaks?: ReqKey; highBreaks?: ReqKey };

/** How far each measured number can move, alone, before the plan stops closing. Looks 25 percent either way. */
export function edges(v: Vehicle, plan: Plan): Edge[] {
  const base = inputs(v);
  return (Object.keys(base) as InputKey[]).map((input) => {
    const failing = (x: number) => check(v, plan.fixes, { ...base, [input]: { ...base[input], mean: x } }).find((r) => !r.ok)?.key;
    const now = base[input].mean;
    const find = (sign: number): [number, ReqKey] | undefined => {
      const far = now * (1 + sign * 0.25);
      if (!failing(far)) return undefined;
      let ok = now, bad = far;
      for (let i = 0; i < 40; i++) { const mid = (ok + bad) / 2; if (failing(mid)) bad = mid; else ok = mid; }
      return [ok, failing(bad)!];
    };
    const lo = find(-1), hi = find(1);
    return { input, now, low: lo?.[0], lowBreaks: lo?.[1], high: hi?.[0], highBreaks: hi?.[1] };
  });
}
