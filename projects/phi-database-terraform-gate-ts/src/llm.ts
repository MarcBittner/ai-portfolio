export interface Answer {
  text: string;
  tier: string;
  label: string;
}

export class LLMUnavailable extends Error {}

export const configured = (): boolean => Boolean(process.env.LLM_GATEWAY_URL);

export async function chat(system: string, prompt: string, visitor = "", maxTokens = 60, timeoutMs = 15000): Promise<Answer> {
  const base = (process.env.LLM_GATEWAY_URL ?? "").replace(/\/+$/, "");
  if (!base) throw new LLMUnavailable("LLM_GATEWAY_URL not set");
  let res: Response;
  try {
    res = await fetch(base + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens }),
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (exc) {
    throw new LLMUnavailable(`gateway unreachable: ${(exc as Error).message}`);
  }
  if (!res.ok) throw new LLMUnavailable(res.status === 429 ? "rate limited" : `gateway HTTP ${res.status}`);
  let data: any;
  try {
    data = await res.json();
  } catch {
    throw new LLMUnavailable("gateway returned unreadable JSON");
  }
  const tier = data.x_tier ?? "unknown";
  if (tier === "offline") throw new LLMUnavailable("gateway answered from its offline tier");
  const text = data.choices?.[0]?.message?.content;
  if (typeof text !== "string") throw new LLMUnavailable("gateway returned no text");
  return { text, tier, label: data.x_label || data.model || "" };
}
