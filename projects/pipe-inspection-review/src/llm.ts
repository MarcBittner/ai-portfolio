export type ModelReply = { text: string; tier: string; label: string };
export type Chat = (system: string, prompt: string, visitor: string) => Promise<ModelReply>;

export function gatewayChat(base = process.env.LLM_GATEWAY_URL ?? ""): Chat {
  return async (system, prompt, visitor) => {
    if (!base) throw new Error("no model gateway configured");
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: 140 }),
      signal: AbortSignal.timeout(60_000),
    });
    if (!res.ok) throw new Error(`model gateway answered HTTP ${res.status}`);
    const body = (await res.json()) as { x_tier?: string; x_label?: string; model?: string; choices: { message: { content: string } }[] };
    if (body.x_tier === "offline") throw new Error("no model was available");
    return { text: body.choices[0].message.content.trim(), tier: body.x_tier ?? "unknown", label: body.x_label ?? body.model ?? "" };
  };
}
