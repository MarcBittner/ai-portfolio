/** Text message wording. A model may write it; code decides whether it can be sent. */
import type { Copy } from "../shared/types.js";

export const STANDARD = "Reminder: your {amount} advance repayment is due {due}. Check the app for details. Reply STOP to opt out.";

const SYSTEM = "Write one SMS reminding a member that a cash advance repayment is due. Use the placeholders {amount} and "
  + "{due} exactly, write no other numbers, include no links, threaten nothing, promise nothing, mention no fees or "
  + "credit score. End with: Reply STOP to opt out. At most 130 characters. Reply with the message only.";

const BANNED = ["late fee", "fee", "penalty", "credit score", "collections", "guarantee", "free", "urgent", "final notice", "immediately",
  "legal", "lawsuit", "sue", "court", "charge"];
const NUMBER_WORD = /\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|percent|dollars?|bucks)\b/i;
// Anything else, an emoji or a curly quote, switches SMS to an encoding that fits 70 characters, not 160.
const ONE_TEXT_CHARS = /^[A-Za-z0-9 .,:;!?'"()&@$%+\-/#*=_{}]*$/;

export type Chat = (url: string, system: string, prompt: string) => Promise<{ text: string; label: string }>;

export const fill = (template: string, cents: number, due: string) =>
  template.replaceAll("{amount}", `$${(cents / 100).toFixed(2)}`).replaceAll("{due}", due);

export function problem(template: string): string {
  if (!template.includes("{amount}")) return "it left out the amount placeholder";
  if (!template.includes("{due}")) return "it left out the due date placeholder";
  if (!/reply stop/i.test(template)) return "it did not say how to reply STOP";
  const own = template.replaceAll("{amount}", "").replaceAll("{due}", "");
  if (/[{}]/.test(own)) return "it used a placeholder that cannot be filled";
  if (/https?:|www\.|[a-z0-9-]\.[a-z]{2,}/i.test(own)) return "it added a link";
  if (/[\d$%]/.test(own) || NUMBER_WORD.test(own)) return "it wrote a number of its own";
  const word = BANNED.find((b) => new RegExp(`\\b${b}s?\\b`, "i").test(own));
  if (word) return `it used "${word}"`;
  if (!ONE_TEXT_CHARS.test(template)) return "it used a character that would split the text in two";
  if (fill(template, 99999, "Wed Sep 30").length > 160) return "it does not fit in one 160 character text";
  if (!/(^|[.!?] +)reply stop to opt out\.?$/i.test(template)) return "it did not end with a clear Reply STOP to opt out";
  return "";
}

export const standardCopy = (checked: string): Copy =>
  ({ template: STANDARD, preview: "", previewFor: "", source: "rules", label: "", checked });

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
  return { text: data.choices[0].message.content, label: String(data.x_label || "").slice(0, 60) };
};

export async function draftCopy(env: Record<string, string | undefined>, chat: Chat = gateway): Promise<Copy> {
  if (!env.LLM_GATEWAY_URL) return standardCopy("No AI model is connected, so the standard wording stays.");
  try {
    const { text: raw, label } = await chat(env.LLM_GATEWAY_URL, SYSTEM, "Product: cash advance. Tone: plain and kind.");
    const text = raw.trim().replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"');
    const why = problem(text);
    if (why) return standardCopy(`The model's draft was rejected because ${why}. The standard wording stays.`);
    return {
      template: text, preview: "", previewFor: "", source: "model", label,
      checked: "Code checked it: no numbers of its own, no links, no blocked words such as fee or legal, ends with STOP, fits one text.",
    };
  } catch {
    return standardCopy("The AI model did not answer, so the standard wording stays.");
  }
}
