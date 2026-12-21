import { Claim, UNIT_LIMIT } from "./data";

export interface Finding { claimId: string; rule: "duplicate" | "unbundling" | "units" | "level-vs-time"; amountAtRisk: number; why: string }

export function audit(claims: Claim[], minutes: Record<string, number>): Finding[] {
  const out: Finding[] = [];
  const seen = new Map<string, string>();
  for (const c of claims) {
    const key = [c.member, c.provider, c.code, c.day].join("|");
    const first = seen.get(key);
    if (first) out.push({ claimId: c.id, rule: "duplicate", amountAtRisk: c.billed, why: `Same member, provider, code and day as ${first}.` });
    else seen.set(key, c.id);
    if (c.bundledWith && c.code === "80053") out.push({ claimId: c.id, rule: "unbundling", amountAtRisk: Number(claims.find((x) => x.code === c.bundledWith && x.member === c.member && x.day === c.day)?.billed ?? 0), why: `${c.code} already includes ${c.bundledWith}; the component was billed separately.` });
    const limit = UNIT_LIMIT[c.code];
    if (limit && c.units > limit) out.push({ claimId: c.id, rule: "units", amountAtRisk: Math.round((c.billed * (c.units - limit)) / c.units * 100) / 100, why: `${c.units} units billed, ${limit} allowed per visit.` });
    const m = minutes[c.id];
    if (c.code === "99215" && m !== undefined && m < 30) out.push({ claimId: c.id, rule: "level-vs-time", amountAtRisk: c.billed - 140, why: `Level 5 visit with ${m} minutes on record; level 3 expected.` });
  }
  return out;
}

export type Decision = "uphold" | "release";
export interface Review { claimId: string; decision: Decision; by: string }

export function summarize(findings: Finding[], reviews: Review[]) {
  const decided = new Map(reviews.map((r) => [r.claimId, r]));
  const upheld = findings.filter((f) => decided.get(f.claimId)?.decision === "uphold");
  return {
    findings: findings.length,
    reviewed: findings.filter((f) => decided.has(f.claimId)).length,
    recoverable: Math.round(upheld.reduce((s, f) => s + f.amountAtRisk, 0) * 100) / 100,
    atRisk: Math.round(findings.reduce((s, f) => s + f.amountAtRisk, 0) * 100) / 100,
  };
}
