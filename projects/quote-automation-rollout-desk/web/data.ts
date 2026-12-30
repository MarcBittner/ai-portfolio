export type Part = { part: string; name: string; unitCost: number; stock: number; exportControlled: boolean; needsCert: boolean; certOnFile: boolean };
export type Customer = { id: string; name: string; tier: "A" | "B"; exportLicence: boolean };
export type Line = {
  id: number; customer: string; part: string; qty: number; lastPrice: number; priceAgeDays: number;
  buyerAction: "quoted" | "held" | "declined"; buyerPrice: number | null; buyerNote: string;
  hRead: number; hPrice: number; hStock: number; hCert: number; hApprove: number;
};
export type Dataset = { parts: Part[]; customers: Customer[]; lines: Line[] };

// How the made-up buyer prices: the answer the automation is replayed against.
const LIST_MARKUP = 1.32;
const TIER_A_DISCOUNT = 0.04;
const MIN_MARGIN = 0.18;
const PRICE_FRESH_DAYS = 90;
const NEGOTIATE_ABOVE = 25000;

const cents = (n: number) => Math.round(n * 100) / 100;

export function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const NAMES = ["Hex bolt, titanium", "Self-locking nut", "Flat washer set", "Hydraulic hose assembly", "Circular connector", "Relay, 28 V", "Blind rivet pack", "Seal kit", "Bearing, flanged", "Clamp, cushioned"];
const CUSTOMERS: Customer[] = [
  { id: "C1", name: "Northfield Airframe (made up)", tier: "A", exportLicence: true },
  { id: "C2", name: "Lakeside Avionics (made up)", tier: "B", exportLicence: true },
  { id: "C3", name: "Harbor MRO (made up)", tier: "A", exportLicence: false },
  { id: "C4", name: "Prairie Defense Systems (made up)", tier: "B", exportLicence: true },
  { id: "C5", name: "Ridge Industrial (made up)", tier: "B", exportLicence: false },
];

export function makeData(seed = 7): Dataset {
  const r = rng(seed);
  const int = (a: number, b: number) => a + Math.floor(r() * (b - a + 1));
  const pick = <T,>(xs: T[]) => xs[int(0, xs.length - 1)];
  const parts: Part[] = Array.from({ length: 40 }, (_, i) => ({
    part: `DMO-${1000 + i * 7}`,
    name: NAMES[i % NAMES.length],
    unitCost: cents(i % 9 === 4 ? 180 + r() * 420 : 2 + r() * 90),
    stock: int(40, 900),
    exportControlled: i % 8 === 3,
    needsCert: i % 3 !== 0,
    certOnFile: i % 11 !== 5,
  }));
  const lines: Line[] = [];
  for (let id = 1; id <= 240; id++) {
    const p = pick(parts);
    const c = pick(CUSTOMERS);
    const qty = r() < 0.07 ? int(300, 1200) : int(5, 120);
    const priceAgeDays = r() < 0.6 ? int(3, PRICE_FRESH_DAYS) : int(PRICE_FRESH_DAYS + 1, 700);
    const disc = c.tier === "A" ? 1 - TIER_A_DISCOUNT : 1;
    // An old price was set against an older, lower cost.
    const drift = priceAgeDays > PRICE_FRESH_DAYS ? 1 - Math.min(0.22, priceAgeDays / 2500) : 1;
    const thin = r() < 0.05 ? 0.86 : 1;
    const lastPrice = cents(p.unitCost * LIST_MARKUP * drift * thin);
    const reusable = priceAgeDays <= PRICE_FRESH_DAYS && (lastPrice * disc - p.unitCost) / (lastPrice * disc) >= MIN_MARGIN;
    let buyerPrice: number | null = cents((reusable ? lastPrice : p.unitCost * LIST_MARKUP) * disc);
    let buyerAction: Line["buyerAction"] = "quoted";
    let buyerNote = reusable ? "Reused the recent price" : "Repriced from today's cost";
    if (p.exportControlled && !c.exportLicence) [buyerAction, buyerPrice, buyerNote] = ["declined", null, "Export controlled part, customer has no licence on file"];
    else if (p.needsCert && !p.certOnFile) [buyerAction, buyerPrice, buyerNote] = ["held", null, "No traceability certificate on file"];
    else if (qty > p.stock) [buyerAction, buyerPrice, buyerNote] = ["held", null, "Not enough stock, asked the supplier"];
    else if (qty * buyerPrice > NEGOTIATE_ABOVE) [buyerPrice, buyerNote] = [cents(buyerPrice * 0.93), "Large line, negotiated by phone"];
    lines.push({
      id, customer: c.id, part: p.part, qty, lastPrice, priceAgeDays, buyerAction, buyerPrice, buyerNote,
      hRead: cents(0.5 + r() * 3), hPrice: cents(reusable ? 1 + r() * 4 : 6 + r() * 18), hStock: cents(0.3 + r() * 2),
      hCert: cents(p.needsCert ? 2 + r() * 14 : 0), hApprove: cents(1 + r() * 9),
    });
  }
  return { parts, customers: CUSTOMERS, lines };
}
