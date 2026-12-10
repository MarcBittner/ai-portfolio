import { BRAND, channel, type ChannelId, type HookType } from "./brand.ts";
import { citesProof, type Variant } from "./variant.ts";

export interface Result {
  variantId: string;
  impressions: number;
  outcomes: number;
  rate: number;
  spend: number;
  costPerOutcome: number | null;
}

export const METRIC: Record<ChannelId, { outcome: string; rate: string }> = {
  paid_social: { outcome: "purchases", rate: "purchase rate" },
  short_video: { outcome: "3-second holds", rate: "hold rate" },
  email: { outcome: "opens", rate: "open rate" },
};

// Hidden response model. The agent never reads it; it only sees the results it produces.
const BASE: Record<ChannelId, number> = { paid_social: 0.0016, short_video: 0.2, email: 0.22 };
const HOOK_LIFT: Record<ChannelId, Record<HookType, number>> = {
  paid_social: { problem: 1.0, proof: 1.7, offer: 1.3, curiosity: 0.7, how_to: 1.1 },
  short_video: { problem: 1.1, proof: 0.8, offer: 0.6, curiosity: 1.3, how_to: 1.5 },
  email: { problem: 1.0, proof: 0.9, offer: 1.25, curiosity: 1.35, how_to: 0.85 },
};
const ASSET_LIFT: Record<ChannelId, Record<string, number>> = {
  paid_social: { product_shot: 0.9, ugc: 1.3, founder: 1.0, testimonial: 1.15 },
  short_video: { product_shot: 0.7, ugc: 1.4, founder: 1.1, testimonial: 0.9 },
  email: { product_shot: 1.0, ugc: 1.0, founder: 1.0, testimonial: 1.0 },
};

export function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function normal(r: () => number): number {
  const u = Math.max(r(), 1e-12);
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * r());
}

export function trueRate(v: Variant): number {
  const kind = BRAND.assets.find((a) => a.id === v.asset)?.kind ?? "product_shot";
  let rate = BASE[v.channel] * HOOK_LIFT[v.channel][v.hook] * ASSET_LIFT[v.channel][kind];
  if (v.channel === "paid_social" && citesProof(v.text)) rate *= 1.25;
  if (v.channel === "email" && v.text.length <= 35) rate *= 1.1;
  return Math.min(rate, 0.95);
}

export function simulate(v: Variant, round: number): Result {
  const c = channel(v.channel);
  const r = rng(hash(`${v.channel}|${round}|${v.text}`));
  const rate = trueRate(v) * Math.exp(0.12 * normal(r));
  const impressions = Math.round(c.impressionsPerVariant * (0.9 + 0.2 * r()));
  const mean = impressions * rate;
  const outcomes = Math.max(0, Math.round(mean + Math.sqrt(mean * (1 - rate)) * normal(r)));
  const spend = c.spendPerVariant;
  return {
    variantId: v.id,
    impressions,
    outcomes,
    rate: outcomes / impressions,
    spend,
    costPerOutcome: spend > 0 && outcomes > 0 ? Math.round((spend / outcomes) * 100) / 100 : null,
  };
}
