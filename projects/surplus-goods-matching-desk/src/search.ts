import { CATEGORIES, REGIONS } from "./db.ts";
import type { Lot } from "./compliance.ts";

export type Filter = { category?: string; needs_cold?: boolean; region?: string; expires_within_days?: number };
export type Search = { filter: Filter; source: string };

const SYSTEM =
  "You turn a request about surplus goods into search filters. Reply with only JSON like " +
  '{"category":"dairy","needs_cold":true,"region":"NJ","expires_within_days":10}. Leave out any field the request does not state. ' +
  `category is one of ${CATEGORIES.join(", ")}. region is one of ${REGIONS.join(", ")}.`;

/** Only values from the known lists get through: a model cannot invent a category or region. */
export function validate(raw: unknown): Filter | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as Record<string, unknown>;
  const f: Filter = {};
  if (r.category !== undefined) {
    if (typeof r.category !== "string" || !(CATEGORIES as readonly string[]).includes(r.category)) return null;
    f.category = r.category;
  }
  if (r.region !== undefined) {
    if (typeof r.region !== "string" || !(REGIONS as readonly string[]).includes(r.region.toUpperCase())) return null;
    f.region = r.region.toUpperCase();
  }
  if (typeof r.needs_cold === "boolean") f.needs_cold = r.needs_cold;
  if (r.expires_within_days !== undefined) {
    const d = Number(r.expires_within_days);
    if (!Number.isInteger(d) || d < 1 || d > 3650) return null;
    f.expires_within_days = d;
  }
  return Object.keys(f).length ? f : null;
}

const WORDS: [RegExp, string][] = [
  [/milk|yogurt|dairy|cheese/i, "dairy"],
  [/produce|salad|fruit|veg/i, "produce"],
  [/soap|hygiene|shampoo/i, "hygiene"],
  [/clean|detergent|disinfect/i, "cleaning"],
  [/\bcans?\b|bean|pasta|rice|pantry|dry/i, "pantry"],
];
const PLACES: Record<string, RegExp> = {
  NYC: /\bNYC\b|new york|brooklyn/i,
  NJ: /\bNJ\b|new jersey|newark/i,
  PHL: /\bPHL\b|philadelphia/i,
  BOS: /\bBOS\b|boston/i,
  DC: /\bDC\b|washington/i,
};

export function parseWithRules(text: string): Filter {
  const f: Filter = {};
  for (const [re, v] of WORDS) if (re.test(text)) { f.category = v; break; }
  if (/chill|cold|refrigerat|fridge|frozen/i.test(text)) f.needs_cold = true;
  for (const [r, re] of Object.entries(PLACES)) if (re.test(text)) { f.region = r; break; }
  const days = text.match(/(?:within|next|in)\s+(\d+)\s+days?/i);
  if (days) f.expires_within_days = Number(days[1]);
  else if (/this week|expir(?:es|ing) soon|friday/i.test(text)) f.expires_within_days = 7;
  return f;
}

export async function parseRequest(text: string, useModel = true): Promise<Search> {
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  const rules = (why: string): Search => ({ filter: parseWithRules(text), source: `built-in keyword rules (${why})` });
  if (!useModel) return rules("no model");
  if (!url) return rules("no model configured");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ messages: [{ role: "system", content: SYSTEM }, { role: "user", content: text.slice(0, 300) }], max_tokens: 70, temperature: 0 }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 45_000)),
    });
    if (!res.ok) return rules(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return rules("model offline");
    const body = String(data.choices?.[0]?.message?.content ?? "");
    let parsed: unknown = null;
    try {
      parsed = JSON.parse(body.match(/\{[\s\S]*\}/)?.[0] ?? "");
    } catch {}
    const filter = validate(parsed);
    return filter ? { filter, source: `${data.x_tier ?? "model"}: ${data.model ?? "unknown"}` } : rules("model reply was not usable");
  } catch {
    return rules("model did not answer");
  }
}

export function applyFilter(lots: Lot[], f: Filter, today: string): Lot[] {
  const limit = f.expires_within_days === undefined ? null : Date.parse(today) + f.expires_within_days * 86_400_000;
  return lots.filter(
    (l) =>
      l.remaining > 0 &&
      (!f.category || l.category === f.category) &&
      (f.needs_cold === undefined || l.needs_cold === f.needs_cold) &&
      (!f.region || l.region === f.region) &&
      (limit === null || Date.parse(l.expires) <= limit),
  );
}
