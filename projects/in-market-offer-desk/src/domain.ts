import { CHANNELS, type Arm, type CampaignInput, type Candidate, type Channel, type Forecast, type Member, type Report, CATEGORIES } from "./types.js";

export const RECENT_PURCHASE_DAYS = 30;

export function fraction(key: string): number {
  let h = 2166136261;
  for (let i = 0; i < key.length; i++) h = Math.imul(h ^ key.charCodeAt(i), 16777619);
  h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export const baseRate = (score: number) => Math.min(0.02 + score / 400, 0.3);
export const offerRate = (score: number, discountPct: number) => Math.min(baseRate(score) * (1 + discountPct / 14), 0.75);

export function parseCampaign(body: unknown): CampaignInput {
  const b = (body ?? {}) as Record<string, unknown>;
  const num = (key: string, lo: number, hi: number) => {
    const v = b[key];
    if (typeof v !== "number" || !Number.isFinite(v) || v < lo || v > hi) throw new Error(`${key} must be a number from ${lo} to ${hi}`);
    return v;
  };
  const category = CATEGORIES.find((c) => c === b.category);
  if (!category) throw new Error("Pick a product category");
  const channels = CHANNELS.filter((c) => Array.isArray(b.channels) && b.channels.includes(c));
  if (!channels.length) throw new Error("Pick at least one channel");
  return {
    category,
    channels,
    minScore: num("minScore", 0, 100),
    discountPct: num("discountPct", 5, 40),
    budgetUsd: num("budgetUsd", 50, 100000),
    holdoutPct: num("holdoutPct", 0, 50),
  };
}

/** Highest intent first; the budget caps expected discount, so it decides how far down the list the offer goes. */
export function buildAudience(candidates: Candidate[], input: CampaignInput): { members: Member[]; forecast: Forecast } {
  const excluded = { belowScore: 0, boughtRecently: 0, noChannel: 0, overBudget: 0 };
  const members: Member[] = [];
  let orders = 0;
  let discount = 0;
  let full = false;
  for (const c of [...candidates].sort((a, b) => b.score - a.score || a.shopperId - b.shopperId)) {
    if (c.score < input.minScore) excluded.belowScore++;
    else if (c.daysSincePurchase !== null && c.daysSincePurchase < RECENT_PURCHASE_DAYS) excluded.boughtRecently++;
    else {
      const channel = input.channels.find((ch: Channel) => c.optedIn.includes(ch));
      if (!channel) {
        excluded.noChannel++;
        continue;
      }
      const arm = fraction(`holdout:${c.shopperId}`) * 100 < input.holdoutPct ? "holdout" : "offer";
      if (arm === "offer") {
        const p = offerRate(c.score, input.discountPct);
        const cost = p * c.priceUsd * (input.discountPct / 100);
        if (full || discount + cost > input.budgetUsd) {
          full = true;
          excluded.overBudget++;
          continue;
        }
        discount += cost;
        orders += p;
      } else if (full) {
        excluded.overBudget++;
        continue;
      }
      members.push({ shopperId: c.shopperId, name: c.name, score: c.score, topProduct: c.topProduct, priceUsd: c.priceUsd, channel, arm });
    }
  }
  const held = members.filter((m) => m.arm === "holdout").length;
  return {
    members,
    forecast: {
      inCategory: candidates.length,
      excluded,
      offered: members.length - held,
      held,
      expectedOrders: Math.round(orders * 10) / 10,
      expectedDiscountUsd: Math.round(discount),
    },
  };
}

export function offerMessage(m: Pick<Member, "name" | "topProduct" | "priceUsd" | "channel">, discountPct: number): string {
  const first = m.name.split(" ")[0];
  const price = `$${(m.priceUsd * (1 - discountPct / 100)).toFixed(2)}`;
  switch (m.channel) {
    case "email":
      return `Subject: ${discountPct}% off the ${m.topProduct}. Hi ${first}, it is ${price} for you this week.`;
    case "app":
      return `${first}, the ${m.topProduct} you looked at is ${discountPct}% off: ${price}.`;
    case "assistant":
      return `You were comparing options. The ${m.topProduct} has a ${discountPct}% reward right now, so it would be ${price}.`;
    case "publisher":
      return `Reward: ${discountPct}% back on the ${m.topProduct}, ${price} after reward.`;
  }
}

export interface Outcome {
  arm: "offer" | "holdout";
  channel: Channel;
  revenueUsd: number | null;
  discountUsd: number;
}

export function buildReport(rows: Outcome[]): Report {
  const arm = (name: Outcome["arm"]): Arm => {
    const mine = rows.filter((r) => r.arm === name);
    const bought = mine.filter((r) => r.revenueUsd !== null);
    return { shoppers: mine.length, orders: bought.length, revenueUsd: round(bought.reduce((s, r) => s + (r.revenueUsd ?? 0), 0)) };
  };
  const offer = arm("offer");
  const holdout = arm("holdout");
  const discountUsd = round(rows.reduce((s, r) => s + r.discountUsd, 0));
  const scale = holdout.shoppers ? offer.shoppers / holdout.shoppers : 0;
  const extraOrders = holdout.shoppers ? Math.round((offer.orders - holdout.orders * scale) * 10) / 10 : 0;
  const extraRevenueUsd = holdout.shoppers ? round(offer.revenueUsd - holdout.revenueUsd * scale) : 0;
  const byChannel = CHANNELS.map((channel) => {
    const mine = rows.filter((r) => r.arm === "offer" && r.channel === channel);
    return { channel, shoppers: mine.length, orders: mine.filter((r) => r.revenueUsd !== null).length };
  }).filter((c) => c.shoppers > 0);
  let verdict: string;
  if (holdout.shoppers < 10) verdict = "The holdout is too small to say whether the offer caused these orders. Hold back more shoppers next time.";
  else if (extraRevenueUsd <= 0) verdict = "No lift: shoppers would have bought about as much without the offer.";
  else verdict = `The offer added about $${extraRevenueUsd.toFixed(0)} in sales beyond what the holdout group suggests, for $${discountUsd.toFixed(0)} in discounts.`;
  return {
    offer,
    holdout,
    discountUsd,
    extraOrders,
    extraRevenueUsd,
    costPerExtraOrderUsd: extraOrders > 0 ? round(discountUsd / extraOrders) : null,
    byChannel,
    verdict,
  };
}

const round = (n: number) => Math.round(n * 100) / 100;
