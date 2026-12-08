import { buildSdl } from "./engine";
import { chat } from "./llm";
import { RULES, classify, parseModelRules, ruleSet, type Evidence, type RuleId } from "./rules";
import { runAttacks, runReferenceFlow, type ReferenceFlow, type ScenarioResult } from "./scenarios";

export type Source = "both" | "keywords" | "model";

export interface RuleRow {
  id: RuleId;
  name: string;
  statement: string;
  source: Source | null;
  enabled: boolean;
  evidence: string | null;
}

export interface Analysis {
  rules: RuleRow[];
  summary: string;
  summarySource: "model" | "template";
  sdl: string;
  scenarios: ScenarioResult[];
  reference: ReferenceFlow;
  provider: { kind: "model" | "deterministic"; tier: string; label: string };
}

const CLASSIFY_SYSTEM =
  "You label legal-payments requirements. Rules: R1 client money held in trust account, never mixed with operating funds; R2 trust money moves to operating only up to an approved invoice; R3 client trust balance never negative; R4 processing fees paid from operating, never client funds; R5 refunds limited to unearned trust balance; R6 retried request with same key must not post twice. Answer only with the ids the requirement states, comma-separated, like R1,R4. Answer NONE if none.";

const SUMMARY_SYSTEM =
  "You write product specs for engineers. Reply with exactly two plain sentences describing the payment service the requirement asks for. No lists.";

export function templateSummary(enabled: RuleId[]): string {
  if (!enabled.length) return "No rule is enforced yet: tick the rules you accept to generate the schema and scenarios.";
  const parts = RULES.filter((r) => enabled.includes(r.id)).map((r) => r.statement.replace(/\.$/, "").toLowerCase());
  return `The service enforces ${parts.length} rule${parts.length > 1 ? "s" : ""}: ${parts.join("; ")}. Every other behaviour is unspecified.`;
}

export function mergeRules(evidence: Evidence[], model: RuleId[] | null): RuleRow[] {
  const kw = new Set(evidence.map((e) => e.rule));
  const md = new Set(model ?? []);
  return RULES.map((r) => {
    const inKw = kw.has(r.id);
    const inMd = md.has(r.id);
    const source: Source | null = inKw && inMd ? "both" : inKw ? "keywords" : inMd ? "model" : null;
    return {
      id: r.id,
      name: r.name,
      statement: r.statement,
      source,
      enabled: inKw,
      evidence: evidence.find((e) => e.rule === r.id)?.sentence ?? null,
    };
  });
}

export async function evaluateRules(enabled: RuleId[]) {
  const set = new Set(enabled);
  return {
    sdl: buildSdl(set),
    scenarios: await runAttacks(set),
    reference: await runReferenceFlow(set),
  };
}

export async function analyze(text: string, visitor: string, useModel: boolean): Promise<Analysis> {
  const evidence = classify(text);
  const kw = ruleSet(evidence);
  let model: RuleId[] | null = null;
  let summary = templateSummary(kw);
  let summarySource: Analysis["summarySource"] = "template";
  let provider: Analysis["provider"] = {
    kind: "deterministic",
    tier: "none",
    label: useModel ? "model not used" : "model switched off: keyword rules and a template summary",
  };

  if (useModel) {
    const [cls, sum] = await Promise.all([
      chat(CLASSIFY_SYSTEM, text, 30, visitor),
      chat(SUMMARY_SYSTEM, text, 80, visitor),
    ]);
    if (cls.ok && cls.answer.tier !== "offline") {
      model = parseModelRules(cls.answer.text);
      provider = {
        kind: "model",
        tier: cls.answer.tier,
        label: cls.answer.label || `answered by tier ${cls.answer.tier}`,
      };
      if (sum.ok && sum.answer.tier !== "offline" && sum.answer.text.trim()) {
        summary = sum.answer.text.trim();
        summarySource = "model";
      }
    } else {
      const why = cls.ok ? `gateway answered on the offline tier (${cls.answer.label})` : cls.reason;
      provider = { kind: "deterministic", tier: cls.ok ? cls.answer.tier : "none", label: `${why}: keyword rules and a template summary` };
    }
  }

  const rules = mergeRules(evidence, model);
  const enabled = rules.filter((r) => r.enabled).map((r) => r.id);
  return { rules, summary, summarySource, provider, ...(await evaluateRules(enabled)) };
}
