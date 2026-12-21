import type { Ask } from "./captions";

export function gateway(): Ask | undefined {
  const base = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!base) return undefined;
  return async (system, prompt) => {
    const res = await fetch(`${base}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: system },
          { role: "user", content: prompt },
        ],
        max_tokens: 70,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 30000)),
    });
    if (!res.ok) throw new Error(`gateway HTTP ${res.status}`);
    const data = (await res.json()) as {
      x_tier?: string;
      model?: string;
      choices?: { message?: { content?: unknown } }[];
    };
    if (data.x_tier === "offline") throw new Error("gateway is on its offline tier");
    const text = data.choices?.[0]?.message?.content;
    if (typeof text !== "string") throw new Error("malformed gateway reply");
    return { text, model: data.model ?? "unknown", tier: data.x_tier ?? "unknown" };
  };
}
