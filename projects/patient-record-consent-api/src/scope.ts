import { FIELDS } from "./data.ts";
import { business } from "./api.ts";

const RULES: [string, RegExp][] = [
  ["demographics", /name|contact|phone|language/i],
  ["insurance_member_id", /insur|member|plan|coverage/i],
  ["allergies", /allerg|reaction/i],
  ["medications", /medic|prescri|drug|dose/i],
  ["immunizations", /vaccin|immuniz|shot/i],
  ["problem_list", /diagnos|condition|problem/i],
  ["lab_results", /\blabs?\b|lab result|a1c|blood test/i],
  ["imaging_reports", /imaging|x-?ray|\bmri\b|\bct\b|scan/i],
  ["visit_notes", /visit notes|clinical notes|chart notes/i],
  ["mental_health_notes", /mental|therap|psych/i],
  ["date_of_birth", /birth|\bdob\b|\bage\b/i],
  ["ssn_last4", /social security|\bssn\b/i],
  ["home_address", /address|where .* live/i],
  ["billing_balance", /balance|bill|owe/i],
];

export function keywordFields(request: string): string[] {
  return RULES.filter(([, re]) => re.test(request)).map(([f]) => f);
}

export function parseFields(reply: string): string[] {
  return Object.keys(FIELDS).filter((f) => new RegExp(`\\b${f}\\b`).test(reply));
}

const SYSTEM =
  "An application asks for a patient's health record data. Check every sentence of the request and list the id of every field it needs, " +
  "including allergies and current medications when it asks to check a prescription. Reply with only ids, comma separated.\n" +
  Object.entries(FIELDS).map(([id, d]) => `${id}: ${d}`).join("\n");

async function askModel(request: string): Promise<{ fields: string[]; source: string }> {
  const rules = (why: string) => ({ fields: keywordFields(request), source: `keyword rules (${why})` });
  const url = process.env.LLM_GATEWAY_URL?.replace(/\/$/, "");
  if (!url) return rules("no model configured");
  try {
    const res = await fetch(`${url}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        messages: [{ role: "system", content: SYSTEM }, { role: "user", content: request }],
        max_tokens: 80,
        temperature: 0,
      }),
      signal: AbortSignal.timeout(Number(process.env.LLM_TIMEOUT_MS ?? 45_000)),
    });
    if (!res.ok) return rules(`model returned HTTP ${res.status}`);
    const data: any = await res.json();
    if (data.x_tier === "offline") return rules("model offline");
    const fields = parseFields(String(data.choices?.[0]?.message?.content ?? ""));
    if (!fields.length) return rules("model reply named no field");
    const label = data.x_tier === "fallback" ? "small fallback model" : "model";
    return { fields, source: `${label}: ${data.model ?? "unknown"}` };
  } catch {
    return rules("model did not answer");
  }
}

// The model only proposes. The business's allow list is applied by code, and the consumer still has to approve.
export async function proposeScope(businessId: string, request: string) {
  const b = business(businessId);
  const { fields, source } = await askModel(request.slice(0, 600));
  return {
    source,
    may_ask_for: fields.filter((f) => b.allowed.includes(f)),
    refused: fields.filter((f) => !b.allowed.includes(f)),
    purpose: b.purpose,
  };
}
