import type { Complete } from "./ai";

export function gatewayComplete(url = process.env.LLM_GATEWAY_URL ?? ""): Complete | undefined {
  if (!url) return undefined;
  return async (system, prompt) => {
    const r = await fetch(url.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": "salon-desk" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 60, temperature: 0 }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT ?? 45) * 1000),
    });
    if (!r.ok) throw new Error(r.status === 429 ? "rate limited" : `HTTP ${r.status}`);
    const d = (await r.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; model?: string };
    if (d.x_tier === "offline") throw new Error("gateway offline tier");
    const text = d.choices?.[0]?.message?.content;
    if (!text) throw new Error("malformed gateway reply");
    return { text, tier: d.x_tier ?? "unknown", model: d.model ?? "" };
  };
}
