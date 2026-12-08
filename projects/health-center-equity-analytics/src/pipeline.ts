import { chat, configured, LLMUnavailable } from "./llm";
import { compute, facts, Result, Spec } from "./measures";
import { extractJson, guard, PARSE_SYSTEM, ruleParse, validate } from "./query";

export const SUMMARY_SYSTEM = "You are a data analyst at a community health center. Write at most two plain sentences using only the numbers given. Do not add numbers.";

export interface Answer {
  status: "ok" | "refused" | "abstained";
  question: string;
  reason?: string;
  spec?: Spec;
  parsedBy?: "model" | "rules";
  agreesWithRules?: boolean | null;
  modelNote?: string;
  tier?: string;
  tierLabel?: string;
  result?: Result;
  summary?: string;
  summaryBy?: "model" | "template";
  summaryNote?: string;
}

export const same = (a: Spec, b: Spec) => JSON.stringify([a.measure, a.by, Object.entries(a.filters).sort()]) === JSON.stringify([b.measure, b.by, Object.entries(b.filters).sort()]);

export function templateSummary(r: Result): string {
  if (r.overall.suppressed) return `Fewer than 11 eligible patients match, so no rate is shown.`;
  let s = `${r.label}: ${r.overall.rate}% of ${r.overall.n} eligible patients.`;
  const flagged = r.rows.filter((x) => x.flagged);
  if (flagged.length) s += ` Largest gaps: ${flagged.map((x) => `${x.group} (${x.rate}%, n=${x.n})`).join(", ")}.`;
  else if (r.rows.length) s += " No group is flagged.";
  return s;
}

// Every number the model writes must be one the code computed.
export function numbersGrounded(text: string, r: Result): string | null {
  const allowed = new Set<string>();
  const add = (x: number | null) => { if (x !== null) { allowed.add(String(x)); allowed.add(String(Math.round(x))); } };
  for (const row of [r.overall, ...r.rows]) { add(row.rate); add(row.n); add(row.numerator); add(row.gapPoints === null ? null : Math.abs(row.gapPoints)); if (row.ci) { add(row.ci[0]); add(row.ci[1]); } }
  for (const m of text.match(/\d+(?:\.\d+)?/g) ?? []) if (!allowed.has(m)) return `the model wrote ${m}, which is not in the results`;
  return null;
}

export async function ask(question: string, opts: { useModel: boolean; visitor: string }): Promise<Answer> {
  const q = question.trim().slice(0, 400);
  const blocked = guard(q);
  if (blocked) return { status: "refused", question: q, reason: blocked };
  const rules = ruleParse(q);
  let spec = rules.spec;
  let parsedBy: Answer["parsedBy"] = "rules";
  let modelNote: string | undefined;
  let tier: string | undefined;
  let tierLabel: string | undefined;
  let agrees: boolean | null = null;
  if (opts.useModel && configured()) {
    try {
      const reply = await chat(PARSE_SYSTEM, q, opts.visitor, 90);
      tier = reply.tier;
      tierLabel = reply.label;
      const v = validate(extractJson(reply.text));
      if (v.spec) {
        agrees = rules.spec ? same(v.spec, rules.spec) : null;
        spec = v.spec;
        parsedBy = "model";
      } else modelNote = `model output rejected by the validator: ${v.error}`;
    } catch (e) {
      modelNote = e instanceof LLMUnavailable ? e.message : `model output rejected: ${e instanceof Error ? e.message : "unreadable"}`;
    }
  } else if (opts.useModel) modelNote = "no model is configured here";
  if (!spec) return { status: "abstained", question: q, reason: `Could not map this question to a measure (${rules.missing}). ${modelNote ?? "Turn the model on or name a measure."}`, modelNote, tier, tierLabel };
  const result = compute(spec);
  const ans: Answer = { status: "ok", question: q, spec, parsedBy, agreesWithRules: agrees, modelNote, tier, tierLabel, result, summary: templateSummary(result), summaryBy: "template" };
  if (opts.useModel && configured() && !result.overall.suppressed) {
    try {
      const reply = await chat(SUMMARY_SYSTEM, facts(result).join("\n"), opts.visitor, 90);
      const bad = numbersGrounded(reply.text, result);
      if (bad) ans.summaryNote = `model summary rejected: ${bad}`;
      else { ans.summary = reply.text.trim(); ans.summaryBy = "model"; ans.tier = ans.tier ?? reply.tier; ans.tierLabel = ans.tierLabel ?? reply.label; }
    } catch (e) {
      ans.summaryNote = e instanceof LLMUnavailable ? e.message : "model summary unavailable";
    }
  }
  return ans;
}
