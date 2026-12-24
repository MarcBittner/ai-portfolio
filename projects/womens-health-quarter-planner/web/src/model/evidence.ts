import type { Beta, Launch } from "./types";

const Z = 1.959964;

function wilson(helped: number, n: number): [number, number] {
  const p = helped / n;
  const mid = p + (Z * Z) / (2 * n);
  const half = Z * Math.sqrt((p * (1 - p)) / n + (Z * Z) / (4 * n * n));
  const den = 1 + (Z * Z) / n;
  return [(mid - half) / den, (mid + half) / den];
}

/** Lift in percentage points with Newcombe's 95% interval, which stays honest on small betas. */
export function liftInterval(b: Beta) {
  const p1 = b.helped / b.members;
  const p2 = b.controlHelped / b.controlMembers;
  const [l1, u1] = wilson(b.helped, b.members);
  const [l2, u2] = wilson(b.controlHelped, b.controlMembers);
  const d = p1 - p2;
  return {
    lift: d * 100,
    low: (d - Math.hypot(p1 - l1, u2 - p2)) * 100,
    high: (d + Math.hypot(u1 - p1, p2 - l2)) * 100,
  };
}

export type Verdict = "none" | "working" | "flat" | "unclear";

const pt = (n: number) => (Math.round(n * 10) / 10).toFixed(1);

export function readBeta(l: Launch): { verdict: Verdict; lift: number; text: string } {
  if (!l.beta) {
    return { verdict: "none", lift: l.plannedLift / 2, text: `No beta yet. The planned ${pt(l.plannedLift)} points count at half.` };
  }
  const { lift, low, high } = liftInterval(l.beta);
  const seen = `Beta: ${pt(lift)} points (95% range ${pt(low)} to ${pt(high)})`;
  if (high < l.worthLift) {
    return { verdict: "flat", lift: 0, text: `${seen}. Even the best case is under the ${pt(l.worthLift)} points worth shipping, so it counts as nothing.` };
  }
  if (low > 0) return { verdict: "working", lift, text: `${seen}. It works and counts in full.` };
  return { verdict: "unclear", lift: Math.max(0, lift) / 2, text: `${seen}. The range includes zero, so it counts at half.` };
}

export const countedLift = (l: Launch) => readBeta(l).lift;
