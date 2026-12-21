import type { Finding } from "./a11y";

export interface Candidate {
  id: string;
  title: string;
  broken: boolean;
}

export interface GateRow {
  id: string;
  title: string;
  violations: string[];
  verdict: "ship" | "hold";
}

export function decide(candidates: Candidate[], findings: Record<string, Finding[]>): GateRow[] {
  return candidates.map((c) => {
    const violations = (findings[c.id] ?? []).map((f) => f.rule);
    return { id: c.id, title: c.title, violations, verdict: violations.length ? "hold" : "ship" };
  });
}

export function releaseVerdict(rows: GateRow[]): "ship" | "hold" {
  return rows.length > 0 && rows.every((r) => r.verdict === "ship") ? "ship" : "hold";
}
