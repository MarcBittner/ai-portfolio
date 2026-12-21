import { makeSubscribers, rng, type Subscriber } from "./data.ts";
import { propose, TACTICS, trueEffect, type TacticId } from "./tactics.ts";

export type Cell = {
  tactic: TacticId;
  name: string;
  segment: string;
  treated: number;
  holdout: number;
  retainedTreatedPct: number;
  retainedHoldoutPct: number;
  liftPts: number;
  z: number;
  netUsdPerSubscriber: number;
  decision: "ship" | "reject";
  why: string;
};
export type Run = { seed: number; population: number; atRisk: number; budgetUsd: number; spentUsd: number; cells: Cell[]; shipped: number };

export const RISK_CUTOFF = 0.25;
export const Z_SHIP = 1.64;
const LIFETIME_VALUE_USD = 3;

export function zTest(x1: number, n1: number, x2: number, n2: number): number {
  const p = (x1 + x2) / (n1 + n2);
  const se = Math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2));
  return se === 0 ? 0 : (x1 / n1 - x2 / n2) / se;
}

export function runAgent(seed = 7, budgetUsd = 400, population = 3000): Run {
  const all = makeSubscribers(population, seed);
  const atRisk = all.filter((s) => s.risk >= RISK_CUTOFF);
  const groups = new Map<TacticId, Subscriber[]>();
  for (const s of atRisk) {
    const t = propose(s);
    groups.set(t, [...(groups.get(t) ?? []), s]);
  }
  const rand = rng(seed ^ 0x9e3779b9);
  let spent = 0;
  const cells: Cell[] = [];
  for (const tactic of TACTICS) {
    const members = groups.get(tactic.id) ?? [];
    if (members.length < 20) continue;
    let tn = 0, hn = 0, tKept = 0, hKept = 0, cost = 0;
    for (const s of members) {
      const treated = rand() < 0.5;
      const eff = treated ? trueEffect(tactic.id, s) : 0;
      const churn = Math.min(0.95, Math.max(0.02, s.risk * (1 - eff)));
      const kept = rand() >= churn;
      if (treated) (tn++, (tKept += kept ? 1 : 0), (cost += tactic.costUsd(s)));
      else (hn++, (hKept += kept ? 1 : 0));
    }
    const z = zTest(tKept, tn, hKept, hn);
    const lift = tKept / tn - hKept / hn;
    const valuePerSub = lift * s0(members) * LIFETIME_VALUE_USD;
    const net = valuePerSub - cost / tn;
    let decision: Cell["decision"] = "ship";
    let why = "lift is significant and pays for the offer";
    if (z < Z_SHIP) (decision = "reject"), (why = "lift not distinguishable from the holdout");
    else if (budgetUsd <= 0 || spent + cost > budgetUsd) (decision = "reject"), (why = "over the test budget");
    else if (net <= 0) (decision = "reject"), (why = "retained value is below the cost of the offer");
    if (decision === "ship" || spent + cost <= budgetUsd) spent += cost;
    cells.push({
      tactic: tactic.id, name: tactic.name, segment: segmentOf(tactic.id),
      treated: tn, holdout: hn,
      retainedTreatedPct: pct(tKept / tn), retainedHoldoutPct: pct(hKept / hn),
      liftPts: Math.round(lift * 1000) / 10, z: Math.round(z * 100) / 100,
      netUsdPerSubscriber: Math.round(net * 100) / 100, decision, why,
    });
  }
  return { seed, population, atRisk: atRisk.length, budgetUsd, spentUsd: Math.round(spent * 100) / 100, cells, shipped: cells.filter((c) => c.decision === "ship").length };
}

const pct = (x: number) => Math.round(x * 1000) / 10;
const s0 = (m: Subscriber[]) => m.reduce((a, s) => a + s.priceUsd, 0) / m.length;
const segmentOf = (t: TacticId) =>
  ({ slower_cadence: "ships too often", skip_next: "skipping orders", free_shipping: "late delivery", swap_product: "not reading email", discount_10: "no clear signal" })[t];

export function subscriberFor(seed: number, id: string, population = 3000): Subscriber | undefined {
  return makeSubscribers(population, seed).find((s) => s.id === id);
}
