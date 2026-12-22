import type { Alert, Blocked, Fact, Field, Proposal } from "./types.js";

const LEXICON: [Field, string, RegExp][] = [
  ["type", "crash", /\b(crash(ed)?|accident|collision|rear[- ]?ended|rolled over)\b/i],
  ["type", "fire", /\b(fire|flames|smoke)\b/i],
  ["type", "fall", /\b(fell|fallen|fall)\b/i],
  ["type", "gas", /\b(gas smell|smells? (like |of )?gas|carbon monoxide)\b/i],
  ["type", "medical", /\b(chest pains?|not breathing|seizure|collapsed|passed out)\b/i],
  ["type", "threat", /\b(break(ing)? in|broke in|gun|knife|threatening)\b/i],
  ["hazard", "fire", /\b(fire|flames)\b/i],
  ["hazard", "smoke", /\bsmoke\b/i],
  ["hazard", "fuel leak", /\b(leaking (fuel|gas|petrol)|fuel (is )?leak(ing)?)\b/i],
  ["hazard", "gas", /\b(gas smell|smells? (like |of )?gas)\b/i],
  ["hazard", "weapon", /\b(gun|knife)\b/i],
  ["injury", "not breathing", /\bnot breathing\b/i],
  ["injury", "unconscious", /\b(unconscious|passed out|not respond(ing|ed)|wont wake|won't wake)\b/i],
  ["injury", "bleeding", /\bbleeding\b/i],
  ["injury", "chest pain", /\bchest pains?\b/i],
  ["injury", "hurt", /\b(hurt|injured|trapped|cant move|can't move)\b/i],
  ["access", "entry note", /\b((gate|door|entry) code \w+|(back|side|rear) (door|gate)[^.,;]*|\d+(st|nd|rd|th) floor|apt \w+)/i],
];

const NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];
const PEOPLE = /\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten) (people|persons|kids|children|adults|of us|passengers)\b/i;

export const toNumber = (s: string): number => {
  const i = NUMBER_WORDS.indexOf(s.toLowerCase());
  return i >= 0 ? i : Number(s);
};

export function negated(note: string, quote: string): boolean {
  const lower = note.toLowerCase();
  const at = lower.indexOf(quote.toLowerCase());
  if (at < 0) return false;
  const clause = lower.slice(0, at).split(/[.,;!?]/).pop() ?? "";
  const lead = `${clause.split(/\s+/).filter(Boolean).slice(-3).join(" ")} `;
  return /\b(no|not|nobody|without|isnt|isn't|none)\b/.test(lead);
}

const denies = (quote: string, value: string): boolean =>
  new RegExp(`\\b(no|not|nobody|without)\\s+(\\w+\\s+)?${value.replace(/[^a-z ]/gi, "")}\\b`, "i").test(quote);

export function readWithRules(alert: Alert): Fact[] {
  const facts: Fact[] = [];
  const add = (field: Field, value: string, quote: string) => {
    if (!negated(alert.note, quote)) facts.push({ field, value, quote, alertId: alert.id, by: "rules" });
  };
  for (const [field, value, pattern] of LEXICON) {
    if (field === "access") {
      for (const m of alert.note.matchAll(new RegExp(pattern.source, "gi"))) add(field, m[0], m[0]);
      continue;
    }
    const hit = alert.note.match(pattern);
    if (hit) add(field, value, hit[0]);
  }
  const people = alert.note.match(PEOPLE);
  if (people) add("people", String(toNumber(people[1]!)), people[0]);
  return facts;
}

export function deviceFacts(alert: Alert): Fact[] {
  return Object.entries(alert.device).map(([field, value]) => ({
    field: field as Field,
    value,
    quote: `${alert.source} data: ${field} = ${value}`,
    alertId: alert.id,
    by: "device" as const,
  }));
}

const ALLOWED: Record<Field, string[] | null> = {
  type: ["crash", "fire", "fall", "gas", "medical", "threat"],
  hazard: ["fire", "smoke", "fuel leak", "gas", "weapon"],
  injury: ["not breathing", "unconscious", "bleeding", "chest pain", "hurt"],
  people: null,
  access: null,
};

export function checkProposals(alerts: Alert[], proposals: Proposal[]): { facts: Fact[]; blocked: Blocked[] } {
  const facts: Fact[] = [];
  const blocked: Blocked[] = [];
  for (const p of proposals) {
    const quote = p.quote.trim().replace(/[.,;!?]+$/, "");
    const holds = (a: Alert) => a.note.toLowerCase().includes(quote.toLowerCase());
    const source = alerts.find((a) => a.id === p.alertId && holds(a)) ?? alerts.find(holds);
    const note = source?.note ?? "";
    const alertId = source?.id ?? p.alertId;
    const field = p.field as Field;
    let reason = "";
    if (!(field in ALLOWED)) reason = "not a field the brief has";
    else if (quote.length < 3 || !source) reason = "the quoted words are not in the message";
    else if (negated(note, quote) || denies(quote, p.value)) reason = "the message says the opposite";
    else if (ALLOWED[field] && !ALLOWED[field]!.includes(p.value)) reason = "value is not on the dispatch list";
    else if (field === "people" && !quote.split(/\W+/).some((w) => w !== "" && toNumber(w) === Number(p.value))) reason = "that number is not in the quoted words";
    const value = field === "access" ? quote : p.value;
    const seen = (list: { field: string; value: string; quote: string }[]) => list.some((o) => o.field === field && o.value === value && o.quote === quote);
    if (reason) {
      if (!seen(blocked)) blocked.push({ ...p, value, quote, alertId, reason });
    } else if (!seen(facts)) facts.push({ field, value, quote, alertId, by: "model" });
  }
  return { facts, blocked };
}
