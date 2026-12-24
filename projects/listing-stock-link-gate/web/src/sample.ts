import type { Listing, Recipe, Sku } from "./checks";

type Family = { family: string; words: string[]; code: string; grams: number; price: number; caseQty?: number; name?: string; variants: [string, string[], number, number?][] };

/* variant, words that name it, units on the shelf, grams when they differ */
const FAMILIES: Family[] = [
  { family: "Oat Bar", words: ["oat bar", "oat bars"], code: "OAT", grams: 45, price: 2.5, caseQty: 12, variants: [["Chocolate", ["chocolate"], 1840], ["Berry", ["berry"], 1320], ["Nut", ["nut"], 960]] },
  { family: "Cold Brew", words: ["cold brew"], code: "BREW", grams: 372, price: 3.5, caseQty: 12, variants: [["Original", ["original"], 720], ["Vanilla", ["vanilla"], 516]] },
  { family: "Bath Soap", words: ["bath soap", "soap"], code: "SOAP", grams: 112, price: 7, caseQty: 24, variants: [["Cedar", ["cedar"], 430], ["Citrus", ["citrus"], 388], ["Unscented", ["unscented"], 215]] },
  { family: "Soy Candle", words: ["soy candle", "candle"], code: "CNDL", grams: 318, price: 24, variants: [["Fig", ["fig"], 164], ["Amber", ["amber"], 142]] },
  { family: "Logo Tee", words: ["logo tee"], code: "TEE", grams: 182, price: 28, variants: [["Black M", ["black", "m"], 96], ["Black L", ["black", "l"], 88, 196], ["White M", ["white", "m"], 74], ["White L", ["white", "l"], 61, 196]] },
  { family: "Steel Bottle", words: ["steel bottle"], code: "BTL", grams: 294, price: 26, caseQty: 6, variants: [["Blue", ["blue"], 208], ["Green", ["green"], 177]] },
  { family: "Whey Protein", words: ["whey protein"], code: "WHEY", grams: 1085, price: 38, variants: [["Vanilla", ["vanilla"], 122], ["Cacao", ["cacao"], 109]] },
  { family: "Hydration Sachets", words: ["hydration sachets"], code: "HYD", grams: 214, price: 29, name: "Hydration Sachets 30 Count", variants: [["", [], 260]] },
];

export const SKUS: Sku[] = FAMILIES.flatMap((f, i) => f.variants.map(([variant, variantWords, onHand, grams], j) => ({
  id: `${f.code}${variant ? "-" + variant.replace(/ /g, "").slice(0, 6).toUpperCase() : ""}`, family: f.family, words: f.words, variant, variantWords,
  name: f.name ?? `${f.family} ${variant}`.trim(), barcode: `08500${i}10${j}0${(i * 3 + j * 7) % 10}`, caseBarcode: f.caseQty ? `108500${i}10${j}0${(i + j) % 10}` : undefined,
  caseQty: f.caseQty, grams: grams ?? f.grams, price: f.price, onHand,
})));

const by = (id: string) => SKUS.find((s) => s.id === id)!;

function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const AUDIT_SIZE = 800;
const CHANNELS = ["Web store", "Marketplace A", "Marketplace B"];

