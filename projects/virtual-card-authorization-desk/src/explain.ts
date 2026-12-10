import { CARDS, REASONS, dollars, type Decision } from "./engine.ts";

export type Explanation = { text: string; source: string };

export function facts(d: Decision) {
  const card = CARDS.find((c) => c.id === d.cardId)!;
  return {
    amount: dollars(d.amountCents),
    merchant: d.merchant,
    card: card.label,
    reason: REASONS[d.reason],
    monthlyLimit: dollars(card.monthlyCents),
    perChargeLimit: dollars(card.perChargeCents),
  };
}

const NEXT: Partial<Record<Decision["reason"], string>> = {
  card_paused: "Unpause the card if you want this charge to go through.",
  wrong_merchant: "If you did not try this purchase, your card did its job. Consider replacing the card number.",
  over_monthly_limit: "Raise the monthly limit if you want to make this purchase.",
  over_charge_limit: "Raise the per-charge limit if you want to make this purchase.",
};

export function template(d: Decision): string {
  const f = facts(d);
  return `We declined ${f.amount} at ${f.merchant}. ${f.reason}. ${NEXT[d.reason] ?? "Please try again."}`;
}

/** A model may only restate the facts: any amount it did not get from us, or a claim of success, is rejected. */
export function check(text: string, d: Decision): string | null {
  const f = facts(d);
  const known = new Set([f.amount, f.monthlyLimit, f.perChargeLimit].flatMap((v) => [v, v.replace(/\.00$/, "")]));
  const stated = text.match(/\$\d+(?:,\d{3})*(?:\.\d+)?/g) ?? [];
  const wrong = stated.find((a) => !known.has(a.replaceAll(",", "")));
  if (wrong) return `it stated an amount we never gave it (${wrong})`;
  if (!/declin|block|not (?:go|been|approve|process|complete)|did not|didn't|couldn't|could not|unable|stopped|refused/i.test(text))
    return "it did not say the charge was declined";
  if (text.length > 400) return "it was too long";
  return null;
}

export async function explain(d: Decision, useModel: boolean): Promise<Explanation> {
  const fallback = (why: string) => ({ text: template(d), source: `written by code (${why})` });
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!useModel) return fallback("model not requested");
  if (!url) return fallback("no model configured");
  const f = facts(d);
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: "You tell a cardholder why a card charge was declined. Two short, plain sentences. Use only the facts given. No apology, no greeting." },
          { role: "user", content: `Charge: ${f.amount} at ${f.merchant}\nCard: ${f.card}\nDeclined because: ${f.reason}` },
        ],
        max_tokens: 60,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 45_000)),
    });
    if (!res.ok) return fallback(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return fallback("model offline");
    const text = String(data.choices?.[0]?.message?.content ?? "").trim();
    if (!text) return fallback("model reply was empty");
    const problem = check(text, d);
    if (problem) return fallback(`model draft rejected: ${problem}`);
    return { text, source: `${data.x_tier === "fallback" ? "small fallback model" : "model"}: ${data.model ?? "unknown"}, checked by code` };
  } catch {
    return fallback("model did not answer");
  }
}
