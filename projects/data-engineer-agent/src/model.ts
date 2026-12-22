export type ModelReply = { text: string; tier: string; label: string };
export type Model = (system: string, prompt: string, maxTokens: number) => Promise<ModelReply>;

export const redact = (s: string) => s.replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, "[email]").replace(/\bAccount \d+\b/g, "[name]");

export const gatewayModel =
  (base: string): Model =>
  async (system, prompt, maxTokens) => {
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": "data-engineer-agent" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: system },
          { role: "user", content: redact(prompt) },
        ],
        max_tokens: maxTokens,
      }),
      // Every call runs in a background job; a CPU model can need well over a minute.
      signal: AbortSignal.timeout(120_000),
    });
    if (!res.ok) throw new Error(`gateway answered ${res.status}`);
    const d = (await res.json()) as any;
    return { text: String(d.choices?.[0]?.message?.content ?? ""), tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
  };
