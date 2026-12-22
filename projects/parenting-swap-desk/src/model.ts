import { TODAY, label, type Calendar } from "./family.js";
import { REASONS, currentReader, mentions, type Reading } from "./reader.js";

export interface Drafted {
  reading: Reading;
  source: string;
  checked: string;
}

export type Chat = (system: string, prompt: string, visitor: string) => Promise<{ text: string; label: string }>;

const SYSTEM =
  'Read one co-parent\'s message asking to change parenting time. Reply with JSON only: {"give":"YYYY-MM-DD or null","take":"YYYY-MM-DD or null","reason":""}. ' +
  '"give" is the night the writer needs the other parent to cover. "take" is the night the writer offers to have instead. ' +
  `reason is one of: ${REASONS.map(([r]) => r).join(", ")}, or empty. Never invent a date.`;

export const gateway: Chat = async (system, prompt, visitor) => {
  const res = await fetch(`${process.env.LLM_GATEWAY_URL!.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor, "user-agent": "parenting-swap-desk" },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 120 }),
    signal: AbortSignal.timeout(20_000),
  });
  if (!res.ok) throw new Error(`gateway ${res.status}`);
  const data = (await res.json()) as { x_tier?: string; x_label?: string; choices: { message: { content: string } }[] };
  if (data.x_tier === "offline") throw new Error("no model available");
  return { text: data.choices[0].message.content, label: data.x_label || data.x_tier || "language model" };
};

export function problem(raw: string, message: string): { reading?: Reading; why: string } {
  let data: Record<string, unknown>;
  try {
    data = JSON.parse(raw.slice(raw.indexOf("{"), raw.lastIndexOf("}") + 1));
  } catch {
    return { why: "Model answer was not readable" };
  }
  const said = new Set(mentions(message).map((m) => m.date));
  const dates: (string | null)[] = [];
  for (const key of ["give", "take"]) {
    const v = data[key];
    if (v === null || v === "null" || v === "" || v === undefined) dates.push(null);
    else if (typeof v === "string" && said.has(v)) dates.push(v);
    else return { why: "Model named a date the message does not contain" };
  }
  if (dates[0] && dates[0] === dates[1]) return { why: "Model used one date for both nights" };
  const reason = REASONS.map(([r]) => r).find((r) => r === data.reason) ?? "";
  return { reading: { give: dates[0], take: dates[1], reason }, why: "" };
}

export async function draft(message: string, cal: Calendar, visitor = "", chat?: Chat): Promise<Drafted> {
  const call = chat ?? (process.env.LLM_GATEWAY_URL ? gateway : undefined);
  let why = "No model is configured";
  if (call) {
    try {
      const found = [...new Set(mentions(message).map((m) => m.date))];
      const prompt =
        `Today is ${TODAY}. Writer's own nights: ${Object.keys(cal).filter((d) => cal[d] === "dana").join(", ")}.\n` +
        `Dates in the message: ${found.map((d) => `${d} (${label(d)})`).join("; ")}\nMessage: ${message}`;
      const { text, label: source } = await call(SYSTEM, prompt, visitor);
      const checked = problem(text, message);
      if (checked.reading) return { reading: checked.reading, source, checked: "Every date it named is in the message" };
      why = checked.why;
    } catch {
      why = "Model unavailable";
    }
  }
  return { reading: currentReader(message, cal), source: "Built-in reader (no model)", checked: why };
}
