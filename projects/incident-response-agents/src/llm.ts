export interface Answer {
  text: string;
  tier: string;
  label: string;
  tokensIn: number;
  tokensOut: number;
}

export class LLMUnavailable extends Error {}

export const configured = (): boolean => Boolean(process.env.LLM_GATEWAY_URL);

export async function chat(system: string, prompt: string, visitor = "", maxTokens = 60): Promise<Answer> {
  const base = (process.env.LLM_GATEWAY_URL ?? "").replace(/\/+$/, "");
  if (!base) throw new LLMUnavailable("LLM_GATEWAY_URL not set");
  let data: {
    choices?: { message?: { content?: string } }[];
    x_tier?: string;
    x_label?: string;
    model?: string;
    usage?: { prompt_tokens?: number; completion_tokens?: number };
  };
  try {
    const r = await fetch(`${base}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({
        messages: [{ role: "system", content: system }, { role: "user", content: prompt }],
        max_tokens: maxTokens,
      }),
      signal: AbortSignal.timeout(15_000),
    });
    if (!r.ok) throw new LLMUnavailable(r.status === 429 ? "rate limited" : `gateway HTTP ${r.status}`);
    data = (await r.json()) as typeof data;
  } catch (e) {
    if (e instanceof LLMUnavailable) throw e;
    throw new LLMUnavailable(`gateway unreachable: ${(e as Error).message}`);
  }
  const tier = data.x_tier ?? "unknown";
  if (tier === "offline") throw new LLMUnavailable("gateway answered from its offline tier");
  return {
    text: data.choices?.[0]?.message?.content ?? "",
    tier,
    label: data.x_label || data.model || "",
    tokensIn: data.usage?.prompt_tokens ?? 0,
    tokensOut: data.usage?.completion_tokens ?? 0,
  };
}
