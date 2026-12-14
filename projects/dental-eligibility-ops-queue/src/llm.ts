import { readNoteByRules, validateModelReading, type NoteReading } from "./domain.js";

const SYSTEM = `You read an insurer's dental eligibility note (benefits, limits, referral and prior authorization). Reply with JSON only:
{"referralRequired":bool,"referralQuote":string|null,"priorAuthRequired":bool,"priorAuthQuote":string|null,"visitLimit":number|null,"visitLimitQuote":string|null}
Every quote must be copied word for word from the note.`;

export type ModelRead = {
  source: "model" | "rules";
  label: string;
  reading: NoteReading;
  rejected: string[];
  disagreements: string[];
};

function disagreements(model: NoteReading, rules: NoteReading): string[] {
  const out: string[] = [];
  if (model.referralRequired !== rules.referralRequired) out.push("referral");
  if (model.priorAuthRequired !== rules.priorAuthRequired) out.push("prior authorization");
  if (model.visitLimit !== rules.visitLimit) out.push("visit limit");
  return out;
}

export async function readNote(note: string, visitor: string, fetcher: typeof fetch = fetch): Promise<ModelRead> {
  const rules = readNoteByRules(note);
  const fallback = (label: string): ModelRead => ({ source: "rules", label, reading: rules, rejected: [], disagreements: [] });
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return fallback("No model configured; showing the rules reader");
  try {
    const deadline = AbortSignal.timeout(25_000);
    const call = () =>
      fetcher(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: note }], max_tokens: 160 }),
        signal: deadline,
      });
    let res = await call();
    for (let i = 0; i < 1 && res.status === 429; i++) {
      const err = ((await res.clone().json().catch(() => null)) as { error?: { retryable?: boolean } } | null)?.error;
      if (!err?.retryable) break;
      await new Promise((r) => setTimeout(r, 8000));
      res = await call();
    }
    if (!res.ok) return fallback(`Model unavailable (HTTP ${res.status}); showing the rules reader`);
    const body = (await res.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string };
    const text = body.choices?.[0]?.message?.content ?? "";
    const json = text.match(/\{[\s\S]*\}/)?.[0];
    if (body.x_tier === "offline" || !json) return fallback("Model gave no usable answer; showing the rules reader");
    const { reading, rejected } = validateModelReading(note, JSON.parse(json));
    return { source: "model", label: body.x_label || body.x_tier || "model", reading, rejected, disagreements: disagreements(reading, rules) };
  } catch {
    return fallback("Model did not answer in time; showing the rules reader");
  }
}
