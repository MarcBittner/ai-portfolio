import type { Benefits, Category } from "./x12.js";

/** What gets written into the practice management system. */
export type Breakdown = {
  active: boolean | null;
  annualMax: number | null;
  annualRemaining: number | null;
  deductible: number | null;
  deductibleRemaining: number | null;
  preventivePct: number | null;
  basicPct: number | null;
  majorPct: number | null;
  preventivePerYear: number | null;
};

export const FIELDS: (keyof Breakdown)[] = ["active", "annualMax", "annualRemaining", "deductible", "deductibleRemaining", "preventivePct", "basicPct", "majorPct", "preventivePerYear"];

export function toBreakdown(b: Benefits): Breakdown {
  return {
    active: b.active?.value ?? null,
    annualMax: b.annualMax?.value ?? null,
    annualRemaining: b.annualRemaining?.value ?? null,
    deductible: b.deductible?.value ?? null,
    deductibleRemaining: b.deductibleRemaining?.value ?? null,
    preventivePct: b.planPays.preventive?.value ?? null,
    basicPct: b.planPays.basic?.value ?? null,
    majorPct: b.planPays.major?.value ?? null,
    preventivePerYear: b.visitsPerYear.preventive?.value ?? null,
  };
}

export type Problem = { rule: string; detail: string; source: "payer data" | "our mapping" | "needs a person" };

const PCT: Record<Category, keyof Breakdown> = { preventive: "preventivePct", basic: "basicPct", major: "majorPct" };

/** Every check a draft must pass before it may be written. Runs on whatever the planner or model proposed. */
export function guard(draft: Breakdown, parsed: Benefits, category: Category): Problem[] {
  const problems: Problem[] = [];
  const truth = toBreakdown(parsed);
  for (const f of FIELDS) {
    if (draft[f] !== truth[f]) problems.push({ rule: "grounded-in-271", detail: `${f}: draft says ${draft[f]}, the 271 segments say ${truth[f]}`, source: "our mapping" });
  }
  if (parsed.active === null) problems.push({ rule: "coverage-status", detail: "The response does not say whether coverage is active", source: "payer data" });
  if (parsed.active?.value === false) problems.push({ rule: "coverage-status", detail: "Coverage is terminated; the patient needs new insurance before treatment", source: "needs a person" });
  if (parsed.active?.value) {
    if (truth[PCT[category]] === null) problems.push({ rule: "required-field", detail: `No coinsurance returned for ${category} services`, source: "payer data" });
    if (truth.annualRemaining === null) problems.push({ rule: "required-field", detail: "No remaining annual maximum returned", source: "payer data" });
  }
  if (truth.annualMax !== null && truth.annualRemaining !== null && truth.annualRemaining > truth.annualMax) {
    problems.push({ rule: "internal-consistency", detail: `Remaining $${truth.annualRemaining} is more than the annual maximum $${truth.annualMax}`, source: "payer data" });
  }
  return problems;
}

export type Restriction = { kind: "waiting-period" | "missing-tooth" | "prior-authorization" | "other"; quote: string; affects: Category[] };

/** Free-text MSG segments carry conditions no EB field holds. */
export function readRestrictionsByRules(messages: string[]): Restriction[] {
  return messages.map((quote) => {
    if (/waiting period/i.test(quote)) return { kind: "waiting-period", quote, affects: ["major"] };
    if (/missing tooth/i.test(quote)) return { kind: "missing-tooth", quote, affects: ["major"] };
    if (/prior auth|pre-?auth|predetermination/i.test(quote)) return { kind: "prior-authorization", quote, affects: ["major"] };
    return { kind: "other", quote, affects: [] };
  });
}

const KINDS = ["waiting-period", "missing-tooth", "prior-authorization", "other"] as const;

/** A model reading only counts when its quote is word for word in a payer message. */
export function validateRestrictions(messages: string[], reply: unknown): { accepted: Restriction[]; rejected: string[] } {
  const accepted: Restriction[] = [];
  const rejected: string[] = [];
  const list = (reply as { restrictions?: unknown })?.restrictions;
  for (const item of Array.isArray(list) ? list.slice(0, 8) : []) {
    const { kind, quote } = item as { kind?: string; quote?: string };
    const k = KINDS.find((x) => x === kind);
    if (!k || typeof quote !== "string" || quote.length < 8 || !messages.some((m) => m.includes(quote))) {
      rejected.push(String(quote ?? kind ?? "empty"));
      continue;
    }
    accepted.push({ kind: k, quote, affects: k === "other" ? [] : ["major"] });
  }
  return { accepted, rejected };
}
