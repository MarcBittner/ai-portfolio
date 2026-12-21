import type { Plan } from "./plan.ts";

export interface Candidate {
  id: string;
  costPer1k: number;
  note: string;
  plan(question: string, truth: Plan): unknown;
}

function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967296;
}

function clone(p: Plan): Plan {
  return { metric: p.metric, groupBy: p.groupBy, filters: { ...p.filters } };
}

function swapMetric(p: Plan): Plan {
  const o = clone(p);
  if (o.metric === "aov") o.metric = "revenue";
  else if (o.metric === "revenue") o.metric = "aov";
  return o;
}

function dropFilter(p: Plan): Plan {
  const o = clone(p);
  const k = Object.keys(o.filters)[0] as keyof Plan["filters"] | undefined;
  if (k) delete o.filters[k];
  return o;
}

// Offline stand-ins for model endpoints. Each has a fixed, reproducible error profile so the eval and the router are testable without a network.
function profile(id: string, costPer1k: number, note: string, rates: { drop: number; invent: number; swap: number }): Candidate {
  return {
    id, costPer1k, note,
    plan(question, truth) {
      const r = hash(id + "|" + question);
      if (r < rates.invent) return { ...clone(truth), groupBy: "ltv_bucket" };
      if (r < rates.invent + rates.drop) return Object.keys(truth.filters).length ? dropFilter(truth) : truth;
      if (r < rates.invent + rates.drop + rates.swap) return swapMetric(truth);
      return truth;
    },
  };
}

export const CANDIDATES: Candidate[] = [
  profile("small-fast", 1, "cheapest; drops filters and invents columns", { invent: 0.12, drop: 0.3, swap: 0.1 }),
  profile("mid-balanced", 4, "incumbent", { invent: 0.03, drop: 0.06, swap: 0.05 }),
  profile("mid-balanced-v2", 3, "candidate: cheaper, newer", { invent: 0.02, drop: 0.05, swap: 0.22 }),
  profile("large-quality", 16, "most expensive", { invent: 0, drop: 0, swap: 0 }),
];

export const byId = (id: string): Candidate | undefined => CANDIDATES.find((c) => c.id === id);
