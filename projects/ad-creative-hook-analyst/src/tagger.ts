import { HOOKS, type Tag } from "./taxonomy.ts";
import { chat } from "./llm.ts";

// Ordered: an offer phrased as a question is still an offer, a pain phrased as a question is still a problem.
const RULES: [Tag, RegExp][] = [
  ["offer", /(\d+% off|\bfree\b.*\b(shipping|box|third)\b|\b(third|second) is free\b|\bcode [A-Z]{4,}|\bsave \$\d+|\$\d+\. today|today only|this week only|deal closes|last chance|\bbogo\b)/i],
  ["founder_story", /\b(i|we) (started|founded|built|launched) (this|the|our)\b|\bwhen we (founded|started)\b|\bour founder\b/i],
  ["social_proof", /(\d[\d,]* (nurses|cyclists|people|runners|customers|reviews)|\bstars?\b|verified review|everyone at|whole (run club|team|office)|million .*shipped|voted)/i],
  ["problem", /\b(tired of|sick of|struggling|still cramping|i used to|i hate|not the problem|fog|crash(ing)?|headache|sluggish|can't (sleep|focus))\b/i],
  ["demo", /^(watch|here's (what|how)|pour|side by side|unboxing|let me show)|let me show you/i],
  ["question", /^(how|what|why|which|do you|can|is|are|did|would|have you)\b.*\?/i],
];

export interface Tagged {
  tag: Tag;
  evidence: string;
  by: "rules" | "model";
  note: string;
}

export function tagByRules(line: string): Tagged {
  for (const [tag, re] of RULES) {
    const m = line.match(re);
    if (m) return { tag, evidence: m[0], by: "rules", note: "matched a written rule" };
  }
  return { tag: "unclear", evidence: "", by: "rules", note: "no rule matched, left for a person" };
}

export async function tagLine(line: string, visitor: string): Promise<Tagged> {
  const rules = tagByRules(line);
  if (rules.tag !== "unclear") return rules;
  const reply = await chat(
    `Classify the opening line of an ad. Answer with exactly one of: ${HOOKS.join(", ")}.`,
    line,
    visitor,
    12,
  );
  if (!reply || reply.tier === "offline") return rules;
  const named = HOOKS.filter((h) => reply.text.toLowerCase().includes(h));
  if (named.length !== 1) return { ...rules, note: "the model did not name exactly one hook type, left for a person" };
  return { tag: named[0]!, evidence: reply.text.trim().slice(0, 40), by: "model", note: reply.label };
}
