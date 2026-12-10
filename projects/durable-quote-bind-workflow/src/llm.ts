export type Reply = { text: string; source: string } | { error: string };

/** One chat call to an OpenAI-compatible gateway. The caller decides what to do with the text. */
export async function chat(system: string, user: string, maxTokens: number): Promise<Reply> {
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!url) return { error: "no model configured" };
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: system },
          { role: "user", content: user },
        ],
        max_tokens: maxTokens,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 90_000)),
    });
    if (!res.ok) return { error: `model returned HTTP ${res.status}` };
    const data: any = await res.json();
    if (data.x_tier === "offline") return { error: "model offline" };
    const text = String(data.choices?.[0]?.message?.content ?? "").trim();
    if (!text) return { error: "model returned nothing" };
    return { text, source: `${data.x_tier ?? "model"}: ${data.model ?? "unknown"}` };
  } catch {
    return { error: "model did not answer" };
  }
}
