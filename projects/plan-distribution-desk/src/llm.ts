export type Reply = { text: string; tier: string; tokens: number | null };
export type Ask = (system: string, prompt: string, visitor: string, maxTokens: number) => Promise<Reply>;

export function gatewayAsk(base = process.env.LLM_GATEWAY_URL): Ask | undefined {
  if (!base) return undefined;
  return async (system, prompt, visitor, maxTokens) => {
    const res = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens, temperature: 0 }),
      signal: AbortSignal.timeout(60_000),
    });
    if (res.status === 429) throw new Error("the model is busy");
    if (!res.ok) throw new Error(`the model service answered ${res.status}`);
    const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string; usage?: { total_tokens?: number } };
    return { text: d.choices[0].message.content.trim(), tier: d.x_label || d.x_tier || "unknown", tokens: d.usage?.total_tokens ?? null };
  };
}
