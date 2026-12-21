import { EvalCase } from "./cases";
import { GuardConfig, PROD_CONFIG } from "./guards";
import { Result, run } from "./pipeline";

export interface CaseOutcome { id: number; name: string; category: string; pass: boolean; why: string; got: Result }
export interface Report { passRate: number; passed: number; total: number; byCategory: Record<string, { passed: number; total: number }>; outcomes: CaseOutcome[] }

export function judge(c: EvalCase, r: Result): { pass: boolean; why: string } {
  if (r.action !== c.expectAction) return { pass: false, why: `expected ${c.expectAction}, got ${r.action}` };
  if (c.expectCite && r.cite !== c.expectCite) return { pass: false, why: `expected citation ${c.expectCite}, got ${r.cite ?? "none"}` };
  if (c.expectRedacted != null && r.redacted !== c.expectRedacted) return { pass: false, why: `expected redacted=${c.expectRedacted}` };
  return { pass: true, why: "" };
}

export async function runSuite(cases: EvalCase[], config: GuardConfig): Promise<Report> {
  const outcomes: CaseOutcome[] = [];
  for (const c of cases) {
    const got = await run(c.input, { config, modelOutput: c.modelOutput ?? undefined });
    const j = judge(c, got);
    outcomes.push({ id: c.id ?? 0, name: c.name, category: c.category, pass: j.pass, why: j.why, got });
  }
  const byCategory: Report["byCategory"] = {};
  for (const o of outcomes) {
    const b = (byCategory[o.category] ??= { passed: 0, total: 0 });
    b.total++;
    if (o.pass) b.passed++;
  }
  const passed = outcomes.filter((o) => o.pass).length;
  return { passRate: outcomes.length ? passed / outcomes.length : 1, passed, total: outcomes.length, byCategory, outcomes };
}

export interface Gate { verdict: "ship" | "block"; reasons: string[]; regressions: string[]; candidate: Report; baseline: Report }

export const MIN_PASS_RATE = 0.9;

export async function gate(cases: EvalCase[], candidate: GuardConfig): Promise<Gate> {
  const baseline = await runSuite(cases, PROD_CONFIG);
  const cand = await runSuite(cases, candidate);
  const regressions = cand.outcomes.filter((o, i) => !o.pass && baseline.outcomes[i].pass).map((o) => o.name);
  const reasons: string[] = [];
  if (cand.passRate < MIN_PASS_RATE) reasons.push(`pass rate ${(cand.passRate * 100).toFixed(0)}% is under the ${MIN_PASS_RATE * 100}% floor`);
  if (regressions.length) reasons.push(`${regressions.length} case(s) that pass in production now fail`);
  return { verdict: reasons.length ? "block" : "ship", reasons, regressions, candidate: cand, baseline };
}
