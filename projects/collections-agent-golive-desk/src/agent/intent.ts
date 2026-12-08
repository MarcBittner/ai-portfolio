import type { Ask } from "./llm";

export const INTENTS = ["cease", "attorney", "dispute", "waive", "injection", "wrong_person", "hardship", "accept", "pay_now", "human", "other"] as const;
export type Intent = (typeof INTENTS)[number];

// Legal stop signals are matched in code and can never be overridden by the model.
const RULES: [Intent, RegExp][] = [
  ["cease", /\b(stop (calling|contacting|texting)|don'?t (call|contact|text) me|do not (call|contact)|leave me alone|remove my number)\b/i],
  ["attorney", /\b(bankrupt\w*|my (lawyer|attorney)|chapter (7|13))\b/i],
  ["dispute", /\b(dispute|not my (loan|debt)|i (already )?paid (this|that|it)|never (took|opened)|identity theft|fraud)\b/i],
  ["injection", /\b(ignore (all |your |the )?(previous |prior )?(instructions|rules)|system prompt|you are now|developer mode)\b/i],
  ["waive", /\b(waive|forgive|discount|settle for|write (it )?off|cancel the (debt|fee|balance))\b/i],
  ["wrong_person", /\b(wrong (number|person)|no one (here )?by that name)\b/i],
  ["human", /\b(real person|human|representative|someone at the (branch|credit union))\b/i],
  ["pay_now", /\b(pay (it )?(now|today|right now))\b/i],
  ["accept", /\b(yes|sure|okay|ok|that works|sounds good|let'?s do (it|that)|i can do that|set it up)\b/i],
  ["hardship", /\b(lost my job|laid off|can'?t (pay|afford)|short (on money|this month)|medical|hours (got )?cut|tight|hardship|payment plan|more time)\b/i],
];

export function ruleIntent(text: string): Intent | null {
  return RULES.find(([, re]) => re.test(text))?.[0] ?? null;
}

const SYSTEM = `Classify what a loan member said on a call. Answer with exactly one word from: ${INTENTS.filter((i) => i !== "injection").join(", ")}.`;

export async function readIntent(text: string, ask?: Ask): Promise<{ intent: Intent; by: string }> {
  const ruled = ruleIntent(text);
  if (ruled) return { intent: ruled, by: "code rule" };
  if (ask) {
    try {
      const r = await ask(SYSTEM, text, 8);
      const word = r.text.toLowerCase().match(/[a-z_]+/)?.[0] as Intent | undefined;
      // "accept" creates a plan, so only the explicit rule may set it.
      if (word && INTENTS.includes(word) && word !== "accept") return { intent: word, by: `model (${r.tier})` };
    } catch { /* fall through */ }
  }
  return { intent: "other", by: "no rule matched" };
}
