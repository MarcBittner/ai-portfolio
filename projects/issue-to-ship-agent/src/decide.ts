import type { Report } from "./data.js";

export type Action = "rollback" | "fix-forward" | "config-change" | "ask-customer";
export type Decision = {
  priority: number;
  blastRadiusPct: number;
  worstMetric: string;
  suspectDeploy: string | null;
  action: Action;
  why: string[];
};

const ratio = (b: number, n: number) => n / Math.max(b, 0.5);

export function decide(r: Report): Decision {
  const blastRadiusPct = Math.round((r.tenantsAffected / r.tenantsTotal) * 100);
  const worst = [...r.metrics].sort((a, b) => ratio(b.baseline, b.now) - ratio(a.baseline, a.now))[0];
  const degraded = ratio(worst.baseline, worst.now) >= 1.3;
  // A deploy is suspect only if it landed on the same service shortly before the symptoms began.
  const suspect = r.deploys.find(
    (d) => d.service === r.service && d.minutesAgo >= r.startedMinutesAgo && d.minutesAgo - r.startedMinutesAgo <= 15,
  );

  const action: Action = !degraded
    ? "ask-customer"
    : suspect && !r.schemaChanged
      ? "rollback"
      : r.configOnly
        ? "config-change"
        : "fix-forward";

  const priority = degraded ? Math.min(100, Math.round(blastRadiusPct * 0.6 + (r.blocking ? 50 : 0) + 15)) : 5;

  const why = [
    `${r.tenantsAffected} of ${r.tenantsTotal} tenants affected (${blastRadiusPct}%)`,
    `${worst.name}: ${worst.baseline} → ${worst.now} ${worst.unit}`,
    suspect
      ? `release ${suspect.id} landed ${suspect.minutesAgo - r.startedMinutesAgo} min before the first symptom`
      : "no release on this service lines up with the start",
  ];
  if (suspect && r.schemaChanged) why.push("the release changed the schema, so rolling back would strand buffered rows");
  if (!degraded) why.push("metrics are within 30% of normal, so there is nothing to fix yet");

  return { priority, blastRadiusPct, worstMetric: worst.name, suspectDeploy: suspect?.id ?? null, action, why };
}

export type Stage = { trafficPct: number; errorRate: number; passed: boolean };
export type Rollout = { stages: Stage[]; outcome: "shipped" | "auto-reverted" };

export const ERROR_BUDGET_PCT = 1;

export function canary(errorRate: number): Rollout {
  const stages: Stage[] = [];
  for (const trafficPct of [5, 25, 100]) {
    const passed = errorRate <= ERROR_BUDGET_PCT;
    stages.push({ trafficPct, errorRate, passed });
    if (!passed) return { stages, outcome: "auto-reverted" };
  }
  return { stages, outcome: "shipped" };
}

/** Numbers in model text that appear nowhere in the evidence. */
export function inventedNumbers(draft: string, evidence: string): string[] {
  const norm = (s: string) => (s.match(/\d+(?:[.,]\d+)*/g) ?? []).map((n) => n.replace(/,/g, ""));
  const known = new Set(norm(evidence));
  return [...new Set(norm(draft).filter((n) => !known.has(n)))];
}
