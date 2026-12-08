import { Coded, Mapped, Segment } from "./types";

const RULES: { code: Mapped; any: string[][] }[] = [
  { code: "97153", any: [["dtt"], ["discrete", "trial"], ["natural", "environment", "teaching"], ["social", "skills", "group"], ["mand", "training"], ["direct", "therapy"], ["skill", "acquisition"], ["behavior", "reduction"], ["1:1", "session"], ["aba", "session"]] },
  { code: "97155", any: [["protocol", "modification"], ["modified", "protocol"], ["supervisor", "modified"]] },
  { code: "97156", any: [["parent", "training"], ["caregiver", "training"], ["parent", "coaching"], ["caregiver", "guidance"]] },
  { code: "97151", any: [["assessment"], ["vb", "mapp"], ["fba"]] },
  { code: "NONE", any: [["lunch"], ["break"], ["travel"], ["drive"], ["drove"], ["cancel"], ["canceled"], ["cancelled"], ["no", "show"], ["paperwork"], ["data", "entry"], ["setup"], ["cleanup"], ["sick"], ["nap"]] },
];

export const normalize = (t: string): string[] =>
  t.toLowerCase().replace(/[()/,;.]/g, " ").replace(/-/g, " ").replace(/[^a-z0-9: ]/g, " ").split(/\s+/).filter(Boolean);

function hits(tokens: string[]): Map<Mapped, number> {
  const out = new Map<Mapped, number>();
  for (const r of RULES) for (const phrase of r.any) {
    if (phrase.every((p) => tokens.includes(p))) out.set(r.code, Math.max(out.get(r.code) ?? 0, phrase.length));
  }
  return out;
}

export function classifyRules(seg: Segment): Coded {
  const found = hits(normalize(seg.text));
  if (found.size === 1) {
    const [code] = [...found.keys()];
    return { ...seg, code, source: "rules", why: code === "NONE" ? "not billable time" : "matched a known phrase" };
  }
  if (found.size === 0) return { ...seg, code: null, source: "unresolved", why: "no known phrase" };
  const candidates = [...found.keys()];
  return { ...seg, code: null, source: "unresolved", why: "matches more than one kind of time: " + candidates.join(", "), candidates };
}

export function classifyExact(seg: Segment): Coded {
  const names: Record<string, Mapped> = { "direct therapy": "97153", "protocol modification": "97155", "parent training": "97156", assessment: "97151", "lunch break": "NONE" };
  const code = names[normalize(seg.text).join(" ")];
  return code ? { ...seg, code, source: "rules", why: "exact name" } : { ...seg, code: null, source: "unresolved", why: "not an exact name" };
}

const KEYWORD: Record<string, Mapped> = {
  dtt: "97153", mand: "97153", mands: "97153", therapy: "97153", protocol: "97155", supervisor: "97155",
  parent: "97156", caregiver: "97156", mom: "97156", dad: "97156", assessment: "97151", fba: "97151",
  lunch: "NONE", drive: "NONE", travel: "NONE", canceled: "NONE", cancelled: "NONE", nap: "NONE", paperwork: "NONE",
};
export function classifyKeyword(seg: Segment): Coded {
  for (const tok of normalize(seg.text)) {
    const code = KEYWORD[tok];
    if (code) return { ...seg, code, source: "rules", why: `keyword "${tok}"` };
  }
  return { ...seg, code: null, source: "unresolved", why: "no keyword" };
}

export function parseModelCode(text: string): Mapped | null {
  const m = /\b(97153|97155|97156|97151|NONE)\b/.exec(text.toUpperCase());
  return m ? (m[1] as Mapped) : null;
}
