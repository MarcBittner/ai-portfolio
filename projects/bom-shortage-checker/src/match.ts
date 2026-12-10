import type { Category, Offer, Part } from "./catalog";

export interface BomLine { ref: string; qty: number; text: string }
export type Method = "part-number" | "supplier-sku" | "packaging-suffix" | "description" | "model" | "none";
export interface Match { partId: string | null; method: Method; note: string; candidates: string[] }
export interface Spec { category?: Category; value?: number; pkg?: string; voltage?: number; tolerance?: number }

export const MAX_LINES = 60;

export function parseBom(csv: string): BomLine[] {
  const lines: BomLine[] = [];
  for (const raw of csv.split("\n")) {
    const row = raw.trim();
    if (!row || /^ref\s*,/i.test(row)) continue;
    const [ref, qty, ...rest] = row.split(",");
    const text = rest.join(",").trim();
    const n = Number(qty);
    if (!text || !Number.isInteger(n) || n < 1 || n > 10000) {
      throw new Error(`Row "${row.slice(0, 60)}" needs: reference, whole quantity, part`);
    }
    lines.push({ ref: ref.trim().slice(0, 40), qty: n, text: text.slice(0, 120) });
  }
  if (!lines.length) throw new Error("The bill of materials is empty");
  if (lines.length > MAX_LINES) throw new Error(`At most ${MAX_LINES} lines in this demo`);
  return lines;
}

const norm = (s: string) => s.toUpperCase().replace(/[^A-Z0-9]/g, "");
const PACKAGING_SUFFIX = /[-#/ ](TR|CT|REEL|T&R|PBF|ND)$/i;
const SCALE: Record<string, number> = { p: 1e-12, n: 1e-9, u: 1e-6, "µ": 1e-6, k: 1e3, m: 1e6 };

export function parseSpec(text: string): Spec {
  const t = text.toLowerCase();
  const spec: Spec = {};
  if (/\b(cap|capacitor|ceramic)\b|\d\s*[pnuµ]f\b/.test(t)) spec.category = "capacitor";
  else if (/\b(res|resistor|ohm)\b|\b\d+(\.\d+)?k\b|\b\dk\d\b/.test(t)) spec.category = "resistor";
  else if (/\b(ldo|regulator)\b/.test(t)) spec.category = "regulator";
  else if (/\b(mcu|microcontroller)\b/.test(t)) spec.category = "mcu";
  else if (/\bled\b|indicator light/.test(t)) spec.category = "led";
  else if (/\b(crystal|xtal)\b/.test(t)) spec.category = "crystal";
  else if (/\b(usb|connector|socket|receptacle)\b/.test(t)) spec.category = "connector";

  const cap = t.match(/(\d+(?:\.\d+)?)\s*([pnuµ])f\b/);
  const rkr = t.match(/\b(\d+)k(\d)\b/);
  const res = t.match(/\b(\d+(?:\.\d+)?)\s*(k|m)?\s*(?:ohm\b|Ω)/) ?? t.match(/\b(\d+(?:\.\d+)?)(k)\b/);
  const mhz = t.match(/(\d+(?:\.\d+)?)\s*mhz/);
  if (cap) spec.value = Number(cap[1]) * SCALE[cap[2]];
  else if (spec.category === "resistor" && rkr) spec.value = Number(`${rkr[1]}.${rkr[2]}`) * 1e3;
  else if (spec.category === "resistor" && res) spec.value = Number(res[1]) * (res[2] ? SCALE[res[2]] : 1);
  else if (mhz) spec.value = Number(mhz[1]) * 1e6;

  const pkg = t.match(/\b(0201|0402|0603|0805|1206|sot-?223|sot-?23-5|lqfp-?48)\b/);
  if (pkg) spec.pkg = pkg[1].toUpperCase().replace(/^(SOT|LQFP)(?=\d)/, "$1-");
  const volt = t.match(/\b(\d+(?:\.\d+)?)\s*v\b/) ?? t.match(/\b(\d)v(\d)\b/);
  if (volt) spec.voltage = volt.length > 2 && volt[2] ? Number(`${volt[1]}.${volt[2]}`) : Number(volt[1]);
  const tol = t.match(/(\d+(?:\.\d+)?)\s*%/);
  if (tol) spec.tolerance = Number(tol[1]);
  return spec;
}

const sameValue = (a: number, b: number) => Math.abs(a - b) <= Math.abs(b) * 1e-6;

/** Every way a part contradicts what the BOM line states. Empty means nothing conflicts. */
export function conflicts(spec: Spec, part: Part): string[] {
  const out: string[] = [];
  if (spec.category && spec.category !== part.category) out.push(`is a ${part.category}, line asks for a ${spec.category}`);
  if (spec.value !== undefined && part.value !== null && !sameValue(part.value, spec.value)) out.push("value differs");
  if (spec.pkg && spec.pkg !== part.pkg) out.push(`package ${part.pkg}, line asks for ${spec.pkg}`);
  if (spec.voltage !== undefined && part.voltage !== null) {
    const bad = part.category === "regulator" ? part.voltage !== spec.voltage : part.voltage < spec.voltage;
    if (bad) out.push(`voltage ${part.voltage} V, line asks for ${spec.voltage} V`);
  }
  if (spec.tolerance !== undefined && part.tolerance !== null && part.tolerance > spec.tolerance) {
    out.push(`tolerance ${part.tolerance}% is looser than ${spec.tolerance}%`);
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
      note: `One character away from ${near.map((p) => p.mpn).join(" and ")}. An engineer must confirm.`,
    };
  }
  const spec = parseSpec(text);
  if (spec.category && (spec.value !== undefined || spec.pkg)) {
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
