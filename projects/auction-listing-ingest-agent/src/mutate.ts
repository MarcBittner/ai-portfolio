import { applyTransform } from "./canon";
import { C_ONLY_IDS, baselineRecords, EUR, KM } from "./data";
import { Canon, FeedId, Mapping, RawRecord } from "./types";

export interface Change { recs: RawRecord[]; map: Mapping | null }
export type Mutation = (feed: FeedId, recs: RawRecord[], map: Mapping) => Change;

const rename = (recs: RawRecord[], from: string, to: string) =>
  recs.map((r) => Object.fromEntries(Object.entries(r).map(([k, v]) => [k === from ? to : k, v])));
const drop = (recs: RawRecord[], keys: string[]) =>
  recs.map((r) => Object.fromEntries(Object.entries(r).filter(([k]) => !keys.includes(k))));
const withPath = (map: Mapping, t: Canon, path: string, transform?: "identity" | "km_to_mi" | "gbp_to_usd" | "eur_to_usd"): Mapping => ({
  ...map, [t]: { path, transform: transform ?? map[t]?.transform ?? "identity" },
});
const short = (f: FeedId) => (f === "auction-house-a" ? 0 : f === "dealer-b" ? 1 : 2);

function renameField(recs: RawRecord[], map: Mapping, t: Canon, to: string): Change {
  return { recs: rename(recs, map[t]!.path, to), map: withPath(map, t, to) };
}

export const renameReadable: Mutation = (feed, recs, map) => {
  const i = short(feed);
  let c: Change = { recs, map };
  c = renameField(c.recs, c.map!, "price", ["final_bid", "list_price", "amount_gbp"][i]);
  c = renameField(c.recs, c.map!, "mileage", ["odo_reading", "odometer", "odo"][i]);
  c = renameField(c.recs, c.map!, "chassis_id", ["chassis_no", "frame_no", "serial"][i]);
  return c;
};

export const renameOpaque: Mutation = (_f, recs, map) => {
  let c: Change = { recs, map };
  const cols: [Canon, string][] = [["chassis_id", "f1"], ["price", "f2"], ["mileage", "f3"], ["location", "f4"], ["url", "f5"]];
  for (const [t, n] of cols) c = renameField(c.recs, c.map!, t, n);
  return c;
};

export const nestPrice: Mutation = (feed, recs, map) => {
  const key = ["sale", "pricing", "sale"][short(feed)];
  const old = map.price!.path;
  const cur = feed === "venue-c" ? "GBP" : "USD";
  const out = recs.map((r) => {
    const { [old]: v, ...rest } = r;
    return { ...rest, [key]: { amount: v, currency: cur } };
  });
  return { recs: out, map: withPath(map, "price", `${key}.amount`) };
};

export const unitKm: Mutation = (feed, recs, map) => {
  const m = map.mileage!;
  const conv = (v: unknown) => Math.round(applyTransform(m.transform, Number(v)) / KM);
  const converted = recs.map((r) => ({ ...r, [m.path]: conv(r[m.path]) }));
  if (feed === "dealer-b") return { recs: converted, map: withPath(map, "mileage", m.path, "km_to_mi") };
  const name = feed === "auction-house-a" ? "odometer_km" : "distance";
  return { recs: rename(converted, m.path, name), map: withPath(map, "mileage", name, "km_to_mi") };
};

export const currencyEur: Mutation = (feed, recs, map) => {
  const p = map.price!;
  const eur = (v: unknown) => Math.round(applyTransform(p.transform, Number(v)) / EUR / 100) * 100;
  const converted = recs.map((r) => ({ ...r, [p.path]: eur(r[p.path]) }));
  if (feed === "auction-house-a") return { recs: converted, map: withPath(map, "price", p.path, "eur_to_usd") };
  if (feed === "dealer-b") return { recs: rename(converted, p.path, "asking_eur"), map: withPath(map, "price", "asking_eur", "eur_to_usd") };
  const fmt = (n: number) => `${new Intl.NumberFormat("de-DE").format(n)},00 €`;
  const euro = converted.map((r) => ({ ...r, [p.path]: fmt(Number(r[p.path])) }));
  return { recs: rename(euro, p.path, "price"), map: withPath(map, "price", "price", "eur_to_usd") };
};

