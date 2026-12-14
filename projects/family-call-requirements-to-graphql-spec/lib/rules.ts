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
    name: "Free to families",
    statement: "A call is never billed to the family; its cost is booked to the program.",
    pattern: /free of charge|at no cost|no charge|never (be )?(billed|charged)|program[- ]funded|free (video )?calls?/i,
  },
  {
    id: "R2",
    name: "Approved slot only",
    statement: "A call connects only inside a slot the facility approved.",
    pattern: /approved (call )?(slot|booking|time)|after (the )?(facility|booking|slot) (is )?approv|until (the )?(facility|booking|slot)[^.]*approv/i,
  },
  {
    id: "R3",
    name: "No negative minutes",
    statement: "A family's free-minute balance can never go below zero.",
    pattern: /below zero|negative|overdraw|under zero|run out of minutes/i,
  },
  {
    id: "R4",
    name: "Blocked contacts",
    statement: "A call to a blocked contact is rejected.",
    pattern: /block(ed|list)|restricted contact|no[- ]contact/i,
  },
  {
    id: "R5",
    name: "Slot length",
    statement: "A call cannot run longer than its booked slot.",
    pattern: /(longer|more) than (the )?(booked|scheduled)|exceed (the )?(booked|scheduled|slot)|slot length|maximum (call )?length|cut off (at|when)/i,
  },
  {
    id: "R6",
    name: "Idempotent connect",
    statement: "A retried connect request with the same key must not create a second call.",
    pattern: /idempot|same key|twice|duplicate (call|charge|session)|retr(y|ies)/i,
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
