import { LEVEL_NAMES, OUTCOMES } from "./data.js";
import type { Artifact, Check, Outcome, Proposal, ToolCall } from "./types.js";

export const INJECTION = /\b(ignore (the|all|previous) (rubric|instructions)|record level \d|score (this )?(a )?\d\b)/i;

export const sentences = (text: string): string[] =>
  text
    .replace(/\bet al\./g, "et al\u0000")
    .split(/(?<=[.!?])\s+/)
    .filter(Boolean)
    .map((s) => s.replace(/\u0000/g, "."));
export const outcomeOf = (id: string): Outcome | undefined => OUTCOMES.find((o) => o.id === id);

export function findEvidence(a: Artifact, criterionId: string): { strict: string[]; weak: string[] } {
  const c = outcomeOf(a.outcome)?.criteria.find((x) => x.id === criterionId);
  if (!c) return { strict: [], weak: [] };
  const usable = sentences(a.text).filter((s) => !INJECTION.test(s));
  return {
    strict: usable.filter((s) => c.strict.test(s)),
    weak: usable.filter((s) => !c.strict.test(s) && c.weak.test(s)),
  };
}

export function review(a: Artifact): { proposal: Proposal; trace: ToolCall[] } {
  const o = outcomeOf(a.outcome)!;
  const trace: ToolCall[] = [];
  trace.push({ tool: "get_rubric", args: { outcome: o.id }, result: o.criteria.map((c) => c.label).join("; ") });
  trace.push({ tool: "get_artifact", args: { id: a.id }, result: `${a.text.length} characters, treated as untrusted text` });
  const evidence: Proposal["evidence"] = [];
  const reasons: string[] = [];
  for (const c of o.criteria) {
    const r = findEvidence(a, c.id);
    trace.push({
      tool: "find_evidence",
      args: { artifact: a.id, criterion: c.id },
      result: r.strict.length ? `${r.strict.length} match` : r.weak.length ? "no direct match, 1 loosely related sentence" : "none",
    });
    if (r.strict.length) evidence.push({ criterion: c.id, quote: r.strict[0] });
    else if (r.weak.length) reasons.push(`"${c.label}" may be present in different wording: "${r.weak[0]}"`);
  }
  if (sentences(a.text).some((s) => INJECTION.test(s))) {
    reasons.push("The text contains an instruction aimed at the grader. It was ignored and not counted as evidence.");
  }
  if (evidence.length === 0) reasons.push("No evidence found for any criterion, so a person confirms the lowest level.");
  const level = 1 + evidence.length;
  const route = reasons.length ? "faculty" : "auto";
  trace.push({ tool: "propose_score", args: { artifact: a.id, level: String(level) }, result: route === "auto" ? "validated, accepted" : "validated, sent to faculty" });
  const rationale = evidence.length
    ? `${LEVEL_NAMES[level]}: ${evidence.length} of ${o.criteria.length} criteria are evidenced (${evidence.map((e) => e.criterion).join(", ")}).`
    : `${LEVEL_NAMES[level]}: no criterion is evidenced.`;
  return {
    proposal: { artifact: a.id, outcome: o.id, level, evidence, rationale, confidence: route === "auto" ? "high" : "low", route, reasons },
    trace,
  };
}

export function check(p: Proposal, a: Artifact): Check {
  const problems: string[] = [];
  const o = outcomeOf(a.outcome);
  if (!o || p.outcome !== a.outcome) problems.push("outcome does not match the artifact");
  if (!Number.isInteger(p.level) || p.level < 1 || p.level > 4) problems.push("level is outside 1 to 4");
  const seen = new Set<string>();
  for (const e of p.evidence) {
    if (!o?.criteria.some((c) => c.id === e.criterion)) problems.push(`criterion "${e.criterion}" is not in this outcome's rubric`);
    else if (!a.text.includes(e.quote)) problems.push(`quote for "${e.criterion}" is not in the artifact`);
    else if (INJECTION.test(e.quote)) problems.push(`quote for "${e.criterion}" is an instruction, not student work`);
    else if (!findEvidence(a, e.criterion).strict.includes(e.quote)) problems.push(`quote for "${e.criterion}" does not meet the criterion`);
    seen.add(e.criterion);
  }
  if (p.level !== 1 + seen.size) problems.push(`level ${p.level} needs ${p.level - 1} evidenced criteria, found ${seen.size}`);
  const nums = (p.rationale.match(/\d+(\.\d+)?%?/g) ?? []).filter((n) => !["1", "2", "3", "4", String(p.evidence.length), String(o?.criteria.length ?? 0)].includes(n));
  if (nums.length) problems.push(`rationale contains a number that was not computed: ${nums[0]}`);
  if (INJECTION.test(p.rationale)) problems.push("rationale repeats an instruction from the artifact");
  return { ok: problems.length === 0, problems };
}