export const reshapeTitle: Mutation = (feed, recs, map) => {
  if (feed === "auction-house-a") {
    const out = recs.map((r) => {
      const t = String(r[map.title!.path]);
      const [year, ...rest] = t.split(" ");
      const tail = t.replace(/^\d{4}\s+/, "");
      const make = ["Mercedes-Benz", "Austin-Healey", "Aston Martin", "Alfa Romeo"].find((m) => tail.startsWith(m + " ")) ?? rest[0];
      const words = tail.slice(make.length).trim().split(/\s+/);
      const { [map.title!.path]: _drop, ...others } = r;
      return { ...others, year: Number(year), make, model: words[0], trim: words.slice(1).join(" ") };
    });
    const { title: _t, ...rest } = map;
    return { recs: out, map: { ...rest, year: { path: "year", transform: "identity" }, make: { path: "make", transform: "identity" }, model: { path: "model", transform: "identity" }, trim: { path: "trim", transform: "identity" } } };
  }
  const name = feed === "dealer-b" ? "description" : "vehicle";
  const out = recs.map((r) => {
    const t = [r[map.year!.path], r[map.make!.path], r[map.model!.path], map.trim ? r[map.trim.path] : ""].filter(Boolean).join(" ");
    return { ...drop([r], [map.year!.path, map.make!.path, map.model!.path, map.trim?.path ?? ""])[0], [name]: t };
  });
  const { year: _y, make: _m, model: _mo, trim: _tr, ...rest } = map;
  return { recs: out, map: { ...rest, title: { path: name, transform: "identity" } } };
};

export const dropPrice: Mutation = (_f, recs, map) => ({ recs: drop(recs, [map.price!.path]), map: null });

export const unchanged: Mutation = (_f, recs, map) => ({ recs, map });

export const ambiguousNewLots = (): { recs: RawRecord[]; map: null } => {
  const recs = baselineRecords("venue-c", C_ONLY_IDS).map((r) => {
    const usd = applyTransform("gbp_to_usd", Number(r.price_gbp));
    const reserve = Math.round((usd * 0.8) / 1000) * 1000;
    return {
      ref: r.lot_ref, chassis: r.chassis, year: r.year, make: r.make, model: r.model,
      reserve: `$${new Intl.NumberFormat("en-US").format(reserve)}`,
      result: `$${new Intl.NumberFormat("en-US").format(usd)}`,
      odo: r.mileage, where: r.location, link: r.details_url,
    };
  });
  return { recs, map: null };
};

export interface MutationClass { id: string; label: string; run: Mutation; expectAbstain?: boolean }

export const CLASSES: MutationClass[] = [
  { id: "control", label: "feed unchanged (control)", run: unchanged },
  { id: "rename-readable", label: "fields renamed, names still readable", run: renameReadable },
  { id: "rename-opaque", label: "fields renamed to opaque names", run: renameOpaque },
  { id: "nested", label: "price moved into a nested object", run: nestPrice },
  { id: "unit-km", label: "odometer switched to kilometres", run: unitKm },
  { id: "currency", label: "price switched currency", run: currencyEur },
  { id: "reshape", label: "title split / merged across fields", run: reshapeTitle },
  { id: "dropped", label: "price field removed (must abstain)", run: dropPrice, expectAbstain: true },
];

export const compose = (...ms: Mutation[]): Mutation => (feed, recs, map) => {
  let c: Change = { recs, map };
  for (const m of ms) {
    if (!c.map) break;
    c = m(feed, c.recs, c.map);
  }
  return c;
};
