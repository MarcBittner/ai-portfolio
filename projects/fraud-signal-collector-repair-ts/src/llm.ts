export interface Reply {
  text: string;
  tier: string;
  label: string;
}

const offline = (text: string, label: string): Reply => ({ text, tier: "offline", label });

export async function chat(system: string, prompt: string, fallback: string, visitor = "", maxTokens = 220): Promise<Reply> {
  const base = (process.env.LLM_GATEWAY_URL ?? "").replace(/\/+$/, "");
  if (!base) return offline(fallback, "deterministic template (no gateway configured)");
  let text: string;
  let tier: string;
  let label: string;
  try {
    const r = await fetch(`${base}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: prompt }], max_tokens: maxTokens }),
      signal: AbortSignal.timeout(60_000),
    });
    if (!r.ok) return offline(fallback, `deterministic template (${r.status === 429 ? "rate limit reached" : `gateway HTTP ${r.status}`})`);
    const d = (await r.json()) as { choices: { message: { content: string } }[]; x_tier?: string; x_label?: string };
    text = d.choices[0].message.content.trim();
    tier = d.x_tier ?? "?";
    label = d.x_label ?? "";
  } catch {
    return offline(fallback, "deterministic template (gateway unreachable)");
  }
  text = text.replace(/^#+\s*.*\n+/, "").replaceAll("**", "").trim();
  const cut = Math.max(text.lastIndexOf(". "), text.lastIndexOf("? "));
  if (text && !".!?".includes(text[text.length - 1]) && cut > 0) text = text.slice(0, cut + 1);
  if (!text || text.length > 1200) return offline(fallback, "deterministic template (model reply rejected)");
  if (tier === "fallback" || tier === "offline") label = label || "answered by a small fallback model";
  return { text, tier, label };
}
