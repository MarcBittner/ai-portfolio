export type RuleId = "R1" | "R2" | "R3" | "R4" | "R5" | "R6";

export interface Rule {
  id: RuleId;
  name: string;
  statement: string;
  pattern: RegExp;
}

export const RULES: Rule[] = [
  {
    id: "R1",
    name: "Trust segregation",
    statement: "Client money lands in the trust account and never mixes with operating funds.",
    pattern: /trust account|iolta|segregat|commingl|never mix|separate from (the )?(firm|operating)/i,
  },
  {
    id: "R2",
    name: "Earned only",
    statement: "Trust money moves to operating only up to an approved invoice.",
    pattern: /approved invoice|invoice is approved|after (the )?(invoice|work) is approved|earned (fees|only)|only (up to|after)[^.]*(earned|approved)/i,
  },
  {
    id: "R3",
    name: "No negative trust balance",
    statement: "A client's trust balance can never go below zero.",
    pattern: /below zero|negative|overdraw|under zero/i,
  },
  {
    id: "R4",
    name: "Fees from operating",
    statement: "Processor fees are paid from the operating account, never from client funds.",
    pattern: /fees?[^.]*operating|operating[^.]*fees?|never from client funds/i,
  },
  {
    id: "R5",
    name: "Refund limit",
    statement: "A refund cannot exceed the client's unearned trust balance.",
    pattern: /refunds?[^.]*(unearned|trust balance|not exceed|limited|only)|unearned[^.]*refund/i,
  },
  {
    id: "R6",
    name: "Idempotent posting",
    statement: "A retried request with the same key must not post twice.",
    pattern: /idempot|same key|twice|duplicate (charge|post|payment)|retr(y|ies)/i,
  },
];

export const RULE_IDS = RULES.map((r) => r.id);

export function isRuleId(x: string): x is RuleId {
  return (RULE_IDS as string[]).includes(x);
}

export function splitSentences(text: string): string[] {
  return text
    .split(/(?<=[.!?])\s+|\n+/)
    .map((s) => s.trim())
    .filter(Boolean);
}

export interface Evidence {
  rule: RuleId;
  sentence: string;
}

export function classify(text: string): Evidence[] {
  const out: Evidence[] = [];
  for (const sentence of splitSentences(text)) {
    for (const r of RULES) {
      if (r.pattern.test(sentence)) out.push({ rule: r.id, sentence });
    }
  }
  return out;
}

export function ruleSet(evidence: Evidence[]): RuleId[] {
  const seen = new Set(evidence.map((e) => e.rule));
  return RULE_IDS.filter((id) => seen.has(id));
}

export function parseModelRules(text: string): RuleId[] {
  const found = new Set<string>();
  for (const m of text.toUpperCase().matchAll(/\bR[1-9]\b/g)) found.add(m[0]);
  return RULE_IDS.filter((id) => found.has(id));
}