/** Listings that people opened and counted, with the mistakes merchants make when they fill in a barcode. */
export function makeAudit(seed = 7, size = AUDIT_SIZE): Listing[] {
  const next = random(seed), pick = <T,>(xs: T[]) => xs[Math.floor(next() * xs.length)];
  const siblings = (s: Sku) => SKUS.filter((x) => x.family === s.family && x.id !== s.id);
  return Array.from({ length: size }, (_, i) => {
    const s = pick(SKUS), n = pick([2, 3, 4, 6, 12]), kind = next();
    let title = s.name + pick(["", "", "", " | Free Shipping", " (New)"]), barcode = s.barcode, truth: Recipe = { [s.id]: 1 };
    if (kind < 0.07) barcode = "";
    else if (kind < 0.13) { title = `${s.name} ${pick([`${n} Pack`, `Pack of ${n}`, `(${n}-Pack)`])}`; truth = { [s.id]: n }; barcode = ""; }
    else if (kind < 0.17) { title = `${s.name} ${pick([`${n} Pack`, `Pack of ${n}`, `x ${n}`])}`; truth = { [s.id]: n }; }
    else if (kind < 0.18) { title = `${s.name}${pick([" Family Stash", " Value Bundle", ", Stock Up"])}`; truth = { [s.id]: n }; }
    else if (kind < 0.184) truth = { [s.id]: n };
    else if (kind < 0.224 && s.caseBarcode) { title = `${s.name} Case of ${s.caseQty}`; truth = { [s.id]: s.caseQty! }; barcode = s.caseBarcode; }
    else if (kind < 0.236 && s.caseBarcode) barcode = s.caseBarcode;
    else if (kind < 0.262 && siblings(s).length) barcode = pick(siblings(s)).barcode;
    else if (kind < 0.29 && siblings(s).length) {
      const other = pick(siblings(s));
      title = `${s.family} Set, ${s.variant} and ${other.variant}`;
      truth = { [s.id]: 1, [other.id]: 1 };
      if (next() < 0.5) barcode = "";
    } else if (kind < 0.33 && s.variant) title = s.family;
    const goods = Object.entries(truth).reduce((a, [id, q]) => a + q * by(id).grams!, 0);
    const price = Object.entries(truth).reduce((a, [id, q]) => a + q * by(id).price, 0);
    const stale = next() < 0.02, noWeight = next() < 0.05, promo = next();
    return {
      id: `A${i + 1}`, channel: pick(CHANNELS), title, barcode, truth,
      grams: noWeight ? null : Math.round((stale ? s.grams! : goods) * (1 + next() * 0.05) + next() * 18),
      price: Math.round(price * (promo < 0.09 ? 0.5 : promo < 0.12 ? 1.6 : 0.9 + next() * 0.2) * 100) / 100,
      sold: Math.floor(-Math.log(1 - next()) * 9) + 1,
    };
  });
}

const fresh = (id: string, channel: string, title: string, barcode: string, grams: number | null, price: number, sold: number): Listing => {
  const s = SKUS.find((x) => x.barcode === barcode), c = SKUS.find((x) => x.caseBarcode === barcode);
  return { id, channel, title, barcode, grams, price, sold, linked: s ? { [s.id]: 1 } : c ? { [c.id]: c.caseQty! } : undefined };
};

/** Today's work list. A listing with a known barcode went live on the barcode rule and has sold since. */
export const NEW: Listing[] = [
  fresh("N1", "Marketplace A", "Oat Bar Chocolate, two boxes of six", by("OAT-CHOCOL").barcode, 577, 27.5, 61),
  fresh("N2", "Web store", "Bath Soap Cedar", by("SOAP-CITRUS").barcode, 121, 7, 34),
  fresh("N3", "Marketplace B", "Oat Bar Variety (4 Chocolate, 4 Berry, 4 Nut)", by("OAT-BERRY").barcode, 571, 29, 18),
  fresh("N4", "Marketplace A", "Steel Bottle Blue", by("BTL-BLUE").caseBarcode!, 306, 26, 9),
  fresh("N5", "Web store", "Whey Protein Vanilla", by("WHEY-VANILL").barcode, 1130, 38, 22),
  fresh("N6", "Marketplace B", "Soy Candle Fig and Bath Soap Cedar gift set", "", 452, 31, 0),
  fresh("N7", "Marketplace A", "Cold Brew Original Case of 12", by("BREW-ORIGIN").caseBarcode!, 4610, 40, 14),
  fresh("N8", "Web store", "Hydration Sachets 30 Count", by("HYD").barcode, 226, 29, 41),
  fresh("N9", "Marketplace B", "Logo Tee Black M", by("TEE-BLACKM").barcode, 190, 19, 27),
  fresh("N10", "Marketplace A", "Cold Brew Vanilla", by("BREW-VANILL").barcode, null, 3.5, 12),
];
