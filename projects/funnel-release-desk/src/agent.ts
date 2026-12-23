import { z } from "zod";
import { PRODUCT, lowestPrice, type Goal, type Guardrails, type PageSpec } from "./domain.js";
import { BANNED, checkRelease, passed, type Check } from "./gates.js";
import { traffic } from "./sim.js";

export const Copy = z.object({
  headline: z.string().trim().min(8).max(80),
  subhead: z.string().trim().min(8).max(140),
  bullets: z.array(z.string().trim().min(3).max(90)).length(3),
  cta: z.string().trim().min(2).max(30),
}).strict();
export type Copy = z.infer<typeof Copy>;

export interface Step { tool: string; summary: string }
export interface Run { draft: PageSpec; checks: Check[]; steps: Step[]; source: string }
export type Writer = (goal: Goal, live: PageSpec, visitor: string) => Promise<{ text: string; label: string }>;

export const SYSTEM = `You write landing page copy for ${PRODUCT}, a food supplement. Never say or imply that it cures, treats or heals anything, never mention insomnia or anxiety, never promise results.
Reply with JSON only: {"headline": string up to 80 characters, "subhead": string up to 140 characters, "bullets": [exactly 3 strings up to 90 characters], "cta": string up to 30 characters}. Do not state a price.`;

const BRIEF: Record<Goal, string> = {
  conversion: "The price is being lowered. Write copy that makes trying one jar feel easy.",
  order_value: "Write copy that makes a second jar feel like a sensible add-on.",
  copy: "Write a fresh version of the page with the same offer.",
};

export const scripted: Record<Goal, Copy> = {
  conversion: {
    headline: "Try a calmer evening, 30-day guarantee",
    subhead: "One jar, two gummies after dinner. Send it back if it is not for you.",
    bullets: ["200 mg magnesium glycinate per serving", "No added sugar", "One-time order, never a subscription"],
    cta: "Try one jar",
  },
  order_value: {
    headline: "Make your evening routine last 60 nights",
    subhead: "Start with one jar and add a second for less before you check out.",
    bullets: ["200 mg magnesium glycinate per serving", "No added sugar", "30-day money-back guarantee"],
    cta: "Get my jar",
  },
  copy: {
    headline: "2 gummies, one quieter evening",
    subhead: "Magnesium glycinate with a 30-day money-back guarantee.",
    bullets: ["200 mg magnesium glycinate per serving", "No added sugar", "Made to sit beside your bedtime tea"],
    cta: "Start tonight",
  },
};

export const gatewayWriter: Writer = async (goal, live, visitor) => {
  const res = await fetch(`${process.env.LLM_GATEWAY_URL!.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "funnel-release-desk" },
    body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: `${BRIEF[goal]}\nCurrent headline: ${live.headline}` }], max_tokens: 250 }),
    signal: AbortSignal.timeout(15000),
  });
  const data = (await res.json()) as { x_tier?: string; x_label?: string; choices?: { message: { content: string } }[] };
  if (!res.ok || data.x_tier === "offline" || !data.choices) throw new Error("no model available");
  return { text: data.choices[0].message.content, label: data.x_label || data.x_tier || "language model" };
};

async function writeCopy(goal: Goal, live: PageSpec, visitor: string, write?: Writer): Promise<{ copy: Copy; source: string }> {
  let why = "no model configured";
  if (write) {
    try {
      const { text, label } = await write(goal, live, visitor);
      const parsed = Copy.safeParse(JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1)));
      if (!parsed.success) why = "the model reply did not match the schema";
      else if (BANNED.test(JSON.stringify(parsed.data))) why = "the model reply made a health claim";
      else return { copy: parsed.data, source: label };
    } catch {
      why = "the model did not answer";
    }
  }
  return { copy: scripted[goal], source: `scripted copy, because ${why}` };
}

/**
 * First round: the proposer is told the goal but not the guardrails. With feedback from a failed
 * run it moves the price to the nearest one that passes.
 */
export async function runAgent(goal: Goal, live: PageSpec, g: Guardrails, previous: PageSpec | undefined, visitor: string, write?: Writer): Promise<Run> {
  const steps: Step[] = [];
  const now = traffic(live, 1000);
  steps.push({ tool: "get_funnel", summary: `Read the live page: $${live.price_cents / 100}, upsell $${live.upsell_price_cents / 100}` });
  steps.push({ tool: "get_metrics", summary: `Live converts ${now.conversion_pct}% of visitors, earns ${now.margin_per_visitor_cents} cents margin per visitor` });

  let draft: PageSpec;
  let source: string;
  if (previous) {
    const failed = checkRelease(previous, live, g).filter((c) => !c.ok);
    const floor = lowestPrice(g, live.price_cents);
    const ceiling = Math.floor((live.price_cents * (100 + g.max_price_change_pct)) / 10000) * 100;
    draft = { ...previous, price_cents: Math.min(Math.max(previous.price_cents, floor), Math.max(floor, ceiling)) };
    if (failed.some((c) => c.id === "claims" || c.id === "render")) draft = { ...draft, ...scripted[goal], terms: live.terms };
    source = "revision of the last draft";
    steps.push({ tool: "read_check_failures", summary: failed.map((c) => `${c.name}: ${c.detail}`).join("; ") || "No failures to fix" });
  } else {
    const written = await writeCopy(goal, live, visitor, write);
    source = written.source;
    draft = { ...live, ...written.copy };
    if (goal === "conversion") draft.price_cents = Math.round((live.price_cents * 0.7) / 100) * 100;
    if (goal === "order_value") {
      draft.upsell_price_cents = Math.round(live.upsell_price_cents * 1.14);
      draft.upsell_title = "a second jar, 30 more nights";
    }
  }
  steps.push({ tool: "propose_page", summary: `Proposed “${draft.headline}” at $${draft.price_cents / 100} with a $${(draft.upsell_price_cents / 100).toFixed(2)} upsell (${source})` });
  const checks = checkRelease(draft, live, g);
  steps.push({ tool: "check_release", summary: passed(checks) ? `All ${checks.length} checks passed` : `${checks.filter((c) => !c.ok).length} of ${checks.length} checks failed` });
  return { draft, checks, steps, source };
}
