import { CATEGORIES } from "./types.ts";

const CITIES: [string, string, number, number][] = [
  ["New York", "NY", 40.71, -74.0], ["Newark", "NJ", 40.73, -74.17], ["Philadelphia", "PA", 39.95, -75.16],
  ["Boston", "MA", 42.36, -71.06], ["Baltimore", "MD", 39.29, -76.61], ["Pittsburgh", "PA", 40.44, -80.0],
  ["Cleveland", "OH", 41.5, -81.69], ["Chicago", "IL", 41.88, -87.63], ["Atlanta", "GA", 33.75, -84.39],
  ["Miami", "FL", 25.76, -80.19], ["Houston", "TX", 29.76, -95.37], ["Dallas", "TX", 32.78, -96.8],
  ["Denver", "CO", 39.74, -104.99], ["Phoenix", "AZ", 33.45, -112.07], ["Los Angeles", "CA", 34.05, -118.24],
  ["Oakland", "CA", 37.8, -122.27], ["Seattle", "WA", 47.61, -122.33], ["Detroit", "MI", 42.33, -83.05],
];
const KIND = ["Food Bank", "Community Pantry", "Family Center", "Shelter", "Outreach Mission", "Neighbors Fund", "Youth Alliance", "Relief Network"];
const LEAD = ["Harbor", "Riverside", "Oak", "Union", "Grace", "Hope", "Lakeview", "Cedar", "Summit", "Bridge", "Maple", "Eastside", "Westgate", "Pioneer"];

export function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const addDays = (base: Date, n: number) => new Date(base.getTime() + n * 86_400_000).toISOString().slice(0, 10);

export function charityRows(n: number, asOf: Date) {
  const r = rng(7);
  const pick = <T,>(a: readonly T[]) => a[Math.floor(r() * a.length)];
  return Array.from({ length: n }, (_, i) => {
    const [city, state, lat, lon] = pick(CITIES);
    const cats = CATEGORIES.filter(() => r() < 0.34);
    if (!cats.length) cats.push(pick(CATEGORIES));
    const revoked = r() < 0.04;
    return {
      id: i + 1,
      name: `${pick(LEAD)} ${pick(KIND)} ${i + 1}`,
      city,
      state,
      lat: lat + (r() - 0.5) * 0.5,
      lon: lon + (r() - 0.5) * 0.5,
      categories: cats,
      cold_storage: r() < 0.3,
      weekly_capacity_lbs: 400 + Math.floor(r() * r() * 9000),
      tax_status: revoked ? "revoked" : "active",
      verified_until: addDays(asOf, r() < 0.07 ? -Math.floor(r() * 200) - 1 : 30 + Math.floor(r() * 500)),
      people_served: 80 + Math.floor(r() * 4000),
    };
  });
}

const PRODUCTS: [string, string, string, number, boolean, number][] = [
  ["Northgate Foods", "Shelf-stable pasta, 12-count cases", "packaged food", 9000, false, 1.1],
  ["Brightfield Grocers", "Bagged salad and greens", "fresh produce", 4200, true, 1.8],
  ["Alder & Row", "Winter jackets, overstock", "apparel", 2600, false, 14],
  ["Clearwater Care", "Soap, shampoo, toothpaste", "hygiene", 3100, false, 3.4],
  ["Hearthline Home", "Towels and bedding sets", "household", 5200, false, 5.2],
  ["Pencilworks", "Backpacks and notebooks", "school supplies", 1800, false, 4.0],
  ["Valley Dairy", "Yogurt cups, 3 days to date", "fresh produce", 6500, true, 2.2],
  ["Northgate Foods", "Canned soup, label misprint", "packaged food", 14000, false, 0.9],
];

export function donationRows(asOf: Date) {
  const days = [60, 4, 120, 400, 300, 200, 3, 180];
  const origins = [CITIES[0], CITIES[2], CITIES[7], CITIES[14], CITIES[8], CITIES[3], CITIES[11], CITIES[16]];
  return PRODUCTS.map(([brand, product, category, lbs, cold, v], i) => ({
    id: i + 1, brand, product, category, lbs, value_per_lb: v, cold_chain: cold,
    origin_city: `${origins[i][0]}, ${origins[i][1]}`, lat: origins[i][2], lon: origins[i][3], expires_on: addDays(asOf, days[i]),
  }));
}
