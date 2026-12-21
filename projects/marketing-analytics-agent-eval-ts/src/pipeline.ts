import { buildWarehouse, type Warehouse } from "./data.ts";
import { execute, recompute, sameResult, type Result } from "./engine.ts";
import { CANDIDATES, byId, type Candidate } from "./models.ts";
import { validatePlan, type Plan } from "./plan.ts";
import { readQuestion } from "./question.ts";

export interface Step { stage: string; ok: boolean; detail: string; ms: number }
export interface Answer {
  question: string;
  status: "answered" | "refused" | "clarify" | "failed";
  model?: string;
  attempts: { model: string; outcome: string }[];
  plan?: Plan;
  result?: Result;
  sentence?: string;
  options?: string[];
  reason?: string;
  cost: number;
  trace: Step[];
}

export const LADDER = ["small-fast", "mid-balanced", "large-quality"];

const WH = buildWarehouse();
export const warehouse = (): Warehouse => WH;

function covers(cues: string[], p: Plan): string | null {
  for (const c of cues) {
    if (c === "region" && p.filters.region === undefined) return "question names a region the plan does not filter on";
    if ((c === "opted_in" || c === "lapsed") && p.filters[c] === undefined) return `question mentions ${c} but the plan has no such filter`;
    if (c.startsWith("by:") && p.groupBy !== c.slice(3)) return `question groups by ${c.slice(3)} but the plan does not`;
  }
  return null;
}

export function narrate(plan: Plan, r: Result): string {
  const keys = Object.keys(r).sort((a, b) => r[b]! - r[a]!);
  const unit = plan.metric === "revenue" || plan.metric === "aov" ? "$" : "";
  const fmt = (v: number) => (plan.metric === "conversion" ? `${(v * 100).toFixed(1)}%` : `${unit}${v.toLocaleString("en-US")}`);
  if (plan.groupBy === null) return `${plan.metric}: ${fmt(r.all ?? 0)}`;
  return `${plan.metric} by ${plan.groupBy}: ${keys.map((k) => `${k} ${fmt(r[k]!)}`).join(", ")}. Highest: ${keys[0]}.`;
}

export interface RunOptions { model?: string; escalate?: boolean }

export function run(question: string, opts: RunOptions = {}, w: Warehouse = WH, now: () => number = () => performance.now()): Answer {
  const trace: Step[] = [];
  const step = <T>(stage: string, fn: () => { ok: boolean; detail: string; value: T }): T => {
    const t0 = now();
    const o = fn();
    trace.push({ stage, ok: o.ok, detail: o.detail, ms: Math.round((now() - t0) * 100) / 100 });
    return o.value;
  };
  const base: Answer = { question, status: "failed", attempts: [], cost: 0, trace };

  const intake = step("input guard", () => {
    const i = readQuestion(question);
    return { ok: i.kind === "plan", detail: i.kind, value: i };
  });
  if (intake.kind === "refused") return { ...base, status: "refused", reason: intake.reason };
  if (intake.kind === "clarify") return { ...base, status: "clarify", reason: intake.reason, options: intake.options };

  const ladder = opts.model ? [opts.model] : LADDER;
  const tryModels = opts.escalate === false ? ladder.slice(0, 1) : ladder;
  for (const id of tryModels) {
    const cand: Candidate | undefined = byId(id);
    if (!cand) return { ...base, status: "failed", reason: `unknown model ${id}` };
    base.cost += cand.costPer1k;
    const raw = step(`plan · ${id}`, () => ({ ok: true, detail: "structured plan returned", value: cand.plan(question, intake.plan) }));
    const checked = step("schema check", () => {
      const v = validatePlan(raw);
      return { ok: v.ok, detail: v.ok ? "plan on allow-list" : v.reason, value: v };
    });
    if (!checked.ok) { base.attempts.push({ model: id, outcome: `rejected: ${checked.reason}` }); continue; }
    const miss = step("coverage check", () => {
      const m = covers(intake.cues, checked.plan);
      return { ok: m === null, detail: m ?? "every cue in the question is in the plan", value: m };
    });
    if (miss) { base.attempts.push({ model: id, outcome: `rejected: ${miss}` }); continue; }
    const result = step("execute", () => {
      const r = execute(w, checked.plan);
      return { ok: true, detail: `${Object.keys(r).length} group(s)`, value: r };
    });
    const agrees = step("independent recompute", () => {
      const ok = sameResult(result, recompute(w, checked.plan));
      return { ok, detail: ok ? "second code path agrees" : "second code path disagrees", value: ok };
    });
    if (!agrees) { base.attempts.push({ model: id, outcome: "rejected: recompute disagrees" }); continue; }
    base.attempts.push({ model: id, outcome: "accepted" });
    const sentence = step("narrate", () => {
      const s = narrate(checked.plan, result);
      return { ok: true, detail: "sentence written by code from the verified numbers", value: s };
    });
    return { ...base, status: "answered", model: id, plan: checked.plan, result, sentence };
  }
  return { ...base, status: "failed", reason: "no model produced a plan that passed every check" };
}

export { CANDIDATES };
