/** Shared by the tests only. */
import { parseDesign, type Call, type Design, type Service } from "./design";
import { review } from "./rules";
import { SAMPLE } from "./sample";
import { callEffort, EFFORT, solve } from "./solve";

export const call = (to: string, timeout_ms: number, attempts: number, over: Partial<Call> = {}): Call =>
  ({ to, timeout_ms, attempts, backoff_ms: 0, forwards_key: false, parallel: false, ...over });
const base = { does: "", work_ms: 0, calls: [], p99_ms: 0, error_ms: 0, cost_usd: 0, capacity_rps: 1000, effect: "", dedupes: false };
export const svc = (name: string, over: Partial<Service>): Service => ({ ...base, name, team: `team ${name}`, ...over });
export const design = (services: Service[], over = {}): Design =>
  ({ journey: { name: "t", entry: services[0].name, promise_ms: 10_000, requests_per_s: 1, cost_limit_usd: 100, eval_floor_pct: 0, ...over }, services });
export const sample = (): Design => {
  const p = parseDesign(SAMPLE);
  if (!p.ok) throw new Error(JSON.stringify(p.problems));
  return p.design;
};

/** A small seeded generator, so a failing design can be found again. */
export function rng(seed: number) {
  let x = seed * 2654435761 + 1;
  return (n: number) => { x = (Math.imul(x ^ (x >>> 15), 2246822519) + 1013904223) >>> 0; return (x >>> 8) % n; };
}
export function randomDesign(seed: number, depth = 4): Design {
  const r = rng(seed), leaves = ["x", "y"].map((n) => svc(n, { p99_ms: 50 + r(20) * 50, error_ms: r(4) * 20, cost_usd: r(3), capacity_rps: 1 + r(12), effect: r(2) ? "order" : "", dedupes: !!r(2) }));
  const names = ["a", "b", "c", "d"].slice(0, depth - 1), mids: Service[] = [];
  names.forEach((n, i) => {
    const below = [...names.slice(i + 1), "x", "y"], first = i + 1 < names.length ? names[i + 1] : "x", second = below[r(below.length)];
    const make = (to: string, parallel: boolean) => call(to, 100 + r(40) * 100, 1 + r(3), {
      backoff_ms: r(3) * 100, forwards_key: !!r(2), parallel, fallback: r(3) ? undefined : { gives: "f", ms: r(3) * 50, live: !!r(2), eval_pct: 80 + r(20) } });
    mids.push(svc(n, { work_ms: r(3) * 10, calls: second === first || !r(3) ? [make(first, false)] : [make(first, false), make(second, !!r(2))] }));
  });
  const all = [...mids, ...leaves], used = new Set(all.flatMap((s) => s.calls.map((c) => c.to)));
  return design(all.filter((s, i) => i === 0 || used.has(s.name)), { promise_ms: 1000 + r(80) * 100, cost_limit_usd: 2 + r(12), eval_floor_pct: 85 });
}

/** Every combination on a 100 ms grid, scored with review() alone. */
export function bruteForce(d: Design, top: number): number | null {
  const hops = d.services.flatMap((s, si) => s.calls.map((c, ci) => ({ si, ci, c, team: s.team })));
  const variants = hops.map(({ c }) => {
    const out: Call[] = [];
    const times = new Set([c.timeout_ms]);
    for (let t = 100; t <= top; t += 100) times.add(t);
    for (const timeout_ms of times) for (let attempts = 1; attempts <= Math.max(2, c.attempts); attempts++)
      for (const forwards_key of c.forwards_key ? [true] : [false, true])
        for (const live of c.fallback && !c.fallback.live ? [false, true] : [null])
          out.push({ ...c, timeout_ms, attempts, forwards_key, backoff_ms: attempts > c.attempts && !c.backoff_ms ? 200 : c.backoff_ms, fallback: live === null ? c.fallback : { ...c.fallback!, live } });
    return out.sort((a, b) => callEffort(c, a) - callEffort(c, b));
  });
  let least: number | null = null;
  const pick = (i: number, chosen: Call[], effort: number, teams: Set<string>) => {
    if (least !== null && effort >= least) return;
    if (i === hops.length) {
      const next = { ...d, services: d.services.map((s, si) => ({ ...s, calls: s.calls.map((_, ci) => chosen[hops.findIndex((h) => h.si === si && h.ci === ci)]) })) };
      if (review(next).failed === 0) least = effort;
      return;
    }
    for (const v of variants[i]) {
      const e = callEffort(hops[i].c, v), joins = e > 0 && !teams.has(hops[i].team);
      pick(i + 1, [...chosen, v], effort + e + (joins ? EFFORT.team : 0), joins ? new Set([...teams, hops[i].team]) : teams);
    }
  };
  pick(0, [], 0, new Set());
  return least;
}

/** Solves the small failing designs among these seeds both ways. */
export function compare(from: number, to: number) {
  const rows: { seed: number; found: number | null; truth: number | null; passes: boolean }[] = [];
  for (let seed = from; seed <= to; seed++) {
    const d = randomDesign(seed, 3);
    if (d.services.flatMap((s) => s.calls).length > 2 || review(d).failed === 0) continue;
    const plan = solve(d);
    rows.push({ seed, found: plan?.effort ?? null, truth: bruteForce(d, 5000), passes: !plan || review(plan.design).failed === 0 });
  }
  return rows;
}
