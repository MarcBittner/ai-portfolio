// The note back to the product team. A model may word it; code checks how each finding is filed.
export type Kind = "One-off fix" | "Reusable node improvement" | "Product feature";
const KINDS: Kind[] = ["One-off fix", "Reusable node improvement", "Product feature"];
export type Finding = { order: string; kind: Kind; what: string; why: string };

export function findings(): Finding[] {
  return [
    { order: "SO-1002", kind: "Reusable node improvement", what: "Create-if-absent: look up the order before retrying",
      why: "The ERP has no idempotency header, so other customers of this connector need the lookup too." },
    { order: "SO-1003", kind: "Product feature", what: "Atomic idempotency claim shared by all executions",
      why: "Other webhook workflows need it too, and data saved at the end of an execution cannot act as a lock." },
    { order: "SO-1004", kind: "Reusable node improvement", what: "Retry that waits as long as Retry-After asks",
      why: "Back-to-back tries fail against a rate-limited API." },
    { order: "SO-1005", kind: "One-off fix", what: "Fill in the missing customer tax ID",
      why: "Bad data at this customer. The error queue already handles it." },
  ];
}

export function template(list: Finding[]): string {
  return ["Product note: order to invoice workflow", "",
    ...list.map((f) => `- ${f.order}, ${f.kind}: ${f.what}. ${f.why}`)].join("\n");
}

export function problem(text: string, list: Finding[]): string {
  const lines = text.split("\n");
  for (const f of list) {
    const mine = lines.filter((l) => l.includes(f.order));
    if (!mine.length) return `left out ${f.order}`;
    const filed = KINDS.filter((k) => mine.some((l) => l.toLowerCase().includes(k.toLowerCase())));
    if (filed.length !== 1 || filed[0] !== f.kind) return `filed ${f.order} as something other than "${f.kind}"`;
  }
  const unknown = (text.match(/SO-\d+/g) ?? []).find((id) => !list.some((f) => f.order === id));
  if (unknown) return `named ${unknown}, which is not a finding`;
  const figure = text.replace(/SO-\d+/g, "").match(/\$?\s?\d[\d,.]*/);
  if (figure) return `quoted a number (${figure[0].trim()}) that the findings do not contain`;
  return "";
}

export type Chat = (system: string, prompt: string) => Promise<{ text: string; label: string }>;

const SYSTEM =
  "You write a short note from a deployment engineer to a product team. Write one line per finding, " +
  "each starting with '- ', containing the order ID and the class exactly as given. " +
  "Add no other findings, order IDs, numbers or facts. Under 150 words.";

export function gatewayChat(base: string): Chat {
  return async (system, prompt) => {
    const root = base.replace(/\/+$/, "").replace(/\/v1$/, "");
    const res = await fetch(`${root}/v1/chat/completions`, {
      method: "POST", signal: AbortSignal.timeout(10_000),
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }],
        max_tokens: 400 }),
    });
    const data: any = await res.json();
    if (!res.ok || data.x_tier === "offline") throw new Error("no model available");
    return { text: String(data.choices[0].message.content).trim(), label: data.x_label || data.model || "language model" };
  };
}

export async function writeNote(chat: Chat | null) {
  const list = findings();
  const fallback = (reason: string) => ({ text: template(list), source: "Rule-based template", reason });
  if (!chat) return fallback("No model is configured");
  try {
    const { text, label } = await chat(SYSTEM, list.map((f) => `${f.order} | ${f.kind} | ${f.what} | ${f.why}`).join("\n"));
    const wrong = problem(text, list);
    return wrong
      ? fallback(`Model draft rejected: it ${wrong}`)
      : { text, source: label, reason: "Checked: every finding present and filed under the right class" };
  } catch {
    return fallback("The model was unavailable");
  }
}
