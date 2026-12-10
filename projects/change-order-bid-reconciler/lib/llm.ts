import type { Ask } from "./reader";

export function gateway(): Ask | undefined {
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!url) return undefined;
  return async (system, prompt) => {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: system },
          { role: "user", content: prompt },
        ],
        max_tokens: 40,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 30000)),
    });
    if (!res.ok) throw new Error(`gateway HTTP ${res.status}`);
    const d = await res.json();
    if (d.x_tier === "offline") throw new Error("gateway is on its offline tier");
    const text = d.choices?.[0]?.message?.content;
    if (typeof text !== "string") throw new Error("malformed gateway reply");
    return { text, source: `model ${d.model ?? "unknown"} (${d.x_tier ?? "unknown"} tier)` };
  };
}
