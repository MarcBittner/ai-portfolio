import { clock, type TimelineEvent } from "./analyze";

export interface Answer { text: string; tier: string; label: string }
export type Chat = (system: string, prompt: string, visitor: string) => Promise<Answer>;

export const SYSTEM =
  "You write a flight test debrief note. Use only the facts given. Write at most 3 short sentences. After each claim cite the fact id in square brackets, like [D1]. Say what happened and what to check next. Do not add numbers that are not in the facts.";

export const facts = (events: TimelineEvent[]) => events.map((e) => `[${e.id}] ${clock(e.t)} ${e.text}`).join("\n");

/** A model note is shown only if it cites the divergence, cites nothing unknown, and states no number absent from the facts. */
export function checkNote(note: string, events: TimelineEvent[]): string[] {
  const reasons: string[] = [];
  const ids = new Set(events.map((e) => e.id));
  const cited = [...note.matchAll(/\[([^\]]+)\]/g)].flatMap((m) => m[1].split(/\s*,\s*/));
  if (!cited.includes("D1")) reasons.push("does not cite the divergence [D1]");
  const unknown = cited.filter((c) => !ids.has(c));
  if (unknown.length) reasons.push(`cites facts that do not exist: ${[...new Set(unknown)].join(", ")}`);
  const numbers = (s: string) => s.replace(/\[[^\]]*\]/g, " ").match(/\d+(\.\d+)?/g) ?? [];
  const known = new Set(numbers(facts(events)).map(Number));
  const invented = numbers(note).filter((n) => !known.has(Number(n)));
  if (invented.length) reasons.push(`states numbers that are not in the log: ${[...new Set(invented)].join(", ")}`);
  return reasons;
}

export const gatewayChat: Chat = async (system, user, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error("no model configured");
  const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: 160, temperature: 0 }),
    signal: AbortSignal.timeout(60_000),
  });
  if (!res.ok) throw new Error(res.status === 429 ? "the free model is busy or over its limit" : `the model gateway answered ${res.status}`);
  const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  return { text: d.choices[0].message.content.trim(), tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
};
