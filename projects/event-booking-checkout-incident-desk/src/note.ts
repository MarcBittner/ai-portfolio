import type { Platform } from "./platform";

export interface Note {
  text: string;
  source: "model" | "template";
}

export function template(p: Platform): string {
  const h = p.health();
  const { cause, fix } = p.analysis();
  const stuck = h.bookings - h.confirmed;
  if (stuck === 0) return `Booking success is ${h.successPct}%. All ${h.bookings} bookings are confirmed, 0 are stuck and ${h.doubleCharges} were charged twice.`;
  return [
    `Booking success is ${h.successPct}% against a ${h.targetPct}% target.`,
    `${stuck} bookings are stuck, worth $${(h.stuckCents / 100).toLocaleString("en-US", { maximumFractionDigits: 0 })}.`,
    cause ? `Cause: ${cause.label}. It covers ${cause.explains} of ${cause.failures} failures.` : "Cause: not yet found.",
    p.fixApplied() ? "Fix applied; recovery still to run." : fix ? `Next step: ${fix.label.toLowerCase()}.` : "Next step: keep investigating.",
  ].join(" ");
}

/** A model draft is used only if it quotes the success rate and the stuck count, and invents no other percentage. */
export function acceptable(text: string, p: Platform): boolean {
  const h = p.health();
  const percents = [...text.matchAll(/(\d+(?:\.\d+)?)\s?%/g)].map((m) => Number(m[1]));
  return (
    text.length < 800 &&
    text.includes(`${h.successPct}%`) &&
    new RegExp(`(?<![\\d.])${h.bookings - h.confirmed}(?![\\d.%])`).test(text) &&
    percents.every((n) => n === h.successPct || n === h.targetPct)
  );
}

export async function draftNote(p: Platform, url = process.env.LLM_GATEWAY_URL, call: typeof fetch = fetch): Promise<Note> {
  const facts = template(p);
  if (url) {
    try {
      const res = await call(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", authorization: `Bearer ${process.env.LLM_API_KEY ?? "none"}` },
        body: JSON.stringify({
          model: process.env.LLM_MODEL ?? "default",
          messages: [{ role: "user", content: `Rewrite as a short incident update for product and support. Keep every number exactly. Add no facts.\n\n${facts}` }],
        }),
        signal: AbortSignal.timeout(8000),
      });
      const text: unknown = ((await res.json()) as { choices?: { message?: { content?: unknown } }[] }).choices?.[0]?.message?.content;
      if (typeof text === "string" && acceptable(text.trim(), p)) return { text: text.trim(), source: "model" };
    } catch {
      /* fall through to the template */
    }
  }
  return { text: facts, source: "template" };
}
