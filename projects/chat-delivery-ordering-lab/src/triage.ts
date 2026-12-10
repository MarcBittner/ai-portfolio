import type { Check } from "./sim.ts";

export const CAUSES = {
  once: "Send is not idempotent: a retry creates a second message. Key each send on (conversation, sender, client message id).",
  complete: "A dropped live delivery is never repaired. Give messages a per-conversation sequence and have the client fetch after its last gapless number.",
  order: "The screen is sorted by the sender's phone clock. Sort by a sequence number the server assigns.",
  unread: "An older read receipt overwrites a newer one. Store read position as a high-water mark that only moves forward.",
  push: "Push fires for connected or already-read members, and again on redelivery. Check presence, read position and an earlier push before sending.",
} as const;
export type Cause = keyof typeof CAUSES;

export const REPORTS = [
  { text: "I only sent it once but my match says she got it twice.", cause: "once" },
  { text: "His answer shows up above my question, the chat makes no sense.", cause: "order" },
  { text: "I opened the chat on my iPad and my phone still says I have unread messages.", cause: "unread" },
  { text: "She asked me something on the train and I never saw it until she told me.", cause: "complete" },
  { text: "My phone keeps buzzing for a message I already read an hour ago.", cause: "push" },
] as const;

export function rules(text: string): Cause {
  if (/twice|duplicate|two copies|double/i.test(text)) return "once";
  if (/buzz|notif|push|alert/i.test(text)) return "push";
  if (/unread|badge/i.test(text)) return "unread";
  if (/above|order|before|scrambled|jumbled/i.test(text)) return "order";
  return "complete";
}

const SYSTEM =
  "You triage chat bug reports. Reply with exactly one word.\n" +
  "once = a message appears twice\ncomplete = a message never appeared\norder = messages appear in the wrong order\n" +
  "unread = unread count or badge is wrong\npush = unwanted or repeated phone notification";

export function parseCause(reply: string): Cause | null {
  const word = reply.toLowerCase().match(/\b(once|complete|order|unread|push)\b/)?.[1];
  return (word as Cause | undefined) ?? null;
}

export async function classify(text: string, useModel: boolean): Promise<{ cause: Cause; source: string }> {
  const fallback = (why: string) => ({ cause: rules(text), source: `keyword rules (${why})` });
  if (!useModel) return fallback("model switched off");
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!url) return fallback("no model configured");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: text }], max_tokens: 5, temperature: 0 }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 60_000)),
    });
    if (!res.ok) return fallback(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return fallback("model offline");
    const cause = parseCause(String(data.choices?.[0]?.message?.content ?? ""));
    return cause ? { cause, source: `${data.x_tier ?? "model"}: ${data.model ?? "unknown"}` } : fallback("model reply was not usable");
  } catch {
    return fallback("model did not answer");
  }
}

/** The model only names a suspect. Whether the evidence supports it comes from the checks on the last run. */
export function verdict(cause: Cause, checks: Check[]): { supported: boolean; evidence: string; fix: string } {
  const check = checks.find((c) => c.id === cause)!;
  return { supported: !check.ok, evidence: `${check.label}: ${check.detail}`, fix: CAUSES[cause] };
}
