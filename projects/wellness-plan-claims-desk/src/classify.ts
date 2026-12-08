import { CODES } from "./data";
import { Classified, Code, Line, Mapped } from "./types";

const RULES: { code: Mapped; any: string[][] }[] = [
  { code: "EXAM", any: [["wellness", "exam"], ["annual", "exam"], ["annual", "pe"], ["physical", "exam"], ["pe"]] },
  { code: "VAX_RABIES", any: [["rabies", "vaccine"], ["rabies", "1yr"], ["rabies", "3yr"], ["rabies", "booster"], ["rabies"]] },
  { code: "VAX_DHPP", any: [["dhpp"], ["da2pp"], ["distemper", "parvo"]] },
  { code: "VAX_FVRCP", any: [["fvrcp"], ["feline", "distemper"]] },
  { code: "VAX_BORD", any: [["bordetella"], ["kennel", "cough", "vaccine"]] },
  { code: "FECAL", any: [["fecal"], ["stool", "test"], ["parasite", "screen"]] },
  { code: "HW_TEST", any: [["4dx"], ["heartworm", "test"], ["snap", "test"]] },
  { code: "DENTAL", any: [["dental", "cleaning"], ["dental", "prophy"], ["prophy"], ["dental"]] },
  { code: "MICROCHIP", any: [["microchip"], ["chip", "implant"]] },
  { code: "BLOOD_SENIOR", any: [["senior", "blood"], ["senior", "bloodwork"], ["senior", "panel"]] },
  { code: "NONE", any: [["extraction"], ["extractions"], ["titer"], ["xray"], ["xrays"], ["radiographs"], ["sedation"], ["radiograph"], ["amoxicillin"], ["surgery"], ["spay"], ["neuter"], ["biopsy"], ["boarding"], ["grooming"]] },
];

export const normalize = (t: string): string[] =>
  t.toLowerCase().replace(/x-ray/g, "xray").replace(/[#/+()]/g, " ").replace(/[^a-z0-9. ]/g, " ").split(/\s+/).filter(Boolean);

function hits(tokens: string[]): Map<Mapped, number> {
  const out = new Map<Mapped, number>();
  for (const r of RULES) {
    for (const phrase of r.any) {
      if (phrase.every((p) => tokens.includes(p))) out.set(r.code, Math.max(out.get(r.code) ?? 0, phrase.length));
    }
  }
  return out;
}

export function classifyRules(line: Line): Classified {
  const found = hits(normalize(line.text));
  const base = { ...line };
  if (found.size === 1) {
    const [code] = [...found.keys()];
    return { ...base, code, source: "rules", why: code === "NONE" ? "named service outside the plan" : "matched a known phrase" };
  }
  if (found.size === 0) return { ...base, code: null, source: "unresolved", why: "no known phrase" };
  const candidates = [...found.keys()];
  return { ...base, code: null, source: "unresolved", why: "matches more than one service: " + candidates.join(", "), candidates };
}

/** v0: only the canonical benefit names; v2: any single keyword, no ambiguity check. */
export function classifyExact(line: Line): Classified {
  const t = normalize(line.text).join(" ");
  const names: Record<string, Code> = { "wellness exam": "EXAM", "rabies vaccine": "VAX_RABIES", "dhpp vaccine": "VAX_DHPP", "fecal parasite test": "FECAL" };
  const code = names[t];
  return code ? { ...line, code, source: "rules", why: "exact name" } : { ...line, code: null, source: "unresolved", why: "not an exact benefit name" };
}

const KEYWORD: Record<string, Code> = {
  exam: "EXAM", pe: "EXAM", rabies: "VAX_RABIES", dhpp: "VAX_DHPP", fvrcp: "VAX_FVRCP", bordetella: "VAX_BORD", fecal: "FECAL",
  heartworm: "HW_TEST", "4dx": "HW_TEST", dental: "DENTAL", prophy: "DENTAL", microchip: "MICROCHIP", bloodwork: "BLOOD_SENIOR", blood: "BLOOD_SENIOR",
};
export function classifyKeyword(line: Line): Classified {
  for (const tok of normalize(line.text)) {
    const code = KEYWORD[tok];
    if (code) return { ...line, code, source: "rules", why: `keyword "${tok}"` };
  }
  return { ...line, code: null, source: "unresolved", why: "no keyword" };
}

export const CATALOG_PROMPT = CODES.join(", ") + ", NONE";

export function parseModelCode(text: string): Mapped | null {
  const m = /\b(EXAM|VAX_RABIES|VAX_DHPP|VAX_FVRCP|VAX_BORD|FECAL|HW_TEST|DENTAL|MICROCHIP|BLOOD_SENIOR|NONE)\b/.exec(text.toUpperCase());
  return m ? (m[1] as Mapped) : null;
}
