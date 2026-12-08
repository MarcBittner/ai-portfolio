export interface Answer { text: string; tier: string; label: string }
export type Ask = (system: string, user: string, maxTokens?: number) => Promise<Answer>;

export function gatewayAsk(visitor: string, base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (system, user, maxTokens = 60) => {
    const url = base.replace(/\/$/, "") + "/v1/chat/completions";
    const body = JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: maxTokens, temperature: 0 });
    for (let attempt = 0; ; attempt++) {
      const res = await fetch(url, { method: "POST", headers: { "content-type": "application/json", "x-visitor-id": visitor }, body, signal: AbortSignal.timeout(80_000) });
      if (res.status === 429) {
        const e = (await res.json().catch(() => ({}))) as { error?: { retryable?: boolean; retry_after?: number; limit?: string } };
        if (e.error?.retryable && attempt < 4) { await new Promise((r) => setTimeout(r, Math.min(15, e.error?.retry_after ?? 10) * 1000)); continue; }
        throw new Error(e.error?.limit === "busy" ? "the shared model is busy; try again in a minute" : "visitor allowance on the shared free model is used up for now");
      }
      if (!res.ok) throw new Error(`gateway answered ${res.status}`);
      const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
      return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
    }
  };
}
