import type { Customer, Warehouse } from "./data.ts";
import type { Plan } from "./plan.ts";

export type Result = Record<string, number>;

function keep(c: Customer, f: Plan["filters"]): boolean {
  if (f.opted_in !== undefined && c.optedIn !== f.opted_in) return false;
  if (f.lapsed !== undefined && c.daysSinceOrder > 90 !== f.lapsed) return false;
  if (f.region !== undefined && c.region !== f.region) return false;
  return true;
}

const round = (n: number) => Math.round(n * 100) / 100;

// Path A: join-style fold over fact rows.
export function execute(w: Warehouse, plan: Plan): Result {
  const byId = new Map(w.customers.map((c) => [c.id, c]));
  const num: Result = {};
  const den: Result = {};
  const add = (m: Result, k: string, v: number) => { m[k] = (m[k] ?? 0) + v; };
  const key = (c: Customer, ch?: string) => (plan.groupBy === null ? "all" : plan.groupBy === "channel" ? ch! : String(c[plan.groupBy]));
  if (plan.metric === "customers") {
    for (const c of w.customers) if (keep(c, plan.filters)) add(num, key(c), 1);
  } else if (plan.metric === "revenue" || plan.metric === "aov") {
    for (const o of w.orders) {
      const c = byId.get(o.customerId)!;
      if (!keep(c, plan.filters)) continue;
      add(num, key(c), o.amount);
      add(den, key(c), 1);
    }
  } else {
    for (const s of w.sends) {
      const c = byId.get(s.customerId)!;
      if (!keep(c, plan.filters)) continue;
      add(num, key(c, s.channel), s.converted ? 1 : 0);
      add(den, key(c, s.channel), 1);
    }
  }
  const out: Result = {};
  for (const k of Object.keys(num)) {
    out[k] = round(plan.metric === "aov" || plan.metric === "conversion" ? num[k]! / den[k]! : num[k]!);
  }
  return out;
}

// Path B: per-customer rollup first, then group. Different shape on purpose so a shared bug is unlikely.
export function recompute(w: Warehouse, plan: Plan): Result {
  const orderSum = new Map<number, { s: number; n: number }>();
  for (const o of w.orders) {
    const e = orderSum.get(o.customerId) ?? { s: 0, n: 0 };
    e.s += o.amount; e.n += 1;
    orderSum.set(o.customerId, e);
  }
  const groups = new Map<string, { s: number; n: number }>();
  const bump = (k: string, s: number, n: number) => { const e = groups.get(k) ?? { s: 0, n: 0 }; e.s += s; e.n += n; groups.set(k, e); };
  for (const c of w.customers) {
    if (!keep(c, plan.filters)) continue;
    const g = plan.groupBy === null ? "all" : plan.groupBy === "channel" ? "" : String(c[plan.groupBy]);
    if (plan.metric === "customers") bump(g, 1, 1);
    else if (plan.metric === "revenue" || plan.metric === "aov") {
      const e = orderSum.get(c.id);
      if (e) bump(g, e.s, e.n);
    } else {
      for (const s of w.sends.filter((x) => x.customerId === c.id)) bump(plan.groupBy === "channel" ? s.channel : "all", s.converted ? 1 : 0, 1);
    }
  }
  const out: Result = {};
  for (const [k, e] of groups) {
    if (e.n === 0) continue;
    out[k] = round(plan.metric === "aov" || plan.metric === "conversion" ? e.s / e.n : e.s);
  }
  return out;
}

export function sameResult(a: Result, b: Result): boolean {
  const ks = new Set([...Object.keys(a), ...Object.keys(b)]);
  for (const k of ks) if (Math.abs((a[k] ?? NaN) - (b[k] ?? NaN)) > 0.011) return false;
  return true;
}
