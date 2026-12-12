export type Reply = { text: string; tier: string; label: string };
export type Chat = (system: string, prompt: string, visitor: string, maxTokens: number) => Promise<Reply>;

export const gatewayChat: Chat = async (system, prompt, visitor, maxTokens) => {
  const url = process.env.LLM_GATEWAY_URL;
  if (!url) return { text: "", tier: "off", label: "No model configured; built-in rules answered instead." };
  try {
    const call = () =>
      fetch(`${url.replace(/\/$/, "")}/v1/chat/completions`, {
        method: "POST",
        headers: { "content-type": "application/json", "x-visitor-id": visitor },
        body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens, temperature: 0 }),
        signal: AbortSignal.timeout(110_000),
      });
    let res = await call();
    // A full model queue answers 429 with retryable: true; a spent visitor allowance does not.
    for (let i = 0; i < 3 && res.status === 429; i++) {
      const body: any = await res.clone().json().catch(() => null);
      if (!(body?.retryable ?? body?.error?.retryable)) break;
      await new Promise((r) => setTimeout(r, Math.min(Number(res.headers.get("retry-after")) || 10, 15) * 1000));
      res = await call();
    }
    if (!res.ok) return { text: "", tier: "unavailable", label: `Model unavailable (HTTP ${res.status}); built-in rules answered instead.` };
    const d: any = await res.json();
    const tier = String(d.x_tier ?? "model");
    return { text: tier === "offline" ? "" : String(d.choices?.[0]?.message?.content ?? ""), tier, label: String(d.x_label ?? d.model ?? tier) };
  } catch {
    return { text: "", tier: "unavailable", label: "Model did not answer in time; built-in rules answered instead." };
  }
};

const numbers = (text: string) => new Set((text.replace(/,/g, "").match(/\d+(?:\.\d+)?/g) ?? []).map(Number));

export const grounded = (reply: string, facts: string): boolean => {
  if (!reply.trim() || reply.length > 700) return false;
  const allowed = numbers(facts);
  return [...numbers(reply)].every((n) => allowed.has(n));
};
