import type { Complete } from "../shared/guidance";

export function gateway(url = process.env.LLM_GATEWAY_URL ?? ""): Complete | undefined {
  if (!url) return undefined;
  return async (system, prompt) => {
    const r = await fetch(url.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": "shade-storefront" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 160, temperature: 0.2 }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT ?? 12) * 1000),
    });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const d = (await r.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string };
    const text = d.choices?.[0]?.message?.content;
    if (d.x_tier === "offline" || !text) throw new Error("no model answer");
    return text;
  };
}
