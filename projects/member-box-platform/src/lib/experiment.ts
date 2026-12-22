export type Bucket = { count: number; errors: number; conversions: number; latencies: number[] };
export type Stats = Record<string, Bucket>;

export const MAX_ADDED_P95_MS = 100;
export const MIN_MEMBERS = 100;

export function p95(values: number[]): number {
  if (!values.length) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  return Math.round(sorted[Math.ceil(sorted.length * 0.95) - 1]);
}

export function zScore(a: Bucket, b: Bucket): number {
  if (!a.count || !b.count) return 0;
  const pooled = (a.conversions + b.conversions) / (a.count + b.count);
  const se = Math.sqrt(pooled * (1 - pooled) * (1 / a.count + 1 / b.count));
  return se ? (b.conversions / b.count - a.conversions / a.count) / se : 0;
}

export type Arm = { variant: "A" | "B"; members: number; rate: number; p95: number; errors: number };
export type Verdict = { decision: "ship" | "hold" | "keep running"; reason: string; arms: Arm[] };

export function decide(a: Bucket, b: Bucket): Verdict {
  const arm = (variant: "A" | "B", x: Bucket): Arm => ({
    variant,
    members: x.count,
    rate: x.count ? x.conversions / x.count : 0,
    p95: p95(x.latencies),
    errors: x.errors,
  });
  const arms = [arm("A", a), arm("B", b)];
  const [ctl, test] = arms;
  const added = test.p95 - ctl.p95;
  const z = zScore(a, b);

  if (ctl.members < MIN_MEMBERS || test.members < MIN_MEMBERS)
    return { decision: "keep running", reason: `Each group needs at least ${MIN_MEMBERS} members.`, arms };
  if (test.errors / test.members > ctl.errors / ctl.members + 0.01)
    return { decision: "hold", reason: "B fails more often than A.", arms };
  if (added > MAX_ADDED_P95_MS)
    return { decision: "hold", reason: `B adds ${added} ms at p95. The limit is ${MAX_ADDED_P95_MS} ms.`, arms };
  if (z < 1.96)
    return { decision: "keep running", reason: `The lift is not yet clear of chance (z = ${z.toFixed(1)}, need 1.96).`, arms };
  return { decision: "ship", reason: `B adds more add-ons (z = ${z.toFixed(1)}) and stays inside the speed limit.`, arms };
}
