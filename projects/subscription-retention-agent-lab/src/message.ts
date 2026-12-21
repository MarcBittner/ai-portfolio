import type { Subscriber } from "./data.ts";
import { TACTICS, type TacticId } from "./tactics.ts";

export type Message = { text: string; source: string; rejected?: { text: string; reasons: string[] } };

const KEY: Record<TacticId, RegExp> = {
  skip_next: /skip/i,
  slower_cadence: /(slower|less often|schedule)/i,
  free_shipping: /free shipping/i,
  discount_10: /10\s?%/,
  swap_product: /swap/i,
};

export const template = (s: Subscriber, t: TacticId): string =>
  `Hi, your ${s.plan} subscription matters to us. You can now ${TACTICS.find((x) => x.id === t)!.offer}. Manage it any time from your account.`;

export function check(draft: string, s: Subscriber, t: TacticId): string[] {
  const reasons: string[] = [];
  const offer = TACTICS.find((x) => x.id === t)!.offer;
  if (!KEY[t].test(draft)) reasons.push("it does not state the approved offer");
  for (const other of TACTICS.filter((x) => x.id !== t)) if (KEY[other.id].test(draft)) reasons.push(`it promises another offer: ${other.name}`);
  const allowed = new Set((offer.match(/\d+/g) ?? []).map(Number));
  for (const n of new Set((draft.match(/\d+/g) ?? []).map(Number))) if (!allowed.has(n)) reasons.push(`the number ${n} is not part of the offer`);
  if (/churn|risk score|cancel/i.test(draft)) reasons.push("it mentions internal scoring or pushes cancelling");
  if (draft.trim().length < 40) reasons.push("it is too short to be useful");
  return reasons;
}

export const BAD_DRAFT = "Our system says you may cancel soon, so here is 50% off and free shipping, today only!";

export async function writeMessage(s: Subscriber, t: TacticId, mode: "model" | "bad"): Promise<Message> {
  const fallback = (why: string, rejected?: Message["rejected"]): Message => ({ text: template(s, t), source: `written by code (${why})`, rejected });
  if (mode === "bad") return fallback("the planted draft failed the check", { text: BAD_DRAFT, reasons: check(BAD_DRAFT, s, t) });
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!url) return fallback("no model configured");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: "Write two short friendly sentences to a subscriber. State only the offer given. No other offers, no numbers except those in the offer, never mention scores or cancelling." },
          { role: "user", content: `Product: ${s.plan}. Offer: ${TACTICS.find((x) => x.id === t)!.offer}.` },
        ],
        max_tokens: 80,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 60_000)),
    });
    if (!res.ok) return fallback(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    const draft: string = data?.choices?.[0]?.message?.content?.trim() ?? "";
    const bad = check(draft, s, t);
    if (bad.length) return fallback("the model draft failed the check", { text: draft, reasons: bad });
    return { text: draft, source: `written by the model (${data?.model ?? "gateway"}), checked by code` };
  } catch (e) {
    return fallback(`model unavailable: ${(e as Error).name}`);
  }
}
