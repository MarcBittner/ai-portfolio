export class LLMUnavailable extends Error {}

export interface Reply { text: string; tier: string; label: string }

export const configured = (): boolean => Boolean(process.env.LLM_GATEWAY_URL);

export async function chat(system: string, prompt: string, visitor: string, maxTokens = 160): Promise<Reply> {
  const base = (process.env.LLM_GATEWAY_URL ?? "").replace(/\/$/, "");
  if (!base) throw new LLMUnavailable("LLM_GATEWAY_URL is not set");
  let res: Response;
  try {
    for (let attempt = 0; ; attempt++) {
    res = await fetch(base + "/v1/chat/completions", {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor.slice(0, 80) },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens, temperature: 0 }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT ?? 60) * 1000),
    });
    if (res.status === 429 && attempt < 2 && (await res.clone().text()).includes('"busy"')) { await new Promise((r) => setTimeout(r, 6000)); continue; }
    break;
    }
  } catch (e) {
    throw new LLMUnavailable(e instanceof Error && e.name === "TimeoutError" ? "the model did not answer in time" : "gateway unreachable");
  }
  if (res.status === 429) throw new LLMUnavailable("the shared small model is busy or the visitor limit was reached; try again shortly");
  if (!res.ok) throw new LLMUnavailable(`gateway HTTP ${res.status}`);
  const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  const tier = d.x_tier ?? "unknown";
  if (tier === "offline") throw new LLMUnavailable("no model was reachable; the gateway only had canned offline text");
  return { text: d.choices[0].message.content, tier, label: d.x_label ?? "" };
}
