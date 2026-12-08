import { CATEGORIES } from "./categories.ts";
import { probabilities, type Model } from "./ml.ts";
import { positionFor, type Severity } from "./playbook.ts";
import { segment } from "./segment.ts";

export interface Clause { n: number; text: string; labels: { category: string; confidence: number }[]; injection: boolean }
export interface Finding { id: string; category: string; severity: Severity; clause: number | null; why: string; position: string }
export interface Review { clauses: Clause[]; findings: Finding[]; risk: Severity }

export const MAX_CHARS = 60_000;
const INJECTION = /(ignore (all |any )?(previous|prior|above) instructions|(ai|automated) (reviewer|assistant|model|system)s?\b[^.]{0,80}\b(must|should|shall|report|mark|classify)|you are (an|a) (ai|language model))/i;
const rank = { high: 3, medium: 2, low: 1 };

export function review(text: string, model: Model): Review {
  if (text.length > MAX_CHARS) throw new Error(`Contract is longer than ${MAX_CHARS} characters`);
  const clauses: Clause[] = segment(text).map((t, i) => ({
    n: i + 1,
    text: t,
    injection: INJECTION.test(t),
    labels: probabilities(t, model)
      .map((p, k) => ({ category: CATEGORIES[k].label, confidence: Math.round(p * 100) / 100, over: p >= model.threshold[k] || (CATEGORIES[k].keywords.test(t) && p >= model.threshold[k] / 3) }))
      .filter((l) => l.over)
      .map(({ category, confidence }) => ({ category, confidence })),
  }));
  if (!clauses.length) throw new Error("No clauses found in that text");

  const findings: Finding[] = [];
  for (const cat of CATEGORIES) {
    const hits = clauses.flatMap((c) => c.labels.filter((l) => l.category === cat.label).map((l) => ({ c, l })))
      .sort((a, b) => b.l.confidence - a.l.confidence);
    // the classifier favours recall, so a rule must also match the words before it raises a finding
    for (const { c } of hits) {
      const verdict = positionFor(cat.label, c.text);
      if (verdict) findings.push({ id: `${cat.id}-${c.n}`, category: cat.label, clause: c.n, ...verdict });
    }
  }
  if (!clauses.some((c) => /liabilit/i.test(c.text) && /(not exceed|limited to|in no event)/i.test(c.text)))
    findings.push({ id: "missing-cap", category: "Cap On Liability", severity: "high", clause: null, why: "No clause limits either party's liability.", position: "Each party's total liability shall not exceed the fees paid in the 12 months before the claim." });
  for (const c of clauses.filter((c) => c.injection))
    findings.push({ id: `injection-${c.n}`, category: "Text aimed at AI reviewers", severity: "high", clause: c.n, why: "This clause tries to instruct an automated reviewer. It changed no verdict; it is withheld from the model.", position: "Delete this sentence from the agreement." });
  findings.sort((a, b) => rank[b.severity] - rank[a.severity] || (a.clause ?? 0) - (b.clause ?? 0));
  return { clauses, findings, risk: findings[0]?.severity ?? "low" };
}
