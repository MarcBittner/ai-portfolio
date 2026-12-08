import { casValid } from "./cas";
import { Extraction, Field, FIELDS, Hit } from "./types";
import { fix1, num, trim } from "./numbers";

export type Version = "v1" | "v2" | "v3";
export const VERSIONS: Record<Version, string> = {
  v1: "v1: baseline rules",
  v2: "v2: adds unit conversion, ranges, comma decimals, material lexicon",
  v3: "v3: a loosened PR (no CAS checksum, purity without a keyword)",
};

type Rule = (text: string, v: Version) => Hit | null;

const hit = (m: RegExpExecArray, value: string, group = 0): Hit => {
  const start = m.index + (group ? m[0].indexOf(m[group]) : 0);
  const end = group ? start + m[group].length : m.index + m[0].length;
  return { value, span: { start, end } };
};

const cas: Rule = (text, v) => {
  for (const m of text.matchAll(/\b\d{2,7}-\d{2}-\d\b/g)) {
    if (v === "v3" || casValid(m[0])) return { value: m[0], span: { start: m.index!, end: m.index! + m[0].length } };
  }
  return null;
};

const purity: Rule = (text, v) => {
  const kw = /(?:assay|purity)[^0-9\n]{0,25}?(\d{2,3}\.\d)\s*%/i.exec(text);
  if (kw) return hit(kw, fix1(num(kw[1])), 1);
  if (v === "v1") return null;
  const kw2 = /(?:assay|purity)[^0-9\n]{0,25}?(\d{2,3}[.,]\d)\s*%/i.exec(text);
  if (kw2) return hit(kw2, fix1(num(kw2[1])), 1);
  const after = /(\d{2,3}[.,]\d)\s*%\s*(?:purity|pure|assay)/i.exec(text);
  if (after) return hit(after, fix1(num(after[1])), 1);
  if (v === "v3") {
    const any = /(\d{2,3}[.,]\d)\s*%/.exec(text);
    if (any) return hit(any, fix1(num(any[1])), 1);
  }
  return null;
};

const hcodes: Rule = (text, v) => {
  const re = v === "v1" ? /(?<![\w+])H([2-4]\d\d)(?![\w+])/g : /\bH([2-4]\d\d)(?:[a-z]{1,2})?\b/g;
  const codes = new Set<string>();
  let first = Infinity;
  let last = 0;
  for (const m of text.matchAll(re)) {
    codes.add("H" + m[1]);
    first = Math.min(first, m.index!);
    last = Math.max(last, m.index! + m[0].length);
  }
  return codes.size ? { value: [...codes].sort().join(","), span: { start: first, end: last } } : null;
};

const toC = (f: number) => Math.round((f - 32) / 1.8);

const storage: Rule = (text, v) => {
  const sentence = /(?:stor\w*|keep|hold)[^\n.]*/i.exec(text);
  if (!sentence) return null;
  const s = sentence[0];
  const span = { start: sentence.index, end: sentence.index + s.length };
  if (v === "v1") {
    const plain = /(\d+)\s*[-–]\s*(\d+)\s*°\s*C/.exec(s);
    return plain ? { value: `${plain[1]}/${plain[2]}`, span } : null;
  }
  const dash = /(-?\d+)\s*(?:°\s*[CF]\s*)?(?:[-–]|to)\s*(-?\d+)\s*°\s*([CF])/i.exec(s);
  if (dash) {
    const f = dash[3].toUpperCase() === "F";
    return { value: `${f ? toC(+dash[1]) : dash[1]}/${f ? toC(+dash[2]) : dash[2]}`, span };
  }
  const between = /between\s+(-?\d+)\s+and\s+(-?\d+)\s*°\s*C/i.exec(s);
  if (between) return { value: `${between[1]}/${between[2]}`, span };
  const below = /below\s+(\d+)\s*°\s*C/i.exec(s);
  return below ? { value: `<=${below[1]}`, span } : null;
};

