export interface Reply { text: string; tier: string; label: string }
export type Chat = (system: string, prompt: string, visitor: string, maxTokens: number) => Promise<Reply>;

export const gatewayChat: Chat = async (system, prompt, visitor, maxTokens) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return { text: "", tier: "offline", label: "No model configured" };
  try {
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens }),
      signal: AbortSignal.timeout(90_000),
    });
    if (res.status === 429) return { text: "", tier: "offline", label: "Model busy or visitor limit reached" };
    if (!res.ok) throw new Error(String(res.status));
    const d: any = await res.json();
    const tier = d.x_tier ?? "unknown";
    return { text: tier === "offline" ? "" : String(d.choices[0].message.content).trim(), tier, label: d.x_label ?? tier };
  } catch {
    return { text: "", tier: "offline", label: "Model unreachable" };
  }
};
