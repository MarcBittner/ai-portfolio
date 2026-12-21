export interface Reply {
  text: string;
  tier: string;
  label: string;
  modelUsed: boolean;
}

const SYSTEM =
  "You are a careful engineer answering a question about a legacy codebase. Use only the verified claims given. " +
  "Do not add facts or numbers that are not in the claims. Answer in at most two short sentences.";

const offline = (text: string, label: string): Reply => ({ text, tier: "offline", label, modelUsed: false });

function numbers(text: string): Set<string> {
  return new Set(text.match(/\d+/g) ?? []);
}

export function grounded(reply: string, facts: string): boolean {
  const r = reply.trim();
  if (!r || r.length > 600) return false;
  const allowed = numbers(facts);
  for (const n of numbers(r)) if (!allowed.has(n)) return false;
  return true;
}

export async function narrate(
  question: string,
  claims: string[],
  fallback: string,
  visitor = "",
  maxTokens = 160,
): Promise<Reply> {
  const base = (process.env.LLM_GATEWAY_URL ?? "").replace(/\/+$/, "");
  if (!base) return offline(fallback, "deterministic template (no gateway configured)");
  const facts = claims.join(" | ");
  const prompt = `Question: ${question}\nVerified claims: ${facts}`;
  let text: string;
  let tier: string;
  let label: string;
  try {
    const r = await fetch(`${base}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": visitor },
      body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: prompt }], max_tokens: maxTokens }),
      signal: AbortSignal.timeout(60_000),
    });
    if (!r.ok) {
      return offline(fallback, `deterministic template (${r.status === 429 ? "rate limit reached" : `gateway HTTP ${r.status}`})`);
    }
    const d = (await r.json()) as { choices?: { message?: { content?: string } }[]; x_tier?: string; x_label?: string };
    text = (d.choices?.[0]?.message?.content ?? "").trim();
    tier = d.x_tier ?? "?";
    label = d.x_label ?? "";
  } catch {
    return offline(fallback, "deterministic template (gateway unreachable)");
  }
  text = text.replace(/^#+\s*.*\n+/, "").replaceAll("**", "").trim();
  if (!text || !grounded(text, facts)) {
    return { text: fallback, tier, label: `${label ? label + ": " : ""}reply rejected (stated a fact or number not in the verified claims), template shown`, modelUsed: false };
  }
  if (tier === "fallback" || tier === "offline") label = label || "answered by a small fallback model";
  return { text, tier, label, modelUsed: tier !== "offline" };
}
