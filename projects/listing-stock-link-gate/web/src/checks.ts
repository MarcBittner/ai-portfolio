export type Recipe = Record<string, number>;
export type Sku = {
  id: string; family: string; words: string[]; variant: string; variantWords: string[]; name: string;
  barcode: string; caseBarcode?: string; caseQty?: number; grams: number | null; price: number; onHand: number;
};
export type Listing = {
  id: string; channel: string; title: string; barcode: string; grams: number | null; price: number | null; sold: number;
  linked?: Recipe; truth?: Recipe;
};
export type CheckName = "weight" | "count" | "variant" | "price";
export type State = "agrees" | "against" | "silent";
export type Check = { name: CheckName; state: State; says: string };

export const CHECKS: { name: CheckName; label: string }[] = [
  { name: "weight", label: "Weight" }, { name: "count", label: "Pack count in the title" },
  { name: "variant", label: "Variant in the title" }, { name: "price", label: "Price per unit" },
];

const NUMBER_WORDS: Record<string, number> = { two: 2, three: 3, four: 4, five: 5, six: 6, eight: 8, ten: 10, twelve: 12, dozen: 12, twin: 2, double: 2, triple: 3, duo: 2, trio: 3 };
const N = `(\\d{1,3}|${Object.keys(NUMBER_WORDS).join("|")})`;
const PACKS = [
  new RegExp(`\\b(?:case|pack|box|set|bundle|lot) of ${N}\\b`, "g"), new RegExp(`\\b${N}[ -]?(?:pack|pk|pcs|pieces|count|ct)\\b`, "g"),
  /\b(\d{1,3}) ?x\b/g, /\bx ?(\d{1,3})\b/g, /\b(dozen|duo|trio)\b/g,
];
const SIZES = /\b\d+(?:\.\d+)? ?(?:g|kg|mg|oz|lb|lbs|ml|l|cm|in|mm)\b/g;
const HINTS = /\b(family|stash|bulk|value|bundle|multi\w*|set|kit|variety|assorted|sampler|mixed|stock|boxes|cases|packs|bags|both|pair)\b/;

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const has = (text: string, word: string) => new RegExp(`\\b${escape(word)}\\b`).test(text);
const toNumber = (s: string) => NUMBER_WORDS[s] ?? Number(s);
export const units = (r: Recipe) => Object.values(r).reduce((a, b) => a + b, 0);

/** Lower case, without sizes and without a count that is part of the product's own name ("30 Count"). */
function clean(title: string, skus: Sku[]): string {
  let t = title.toLowerCase().replace(SIZES, " ");
  for (const s of skus) {
    const own = s.name.toLowerCase().match(/\b\d+ ?(?:count|ct)\b/);
    if (own && s.words.some((w) => has(t, w))) t = t.replace(own[0], " ");
  }
  return t;
}

const inTitle = (t: string, skus: Sku[]) => skus.filter((s) => s.words.some((w) => has(t, w)));
const named = (t: string, s: Sku) => s.variantWords.length > 0 && s.variantWords.every((w) => has(t, w));

/** "(4 Chocolate, 4 Berry)" read part by part. */
function parts(t: string, skus: Sku[]): Recipe {
  const r: Recipe = {};
  for (const s of inTitle(t, skus)) {
    const m = s.variantWords.length === 1 && t.match(new RegExp(`\\b(\\d{1,3}) ?x? ${escape(s.variantWords[0])}\\b`));
    if (m) r[s.id] = Number(m[1]);
  }
  return r;
}

/** Units the title promises. null when it hints at more than one without a clear number. */
export function readCount(title: string, skus: Sku[]): number | null {
  const t = clean(title, skus);
  const sum = units(parts(t, skus));
  const found = new Set(PACKS.flatMap((p) => [...t.matchAll(p)].map((m) => toNumber(m[1]))));
  if (sum) found.add(sum);
  if (found.size > 1 || /\b(boxes|cases|packs|bags) of\b/.test(t)) return null;
  if (found.size === 1) return [...found][0] || null;
  const families = new Set(inTitle(t, skus).map((s) => s.family));
  return HINTS.test(t) || families.size > 1 ? null : 1;
}

/* Spreadsheets drop the zeros a barcode starts with. */
const digits = (b: string) => b.replace(/\s/g, "").replace(/^0+/, "");

export function fromBarcode(l: Listing, skus: Sku[]): Recipe | null {
  const b = digits(l.barcode);
  if (!b) return null;
  const s = skus.find((x) => digits(x.barcode) === b);
  if (s) return { [s.id]: 1 };
  const c = skus.find((x) => x.caseBarcode && digits(x.caseBarcode) === b);
  return c ? { [c.id]: c.caseQty! } : null;
}

