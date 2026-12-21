export interface Reply {
  text: string;
  tier: string;
  label: string;
}

export async function chat(system: string, prompt: string, visitor: string, maxTokens: number): Promise<Reply | null> {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) return null;
  try {
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [
          { role: "system", content: system },
          { role: "user", content: prompt },
        ],
        max_tokens: maxTokens,
      }),
      signal: AbortSignal.timeout(60_000),
    });
    if (!res.ok) return null;
    const d = (await res.json()) as any;
    const text = d?.choices?.[0]?.message?.content;
    if (typeof text !== "string" || !text.trim()) return null;
    return { text: text.trim(), tier: String(d.x_tier ?? ""), label: String(d.x_label ?? d.model ?? "model") };
  } catch {
    return null;
  }
}
