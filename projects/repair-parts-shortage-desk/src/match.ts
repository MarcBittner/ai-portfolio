import type { Category, Offer, Part } from "./catalog";

export interface OrderLine { ref: string; qty: number; text: string }
export type Method = "part-number" | "supplier-sku" | "packaging-suffix" | "description" | "model" | "none";
export interface Match { partId: string | null; method: Method; note: string; candidates: string[] }
export interface Spec { category?: Category; value?: number; fit?: string; rating?: number; grade?: number }

export const MAX_LINES = 60;

export function parseOrders(csv: string): OrderLine[] {
  const lines: OrderLine[] = [];
  for (const raw of csv.split("\n")) {
    const row = raw.trim();
    if (!row || /^(ref|repair order)\s*,/i.test(row)) continue;
    const [ref, qty, ...rest] = row.split(",");
    const text = rest.join(",").trim();
    const n = Number(qty);
    if (!text || !Number.isInteger(n) || n < 1 || n > 10000) {
      throw new Error(`Row "${row.slice(0, 60)}" needs: repair order, whole quantity, part`);
    }
    lines.push({ ref: ref.trim().slice(0, 40), qty: n, text: text.slice(0, 120) });
  }
  if (!lines.length) throw new Error("The parts list is empty");
  if (lines.length > MAX_LINES) throw new Error(`At most ${MAX_LINES} lines in this demo`);
  return lines;
}

const norm = (s: string) => s.toUpperCase().replace(/[^A-Z0-9]/g, "");
const PACKAGING_SUFFIX = /[-#/ ](EA|BX|PK|BULK)$/i;
const FITS: [RegExp, string][] = [
  [/\b(transit|trn)\b/, "TRN"], [/\b(sprinter|spr)\b/, "SPR"], [/\bh6\b/, "H6"], [/\bh7\b/, "H7"],
];

export function parseSpec(text: string): Spec {
  const t = text.toLowerCase();
  const spec: Spec = {};
  if (/\b(brake|pad|pads)\b/.test(t)) spec.category = "brake-pad";
  else if (/\b(oil|filter)\b/.test(t)) spec.category = "oil-filter";
  else if (/\b(battery|batteries|cca)\b/.test(t)) spec.category = "battery";
  else if (/\b(wiper|wipers)\b/.test(t)) spec.category = "wiper";
  else if (/\b(belt|serpentine)\b/.test(t)) spec.category = "belt";

  const inches = t.match(/(\d+(?:\.\d+)?)\s*(?:in|inch|inches)\b/);
  const mm = t.match(/(\d{3,4})\s*mm\b/);
  if (spec.category === "wiper" && inches) spec.value = Number(inches[1]);
  else if (spec.category === "belt" && mm) spec.value = Number(mm[1]);

  for (const [re, fit] of FITS) if (re.test(t)) { spec.fit = fit; break; }
  const cca = t.match(/(\d{3,4})\s*cca\b/);
  if (cca) spec.rating = Number(cca[1]);
  if (/\boem\b/.test(t)) spec.grade = 1;
  else if (/\bpremium\b/.test(t)) spec.grade = 2;
  else if (/\beconomy\b/.test(t)) spec.grade = 3;
  return spec;
}

const sameValue = (a: number, b: number) => Math.abs(a - b) <= Math.abs(b) * 1e-6;

/** Every way a part contradicts what the line states. Empty means nothing conflicts. */
export function conflicts(spec: Spec, part: Part): string[] {
  const out: string[] = [];
  if (spec.category && spec.category !== part.category) out.push(`is a ${part.category}, line asks for a ${spec.category}`);
  if (spec.value !== undefined && part.value !== null && !sameValue(part.value, spec.value)) out.push("size differs");
  if (spec.fit && spec.fit !== part.fit) out.push(`fits ${part.fit}, line asks for ${spec.fit}`);
  if (spec.rating !== undefined && part.rating !== null && part.rating < spec.rating) {
    out.push(`rated ${part.rating} CCA, line asks for ${spec.rating}`);
  }
  if (spec.grade !== undefined && part.grade !== null && part.grade > spec.grade) {
    out.push(`grade ${part.grade} is below the grade the line asks for`);
  }
  return out;
}

function editDistanceOne(a: string, b: string): boolean {
  if (a === b || Math.abs(a.length - b.length) > 1) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  const skipA = a.length >= b.length ? 1 : 0;
  const skipB = b.length >= a.length ? 1 : 0;
  return a.slice(i + skipA) === b.slice(i + skipB);
}

export function matchLine(text: string, parts: Part[], offers: Offer[]): Match {
  const hit = (partId: string, method: Method, note: string): Match => ({ partId, method, note, candidates: [] });
  const key = norm(text);
  const exact = parts.find((p) => norm(p.mpn) === key);
  if (exact) return hit(exact.id, "part-number", "Manufacturer part number");
  const sku = offers.find((o) => norm(o.sku) === key);
  if (sku) return hit(sku.partId, "supplier-sku", `${sku.supplier} order code`);
  if (PACKAGING_SUFFIX.test(text)) {
    const base = norm(text.replace(PACKAGING_SUFFIX, ""));
    const p = parts.find((x) => norm(x.mpn) === base);
    if (p) return hit(p.id, "packaging-suffix", "Same part; suffix only says how it is packed");
  }
  // A part number one character off is often a different rating, so it is never matched automatically.
  const near = key.length >= 8 ? parts.filter((p) => editDistanceOne(norm(p.mpn), key)) : [];
  if (near.length) {
    return {
      partId: null, method: "none", candidates: near.map((p) => p.id),
      note: `One character away from ${near.map((p) => p.mpn).join(" and ")}. A parts lead must confirm.`,
    };
  }
  const spec = parseSpec(text);
  if (spec.category && (spec.value !== undefined || spec.fit)) {
    const fits = parts.filter((p) => !conflicts(spec, p).length && (spec.value === undefined || p.value !== null));
    if (fits.length === 1) return hit(fits[0].id, "description", `Only part that fits: ${fits[0].description}`);
    if (fits.length > 1) {
      return { partId: null, method: "none", candidates: fits.map((p) => p.id), note: `${fits.length} parts fit this description` };
    }
  }
  return { partId: null, method: "none", note: "Rules cannot place this line", candidates: shortlist(text, spec, parts) };
}

function shortlist(text: string, spec: Spec, parts: Part[]): string[] {
  const words = text.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 2);
  return parts
    .filter((p) => !conflicts(spec, p).length)
    .map((p) => ({ p, score: words.filter((w) => `${p.description} ${p.mpn}`.toLowerCase().includes(w)).length + (spec.category ? 1 : 0) }))
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 5)
    .map((x) => x.p.id);
}
