import { Product, Unit } from "./catalog";
import { categoryOf, Hit, SearchIndex, tokens } from "./search";

export type Status = "matched" | "review" | "no match";
export interface Line {
  n: number; room: string; text: string; qty: number | null; unit: Unit | null;
  status: Status; reason: string; sku: string | null; candidates: string[];
  packs: number; orderedQty: number;
}

/** Words that name a property a product either has or does not. */
const SPEC_WORDS = new Set([
  "porcelain", "ceramic", "quartz", "granite", "engineered", "solid", "vinyl", "butcher", "zellige", "subway",
  "matte", "polished", "glossy", "satin", "eggshell", "brushed",
  "gray", "charcoal", "white", "beige", "black", "green", "sage", "navy", "nickel", "brass", "natural", "smoked",
  "12x24", "12x12", "24x24", "3x6", "4x12", "4x4", "2cm", "3cm", "7in", "5in", "3.25in", "12in", "24in", "36in", "60in",
  "kitchen", "bathroom", "pendant", "double", "marble", "walnut", "chrome", "terrazzo", "red",
]);
export const specWords = (text: string): string[] => [...new Set(tokens(text).filter((t) => SPEC_WORDS.has(t)))];
const has = (p: Product, w: string): boolean => p.attrs.includes(w) || tokens(p.name).includes(w);

const QTY = /(\d+(?:\.\d+)?)\s*(sq\.?\s?ft|sqft|sf|square feet|gallons?|gal)\b/i;
const COUNT = /(?:^|:\s*)(\d+)\s*(?:x\s+)?(?=[a-z])/i;

export function parseQty(text: string): { qty: number; unit: Unit } | null {
  const m = text.match(QTY);
  if (m) return { qty: Number(m[1]), unit: /^g/i.test(m[2]) ? "gallon" : "sqft" };
  const c = text.match(COUNT);
  return c ? { qty: Number(c[1]), unit: "each" } : null;
}

const WASTE: Partial<Record<Product["category"], number>> = { "floor tile": 1.1, "wall tile": 1.1, "wood flooring": 1.08 };

/** Cuts waste is added to tile and plank, then rounded up to whole packs. */
export function packsFor(p: Product, qty: number): { packs: number; orderedQty: number } {
  const packs = Math.ceil((qty * (WASTE[p.category] ?? 1)) / p.pack - 1e-9);
  return { packs, orderedQty: Math.round(packs * p.pack * 100) / 100 };
}

export function matchLine(raw: string, n: number, index: SearchIndex): Line {
  const colon = raw.indexOf(":");
  const room = colon > 0 ? raw.slice(0, colon).trim() : "Unassigned";
  const text = colon > 0 ? raw.slice(colon + 1).trim() : raw.trim();
  const line: Line = { n, room, text, qty: null, unit: null, status: "no match", reason: "", sku: null, candidates: [], packs: 0, orderedQty: 0 };
  const q = parseQty(text);
  line.qty = q?.qty ?? null;
  line.unit = q?.unit ?? null;
  const category = categoryOf(text);
  if (!category) return { ...line, reason: "No supplier in the catalog carries this kind of item" };
  const wanted = specWords(text).filter((w) => !(category === "faucet" && w === "single-hole"));
  const hits: Hit[] = index.search(text, category);
  const fits = hits.filter((h) => wanted.every((w) => has(h.product, w)));
  if (!fits.length) {
    const missing = wanted.filter((w) => !hits.some((h) => has(h.product, w)));
    return {
      ...line, status: "review", candidates: hits.slice(0, 3).map((h) => h.product.sku),
      reason: missing.length ? `Nothing in ${category} is ${missing.join(" or ")}. Closest items listed for a person to choose.` : `No ${category} has all of: ${wanted.join(", ")}`,
    };
  }
  line.candidates = fits.map((h) => h.product.sku);
  if (!q) return { ...line, status: "review", reason: "No quantity on the line" };
  if (fits[0].product.unit !== q.unit) return { ...line, status: "review", reason: `${category} is sold by ${fits[0].product.unit}, the line asks for ${q.unit}` };
  if (fits.length > 1) return { ...line, status: "review", reason: `${fits.length} products fit equally. The line does not say which.` };
  const p = fits[0].product;
  return { ...line, status: "matched", sku: p.sku, ...packsFor(p, q.qty), reason: `Only ${category} with ${wanted.join(", ") || "this description"}` };
}

export const matchList = (list: string, index: SearchIndex): Line[] =>
  list.split("\n").map((s) => s.trim()).filter(Boolean).slice(0, 40).map((s, i) => matchLine(s.slice(0, 200), i + 1, index));

export const SAMPLE = `Primary bath: 85 sq ft porcelain floor tile 12x24 matte gray
Primary bath: 60 sq ft glossy white subway tile 3x6 for the shower wall
Primary bath: 2 bathroom faucets matte black
Primary bath: 1 double vanity 60in white oak
Kitchen: 42 sq ft quartz countertop 3cm white
Kitchen: 1 kitchen faucet matte black
Kitchen: 3 pendant lights 12in
Living room: 410 sq ft engineered white oak plank 7in natural
Living room: 4 gallons paint sage green
Kitchen: 30 sq ft marble backsplash tile`;
