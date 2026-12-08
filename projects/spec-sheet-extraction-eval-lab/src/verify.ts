import { numbersIn } from "./numbers";
import { Field } from "./types";

export interface Proposal { field: Field; value: string; quote: string }
export interface Checked extends Proposal { ok: boolean; reason: string; start?: number; end?: number }

const squash = (s: string) => s.toLowerCase().replace(/\s+/g, " ").trim();

export function parseProposals(raw: string, wanted: Field[]): Proposal[] {
  const m = /\{[\s\S]*\}/.exec(raw);
  if (!m) return [];
  let obj: Record<string, unknown>;
  try { obj = JSON.parse(m[0]); } catch { return []; }
  const out: Proposal[] = [];
  for (const f of wanted) {
    const e = obj[f];
    if (!e || typeof e !== "object") continue;
    const { value, quote } = e as { value?: unknown; quote?: unknown };
    if ((typeof value === "string" || typeof value === "number") && typeof quote === "string" && String(value).trim() !== "") {
      out.push({ field: f, value: String(value).trim(), quote });
    }
  }
  return out;
}

export function check(p: Proposal, text: string): Checked {
  const idx = squash(text).indexOf(squash(p.quote));
  if (!squash(p.quote) || idx < 0) return { ...p, ok: false, reason: "the quoted words are not in the document" };
  const raw = text.toLowerCase().indexOf(p.quote.toLowerCase());
  const span = raw >= 0 ? { start: raw, end: raw + p.quote.length } : {};
  const nums = numbersIn(p.value);
  if (nums.length === 0) {
    const ok = squash(p.quote).includes(p.value.toLowerCase());
    return { ...p, ...span, ok, reason: ok ? "value and quote agree" : "the value does not appear in the quote" };
  }
  const inQuote = new Set(numbersIn(p.quote));
  const missing = nums.filter((n) => !inQuote.has(n));
  if (missing.length) return { ...p, ...span, ok: false, reason: `number ${missing[0]} is not in the quote (a converted or invented number goes to review)` };
  return { ...p, ...span, ok: true, reason: "quote found; every number comes from the quote" };
}
