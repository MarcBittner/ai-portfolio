import { EUR, GBP, KM } from "./data";
import { getPath, parseNum } from "./feed";
import { FeedId, FieldMap, Listing, Mapping, Quarantined, RawRecord, Transform } from "./types";

const MAKES = [
  "Mercedes-Benz", "Austin-Healey", "Aston Martin", "Alfa Romeo", "Land Rover", "Rolls-Royce", "De Tomaso",
  "Porsche", "Jaguar", "Ford", "Chevrolet", "Ferrari", "Lamborghini", "Volkswagen", "BMW", "DeLorean",
  "Maserati", "Triumph", "MG", "Plymouth", "Dodge", "Pontiac", "Buick", "Bentley", "Lotus", "Datsun",
];
const ALIASES: Record<string, string> = {
  mercedes: "Mercedes-Benz", merc: "Mercedes-Benz", chevy: "Chevrolet", vw: "Volkswagen",
  alfa: "Alfa Romeo", "austin healey": "Austin-Healey", jag: "Jaguar", lambo: "Lamborghini",
};

export function normaliseMake(raw: string): string {
  const k = raw.trim().toLowerCase().replace(/\s+/g, " ");
  if (ALIASES[k]) return ALIASES[k];
  return MAKES.find((m) => m.toLowerCase() === k) ?? raw.trim();
}

export function splitTitle(title: string): { year: number; make: string; model: string; trim: string } | null {
  const m = title.trim().match(/^(\d{4})\s+(.+)$/);
  if (!m) return null;
  const rest = m[2];
  const make = MAKES.find((x) => rest.toLowerCase().startsWith(x.toLowerCase() + " ")) ??
    Object.keys(ALIASES).filter((a) => rest.toLowerCase().startsWith(a + " ")).map((a) => ALIASES[a])[0];
  if (!make) return null;
  const tail = rest.slice(rest.toLowerCase().startsWith(make.toLowerCase()) ? make.length : rest.indexOf(" ")).trim().split(/\s+/);
  return { year: Number(m[1]), make, model: tail[0] ?? "", trim: tail.slice(1).join(" ") };
}

export function applyTransform(t: Transform, n: number): number {
  if (t === "km_to_mi") return Math.round(n * KM);
  if (t === "gbp_to_usd") return Math.round(n * GBP);
  if (t === "eur_to_usd") return Math.round(n * EUR);
  return n;
}

function pick(rec: RawRecord, f?: FieldMap): unknown {
  return f ? getPath(rec, f.path) : undefined;
}

const str = (v: unknown) => (v === undefined || v === null ? "" : String(v).trim());

export function mapRecord(feed: FeedId, rec: RawRecord, mapping: Mapping): { listing?: Listing; reasons: string[] } {
  const reasons: string[] = [];
  let year = parseNum(pick(rec, mapping.year));
  let make = str(pick(rec, mapping.make));
  let model = str(pick(rec, mapping.model));
  let trim = str(pick(rec, mapping.trim));
  const title = str(pick(rec, mapping.title));
  if (title && (year === null || !make || !model)) {
    const s = splitTitle(title);
    if (s) { year = s.year; make = s.make; model = s.model; trim = trim || s.trim; }
  }
  if (year === null || year < 1885 || year > 2030) reasons.push("year missing or out of range");
  if (!make) reasons.push("make missing");
  if (!model) reasons.push("model missing");

  const priceRaw = parseNum(pick(rec, mapping.price));
  const price = priceRaw === null ? null : applyTransform(mapping.price?.transform ?? "identity", priceRaw);
  if (price === null || price < 500 || price > 30_000_000) reasons.push("price missing or implausible");

  const milesRaw = parseNum(pick(rec, mapping.mileage));
  const miles = milesRaw === null ? null : applyTransform(mapping.mileage?.transform ?? "identity", milesRaw);
  if (miles === null || miles < 0 || miles > 600_000) reasons.push("mileage missing or implausible");

  const url = str(pick(rec, mapping.url));
  if (!/^https?:\/\//.test(url)) reasons.push("url missing");

  if (reasons.length) return { reasons };
  return {
    reasons,
    listing: {
      feed, lot_id: str(pick(rec, mapping.lot_id)), chassis_id: str(pick(rec, mapping.chassis_id)).toUpperCase(),
      year: year as number, make: normaliseMake(make), model, trim,
      price_usd: price as number, mileage_mi: miles as number,
      location: str(pick(rec, mapping.location)), url,
    },
  };
}

export function mapAll(feed: FeedId, records: RawRecord[], mapping: Mapping) {
  const listings: Listing[] = [];
  const quarantine: Quarantined[] = [];
  records.forEach((r, index) => {
    const out = mapRecord(feed, r, mapping);
    if (out.listing) listings.push(out.listing);
    else quarantine.push({ index, reasons: out.reasons });
  });
  return { listings, quarantine };
}

export interface Merged extends Listing {
  sources: { feed: FeedId; lot_id: string; price_usd: number }[];
  price_spread_pct: number;
  merged_by: "chassis" | "fuzzy" | "single";
}

const modelKey = (m: string) => m.toLowerCase().replace(/[^a-z0-9]/g, "");

function sameCar(a: Listing, b: Listing): "chassis" | "fuzzy" | null {
  if (a.chassis_id && b.chassis_id) return a.chassis_id === b.chassis_id ? "chassis" : null;
  if (a.year !== b.year || a.make !== b.make || modelKey(a.model) !== modelKey(b.model)) return null;
  const dm = Math.abs(a.mileage_mi - b.mileage_mi) / Math.max(a.mileage_mi, b.mileage_mi, 1);
  const dp = Math.abs(a.price_usd - b.price_usd) / Math.max(a.price_usd, b.price_usd);
  return dm <= 0.03 && dp <= 0.2 ? "fuzzy" : null;
}

export function dedupe(all: Listing[]): Merged[] {
  const out: Merged[] = [];
  for (const l of all) {
    const hit = out.find((m) => sameCar(m, l) !== null && !m.sources.some((s) => s.feed === l.feed));
    if (!hit) {
      out.push({ ...l, sources: [{ feed: l.feed, lot_id: l.lot_id, price_usd: l.price_usd }], price_spread_pct: 0, merged_by: "single" });
      continue;
    }
    const how = sameCar(hit, l) as "chassis" | "fuzzy";
    hit.sources.push({ feed: l.feed, lot_id: l.lot_id, price_usd: l.price_usd });
    if (!hit.chassis_id) hit.chassis_id = l.chassis_id;
    if (!hit.trim) hit.trim = l.trim;
    if (!hit.location) hit.location = l.location;
    hit.merged_by = hit.merged_by === "fuzzy" || how === "fuzzy" ? "fuzzy" : "chassis";
    const prices = hit.sources.map((s) => s.price_usd);
    hit.price_spread_pct = Math.round(((Math.max(...prices) - Math.min(...prices)) / Math.min(...prices)) * 100);
  }
  return out;
}
