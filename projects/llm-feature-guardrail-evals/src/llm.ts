export interface LlmAnswer { text: string; tier: string; label: string }

export type Llm = (system: string, prompt: string, visitor: string) => Promise<LlmAnswer | null>;

export const gatewayLlm: Llm = async (system, prompt, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return null;
  try {
    const r = await fetch(base.replace(/\/$/, "") + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 300 }),
      signal: AbortSignal.timeout(25000),
    });
    if (!r.ok) return null;
    const d: any = await r.json();
    return { text: d.choices[0].message.content, tier: d.x_tier ?? "model", label: d.x_label ?? "" };
  } catch {
    return null;
  }
};
