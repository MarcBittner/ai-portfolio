import { CITIES, SECTORS, STAGE_LABEL, type Sector, type Stage } from "./universe";

export type Field = "sector" | "stage" | "hq" | "hiring";
export interface Criterion { field: Field; value: string; label: string }

const SECTOR_WORDS: [Sector, RegExp][] = [
  ["cybersecurity", /cyber ?security|infosec|\bsecurity\b/],
  ["healthtech", /health ?tech|healthcare|\bhealth\b|clinical/],
  ["fintech", /fintech|financial|payments?/],
  ["climate", /climate|cleantech|clean energy|carbon/],
  ["logistics", /logistics|freight|supply chain/],
  ["devtools", /dev ?tools|developer tools|\bdevelopers?\b/],
];
const STAGE_WORDS: [Stage, RegExp][] = [
  ["pre_seed", /pre-?seed/],
  ["series_a", /series a\b/],
  ["series_b", /series b\b/],
  ["series_c", /series c\b/],
  ["seed", /\bseed\b/],
];

export const label = (field: Field, value: string): string =>
  field === "sector" ? `sector: ${value}` : field === "stage" ? `latest round: ${STAGE_LABEL[value as Stage]}` : field === "hq" ? `HQ: ${value}` : "hiring now";

export function parseRules(query: string): Criterion[] {
  const q = query.toLowerCase();
  const out: Criterion[] = [];
  for (const [s, re] of SECTOR_WORDS) if (re.test(q)) { out.push({ field: "sector", value: s, label: label("sector", s) }); break; }
  for (const [s, re] of STAGE_WORDS) if (re.test(q)) { out.push({ field: "stage", value: s, label: label("stage", s) }); break; }
  const city = CITIES.find((c) => new RegExp(`\\b(?:in|based in|headquartered in)\\s+${c.toLowerCase()}\\b`).test(q)) ?? (/\b(?:in|based in)\s+nyc\b/.test(q) ? "New York" : null);
  if (city) out.push({ field: "hq", value: city, label: label("hq", city) });
  if (/\bhiring\b|open roles/.test(q)) out.push({ field: "hiring", value: "yes", label: label("hiring", "yes") });
  return out;
}

export interface Verified { accepted: Criterion[]; rejected: { raw: unknown; reason: string }[] }

export function verifyProposal(raw: unknown): Verified {
  const accepted: Criterion[] = [];
  const rejected: Verified["rejected"] = [];
  const list = Array.isArray(raw) ? raw : [];
  if (!Array.isArray(raw)) rejected.push({ raw, reason: "proposal is not a list" });
  for (const item of list.slice(0, 6)) {
    const o = item as { field?: unknown; value?: unknown };
    const field = o?.field, value = o?.value;
    if (typeof field !== "string" || typeof value !== "string") { rejected.push({ raw: item, reason: "missing field or value" }); continue; }
    const ok =
      (field === "sector" && (SECTORS as string[]).includes(value)) ||
      (field === "stage" && value in STAGE_LABEL) ||
      (field === "hq" && CITIES.includes(value)) ||
      (field === "hiring" && value === "yes");
    if (!ok) { rejected.push({ raw: item, reason: `${field}=${value} is not a value the sources can verify` }); continue; }
    if (accepted.some((a) => a.field === field)) { rejected.push({ raw: item, reason: `duplicate ${field}` }); continue; }
    accepted.push({ field: field as Field, value, label: label(field as Field, value) });
  }
  return { accepted, rejected };
}

export interface ModelResult { ok: boolean; note: string; verified?: Verified }

export async function proposeWithModel(query: string, doFetch: typeof fetch = fetch, base = process.env.LLM_GATEWAY_URL): Promise<ModelResult> {
  if (!base) return { ok: false, note: "No model gateway is configured here, so the rules engine was used." };
  const system =
    `Turn the analyst's sentence into JSON only: {"criteria":[{"field":"sector|stage|hq|hiring","value":"..."}]}. ` +
    `sector in ${SECTORS.join(",")}; stage in ${Object.keys(STAGE_LABEL).join(",")}; hq a city name; hiring value yes.`;
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 8000);
  try {
    const res = await doFetch(`${base.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: { "content-type": "application/json", "x-visitor-id": "capix-demo" },
      body: JSON.stringify({ messages: [{ role: "system", content: system }, { role: "user", content: query }], max_tokens: 200 }),
      signal: ctl.signal,
    });
    if (!res.ok) return { ok: false, note: `Model gateway answered ${res.status}; the rules engine was used.` };
    const body = (await res.json()) as { choices?: { message?: { content?: string } }[] };
    const text = body.choices?.[0]?.message?.content ?? "";
    const m = /\{[\s\S]*\}/.exec(text);
    const parsed = m ? (JSON.parse(m[0]) as { criteria?: unknown }) : {};
    return { ok: true, note: "A model proposed these criteria; code kept only the ones the sources can verify.", verified: verifyProposal(parsed.criteria) };
  } catch {
    return { ok: false, note: "The model did not answer in time; the rules engine was used." };
  } finally {
    clearTimeout(timer);
  }
}
