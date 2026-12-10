import { chat } from "./llm.ts";
import { CLASSES, premiumCents, STATES, TERMS, validate, type BusinessClass, type QuoteInput, type Term } from "./rating.ts";

const CLASS_WORDS: Record<BusinessClass, RegExp> = {
  contractor: /\b(contractor|handyman|remodel\w*|carpent\w*|plumb\w*|electrician|roofer|painter|drywall)\b/i,
  cleaning: /\b(clean\w*|janitor\w*|maid|housekeep\w*)\b/i,
  consultant: /\b(consult\w*|advis\w*|freelance\w*|designer|bookkeep\w*|marketing)\b/i,
  food_truck: /\b(food truck|catering|caterer|taco truck|coffee cart)\b/i,
};

const CITIES: Record<string, string> = {
  austin: "TX", dallas: "TX", houston: "TX", "san antonio": "TX",
  "los angeles": "CA", "san diego": "CA", "san francisco": "CA", oakland: "CA", sacramento: "CA",
  brooklyn: "NY", queens: "NY", manhattan: "NY", buffalo: "NY",
  miami: "FL", orlando: "FL", tampa: "FL", chicago: "IL", seattle: "WA", spokane: "WA",
  phoenix: "AZ", tucson: "AZ", denver: "CO", boulder: "CO", atlanta: "GA", charlotte: "NC", raleigh: "NC",
  columbus: "OH", cleveland: "OH", honolulu: "HI", anchorage: "AK", "new orleans": "LA",
};

const TERM_WORDS: Record<Term, RegExp> = {
  job: /\b(one job|single job|a job|per job|this job|one-day|one day|an event|a gig)\b/i,
  month: /\b(month|monthly)\b/i,
  year: /\b(for a year|for the year|full year|annual policy|yearly|12 months|twelve months)\b/i,
};

/** Every dollar amount in the text, as whole dollars. "$180k", "180,000 dollars", "1.2 million". */
export function amounts(text: string): number[] {
  const out: number[] = [];
  const re = /(\$\s?)?(\d[\d,]*(?:\.\d+)?)\s*(k|m|thousand|million|dollars)?\b/gi;
  for (const m of text.matchAll(re)) {
    if (!m[1] && !m[3]) continue;
    const n = Number(m[2].replace(/,/g, ""));
    const unit = (m[3] ?? "").toLowerCase();
    const mult = unit === "k" || unit === "thousand" ? 1e3 : unit === "m" || unit === "million" ? 1e6 : 1;
    if (Number.isFinite(n)) out.push(Math.round(n * mult));
  }
  return out;
}

function statesIn(text: string): string[] {
  const found = new Set<string>();
  const lower = text.toLowerCase();
  for (const [code, s] of Object.entries(STATES)) {
    // "LA" usually means Los Angeles, so Louisiana has to be named.
    if (code !== "LA" && new RegExp(`\\b${code}\\b`).test(text)) found.add(code);
    if (new RegExp(`\\b${s.name}\\b`).test(lower)) found.add(code);
  }
  for (const [city, code] of Object.entries(CITIES)) if (new RegExp(`\\b${city}\\b`).test(lower)) found.add(code);
  if (found.has("WA") && /\bwashington,? d\.?c\b/i.test(text)) found.delete("WA");
  return [...found];
}

export type Field<T> = { value: T | null; from: "model" | "rules" | "default" | "missing"; note: string };
export type Reading = { class: Field<BusinessClass>; state: Field<string>; revenue: Field<number>; term: Field<Term> };

