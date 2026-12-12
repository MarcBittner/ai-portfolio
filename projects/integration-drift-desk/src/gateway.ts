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
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens, temperature: 0 }),
      signal: AbortSignal.timeout(120_000),
    });
    if (!res.ok) return null;
    const d: any = await res.json();
    return { text: String(d.choices[0].message.content).trim(), tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
  } catch {
    return null;
  }
}
