import { openQuestions, parseAsk } from "./parser";
import { isRule, parseLine, ruleKey } from "./rules";
import { ACTIONS, ARGS, Ask, Rejected, Rule, Tier, TRIGGERS } from "./types";

export interface Scope {
  rules: Rule[]; rejected: Rejected[]; questions: string[];
  model: (Tier & { raw: string; accepted: number }) | { error: string } | null;
}

export const SYSTEM = [
  "You turn a customer's request into workflow rules for an ERP. Reply with one rule per line and nothing else.",
  "Line format: trigger | conditions | action | arg",
  `trigger: ${TRIGGERS.join(", ")}`,
  "conditions: always, or joined with &: channel=wholesale, country=CA, total>5000, overdueDays>30",
  `action and arg: ${ACTIONS.map((a) => `${a} (${ARGS[a].join("/")})`).join("; ")}`,
  "Example request: Webstore orders over $100 need ops approval.",
  "Example reply:",
  "order.placed | channel=webstore & total>100 | hold_for_approval | ops",
].join("\n");

export async function scope(ask: string, model?: Ask): Promise<Scope> {
  const rules = parseAsk(ask);
  const rejected: Rejected[] = [];
  let info: Scope["model"] = null;
  if (model) {
    try {
      const r = await model(SYSTEM, ask);
      const lines = r.text.split("\n").map((l) => l.replace(/^[-*\d.\s`]+/, "").trim()).filter((l) => l.includes("|"));
      const seen = new Set(rules.map(ruleKey));
      let accepted = 0;
      for (const l of lines) {
        const p = parseLine(l, ask, "model");
        if (!isRule(p)) { rejected.push(p); continue; }
        if (seen.has(ruleKey(p))) { accepted++; continue; }
        seen.add(ruleKey(p));
        p.evidence = "model proposal";
        rules.push(p);
        accepted++;
      }
      info = { tier: r.tier, label: r.label, raw: r.text, accepted };
    } catch (e) {
      info = { error: e instanceof Error ? e.message : String(e) };
    }
  }
  return { rules, rejected, questions: openQuestions(rules, ask), model: info };
}
