import { FeedId, Mapping, RawRecord } from "./types";

export interface Vehicle {
  id: number; chassis: string; year: number; make: string; model: string; trim: string;
  price: number; mileage: number; city: string; state: string;
}

const V = (id: number, chassis: string, year: number, make: string, model: string, trim: string,
  price: number, mileage: number, city: string, state: string): Vehicle =>
  ({ id, chassis, year, make, model, trim, price, mileage, city, state });

export const VEHICLES: Vehicle[] = [
  V(0, "9118201577", 1967, "Porsche", "911S", "Coupe", 112500, 48200, "Monterey", "CA"),
  V(1, "WDB1980427", 1956, "Mercedes-Benz", "300SL", "Gullwing", 1385000, 61200, "Scottsdale", "AZ"),
  V(2, "XKE1E15234", 1964, "Jaguar", "E-Type", "Series 1 Roadster", 148000, 72100, "Amelia Island", "FL"),
  V(3, "9F02R1234", 1969, "Ford", "Mustang", "Boss 429", 410000, 31800, "Kissimmee", "FL"),
  V(4, "194677S1048", 1967, "Chevrolet", "Corvette", "Stingray 427", 187000, 55400, "Pebble Beach", "CA"),
  V(5, "DB5C2290", 1965, "Aston Martin", "DB5", "Saloon", 905000, 42700, "Monterey", "CA"),
  V(6, "AR1490231", 1969, "Alfa Romeo", "Giulia", "Sprint GTA", 215000, 38900, "Scottsdale", "AZ"),
  V(7, "HBJ8L2201", 1962, "Austin-Healey", "3000", "Mk II BJ7", 74500, 66300, "Auburn", "IN"),
  V(8, "LP400S3124", 1974, "Lamborghini", "Countach", "LP400", 1120000, 19800, "Amelia Island", "FL"),
  V(9, "ZFFLM1B0021", 1985, "Ferrari", "Testarossa", "Monospecchio", 189000, 24600, "Greenwich", "CT"),
  V(10, "U15BKM0771", 1971, "Ford", "Bronco", "Sport", 98000, 61000, "Scottsdale", "AZ"),
  V(11, "1G1YY2185", 1968, "Chevrolet", "Camaro", "Z/28", 132000, 44800, "Kissimmee", "FL"),
  V(12, "WP0JB0924", 1973, "Porsche", "911", "Carrera RS 2.7", 790000, 36400, "Monterey", "CA"),
  V(13, "VWC1T3350", 1963, "Volkswagen", "Beetle", "Ragtop", 31500, 52900, "Auburn", "IN"),
  V(14, "FIA365B7720", 1967, "Ferrari", "365", "GTB/4 Daytona", 1950000, 28700, "Pebble Beach", "CA"),
  V(15, "MIU400S1109", 1969, "Lamborghini", "Miura", "P400 S", 1650000, 33100, "Scottsdale", "AZ"),
  V(16, "BM3200CS55", 1963, "BMW", "3200", "CS Bertone", 118000, 47300, "Auburn", "IN"),
  V(17, "DMC12B4410", 1981, "DeLorean", "DMC-12", "5-speed", 64000, 17200, "Kissimmee", "FL"),
];

export const FEEDS: FeedId[] = ["auction-house-a", "dealer-b", "venue-c"];

export const FEED_LABEL: Record<FeedId, string> = {
  "auction-house-a": "Auction house A (JSON lots)",
  "dealer-b": "Dealer B (JSON inventory)",
  "venue-c": "Venue C (semicolon CSV)",
};

export const FEED_FORMAT: Record<FeedId, "json" | "csv"> = {
  "auction-house-a": "json", "dealer-b": "json", "venue-c": "csv",
};

const A_IDS = [0, 1, 2, 3, 4, 5, 6, 7, 8];
const B_IDS = [2, 3, 4, 5, 9, 10, 11, 12, 13];
const C_IDS = [0, 1, 6, 7, 8, 9, 10, 11, 12, 13];
export const C_ONLY_IDS = [14, 15, 16, 17];