const volume: Rule = (text, v) => {
  const kw = "(?:pack\\w*|volume|content\\w*|capacity|supplied in)";
  const base = new RegExp(`${kw}[^\\d\\n]{0,15}(\\d+(?:[.,]\\d+)?)\\s*(mL|ml|L)\\b`, "i").exec(text);
  if (base) {
    const n = num(base[1]) * (base[2] === "L" ? 1000 : 1);
    return hit(base, trim(n), 1);
  }
  if (v === "v1") return null;
  const multi = new RegExp(`${kw}[^\\d\\n]{0,15}\\d+\\s*x\\s*(\\d+(?:[.,]\\d+)?)\\s*(mL|ml|L)\\b`, "i").exec(text);
  if (multi) return hit(multi, trim(num(multi[1]) * (multi[2] === "L" ? 1000 : 1)), 1);
  const alt = new RegExp(`${kw}[^\\d\\n]{0,15}(\\d+(?:[.,]\\d+)?)\\s*(gallons?|gal|fl\\.? ?oz|[uµ]L)\\b`, "i").exec(text);
  if (alt) {
    const u = alt[2].toLowerCase();
    const per = u.startsWith("gal") ? 3785.41 : u.includes("oz") ? 29.5735 : 0.001;
    const ml = num(alt[1]) * per;
    return hit(alt, trim(per < 1 ? ml : Math.round(ml)), 1);
  }
  return null;
};

const pressure: Rule = (text, v) => {
  const kw = "(?:max(?:imum)?\\.?\\s*(?:working\\s*)?pressure|rated pressure)";
  const bar = new RegExp(`${kw}[^\\d\\n]{0,15}(\\d+(?:[.,]\\d+)?)\\s*bar\\b`, "i").exec(text);
  if (bar) return hit(bar, fix1(num(bar[1])), 1);
  if (v === "v1") return null;
  const other = new RegExp(`${kw}[^\\d\\n]{0,15}(\\d+(?:[.,]\\d+)?)\\s*(psi|MPa|kPa)\\b`, "i").exec(text);
  if (other) {
    const f = { psi: 0.0689476, mpa: 10, kpa: 0.01 }[other[2].toLowerCase() as "psi" | "mpa" | "kpa"];
    return hit(other, fix1(num(other[1]) * f), 1);
  }
  return null;
};

const MATERIALS_V1: [RegExp, string][] = [[/\bPTFE\b/i, "ptfe"], [/\bpolypropylene\b/i, "polypropylene"], [/\bHDPE\b/i, "hdpe"], [/\bsilicone\b/i, "silicone"]];
const MATERIALS_V2: [RegExp, string][] = [[/\b316 stainless steel\b/i, "316-stainless"], [/\bborosilicate glass\b/i, "borosilicate-glass"], ...MATERIALS_V1];

const material: Rule = (text, v) => {
  const line = /(?:wetted|material|body|construction)[^\n]*/i.exec(text) ?? (v === "v1" ? null : /[^\n]*\bwetted\b[^\n]*/i.exec(text));
  if (!line) return null;
  let best: { idx: number; len: number; value: string } | null = null;
  for (const [re, value] of v === "v1" ? MATERIALS_V1 : MATERIALS_V2) {
    const m = re.exec(line[0]);
    if (m && (!best || m.index < best.idx)) best = { idx: m.index, len: m[0].length, value };
  }
  if (!best) return null;
  const start = line.index + best.idx;
  return { value: best.value, span: { start, end: start + best.len } };
};

const RULES: Record<Field, Rule> = {
  cas, purity_pct: purity, h_codes: hcodes, storage_temp_c: storage, volume_ml: volume,
  max_pressure_bar: pressure, wetted_material: material,
};

export const CUES: Record<Field, RegExp> = {
  cas: /\bCAS\b/i,
  purity_pct: /\b(assay|purity)\b/i,
  h_codes: /hazard statement|\bH\d{3}\b/i,
  storage_temp_c: /\b(stor\w*|keep)\b/i,
  volume_ml: /\b(pack\w*|volume|content\w*|capacity|supplied in)\b/i,
  max_pressure_bar: /\bpressure\b/i,
  wetted_material: /\b(wetted|material|body|construction)\b/i,
};

export function extractRules(text: string, version: Version): Extraction {
  const out: Extraction = {};
  for (const f of FIELDS) {
    const h = RULES[f](text, version);
    if (h) out[f] = h;
  }
  return out;
}

export function leftovers(text: string, found: Extraction): Field[] {
  return FIELDS.filter((f) => !found[f] && CUES[f].test(text) && f !== "cas" && f !== "h_codes");
}
