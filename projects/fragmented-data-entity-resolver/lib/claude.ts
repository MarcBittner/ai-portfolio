import Anthropic from "@anthropic-ai/sdk";

export const MODEL = "claude-opus-5-5";
export const MODEL_LABEL = "Claude Opus 5.5";
const DAY_CAP = Number(process.env.ASK_DAY_CAP ?? 400);
const VISITOR_HOUR_CAP = 40;

let client: Anthropic | null = null;
let downUntil = 0;
let day = "";
let used = 0;
const seen = new Map<string, number[]>();

export const claudeConfigured = () => !!process.env.ANTHROPIC_API_KEY;

// The page is public and the key is metered: a daily cap, and an hourly cap per visitor and per client address (a visitor id costs nothing to renew).
function allowed(visitor: string, ip: string): boolean {
  const now = Date.now();
  const today = new Date(now).toISOString().slice(0, 10);
  if (today !== day) { day = today; used = 0; seen.clear(); }
  const keys = ip ? [`v:${visitor}`, `ip:${ip}`] : [`v:${visitor}`];
  const recent = keys.map((k) => (seen.get(k) ?? []).filter((t) => now - t < 3600000));
  if (used >= DAY_CAP || recent.some((r) => r.length >= VISITOR_HOUR_CAP)) return false;
  used += 1;
  keys.forEach((k, i) => seen.set(k, [...recent[i], now]));
  return true;
}

export async function claudeJson(system: string, prompt: string, schema: Record<string, unknown>, visitor: string, ip = ""): Promise<Record<string, unknown> | null> {
  if (!claudeConfigured() || Date.now() < downUntil || !allowed(visitor, ip)) return null;
  client ??= new Anthropic({ timeout: 25000, maxRetries: 1 });
  try {
    const r = await client.messages.create({
      model: MODEL,
      max_tokens: 3000,
      system,
      output_config: { effort: "low", format: { type: "json_schema", schema } },
      messages: [{ role: "user", content: prompt }],
    });
    if (r.stop_reason !== "end_turn") return null;
    const text = r.content.flatMap((b) => (b.type === "text" ? [b.text] : [])).join("");
    const v = JSON.parse(text);
    return v && typeof v === "object" && !Array.isArray(v) ? v : null;
  } catch (e) {
    if (e instanceof Anthropic.APIError) {
      console.error("claude", e.status, e.name);
      downUntil = Date.now() + (e.status === 401 || e.status === 400 || e.status === 403 ? 300000 : 10000);
    } else console.error("claude", e instanceof Error ? e.name : "error");
    return null;
  }
}

export const obj = (properties: Record<string, unknown>) => ({ type: "object", properties, required: Object.keys(properties), additionalProperties: false });
export const list = (items: Record<string, unknown>) => ({ type: "array", items });