export const GBP = 1.27;
export const EUR = 1.08;
export const KM = 0.621371;

const byId = (ids: number[]) => ids.map((i) => VEHICLES[i]);
const round = (n: number, to: number) => Math.round(n / to) * to;

export function baselineRecords(feed: FeedId, ids?: number[]): RawRecord[] {
  if (feed === "auction-house-a") {
    return byId(ids ?? A_IDS).map((v) => ({
      lot_id: `A-${1000 + v.id}`,
      vin: v.chassis,
      title: `${v.year} ${v.make} ${v.model} ${v.trim}`,
      hammer_price: round(v.price * 0.98, 500),
      odometer_mi: v.mileage,
      city: `${v.city}, ${v.state}`,
      url: `https://auction-a.example/lots/${1000 + v.id}`,
    }));
  }
  if (feed === "dealer-b") {
    const alias: Record<string, string> = { "Mercedes-Benz": "Mercedes", Chevrolet: "Chevy", Volkswagen: "VW" };
    return byId(ids ?? B_IDS).map((v) => ({
      stock_no: `B${200 + v.id}`,
      vin: v.id === 3 ? "" : v.chassis,
      year: v.year,
      make: alias[v.make] ?? v.make,
      model: v.model,
      trim: v.trim,
      asking_usd: round(v.price * 1.02, 500),
      miles: v.mileage,
      dealer_city: `${v.city}, ${v.state}`,
      link: `https://dealer-b.example/stock/${200 + v.id}`,
    }));
  }
  return byId(ids ?? C_IDS).map((v) => ({
    lot_ref: `C-${300 + v.id}`,
    chassis: v.chassis,
    year: v.year,
    make: v.make,
    model: v.model,
    price_gbp: round((v.price * 0.98) / GBP, 100),
    mileage: v.mileage,
    location: `${v.city}, ${v.state}`,
    details_url: `https://venue-c.example/lot/${300 + v.id}`,
  }));
}

export const BASELINE_MAPPING: Record<FeedId, Mapping> = {
  "auction-house-a": {
    lot_id: { path: "lot_id", transform: "identity" },
    chassis_id: { path: "vin", transform: "identity" },
    title: { path: "title", transform: "identity" },
    price: { path: "hammer_price", transform: "identity" },
    mileage: { path: "odometer_mi", transform: "identity" },
    location: { path: "city", transform: "identity" },
    url: { path: "url", transform: "identity" },
  },
  "dealer-b": {
    lot_id: { path: "stock_no", transform: "identity" },
    chassis_id: { path: "vin", transform: "identity" },
    year: { path: "year", transform: "identity" },
    make: { path: "make", transform: "identity" },
    model: { path: "model", transform: "identity" },
    trim: { path: "trim", transform: "identity" },
    price: { path: "asking_usd", transform: "identity" },
    mileage: { path: "miles", transform: "identity" },
    location: { path: "dealer_city", transform: "identity" },
    url: { path: "link", transform: "identity" },
  },
  "venue-c": {
    lot_id: { path: "lot_ref", transform: "identity" },
    chassis_id: { path: "chassis", transform: "identity" },
    year: { path: "year", transform: "identity" },
    make: { path: "make", transform: "identity" },
    model: { path: "model", transform: "identity" },
    price: { path: "price_gbp", transform: "gbp_to_usd" },
    mileage: { path: "mileage", transform: "identity" },
    location: { path: "location", transform: "identity" },
    url: { path: "details_url", transform: "identity" },
  },
};

export function serialize(feed: FeedId, records: RawRecord[]): string {
  if (FEED_FORMAT[feed] === "json") {
    const key = feed === "auction-house-a" ? "lots" : "inventory";
    return JSON.stringify({ [key]: records }, null, 1);
  }
  const cols = Object.keys(records[0] ?? {});
  return [cols.join(";"), ...records.map((r) => cols.map((c) => String(r[c] ?? "")).join(";"))].join("\n");
}
