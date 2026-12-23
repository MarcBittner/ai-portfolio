export interface Offer {
  price: number;
  cogs: number;
  shipping: number;
  feeRate: number;
  upsellPrice: number;
  upsellCogs: number;
  upsellTake: number;
}

export const PRODUCT = {
  name: "Nightfall magnesium drink mix",
  servings: 30,
  magnesiumMg: 200,
  guaranteeDays: 60,
  discountPct: 20,
  flavor: "tart cherry",
};

export const DEFAULT_OFFER: Offer = {
  price: 39,
  cogs: 8,
  shipping: 6,
  feeRate: 0.033,
  upsellPrice: 24,
  upsellCogs: 5,
  upsellTake: 0.25,
};

export const FACTS: string[] = [
  `${PRODUCT.magnesiumMg} mg of magnesium per serving`,
  `${PRODUCT.servings} servings per tub`,
  "0 g added sugar",
  `${PRODUCT.flavor} flavor`,
  `${PRODUCT.guaranteeDays}-day money-back guarantee`,
  `${PRODUCT.discountPct}% off the first order`,
];

const round = (n: number) => Math.round(n * 100) / 100;

export function economics(o: Offer) {
  const front = o.price - o.cogs - o.shipping - o.price * o.feeRate;
  const upsell = o.upsellTake * (o.upsellPrice - o.upsellCogs - o.upsellPrice * o.feeRate);
  return {
    orderValue: round(o.price + o.upsellTake * o.upsellPrice),
    front: round(front),
    upsell: round(upsell),
    breakevenCpa: round(front + upsell),
  };
}

export function cleanOffer(input: unknown): Offer {
  const src = (input ?? {}) as Record<string, unknown>;
  const out = { ...DEFAULT_OFFER };
  for (const key of Object.keys(out) as (keyof Offer)[]) {
    const n = Number(src[key]);
    const max = key === "feeRate" || key === "upsellTake" ? 1 : 10000;
    if (src[key] !== undefined && src[key] !== "" && Number.isFinite(n) && n >= 0 && n <= max) out[key] = n;
  }
  return out;
}
