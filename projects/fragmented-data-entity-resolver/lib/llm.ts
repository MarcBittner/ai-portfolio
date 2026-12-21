export interface LlmResult { text: string; tier: string; label: string }

let downUntil = 0;

export function gatewayConfigured(): boolean {
  return !!process.env.LLM_GATEWAY_URL;
}

export async function chat(system: string, prompt: string, visitor: string, maxTokens = 300, timeoutMs = 12000): Promise<LlmResult | null> {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base || Date.now() < downUntil) return null;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens }),
      signal: ctl.signal,
    });
    if (!res.ok) {
      if (res.status !== 429) downUntil = Date.now() + 20000;
      return null;
    }
    const d = await res.json();
    const text = d?.choices?.[0]?.message?.content;
    const tier = String(d?.x_tier ?? "unknown");
    if (typeof text !== "string" || tier === "offline") return null;
    return { text, tier, label: String(d?.x_label ?? tier) };
  } catch {
    downUntil = Date.now() + 20000;
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export function extractJson(text: string): Record<string, unknown> | null {
  const m = text.match(/\{[\s\S]*\}/);
  if (!m) return null;
  try {
    const v = JSON.parse(m[0]);
    return v && typeof v === "object" && !Array.isArray(v) ? v : null;
  } catch {
    return null;
  }
}
