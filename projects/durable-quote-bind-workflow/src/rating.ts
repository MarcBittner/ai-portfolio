export const CLASSES = ["contractor", "cleaning", "consultant", "food_truck"] as const;
export type BusinessClass = (typeof CLASSES)[number];
export const TERMS = ["job", "month", "year"] as const;
export type Term = (typeof TERMS)[number];

export type QuoteInput = { business: string; class: BusinessClass; state: string; revenue: number; term: Term };

export const STATES: Record<string, { name: string; factor: number | null }> = {
  AZ: { name: "arizona", factor: 0.95 },
  CA: { name: "california", factor: 1.15 },
  CO: { name: "colorado", factor: 1.0 },
  FL: { name: "florida", factor: 1.1 },
  GA: { name: "georgia", factor: 1.0 },
  IL: { name: "illinois", factor: 1.05 },
  NC: { name: "north carolina", factor: 0.95 },
  NY: { name: "new york", factor: 1.25 },
  OH: { name: "ohio", factor: 0.9 },
  TX: { name: "texas", factor: 1.0 },
  WA: { name: "washington", factor: 1.05 },
  AK: { name: "alaska", factor: null },
  HI: { name: "hawaii", factor: null },
  LA: { name: "louisiana", factor: null },
};

const BASE: Record<BusinessClass, { minimum: number; perThousand: number }> = {
  contractor: { minimum: 1450, perThousand: 6.5 },
  cleaning: { minimum: 620, perThousand: 2.8 },
  consultant: { minimum: 380, perThousand: 1.2 },
  food_truck: { minimum: 890, perThousand: 4.0 },
};

export const MAX_REVENUE = 5_000_000;

export function validate(q: QuoteInput): string | null {
  if (!CLASSES.includes(q.class)) return `business class "${q.class}" is not offered`;
  if (!TERMS.includes(q.term)) return `term "${q.term}" is not offered`;
  const st = STATES[q.state];
  if (!st) return `unknown state "${q.state}"`;
  if (st.factor === null) return `general liability is not filed in ${q.state}`;
  if (!Number.isInteger(q.revenue) || q.revenue <= 0) return "annual revenue must be a positive whole number";
  if (q.revenue > MAX_REVENUE) return "revenue above $5M goes to an underwriter";
  return null;
}

/** General liability, $1M per occurrence. Deterministic, so a replayed step prices the same. */
export function premiumCents(q: QuoteInput): number {
  const why = validate(q);
  if (why) throw new Error(why);
  const b = BASE[q.class];
  const annual = (b.minimum + (b.perThousand * Math.max(0, q.revenue - 100_000)) / 1000) * STATES[q.state].factor!;
  const cents =
    q.term === "year" ? annual * 100 : q.term === "month" ? (annual * 100 * 1.08) / 12 : Math.max(4900, (annual * 100 * 7 * 1.4) / 365);
  return Math.round(cents);
}

export const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;
