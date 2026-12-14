import { chat } from "./llm.ts";
import { INDUSTRIES, STATES } from "./data.ts";
import type { Filter } from "./search.ts";
import { filterSchema, validateFilter } from "./validate.ts";

const SENIORITY_WORDS: [RegExp, Filter["seniority"]][] = [
  [/\b(c-?level|cxo|chief|ceo|cto|cro)\b/, ["c-level"]],
  [/\bvps?\b|vice president/, ["vp"]],
  [/\bdirectors?\b/, ["director"]],
  [/\bmanagers?\b|\bheads?\b/, ["manager"]],
  [/\b(leaders?|executives?|senior)\b/, ["director", "vp", "c-level"]],
];
const STATE_NAMES: Record<string, string> = { california: "CA", texas: "TX", "new york": "NY", florida: "FL", washington: "WA", illinois: "IL", massachusetts: "MA", colorado: "CO", georgia: "GA", "north carolina": "NC" };
const STOP = new Set(["find", "show", "me", "all", "the", "in", "at", "of", "and", "who", "with", "a", "an", "from", "people", "contacts", "buyers", "verified", "email", "emails", "valid", "recently", "companies", "company"]);

export function rulesToFilter(q: string): Filter {
  const s = q.toLowerCase();
  const f: Filter = {};
  for (const [re, v] of SENIORITY_WORDS) if (re.test(s)) f.seniority = [...new Set([...(f.seniority ?? []), ...v!])];
  const industry = INDUSTRIES.filter((i) => s.includes(i) || (i === "software" && /\bsaas\b|\btech\b/.test(s)));
  if (industry.length) f.industry = industry;
  const states = new Set<string>();
  for (const [n, a] of Object.entries(STATE_NAMES)) if (s.includes(n)) states.add(a);
  for (const a of STATES) if (new RegExp(`\\b${a.toLowerCase()}\\b`).test(s)) states.add(a);
  if (states.size) f.state = [...states];
  if (/\b(verified|valid)\b/.test(s)) f.email = ["valid"];
  const m = /(?:last|past|within)\s+(\d+)\s+(day|week|month)/.exec(s);
  if (m) f.verifiedWithinDays = Math.min(400, Number(m[1]) * ({ day: 1, week: 7, month: 30 } as const)[m[2] as "day"]);
  if (/\bsmall\b/.test(s)) f.size = ["1-50", "51-200"];
  if (/\benterprise\b|\blarge\b/.test(s)) f.size = ["1000+"];
  const used = new Set<string>(["vp", "vps", "director", "directors", "manager", "managers", "chief", "ceo", "cto", "cro", "head", "heads", "saas", "tech", "small", "enterprise", "large", "leaders", "leader", "executives", "executive", "senior", ...INDUSTRIES, ...Object.keys(STATE_NAMES).flatMap((n) => n.split(" ")), ...STATES.map((a) => a.toLowerCase()), "last", "past", "within", "days", "day", "weeks", "week", "months", "month"]);
  const words = (s.match(/[a-z]+/g) ?? []).filter((w) => !STOP.has(w) && !used.has(w) && !/^\d+$/.test(w));
  if (words.length) f.text = words.slice(0, 4).join(" ");
  return f;
}

export interface Asked {
  filter: Filter;
  by: "model" | "rules";
  label: string;
  note?: string;
}

export async function ask(q: string, visitor: string, matches: (f: Filter) => number = () => 1): Promise<Asked> {
  const rules = rulesToFilter(q);
  const reply = await chat(
    `Turn the request into a JSON object matching this JSON schema. Output JSON only.\n${JSON.stringify(filterSchema)}`,
    q,
    visitor,
    200,
  );
  if (reply) {
    try {
      const v = validateFilter(JSON.parse(reply.text.replace(/^```(?:json)?|```$/g, "").trim()));
      if (v.ok && matches(v.filter) > 0) return { filter: v.filter, by: "model", label: reply.label };
      if (v.ok) return { filter: rules, by: "rules", label: "rule parser", note: "model filter matched no contacts; rules used" };
      return { filter: rules, by: "rules", label: "rule parser", note: `model answer rejected by the schema (${v.error}); rules used` };
    } catch {
      return { filter: rules, by: "rules", label: "rule parser", note: "model answer was not JSON; rules used" };
    }
  }
  return { filter: rules, by: "rules", label: "rule parser", note: "model tier not reachable; rules used" };
}
