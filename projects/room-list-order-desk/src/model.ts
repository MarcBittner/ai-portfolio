import { Product } from "./catalog";

export interface Suggestion { sku: string | null; tier: string; label: string; accepted: boolean; reason: string; reply: string }
export type Chat = (system: string, prompt: string, visitor: string) => Promise<{ text: string; tier: string; label: string }>;

export const gatewayChat: Chat = async (system, prompt, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error("no model configured");
  const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 12, temperature: 0 }),
    signal: AbortSignal.timeout(45_000),
  });
  if (!res.ok) throw new Error(res.status === 429 ? "model is busy or over its free limit" : `model gateway answered ${res.status}`);
  const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
};

const SYSTEM = "You help a buyer pick one building material. Reply with the letter of the single best option for the room, or NONE. No other words.";

/** The model only picks from the shortlist search produced; a person still has to accept it. */
export async function suggest(room: string, text: string, candidates: Product[], chat: Chat, visitor: string): Promise<Suggestion> {
  const none = (reason: string, extra: Partial<Suggestion> = {}): Suggestion =>
    ({ sku: null, tier: "none", label: "", accepted: false, reason, reply: "", ...extra });
  const letters = "ABCDE";
  const shortlist = candidates.slice(0, 5);
  if (!shortlist.length) return none("Search found nothing to offer");
  const prompt = `Room: ${room}\nRequest: "${text}"\n${shortlist.map((p, i) => `${letters[i]}. ${p.name}`).join("\n")}\nAnswer:`;
  let answer;
  try {
    answer = await chat(SYSTEM, prompt, visitor);
  } catch (e) {
    return none(`No model answer (${(e as Error).message}). Choose by hand.`);
  }
  const meta = { tier: answer.tier, label: answer.label, reply: answer.text.trim().slice(0, 80) };
  if (answer.tier === "offline") return none("Only the offline placeholder answered. Choose by hand.", meta);
  const letter = meta.reply.toUpperCase().match(/^\W*(?:OPTION\s+)?([A-E])(?=\s*(?:[.):,\-]|$))/)?.[1];
  const pick = letter ? shortlist[letters.indexOf(letter)] : undefined;
  if (!pick) return none("The model did not pick one of the offered items", meta);
  return { ...meta, sku: pick.sku, accepted: true, reason: `Model suggests ${pick.name}. You confirm it.` };
}