export function readByRules(text: string): Reading {
  const cls = CLASSES.find((c) => CLASS_WORDS[c].test(text)) ?? null;
  const states = statesIn(text);
  const money = amounts(text);
  const term = TERMS.find((t) => TERM_WORDS[t].test(text)) ?? null;
  return {
    class: cls ? { value: cls, from: "rules", note: "keyword match" } : { value: null, from: "missing", note: "no business type found" },
    state: states.length === 1 ? { value: states[0], from: "rules", note: "named in the text" } : { value: null, from: "missing", note: states.length ? "more than one state named" : "no state found" },
    revenue: money.length ? { value: Math.max(...money), from: "rules", note: "largest dollar amount in the text" } : { value: null, from: "missing", note: "no revenue found" },
    term: term ? { value: term, from: "rules", note: "named in the text" } : { value: "year", from: "default", note: "term not stated: one year assumed" },
  };
}

function pick(reply: string, name: string): string | undefined {
  return reply.match(new RegExp(`"?${name}"?\\s*:\\s*"?([A-Za-z_ .\\d,$]+?)"?\\s*[,}\\n]`, "i"))?.[1]?.trim();
}

/** Accepts each field the model returned only if the text supports it; otherwise the rules' value stands. */
export function checkModel(text: string, reply: string, rules: Reading): Reading {
  const out: Reading = { ...rules };
  const cls = pick(reply, "class")?.toLowerCase().replace(/ /g, "_") as BusinessClass | undefined;
  if (cls && CLASSES.includes(cls) && CLASS_WORDS[cls].test(text)) out.class = { value: cls, from: "model", note: "checked: a matching word is in the text" };
  else if (cls) out.class = { ...rules.class, note: `model said "${cls}", not supported by the text; ${rules.class.note}` };

  const st = pick(reply, "state")?.toUpperCase();
  if (st && statesIn(text).includes(st)) out.state = { value: st, from: "model", note: "checked: the state or one of its cities is named" };
  else if (st) out.state = { ...rules.state, note: `model said "${st}", not named in the text; ${rules.state.note}` };

  const rev = Number(pick(reply, "revenue")?.replace(/[$,]/g, ""));
  if (Number.isFinite(rev) && amounts(text).includes(Math.round(rev))) out.revenue = { value: Math.round(rev), from: "model", note: "checked: the amount is in the text" };
  else if (pick(reply, "revenue")) out.revenue = { ...rules.revenue, note: `model said ${pick(reply, "revenue")}, not an amount in the text; ${rules.revenue.note}` };

  const term = pick(reply, "term")?.toLowerCase() as Term | undefined;
  if (term && TERMS.includes(term) && (TERM_WORDS[term].test(text) || (term === "year" && rules.term.from === "default")))
    out.term = { value: term, from: "model", note: "checked against the text" };
  else if (term) out.term = { ...rules.term, note: `model said "${term}", not supported; ${rules.term.note}` };
  return out;
}

const SYSTEM =
  'Read a small business insurance request. Reply with only JSON like {"class":"cleaning","state":"TX","revenue":180000,"term":"month"}. ' +
  "class is one of contractor, cleaning, consultant, food_truck. state is a two-letter US code. revenue is annual revenue in dollars. term is job, month or year.";

export async function intake(text: string, useModel: boolean) {
  const rules = readByRules(text);
  let reading = rules;
  let source = "keyword rules (no model)";
  let raw: string | null = null;
  if (useModel) {
    const r = await chat(SYSTEM, text.slice(0, 600), 60);
    if ("error" in r) source = `keyword rules (${r.error})`;
    else {
      raw = r.text.slice(0, 300);
      reading = checkModel(text, r.text, rules);
      source = r.source;
    }
  }
  const missing = Object.entries(reading).filter(([, f]) => f.value === null).map(([k]) => k);
  if (missing.length) return { reading, source, raw, quote: null, decline: `cannot quote yet: missing ${missing.join(", ")}` };
  const input: QuoteInput = {
    business: "Applicant",
    class: reading.class.value!,
    state: reading.state.value!,
    revenue: reading.revenue.value!,
    term: reading.term.value!,
  };
  const why = validate(input);
  if (why) return { reading, source, raw, quote: null, decline: why, input };
  return { reading, source, raw, input, quote: { premium_cents: premiumCents(input) }, decline: null };
}
