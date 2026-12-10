import type { Chat } from "./model";

export const gatewayChat: Chat = async (system, user, visitor, maxTokens) => {
  const base = process.env.LLM_GATEWAY_URL;
  if (!base) throw new Error("no model configured");
  const call = () => fetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-visitor-id": visitor },
    body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: user }], max_tokens: maxTokens, temperature: 0 }),
    signal: AbortSignal.timeout(90_000),
  });
  let res = await call();
  // The shared model answers 429 when its queue is full; the same status without "retryable" is a visitor quota.
  for (let i = 0; i < 2 && res.status === 429 && ((await res.clone().json().catch(() => ({}))) as { retryable?: boolean }).retryable; i++) {
    await new Promise((r) => setTimeout(r, 10_000));
    res = await call();
  }
  if (!res.ok) throw new Error(res.status === 429 ? "model is busy or over its free limit" : `model gateway answered ${res.status}`);
  const d = (await res.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
  if (d.x_tier === "offline") throw new Error("only the offline placeholder answered");
  return { text: d.choices[0].message.content, tier: d.x_tier ?? "unknown", label: d.x_label ?? "" };
};
