// Stands in for the data platform: builds the deliveries the application would read from it.
import type { Delivery, Feed, Row } from "./contract";

export type Scenario = "good" | "renamed_column" | "short_file" | "old_extract";

export const SCENARIOS: Record<Scenario, string> = {
  good: "A normal delivery",
  renamed_column: "Remittance column renamed upstream",
  short_file: "Claims file cut short",
  old_extract: "Yesterday's pipeline run sent again",
};

const FACILITIES = ["North Clinic", "Harbor Medical Center", "Ridge Family Health", "Lakeside Hospital"];
const PAYERS = ["Acme Health Plan", "Blue Harbor Mutual", "Cedar Insurance", "Delta Peak Benefits"];
const AMOUNTS = [128000, 342500, 87600, 615000, 214900, 45800, 978000, 156300, 402700, 73200];
const OUTCOMES = ["paid", "denied", "paid", "underpaid", "none", "paid", "denied", "paid", "recent", "paid", "underpaid", "none"] as const;
const DENIALS = ["CO-197", "CO-16", "CO-29", "CO-18", "CO-197", "CO-16"];

export const day = (now: Date, offset: number) => new Date(now.getTime() + offset * 86_400_000).toISOString().slice(0, 10);

function sample(now: Date, count: number): { claims: Row[]; remits: Row[] } {
  const claims: Row[] = [];
  const remits: Row[] = [];
  for (let i = 0; i < count; i++) {
    const outcome = OUTCOMES[i % OUTCOMES.length];
    const billed = AMOUNTS[i % AMOUNTS.length] + i * 700;
    const expected = Math.round(billed * 0.8);
    const age = outcome === "recent" ? 8 : 38 + ((i * 7) % 90);
    const claimNo = `CLM-${10401 + i}`;
    claims.push({
      claim_no: claimNo,
      facility: FACILITIES[i % FACILITIES.length],
      payer: PAYERS[(i * 3 + 1) % PAYERS.length],
      service_date: day(now, -age),
      filing_deadline: day(now, -age + (i % 5 === 1 ? age + 6 + (i % 9) : 180)),
      billed_cents: billed,
      expected_cents: expected,
    });
    if (outcome === "none" || outcome === "recent") continue;
    remits.push({
      remit_no: `ERA-${70001 + i}`,
      claim_no: claimNo,
      paid_cents: outcome === "paid" ? expected : outcome === "underpaid" ? Math.round(expected * 0.62) : 0,
      reason_code: outcome === "paid" ? null : outcome === "underpaid" ? "CO-45" : DENIALS[i % DENIALS.length],
      posted_on: day(now, -Math.max(1, age - 21)),
    });
  }
  return { claims, remits };
}

function delivery(feed: Feed, rows: Row[], asOf: Date): Delivery {
  const column = feed === "claims" ? "billed_cents" : "paid_cents";
  return { feed, asOf, rows, declaredCount: rows.length, declaredTotalCents: rows.reduce((s, r) => s + (r[column] as number), 0) };
}

/** `run` counts earlier accepted claim deliveries; each later run adds two new claims. */
export function deliveries(scenario: Scenario, run: number, now: Date): Delivery[] {
  const { claims, remits } = sample(now, 48 + Math.min(run, 20) * 2);
  const asOf = new Date(now.getTime() - (scenario === "old_extract" ? 31 : 2) * 3_600_000);
  const c = delivery("claims", claims, asOf);
  const r = delivery("remittances", remits, asOf);
  if (scenario === "renamed_column") {
    r.rows = r.rows.map(({ paid_cents, ...rest }) => ({ ...rest, pmt_amt_cents: paid_cents }));
    return [r];
  }
  if (scenario === "short_file") {
    c.rows = c.rows.slice(0, -9);
    return [c];
  }
  return [c, r];
}
