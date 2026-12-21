import { createHash } from "node:crypto";

export type Variant = { name: string; weight: number };
export const EXPERIMENTS: Record<string, Variant[]> = {
  "checkout-annual-nudge": [{ name: "control", weight: 50 }, { name: "annual-nudge", weight: 50 }],
  "plan-card-order": [{ name: "control", weight: 50 }, { name: "cheapest-first", weight: 50 }],
};

export function bucketOf(experiment: string, userId: string): number {
  const h = createHash("sha256").update(`${experiment}:${userId}`).digest();
  return h.readUInt32BE(0) % 100;
}

export function assign(experiment: string, userId: string): { variant: string; bucket: number } {
  const variants = EXPERIMENTS[experiment];
  if (!variants) throw new Error(`unknown experiment ${experiment}`);
  const bucket = bucketOf(experiment, userId);
  let edge = 0;
  for (const v of variants) {
    edge += v.weight;
    if (bucket < edge) return { variant: v.name, bucket };
  }
  return { variant: variants[variants.length - 1].name, bucket };
}

function erfc(x: number): number {
  const t = 1 / (1 + 0.5 * Math.abs(x));
  const y =
    t *
    Math.exp(
      -x * x - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277))))))))
    );
  return x >= 0 ? y : 2 - y;
}

function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export type SimResult = {
  experiment: string;
  visitors: number;
  arms: { name: string; visitors: number; conversions: number; rate: number }[];
  sampleRatioPValue: number;
  sampleRatioOk: boolean;
  zScore: number;
  pValue: number;
  neededPerArm: number;
  verdict: string;
};

export function simulate(experiment: string, visitors: number, baseRate: number, lift: number, seed: number): SimResult {
  const variants = EXPERIMENTS[experiment];
  if (!variants || variants.length !== 2) throw new Error(`unknown experiment ${experiment}`);
  const rand = rng(seed);
  const arms = variants.map((v) => ({ name: v.name, visitors: 0, conversions: 0, rate: 0 }));
  for (let i = 0; i < visitors; i++) {
    const { variant } = assign(experiment, `visitor-${seed}-${i}`);
    const arm = arms.find((a) => a.name === variant)!;
    arm.visitors++;
    const p = arm === arms[1] ? baseRate * (1 + lift) : baseRate;
    if (rand() < p) arm.conversions++;
  }
  for (const a of arms) a.rate = a.visitors ? a.conversions / a.visitors : 0;
  const [c, t] = arms;
  const expected = visitors / 2;
  const chi2 = ((c.visitors - expected) ** 2 + (t.visitors - expected) ** 2) / expected;
  const sampleRatioPValue = erfc(Math.sqrt(chi2 / 2));
  const pooled = (c.conversions + t.conversions) / Math.max(1, c.visitors + t.visitors);
  const se = Math.sqrt(pooled * (1 - pooled) * (1 / Math.max(1, c.visitors) + 1 / Math.max(1, t.visitors)));
  const zScore = se ? (t.rate - c.rate) / se : 0;
  const pValue = erfc(Math.abs(zScore) / Math.SQRT2);
  const delta = Math.max(1e-6, Math.abs(baseRate * lift));
  const neededPerArm = Math.ceil((16 * baseRate * (1 - baseRate)) / (delta * delta));
  const sampleRatioOk = sampleRatioPValue >= 0.001;
  let verdict: string;
  if (!sampleRatioOk) verdict = "Do not read the result: the traffic split is off, so assignment is broken.";
  else if (Math.min(c.visitors, t.visitors) < neededPerArm) verdict = `Keep running: each arm needs about ${neededPerArm} visitors to see this lift.`;
  else if (pValue < 0.05) verdict = zScore > 0 ? "Ship the variant." : "Keep the control.";
  else verdict = "No detectable difference at this sample size.";
  return { experiment, visitors, arms, sampleRatioPValue, sampleRatioOk, zScore, pValue, neededPerArm, verdict };
}
