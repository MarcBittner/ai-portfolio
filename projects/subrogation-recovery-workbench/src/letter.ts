import type { ClaimCase } from "./data.ts";
import type { Screen } from "./subro.ts";

export type Draft = { text: string; tier: string; label: string; problems: string[]; rejected?: string[] };

export function promptFor(c: ClaimCase, s: Screen): { system: string; prompt: string } {
  return {
    system: "You write short, firm subrogation demand letters for an insurer. Use only the facts and dollar amounts given. Never invent figures, names or dates. Under 120 words.",
    prompt: `Carrier: ${c.tortCarrier}. Loss date: ${c.lossDate}. What happened: ${c.description} Amount paid: $${c.paid}. Deductible: $${c.deductible}. Amount demanded: $${s.expected}. Ask for payment within 30 days.`,
  };
}

export function offlineDraft(c: ClaimCase, s: Screen): string {
  return `Re: loss of ${c.lossDate}, our file ${c.id}\n\nOur insured's policy paid $${c.paid.toLocaleString("en-US")} for this loss and the insured bore a $${c.deductible.toLocaleString("en-US")} deductible. ${c.description} Based on the evidence we hold, your insured is responsible. We demand reimbursement of $${s.expected.toLocaleString("en-US")} within 30 days.`;
}

const money = /\$\s?(\d[\d,]*(?:\.\d+)?)/g;

export function checkDraft(text: string, c: ClaimCase, s: Screen): string[] {
  const problems: string[] = [];
  const allowed = new Set([c.paid, c.deductible, s.expected, c.paid + c.deductible]);
  for (const m of text.matchAll(money)) {
    const n = Number(m[1]!.replace(/,/g, ""));
    if (!allowed.has(n)) problems.push(`Amount $${m[1]} is not in the case file.`);
  }
  if (!text.includes(`$${s.expected.toLocaleString("en-US")}`) && !text.includes(`$${s.expected}`)) problems.push("The demanded amount is missing.");
  if (!/\b30 days\b/.test(text)) problems.push("No 30-day response deadline.");
  if (/\b(sue|lawsuit|criminal|fraud)\b/i.test(text)) problems.push("Contains a threat or accusation the case file does not support.");
  return [...new Set(problems)];
}

export async function draftLetter(c: ClaimCase, s: Screen, visitor: string, gateway = process.env.LLM_GATEWAY_URL, fetcher: typeof fetch = fetch): Promise<Draft> {
  if (gateway) {
    const { system, prompt } = promptFor(c, s);
    try {
      const r = await fetcher(`${gateway.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 200 }),
        signal: AbortSignal.timeout(45_000),
      });
      if (r.ok) {
        const d = (await r.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
        const text = d.choices[0]!.message.content.trim();
        const problems = checkDraft(text, c, s);
        if (!problems.length) return { text, tier: d.x_tier ?? "model", label: d.x_label ?? "", problems };
        const fixed = offlineDraft(c, s);
        return { text: fixed, tier: "template", label: "The model's draft failed the figure check, so the fixed template is shown instead.", problems: checkDraft(fixed, c, s), rejected: problems };
      }
    } catch {
      /* fall through to the template */
    }
  }
  const text = offlineDraft(c, s);
  return { text, tier: "template", label: "No model answered; this is the fixed template.", problems: checkDraft(text, c, s) };
}
