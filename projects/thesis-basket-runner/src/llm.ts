export interface Reply { text: string; tier: string; label: string }
export type Llm = (system: string, prompt: string, maxTokens: number, visitor: string) => Promise<Reply>;

export function gatewayLlm(base: string | undefined, timeoutMs = 60_000, retryMs = 8_000): Llm | null {
  if (!base) return null;
  return async (system, prompt, maxTokens, visitor) => {
    const signal = AbortSignal.timeout(timeoutMs);
    const call = () => fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [{ role: "system", content: system }, { role: "user", content: prompt }],
        max_tokens: maxTokens,
        temperature: 0,
      }),
      signal,
    });
    let res = await call();
    // 429 from the gateway means its CPU queue is full; one retry, inside the same deadline.
    if (res.status === 429) {
      await new Promise((r) => setTimeout(r, retryMs));
      res = await call();
    }
    if (!res.ok) throw new Error(`gateway HTTP ${res.status}`);
    const d: any = await res.json();
    return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? d.model ?? "model" };
  };
}
