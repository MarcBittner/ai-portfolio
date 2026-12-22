// A reader turns a free-text message into fields. Code, not the reader, decides what happens next.
export type Fields = Record<string, string | number | boolean>;
export interface Reading {
  fields: Fields;
  confidence: number;
}
export interface Spec {
  fields: Record<string, "string" | "number" | "boolean" | string[]>;
  instruction: string;
  offline(message: string): Reading;
}

export function validate(spec: Spec, raw: unknown): { reading?: Reading; errors: string[] } {
  const o = (raw && typeof raw === "object" ? raw : {}) as Record<string, unknown>;
  const errors: string[] = [];
  const fields: Fields = {};
  for (const [name, type] of Object.entries(spec.fields)) {
    const v = o[name];
    if (Array.isArray(type)) {
      if (typeof v === "string" && type.includes(v)) fields[name] = v;
      else errors.push(`${name} must be one of ${type.join(", ")}`);
    } else if (typeof v === type) fields[name] = v as string | number | boolean;
    else errors.push(`${name} must be a ${type}`);
  }
  const c = o.confidence;
  if (typeof c !== "number" || c < 0 || c > 1) errors.push("confidence must be a number from 0 to 1");
  return errors.length ? { errors } : { reading: { fields, confidence: c as number }, errors };
}

export interface ReadResult {
  reading: Reading;
  reader: string;
  attempts: number;
  notes: string[];
}

export type Chat = (prompt: string) => Promise<{ text: string; label: string }>;

export const gatewayChat: Chat = async (prompt) => {
  const base = process.env.LLM_GATEWAY_URL ?? "https://llm-gateway.demo.tanglement.ai";
  const res = await fetch(`${base}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ model: "auto", max_tokens: 90, temperature: 0, messages: [{ role: "user", content: prompt }] }),
    signal: AbortSignal.timeout(25_000),
  });
  if (!res.ok) throw new Error(`gateway answered ${res.status}`);
  const j = (await res.json()) as { model?: string; x_label?: string; choices?: { message?: { content?: string } }[] };
  return { text: j.choices?.[0]?.message?.content ?? "", label: j.x_label ?? j.model ?? "live model" };
};

export async function read(spec: Spec, message: string, context: string, chat?: Chat): Promise<ReadResult> {
  const notes: string[] = [];
  if (chat) {
    const shape = Object.entries(spec.fields)
      .map(([k, t]) => `"${k}": ${Array.isArray(t) ? t.map((x) => `"${x}"`).join("|") : t}`)
      .join(", ");
    let prompt = `${spec.instruction}\nReply with one JSON object only: {${shape}, "confidence": 0..1}\nProperty notes: ${context}\nMessage: ${message}`;
    for (let attempt = 1; attempt <= 2; attempt++) {
      try {
        const { text, label } = await chat(prompt);
        const json = text.match(/\{[\s\S]*\}/)?.[0];
        const { reading, errors } = validate(spec, json ? JSON.parse(json) : null);
        if (reading) return { reading, reader: label, attempts: attempt, notes };
        notes.push(`attempt ${attempt} rejected: ${errors.join("; ")}`);
        prompt += `\nYour last answer was rejected: ${errors.join("; ")}.`;
      } catch (e) {
        notes.push(`attempt ${attempt} failed: ${e instanceof Error ? e.message : "error"}`);
      }
    }
    notes.push("fell back to the offline reader");
  }
  return { reading: spec.offline(message), reader: "offline reader (keyword rules, not an LLM)", attempts: chat ? 3 : 1, notes };
}
