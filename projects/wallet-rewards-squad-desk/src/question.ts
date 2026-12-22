// For a failed experiment the model drafts the question to take to research; code checks it is only a question.
import type { Question, Result } from "./desk.js";

export type Chat = (system: string, prompt: string, visitor: string) => Promise<{ text: string; label: string }>;

const SYSTEM = "You are an engineering manager preparing a user research request. Given one failed wallet reward " +
  "experiment, write one open question about user behaviour that research should answer before the next try. " +
  "Ask what people think or do. Do not restate or assume a result. Reply with the question only: one sentence, under 30 words, no numbers.";

export const FALLBACK: Record<string, string> = {
  streak: "What would make someone open the wallet on a fourth week when there is nothing new to claim?",
  referral: "When people see the invite offer on the home screen, what stops them from sending it to a friend?",
};

export function problem(text: string): string {
  if (!text.endsWith("?") || /[.?!\n]./.test(text)) return "Model reply was not a single question";
  if (/\d/.test(text)) return "Model question used a number";
  if (text.split(/\s+/).length > 35) return "Model question was too long";
  return "";
}

export const gateway: Chat = async (system, prompt, visitor) => {
  const res = await fetch(`${process.env.LLM_GATEWAY_URL!.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "wallet-rewards-squad-desk" },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 90 }),
    signal: AbortSignal.timeout(30_000),
  });
  const body = (await res.json()) as { x_tier?: string; x_label?: string; choices?: { message: { content: string } }[] };
  const text = body.choices?.[0]?.message.content.trim();
  if (!res.ok || body.x_tier === "offline" || !text) throw new Error("no model available");
  return { text, label: body.x_label ?? body.x_tier ?? "language model" };
};

export async function question(r: Result, visitor = "", chat?: Chat): Promise<Question> {
  const use = chat ?? (process.env.LLM_GATEWAY_URL ? gateway : undefined);
  let reason = "Model unavailable";
  if (use) {
    try {
      const prompt = `Experiment: ${r.name}\nHypothesis: ${r.hypothesis}\nResult: ${r.call}. ${r.why}`;
      const { text, label } = await use(SYSTEM, prompt, visitor);
      const clean = text.replace(/^["\u201c]|["\u201d]$/g, "").trim();
      reason = problem(clean);
      if (!reason) return { text: clean, source: label, checked: "One question, no invented figures" };
    } catch {
      reason = "Model unavailable";
    }
  }
  return { text: FALLBACK[r.id]!, source: "Written in advance (no model)", checked: reason };
}
