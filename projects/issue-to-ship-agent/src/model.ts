export type ModelNote = { tier: string; label: string };

export type Gateway = (system: string, prompt: string) => Promise<{ text: string } & ModelNote>;

export const httpGateway =
  (base: string): Gateway =>
  async (system, prompt) => {
    const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": "issue-to-ship-agent" },
      body: JSON.stringify({
        messages: [
          { role: "system", content: system },
          { role: "user", content: prompt },
        ],
        max_tokens: 90,
      }),
      signal: AbortSignal.timeout(75_000),
    });
    if (!res.ok) throw new Error(`gateway answered ${res.status}`);
    const d = (await res.json()) as any;
    return { text: String(d.choices?.[0]?.message?.content ?? ""), tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
  };

type Prompt = Array<{ role: string; content: string | Array<{ type: string; text?: string }> }>;

const flatten = (prompt: Prompt, role: string) =>
  prompt
    .filter((m) => m.role === role)
    .map((m) => (typeof m.content === "string" ? m.content : m.content.map((p) => p.text ?? "").join("")))
    .join("\n");

/** An AI SDK v2 language model over the gateway, so a Mastra Agent can use it and we keep the tier label. */
export function gatewayModel(gateway: Gateway, onNote: (n: ModelNote) => void) {
  const call = async ({ prompt }: { prompt: Prompt }) => {
    const r = await gateway(flatten(prompt, "system"), flatten(prompt, "user"));
    onNote({ tier: r.tier, label: r.label });
    return r.text;
  };
  const usage = { inputTokens: 0, outputTokens: 0, totalTokens: 0 };
  return {
    specificationVersion: "v2" as const,
    provider: "llm-gateway",
    modelId: "auto",
    supportedUrls: {},
    async doGenerate(options: any) {
      const text = await call(options);
      return { content: [{ type: "text" as const, text }], finishReason: "stop" as const, usage, warnings: [] };
    },
    async doStream(options: any) {
      const text = await call(options);
      return {
        stream: new ReadableStream({
          start(c) {
            c.enqueue({ type: "stream-start", warnings: [] });
            c.enqueue({ type: "text-start", id: "1" });
            c.enqueue({ type: "text-delta", id: "1", delta: text });
            c.enqueue({ type: "text-end", id: "1" });
            c.enqueue({ type: "finish", finishReason: "stop", usage });
            c.close();
          },
        }),
      };
    },
  };
}
