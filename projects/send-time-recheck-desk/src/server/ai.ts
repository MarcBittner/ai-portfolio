/** Text message wording. A model may write it; code decides whether it can be sent. */
import type { Copy } from "../shared/types.js";

export const STANDARD = "Reminder: your {amount} advance repayment is due {due}. Check the app for details. Reply STOP to opt out.";

const SYSTEM = "Write one SMS reminding a member that a cash advance repayment is due. Use the placeholders {amount} and "
  + "{due} exactly, write no other numbers, include no links, threaten nothing, promise nothing, mention no fees or "
  + "credit score. End with: Reply STOP to opt out. At most 130 characters. Reply with the message only.";

const BANNED = ["late fee", "fee", "penalty", "credit score", "collections", "guarantee", "free", "urgent", "final notice", "immediately"];

export type Chat = (url: string, system: string, prompt: string) => Promise<{ text: string; label: string }>;

export const fill = (template: string, cents: number, due: string) =>
  template.replaceAll("{amount}", `$${(cents / 100).toFixed(2)}`).replaceAll("{due}", due);

export function problem(template: string): string {
  if (!template.includes("{amount}")) return "it left out the amount placeholder";
  if (!template.includes("{due}")) return "it left out the due date placeholder";
  if (!/reply stop/i.test(template)) return "it did not say how to reply STOP";
  const own = template.replaceAll("{amount}", "").replaceAll("{due}", "");
  if (/[{}]/.test(own)) return "it used a placeholder that cannot be filled";
  if (/https?:|www\.|\b[a-z0-9-]+\.(com|co|io|ly|net)\b/i.test(own)) return "it added a link";
  if (/[\d$%]/.test(own)) return "it wrote a number of its own";
  const word = BANNED.find((b) => new RegExp(`\\b${b}s?\\b`, "i").test(own));
  if (word) return `it used "${word}"`;
  if (fill(template, 99999, "Wed Sep 30").length > 160) return "it does not fit in one 160 character text";
  return "";
}

export const standardCopy = (checked: string): Copy =>
  ({ template: STANDARD, preview: "", source: "rules", label: "Standard wording (rule-based)", checked });

const gateway: Chat = async (url, system, prompt) => {
  const res = await fetch(`${url.replace(/\/+$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "user-agent": "send-time-recheck-desk" },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 120 }),
    signal: AbortSignal.timeout(20_000),
  });
  if (!res.ok) throw new Error(`gateway ${res.status}`);
  const data = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  if (data.x_tier === "offline") throw new Error("no model available");
  return { text: data.choices[0].message.content.trim(), label: data.x_label || data.x_tier || "language model" };
};

export async function draftCopy(env: Record<string, string | undefined>, chat: Chat = gateway): Promise<Copy> {
  if (!env.LLM_GATEWAY_URL) return standardCopy("No model is connected, so this is the standard wording.");
  try {
    const { text, label } = await chat(env.LLM_GATEWAY_URL, SYSTEM, "Product: cash advance. Tone: plain and kind.");
    const why = problem(text);
    if (why) return standardCopy(`The model's draft was rejected: ${why}. This is the standard wording.`);
    return {
      template: text, preview: "", source: "model", label,
      checked: "Passed the checks: amount and date filled from live data, STOP line, one text long, no links or banned claims.",
    };
  } catch {
    return standardCopy("The model did not answer, so this is the standard wording.");
  }
}
