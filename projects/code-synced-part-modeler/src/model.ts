export interface Answer { text: string; tier: string; label: string }
export type Chat = (system: string, prompt: string, visitor: string) => Promise<Answer>;

export const gatewayChat: Chat = async (system, user, visitor) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error("No model is configured");
  const res = await fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: 80, temperature: 0 }),
    signal: AbortSignal.timeout(60_000),
  }).catch(() => { throw new Error("The free model did not answer in time"); });
  if (!res.ok) throw new Error(res.status === 429 ? "The free model is busy" : `The model gateway answered ${res.status}`);
  const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
};
