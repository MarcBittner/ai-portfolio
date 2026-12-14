import type { Part } from "./catalog";
import { conflicts, parseSpec } from "./match";

export interface Suggestion { partId: string | null; tier: string; label: string; accepted: boolean; reason: string; reply: string }
export type Chat = (system: string, prompt: string, visitor: string) => Promise<{ text: string; tier: string; label: string }>;

export const gatewayChat: Chat = async (system, prompt, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error("no model configured");
  const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 40, temperature: 0 }),
    signal: AbortSignal.timeout(45_000),
  });
  if (!res.ok) throw new Error(res.status === 429 ? "model is busy or over its free limit" : `model gateway answered ${res.status}`);
  const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
};

const SYSTEM = "You match one line of a fleet repair order parts list to a parts catalog. Reply with the letter of the single best option, or NONE. No other words.";

/** The model only picks from a shortlist; code decides whether the pick survives. */
export async function suggest(text: string, candidates: Part[], chat: Chat, visitor: string): Promise<Suggestion> {
  const none = (reason: string, extra: Partial<Suggestion> = {}): Suggestion =>
    ({ partId: null, tier: "none", label: "", accepted: false, reason, reply: "", ...extra });
  if (!candidates.length) return none("No catalog part is close enough to offer");
  const letters = "ABCDE";
  const prompt = `Repair order line: "${text}"\n${candidates.map((p, i) => `${letters[i]}. ${p.description}`).join("\n")}\nAnswer:`;
  let answer;
  try {
    answer = await chat(SYSTEM, prompt, visitor);
  } catch (e) {
    return none(`No model answer (${(e as Error).message}). Pick by hand.`);
  }
  const meta = { tier: answer.tier, label: answer.label, reply: answer.text.trim().slice(0, 80) };
  if (answer.tier === "offline") return none("Only the offline placeholder answered. Pick by hand.", meta);
  const letter = meta.reply.toUpperCase().match(/^\W*(?:OPTION\s+)?([A-E])(?=\s*(?:[.):,\-]|$))/)?.[1];
  const pick = letter ? candidates[letters.indexOf(letter)] : undefined;
  if (!pick) return none("The model did not pick one of the offered parts", meta);
  const bad = conflicts(parseSpec(text), pick);
  if (bad.length) return none(`Rejected by code: ${pick.mpn} ${bad.join("; ")}`, { ...meta, partId: pick.id });
  return { ...meta, partId: pick.id, accepted: true, reason: `${pick.mpn} passes the fit, size and rating checks. A parts lead still confirms it.` };
}
