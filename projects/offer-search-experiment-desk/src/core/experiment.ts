import { judged, type Judged } from "./catalog.js";
import { search, type Variant } from "./search.js";

export function offline(variant: Variant) {
  const rows = judged.map((j) => {
    const ids = search(j.query, j.shopper, variant).map((h) => h.offer.id);
    const first = ids.findIndex((id) => j.relevant[id]);
    const dcg = (grades: number[]) => grades.reduce((n, g, i) => n + (2 ** g - 1) / Math.log2(i + 2), 0);
    const ideal = dcg(Object.values(j.relevant).sort((a, b) => b - a).slice(0, 6));
    return {
      query: j.query,
      shopper: j.shopper,
      mrr: first < 0 ? 0 : 1 / (first + 1),
      ndcg: dcg(ids.map((id) => j.relevant[id] ?? 0)) / ideal,
      empty: ids.length === 0,
    };
  });
  const mean = (f: (r: (typeof rows)[number]) => number) => rows.reduce((n, r) => n + f(r), 0) / rows.length;
  return { rows, mrr: mean((r) => r.mrr), ndcg: mean((r) => r.ndcg), noResults: mean((r) => (r.empty ? 1 : 0)) };
}

export function seeded(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export type Arm = { sessions: number; clicks: number; orders: number; commission: number };

/* Simulated shoppers read down the list and click by the hand-judged relevance, never by the ranker's own score. */
export function simulate(variant: Variant, sessions: number, random: () => number, price: (id: string) => number): Arm {
  const arm: Arm = { sessions, clicks: 0, orders: 0, commission: 0 };
  const lists = new Map<Judged, string[]>(judged.map((j) => [j, search(j.query, j.shopper, variant).map((h) => h.offer.id)]));
  for (let s = 0; s < sessions; s++) {
    const j = judged[Math.floor(random() * judged.length)];
    for (const [position, id] of lists.get(j)!.entries()) {
      const grade = j.relevant[id] ?? 0;
      if (random() < [0.02, 0.12, 0.3][grade] / (1 + 0.35 * position)) {
        arm.clicks++;
        if (random() < [0.02, 0.08, 0.16][grade]) {
          arm.orders++;
          arm.commission += price(id);
        }
        break;
      }
    }
  }
  return arm;
}

function normalTail(z: number): number {
  const t = 1 / (1 + 0.2316419 * z);
  const poly = t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return Math.exp((-z * z) / 2) * 0.3989422804 * poly;
}

export function compare(a: Arm, b: Arm, metric: "clicks" | "orders") {
  const pa = a[metric] / a.sessions;
  const pb = b[metric] / b.sessions;
  const pooled = (a[metric] + b[metric]) / (a.sessions + b.sessions);
  const se = Math.sqrt(pooled * (1 - pooled) * (1 / a.sessions + 1 / b.sessions));
  const z = se ? (pb - pa) / se : 0;
  return { a: pa, b: pb, lift: pa ? (pb - pa) / pa : 0, pValue: 2 * normalTail(Math.abs(z)) };
}

export type Verdict = { call: "Ship B" | "Keep running" | "Stop B"; reason: string };

export function decide(clicks: ReturnType<typeof compare>, orders: ReturnType<typeof compare>, p95Ms: number, sessionsPerArm: number, planned: number): Verdict {
  if (p95Ms > 1000) return { call: "Stop B", reason: "Search is slower than the 1 second limit." };
  if (sessionsPerArm < planned)
    return { call: "Keep running", reason: `Only ${sessionsPerArm} of the ${planned} planned shoppers per arm. Calling it early would inflate false wins.` };
  if (clicks.pValue < 0.05 && clicks.lift < 0) return { call: "Stop B", reason: "Click rate fell by more than chance." };
  if (clicks.pValue < 0.05 && orders.lift >= 0) return { call: "Ship B", reason: "Click rate rose by more than chance and orders did not fall." };
  return { call: "Keep running", reason: "The difference could still be chance." };
}