export function goods(r: Recipe, skus: Sku[], field: "grams" | "price"): number | null {
  let sum = 0;
  for (const [id, n] of Object.entries(r)) {
    const each = skus.find((s) => s.id === id)?.[field];
    if (each == null) return null;
    sum += n * each;
  }
  return sum;
}

/** A parcel weighs its goods, plus up to 10% and 30 g of packing. 5% below allows for scales. */
export const weightRange = (g: number): [number, number] => [g * 0.95, g * 1.1 + 30];
const weightFits = (grams: number, g: number) => grams >= weightRange(g)[0] && grams <= weightRange(g)[1];

export function fromTitle(l: Listing, skus: Sku[]): Recipe | null {
  const t = clean(l.title, skus), here = inTitle(t, skus);
  const byPart = parts(t, skus);
  if (Object.keys(byPart).length) return byPart;
  const picked: Sku[] = [];
  for (const family of new Set(here.map((s) => s.family))) {
    const members = here.filter((s) => s.family === family), hits = members.filter((s) => named(t, s));
    if (!hits.length && members.length > 1) return null;
    picked.push(...(hits.length ? hits : members));
  }
  if (!picked.length) return null;
  const count = readCount(l.title, skus);
  if (picked.length > 1) {
    const each = count === null || count < picked.length ? 1 : count / picked.length;
    return Number.isInteger(each) ? Object.fromEntries(picked.map((s) => [s.id, each])) : null;
  }
  const [s] = picked;
  if (count !== null) return { [s.id]: count };
  const n = l.grams && s.grams ? Math.round(l.grams / (s.grams * 1.03)) : 0;
  return n > 0 && weightFits(l.grams!, n * s.grams!) ? { [s.id]: n } : null;
}

export function check(l: Listing, r: Recipe, skus: Sku[]): Check[] {
  const g = goods(r, skus, "grams"), p = goods(r, skus, "price"), n = units(r);
  const out: Check[] = [];

  if (l.grams == null || g == null) out.push({ name: "weight", state: "silent", says: l.grams == null ? "The listing has no weight." : "A SKU has no weight." });
  else {
    const [lo, hi] = weightRange(g).map(Math.round);
    out.push({ name: "weight", state: weightFits(l.grams, g) ? "agrees" : "against", says: `The listing weighs ${l.grams} g. This link should weigh ${lo} to ${hi} g.` });
  }

  const count = readCount(l.title, skus), byPart = parts(clean(l.title, skus), skus);
  const partsOff = count === n && Object.entries(byPart).find(([id, q]) => r[id] !== q);
  out.push(partsOff ? { name: "count", state: "against", says: `The title says ${partsOff[1]} ${skus.find((s) => s.id === partsOff[0])!.variant}. This link has ${r[partsOff[0]] ?? 0}.` } : count === null
    ? { name: "count", state: "silent", says: "The title hints at more than one unit but gives no clear number." }
    : { name: "count", state: count === n ? "agrees" : "against", says: `The title says ${count} ${count === 1 ? "unit" : "units"}. This link has ${n}.` });

  out.push(variantCheck(l, r, skus));

  if (l.price == null || !p) out.push({ name: "price", state: "silent", says: "The listing has no price." });
  else {
    const ratio = l.price / p;
    out.push({ name: "price", state: ratio >= 0.6 && ratio <= 1.4 ? "agrees" : "against", says: `The listing costs $${l.price.toFixed(2)}. The units in this link sell for $${p.toFixed(2)}.` });
  }
  return out;
}

function variantCheck(l: Listing, r: Recipe, skus: Sku[]): Check {
  const t = clean(l.title, skus), here = inTitle(t, skus);
  const say = (state: State, says: string): Check => ({ name: "variant", state, says });
  if (!here.length) return say("silent", "The title names no product in the catalog.");
  const mine = skus.filter((s) => r[s.id]);
  const extra = here.find((s) => !mine.some((m) => m.family === s.family));
  if (extra) return say("against", `The title also names ${extra.family}. This link has none.`);
  const stray = mine.find((m) => !here.includes(m));
  if (stray) return say("against", `The title does not name ${stray.family}.`);
  for (const m of mine) {
    const members = here.filter((s) => s.family === m.family), hits = members.filter((s) => named(t, s));
    if (members.length === 1) continue;
    if (!hits.length) return say("silent", `The title does not say which ${m.family}.`);
    const other = hits.find((h) => !r[h.id]);
    if (!hits.includes(m) || other) return say("against", `The title says ${hits.map((h) => h.variant).join(" and ")}. This link is ${mine.map((x) => x.variant).join(" and ")}.`);
  }
  return say("agrees", `The title names ${mine.map((m) => m.name).join(" and ")}.`);
}
