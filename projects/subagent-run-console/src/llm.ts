import { Ask } from "./types";

export function gatewayAsk(visitor: string, base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (system, user, maxTokens) => {
    const res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: maxTokens, temperature: 0 }),
      signal: AbortSignal.timeout(30_000),
    });
    if (res.status === 429) throw new Error("the shared model is busy or the allowance is used up");
    if (!res.ok) throw new Error(`model gateway answered ${res.status}`);
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
    return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
  };
}
