import { parseModelCode } from "./classify";
import { CODE_INFO, CODES } from "./data";
import { Coded, Mapped } from "./types";

export interface ModelAnswer { code: Mapped | null; tier: string; label: string; raw: string }
export const MAX_TOKENS = 12;
export type Ask = (lineText: string) => Promise<ModelAnswer>;

export const SYSTEM = "You code one line of an autism-therapy session note. Codes: " + CODES.map((c) => `${c}=${CODE_INFO[c].name}`).join("; ") +
  ". NONE=not billable (breaks, driving, paperwork, cancellations). Answer with the code only.";

export function gatewayAsk(visitor: string, base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (lineText) => {
    let res: Response | undefined;
    for (let attempt = 0; attempt < 8; attempt++) {
      res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: lineText }], max_tokens: MAX_TOKENS, temperature: 0 }),
        signal: AbortSignal.timeout(70_000),
      });
      if (res.status !== 429) break;
      const body = (await res.json().catch(() => ({}))) as { error?: { retryable?: boolean } };
      if (!body.error?.retryable) throw new Error("model allowance used up for now; try again later");
      await new Promise((r) => setTimeout(r, Math.min(15, Number(res!.headers.get("retry-after") ?? 10)) * 1000));
    }
    if (!res || res.status === 429) throw new Error("the model lane is busy; try again in a minute");
    if (!res.ok) throw new Error(`gateway answered ${res.status}`);
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
    const raw = d.choices[0].message.content.trim();
    return { code: parseModelCode(raw), tier: d.x_tier ?? "unknown", label: d.x_label ?? "", raw };
  };
}

/** The model may only propose a code. It never counts units, and a proposal is not submitted without staff confirmation. */
export async function resolveUnmapped(segs: Coded[], ask: Ask | undefined): Promise<{ segments: Coded[]; note: string }> {
  if (!ask) return { segments: segs, note: "No model configured: unresolved lines stay for staff." };
  const out: Coded[] = [];
  let tier = "";
  for (const s of segs) {
    if (s.code !== null) { out.push(s); continue; }
    try {
      const a = await ask(s.text);
      tier = a.label || a.tier;
      if (a.code === null) { out.push({ ...s, modelNote: `model said "${a.raw.slice(0, 40)}": not a code, rejected` }); continue; }
      if (s.candidates && s.candidates.length > 1 && !s.candidates.includes(a.code)) {
        out.push({ ...s, modelNote: `model proposed ${a.code}, outside the rule candidates (${s.candidates.join(", ")}): rejected` }); continue;
      }
      out.push({ ...s, code: a.code, source: "model", why: `model proposal (${a.label || a.tier}); needs staff confirmation`, modelNote: `model: ${a.code}` });
    } catch (e) {
      return { segments: [...out, ...segs.slice(out.length)], note: e instanceof Error ? e.message : String(e) };
    }
  }
  return { segments: out, note: tier ? `Model tier: ${tier}` : "" };
}
