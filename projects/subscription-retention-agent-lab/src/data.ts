export type Plan = "coffee" | "pet food" | "skincare" | "vitamins";
export type Subscriber = {
  id: string;
  plan: Plan;
  tenureMonths: number;
  everyWeeks: number;
  skipsLast90d: number;
  lateDeliveries: number;
  usedDiscountCode: boolean;
  openedEmails30d: number;
  priceUsd: number;
  risk: number;
  reasons: string[];
};

export function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const PLANS: Plan[] = ["coffee", "pet food", "skincare", "vitamins"];
const PRICE: Record<Plan, number> = { coffee: 24, "pet food": 48, skincare: 36, vitamins: 29 };

export function scoreRisk(s: Omit<Subscriber, "risk" | "reasons" | "id">): { risk: number; reasons: string[] } {
  const reasons: string[] = [];
  let z = -2.2;
  if (s.skipsLast90d >= 2) (z += 1.1), reasons.push("skipped 2+ orders in 90 days");
  if (s.lateDeliveries >= 1) (z += 0.9), reasons.push("had a late delivery");
  if (s.openedEmails30d === 0) (z += 0.7), reasons.push("opened no email in 30 days");
  if (s.usedDiscountCode) (z += 0.6), reasons.push("joined on a discount code");
  if (s.everyWeeks <= 4 && s.skipsLast90d >= 1) (z += 0.5), reasons.push("ships too often for how fast they use it");
  if (s.tenureMonths >= 12) z -= 0.8;
  return { risk: Math.round((1 / (1 + Math.exp(-z))) * 1000) / 1000, reasons };
}

export function makeSubscribers(n: number, seed: number): Subscriber[] {
  const r = rng(seed);
  const out: Subscriber[] = [];
  for (let i = 0; i < n; i++) {
    const plan = PLANS[Math.floor(r() * PLANS.length)];
    const base = {
      plan,
      tenureMonths: Math.floor(r() * r() * 30),
      everyWeeks: [2, 4, 4, 6, 8][Math.floor(r() * 5)],
      skipsLast90d: r() < 0.3 ? 1 + Math.floor(r() * 3) : 0,
      lateDeliveries: r() < 0.15 ? 1 : 0,
      usedDiscountCode: r() < 0.35,
      openedEmails30d: r() < 0.3 ? 0 : 1 + Math.floor(r() * 8),
      priceUsd: PRICE[plan],
    };
    out.push({ id: `sub_${String(i + 1).padStart(4, "0")}`, ...base, ...scoreRisk(base) });
  }
  return out;
}
