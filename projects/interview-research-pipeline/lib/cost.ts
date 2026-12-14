export interface Model { tier: "small" | "large"; inPerM: number; outPerM: number }

export const SMALL: Model = { tier: "small", inPerM: 0.25, outPerM: 1.25 };
export const LARGE: Model = { tier: "large", inPerM: 5, outPerM: 25 };

export const usd = (m: Model, tin: number, tout: number) => (tin * m.inPerM + tout * m.outPerM) / 1e6;
export const tokensOf = (s: string) => Math.ceil(s.length / 4);

export const BUDGETS = {
  normal: { label: "Normal", usd: 0.06 },
  tight: { label: "Tight", usd: 0.02 },
  starved: { label: "Starved", usd: 0.001 },
} as const;
export type BudgetId = keyof typeof BUDGETS;

export const fmt = (n: number) => `$${n.toFixed(4)}`;

/** Picks the model tier for a call: the wanted one if it fits, else the cheaper one, else none. */
export function afford(spent: number, budget: number, want: Model, tin: number, tout: number): { model: Model; cost: number } | null {
  for (const m of want.tier === "large" ? [LARGE, SMALL] : [SMALL]) {
    const cost = usd(m, tin, tout);
    if (spent + cost <= budget + 1e-12) return { model: m, cost };
  }
  return null;
}
