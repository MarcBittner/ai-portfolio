import type { Line } from "./reconcile";

export type Draft = { ok: true; code: string; quantity: number; readBy: string } | { ok: false; reason: string; readBy: string };
export type Proposal = { code: string; quantity: number };
export type Ask = (system: string, prompt: string) => Promise<{ text: string; source: string }>;

const KEYWORDS: Record<string, RegExp> = {
  "03-300": /concrete|slab|pour/i,
  "06-100": /fram|lumber|stud/i,
  "07-210": /insulat|batt/i,
  "09-290": /drywall|sheetrock|gypsum/i,
  "08-110": /\bdoors?\b/i,
  "26-050": /outlet|receptacle/i,
};

const UNIT_WORDS: [string, RegExp][] = [
  ["CY", /^(cy|cubic yards?|yards?)\b/i],
  ["SF", /^(sf|sq\.? ?ft|square feet|square foot)\b/i],
  ["LF", /^(lf|linear feet|linear foot|lineal feet|feet|ft)\b/i],
  ["SHEET", /^sheets?\b/i],
];

const REMOVAL = /\b(delet\w*|remov\w*|omit\w*|credit|cancel\w*|eliminat\w*|fewer|less)\b/i;

/** Numbers written as quantities: skips unit, room and sheet references such as "units 3 and 4" or "4x8". */
export function quantities(note: string): { value: number; after: string }[] {
  const cleaned = note.replace(
    /\b(units?|building|bldg|lot|room|level|floor|grid|sheet no\.?)\s+[0-9]+[a-z]?(\s*(,|and|&)\s*[0-9]+[a-z]?)*/gi,
    " ",
  );
  const out: { value: number; after: string }[] = [];
  for (const m of cleaned.matchAll(/(?<![\w.-])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\dx])/g)) {
    const after = cleaned.slice(m.index + m[0].length).replace(/^[\s-]*(?:(?:extra|more|additional|new|interior)\s+)*/i, "");
    out.push({ value: Number(m[1].replaceAll(",", "")), after });
  }
  return out;
}

const statedUnit = (after: string) => UNIT_WORDS.find(([, re]) => re.test(after))?.[0];

/** Code decides whether a proposed reading is supported by the note, whoever proposed it. */
export function check(note: string, p: Proposal, lines: Line[]): { ok: true; code: string; quantity: number } | { ok: false; reason: string } {
  const line = lines.find((l) => l.code === p.code);
  if (!line) return { ok: false, reason: `Cost code ${p.code || "(none)"} is not on this bid.` };
  const written = quantities(note).filter((q) => q.value === Math.abs(p.quantity));
  if (!p.quantity || written.length === 0) return { ok: false, reason: "The note does not state that quantity. Ask the field for a count." };
  const units = written.map((q) => statedUnit(q.after));
  if (units.every((u) => u && u !== line.unit)) {
    return { ok: false, reason: `The note measures in ${units[0]}, but ${line.code} is bid in ${line.unit}. Convert it before pricing.` };
  }
  const quantity = REMOVAL.test(note) ? -Math.abs(p.quantity) : Math.abs(p.quantity);
  return { ok: true, code: line.code, quantity };
}

export function readByRules(note: string, lines: Line[]): Proposal | { reason: string } {
  const hits = lines.filter((l) => KEYWORDS[l.code]?.test(note));
  if (hits.length !== 1) return { reason: hits.length ? "The note touches more than one bid line. Split it." : "No bid line matches this note." };
  const found = quantities(note);
  if (found.length === 0) return { reason: "The note has no quantity. Ask the field for a count." };
  const best = found.find((q) => statedUnit(q.after)) ?? found[0];
  return { code: hits[0].code, quantity: best.value };
}

export function parseModel(text: string): Proposal | null {
  const m = text.match(/\{[^{}]*\}/);
  if (!m) return null;
  try {
    const o = JSON.parse(m[0]);
    const quantity = Number(o.quantity);
    return typeof o.code === "string" && Number.isFinite(quantity) ? { code: o.code.trim(), quantity } : null;
  } catch {
    return null;
  }
}

export async function readNote(note: string, lines: Line[], ask?: Ask): Promise<Draft> {
  let why = "no model configured";
  if (ask) {
    try {
      const system =
        'You match a construction field note to one bid line. Reply with JSON only: {"code":"<cost code>","quantity":<number written in the note, 0 if none>}';
      const list = lines.map((l) => `${l.code} ${l.description} (${l.unit})`).join("\n");
      const reply = await ask(system, `Bid lines:\n${list}\n\nField note: ${note}`);
      const proposal = parseModel(reply.text);
      if (proposal) {
        const verdict = check(note, proposal, lines);
        if (verdict.ok) return { ...verdict, readBy: reply.source };
        why = `the model's reading failed the check (${verdict.reason})`;
      } else why = "the model did not return a usable answer";
    } catch (e) {
      why = `model unavailable: ${e instanceof Error ? e.message : "error"}`;
    }
  }
  const readBy = `rules, because ${why}`;
  const proposal = readByRules(note, lines);
  if ("reason" in proposal) return { ok: false, reason: proposal.reason, readBy };
  return { ...check(note, proposal, lines), readBy };
}
