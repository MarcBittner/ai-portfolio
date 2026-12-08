import { Ask } from "./types";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export function gatewayAsk(visitor: string, base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (system, user, maxTokens = 60) => {
    for (let attempt = 0; ; attempt++) {
      const res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: maxTokens, temperature: 0 }),
        signal: AbortSignal.timeout(40_000),
      });
      if (res.status === 429) {
        const body = (await res.json().catch(() => ({}))) as { error?: { retryable?: boolean; retry_after?: number } };
        if (body.error?.retryable && attempt < 1) { await sleep(Math.min(10, body.error.retry_after ?? 10) * 1000); continue; }
        throw new Error(body.error?.retryable ? "the shared model is busy; code-only result shown" : "model allowance used up for now; code-only result shown");
      }
      if (!res.ok) throw new Error(`gateway answered ${res.status}`);
      const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
      return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
    }
  };
}
