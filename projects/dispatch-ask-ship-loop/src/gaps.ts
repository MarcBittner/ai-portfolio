import { Ask, FACTS, FactKey } from "./types";

const DETECT: Record<FactKey, RegExp> = {
  stakeholder: /\b[A-Z][a-z]+ (from|in|at)\b|\b(lead|manager|ops|customer success|support|finance|retailers?|customers?)\b/i,
  metric: /\b(p\d\d|average|avg|time[- ]to|minutes?|seconds?|latency|cancellations?|deadhead|miles|conversion|load in)\b/i,
  target: /\b(under|below|less than|at least|within)\s+\d+|\d+\s*(%|percent)/i,
  constraint: /\b(never|must|only|no more than|except|quiet hours|without)\b/i,
  deadline: /\b(by (friday|monday|tuesday|wednesday|thursday|next \w+|end of \w+)|this (week|quarter|sprint|friday)|next (sprint|week|quarter)|before (monday|friday|\w+day)|tomorrow|today)\b/i,
};

export function presentFacts(ask: string): FactKey[] {
  return FACTS.filter((f) => DETECT[f].test(ask));
}

export const missingFacts = (ask: string): FactKey[] => {
  const p = new Set(presentFacts(ask));
  return FACTS.filter((f) => !p.has(f));
};

export const TEMPLATES: Record<FactKey, string> = {
  stakeholder: "Who lives with this problem day to day, and can I talk to them this week?",
  metric: "Which single number tells us this got better, and where do we read it today?",
  target: "What value of that number would make you call it fixed?",
  constraint: "What must never happen while we fix this (safety, cost, a rule we cannot bend)?",
  deadline: "What is the date or loop this has to ship by, and what happens if it slips?",
};

export interface Question { fact: FactKey; text: string; source: "model" | "template" }

const SYSTEM = "You are a senior product engineer scoping a request from an ops person. Write exactly one short question per item, in the order given, one per line, each ending with a question mark. No numbering, no preamble.";

export async function questionsFor(ask: string, ai?: Ask): Promise<{ questions: Question[]; missing: FactKey[]; tier?: string; label?: string; note?: string }> {
  const missing = missingFacts(ask);
  const fallback = missing.map((fact): Question => ({ fact, text: TEMPLATES[fact], source: "template" }));
  if (!ai || missing.length === 0) return { questions: fallback, missing };
  try {
    const r = await ai(SYSTEM, `Request: ${ask}\nItems to ask about: ${missing.join(", ")}`, 40 * missing.length + 20);
    const lines = r.text.split("\n").map((l) => l.replace(/^[\s\-*\d.)]+/, "").replace(/\?+$/, "?").trim()).filter((l) => l.endsWith("?") && l.length >= 12 && l.length <= 160);
    const questions = missing.map((fact, i): Question => (lines[i] ? { fact, text: lines[i], source: "model" } : fallback[i]));
    return { questions, missing, tier: r.tier, label: r.label };
  } catch (e) {
    return { questions: fallback, missing, note: e instanceof Error ? e.message : String(e) };
  }
}
