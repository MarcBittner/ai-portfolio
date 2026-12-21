import { SOL_YEARS, TODAY, type ClaimCase } from "./data.ts";

export type Screen = {
  id: string;
  recoverable: boolean;
  reasons: string[];
  gross: number;
  expected: number;
  cappedByLimit: boolean;
  solDate: string;
  daysToSol: number;
  forum: "arbitration" | "demand-letter" | "none";
  evidenceScore: number;
  priority: number;
};

const WEIGHT = { "police-report": 25, photos: 15, "repair-estimate": 20, witness: 20, dashcam: 20 } as const;

export function daysBetween(a: string, b: string): number {
  return Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);
}

export function solDate(c: ClaimCase): string {
  const d = new Date(`${c.lossDate}T00:00:00Z`);
  d.setUTCFullYear(d.getUTCFullYear() + (SOL_YEARS[c.state] ?? 2));
  return d.toISOString().slice(0, 10);
}

export function screenCase(c: ClaimCase, today = TODAY): Screen {
  const reasons: string[] = [];
  const sol = solDate(c);
  const daysToSol = daysBetween(today, sol);
  const gross = c.paid + c.deductible;

  if (c.tortCarrier === "none") reasons.push("No responsible third party identified.");
  if (daysToSol <= 0) reasons.push(`Statute of limitations ran on ${sol}.`);
  if (c.insuredFaultPct >= 51) reasons.push(`Insured is ${c.insuredFaultPct}% at fault; most comparative-fault rules bar recovery.`);

  const recoverable = reasons.length === 0;
  const share = Math.round((gross * (100 - c.insuredFaultPct)) / 100);
  const cappedByLimit = recoverable && share > c.tortPolicyLimit;
  const expected = recoverable ? Math.min(share, c.tortPolicyLimit) : 0;
  if (cappedByLimit) reasons.push(`Recovery capped by the other policy limit of $${c.tortPolicyLimit.toLocaleString("en-US")}.`);
  if (recoverable && daysToSol <= 90) reasons.push(`Limitation date is ${daysToSol} days away.`);

  const evidenceScore = Math.min(100, c.evidence.reduce((s, e) => s + WEIGHT[e], 0));
  const forum = !recoverable ? "none" : c.tortCarrierSignatory && expected <= 100_000 ? "arbitration" : "demand-letter";
  const urgency = recoverable ? Math.max(0, 120 - daysToSol) / 120 : 0;
  const priority = recoverable ? Math.round(expected * (evidenceScore / 100) * (1 + urgency)) : 0;

  return { id: c.id, recoverable, reasons, gross, expected, cappedByLimit, solDate: sol, daysToSol, forum, evidenceScore, priority };
}
