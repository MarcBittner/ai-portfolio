import { chat, configured, LLMUnavailable } from "./llm";
import { extractRules, leftovers, Version } from "./extract";
import { check, Checked, parseProposals } from "./verify";
import { Doc, Field, Span } from "./types";

export interface FieldResult { field: Field; value: string; span?: Span; source: "rules" | "model" }
export interface Analysis {
  docId: string;
  version: Version;
  fields: FieldResult[];
  leftovers: Field[];
  checked: Checked[];
  llm: { used: boolean; calls: number; tier?: string; label?: string; error?: string; simulated?: boolean };
}

const HINTS: Record<string, string> = {
  purity_pct: "number in percent",
  storage_temp_c: 'degrees Celsius as "low/high" like "2/8", or "<=30"',
  volume_ml: "volume of one container in mL",
  max_pressure_bar: "maximum working pressure in bar",
  wetted_material: "one lowercase word",
};

export const SYSTEM = 'You read a product spec sheet. Reply with JSON only: {"<field>": {"value": ..., "quote": "<exact words copied from the sheet>"}}. Leave a field out if the sheet does not state it. Never guess.';

export function buildPrompt(text: string, fields: Field[]): string {
  const lines = fields.map((f) => `- ${f}: ${HINTS[f]}`).join("\n");
  return `Fields wanted:\n${lines}\n\nSheet:\n${text}`;
}

export async function analyze(doc: Doc, opts: { version: Version; useModel: boolean; simulateBad: boolean; visitor: string }): Promise<Analysis> {
  const found = extractRules(doc.text, opts.version);
  const fields: FieldResult[] = Object.entries(found).map(([f, h]) => ({ field: f as Field, value: h.value, span: h.span, source: "rules" as const }));
  const left = leftovers(doc.text, found);
  const out: Analysis = { docId: doc.id, version: opts.version, fields, leftovers: left, checked: [], llm: { used: false, calls: 0 } };
  if (!opts.useModel || left.length === 0) return out;

  let raw: string;
  if (opts.simulateBad) {
    raw = JSON.stringify({ [left[0]]: { value: "99", quote: "certified for 99 bar service" } });
    out.llm = { used: true, calls: 0, simulated: true, tier: "simulated", label: "injected wrong answer, no model was called" };
  } else {
    if (!configured()) { out.llm.error = "no model is configured on this server"; return out; }
    try {
      const r = await chat(SYSTEM, buildPrompt(doc.text, left), opts.visitor);
      raw = r.text;
      out.llm = { used: true, calls: 1, tier: r.tier, label: r.label };
    } catch (e) {
      out.llm.error = e instanceof LLMUnavailable ? e.message : "model call failed";
      return out;
    }
  }
  const props = parseProposals(raw, left);
  if (props.length === 0) out.llm.error = out.llm.error ?? "the model returned nothing usable; no field was added";
  for (const p of props) {
    const c = check(p, doc.text);
    out.checked.push(c);
    if (c.ok) out.fields.push({ field: p.field, value: p.value, span: c.start === undefined ? undefined : { start: c.start, end: c.end! }, source: "model" });
  }
  return out;
}
