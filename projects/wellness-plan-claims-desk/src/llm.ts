import { CATALOG_PROMPT, parseModelCode } from "./classify";
import { BENEFITS } from "./data";
import { Classified, Mapped } from "./types";

export interface ModelAnswer { code: Mapped | null; tier: string; label: string; raw: string }
export const MAX_TOKENS = 20;
export type Ask = (lineText: string) => Promise<ModelAnswer>;

export const SYSTEM = "You map one veterinary invoice line to a wellness plan benefit code. Codes: " + BENEFITS.map((b) => `${b.code}=${b.name}`).join("; ") +
  ". NONE=anything else. Answer with the code only.";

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

/** The model may only propose a catalog code. It never prices, and a proposal is not posted without staff approval. */
export async function resolveUnmapped(lines: Classified[], ask: Ask | undefined): Promise<{ lines: Classified[]; note: string }> {
  if (!ask) return { lines, note: "No model configured: unmapped lines stay for staff." };
  const out: Classified[] = [];
  let tier = "";
  for (const l of lines) {
    if (l.code !== null) { out.push(l); continue; }
    try {
      const a = await ask(l.text);
      tier = a.label || a.tier;
      if (a.code === null) { out.push({ ...l, modelNote: `model said "${a.raw.slice(0, 40)}": not a catalog code, rejected` }); continue; }
      if (l.candidates && l.candidates.length > 1 && !l.candidates.includes(a.code)) {
        out.push({ ...l, modelNote: `model proposed ${a.code}, outside the rule candidates (${l.candidates.join(", ")}): rejected` }); continue;
      }
      out.push({ ...l, code: a.code, source: "model", why: `model proposal (${a.label || a.tier}); needs staff approval`, modelNote: `model: ${a.code}` });
    } catch (e) {
      return { lines: [...out, ...lines.slice(out.length)], note: e instanceof Error ? e.message : String(e) };
    }
  }
  return { lines: out, note: tier ? `Model tier: ${tier}` : "" };
}
