export interface Override { daysAgo: number; from: number; to: number }
export interface Account {
  id: string;
  name: string;
  segment: "SMB" | "Mid-market" | "Enterprise";
  arr: number;
  csm: string;
  health: number;
  weeklyLogins: number[];
  exportsLast30d: number;
  exportColumns: string[];
  playbooksStarted: number;
  playbooksFinished: number;
  championChangedDaysAgo: number | null;
  renewalInDays: number;
  tickets90d: number;
  overrides: Override[];
}

function rng(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const NAMES = ["Harbor Freight Co-op", "Northwind Dental", "Lumen Fitness", "Pinecrest Logistics", "Atlas Veterinary", "Brightpath Tutoring", "Copperline Energy", "Dovetail Legal", "Eastgate Realty", "Fernhill Foods", "Granite Payments", "Helix Clinics", "Ironbridge Staffing", "Juniper Cloud", "Kestrel Aviation", "Larkspur Studios", "Meridian Health", "Nimbus Telecom", "Orchard Retail", "Postmark Media", "Quarry Mining", "Riverstone Bank", "Saltmarsh Marine", "Tidewater Foods", "Umbra Security", "Vantage Staffing", "Willow Education", "Xylem Labs", "Yellowfin Travel", "Zephyr Wind", "Alder Insurance", "Birchwood Homes", "Cinder Robotics", "Driftwood Hotels", "Ember Analytics", "Foxglove Pharma", "Gable Builders", "Hollow Oak Software", "Indigo Learning", "Jasper Credit"];
const CSMS = ["Priya", "Dev", "Maren", "Tomas"];
const COLUMNS = ["health score", "last login", "renewal date", "owner", "open playbooks", "ARR"];

export function buildAccounts(): Account[] {
  const r = rng(20261214);
  return NAMES.map((name, i) => {
    const segment = i % 7 === 0 ? "Enterprise" : i % 3 === 0 ? "Mid-market" : "SMB";
    const arr = Math.round((segment === "Enterprise" ? 180 : segment === "Mid-market" ? 60 : 18) * (0.6 + r() * 0.9)) * 1000;
    const base = 6 + Math.floor(r() * 24);
    const champion = i % 4 === 1 ? 10 + Math.floor(r() * 40) : null;
    const weeklyLogins = Array.from({ length: 8 }, (_, w) => {
      const drop = champion !== null && w >= 4 ? 0.45 : 1;
      return Math.max(0, Math.round(base * drop * (0.85 + r() * 0.3)));
    });
    const exporter = i % 5 === 2;
    const started = 2 + Math.floor(r() * 8);
    const stalled = i % 6 === 3;
    const recent = weeklyLogins.slice(4).reduce((a, b) => a + b, 0) / 4;
    const health = Math.max(5, Math.min(98, Math.round(30 + recent * 2.2 + (champion !== null ? -8 : 6) + (r() * 10 - 5))));
    const overridden = i % 4 === 0 || i % 9 === 4;
    const overrides: Override[] = overridden
      ? Array.from({ length: 1 + Math.floor(r() * 3) }, () => ({ daysAgo: 1 + Math.floor(r() * 28), from: health, to: Math.min(98, health + 15 + Math.floor(r() * 20)) }))
      : [];
    return {
      id: `A${String(i + 1).padStart(2, "0")}`,
      name,
      segment,
      arr,
      csm: CSMS[i % CSMS.length] as string,
      health,
      weeklyLogins,
      exportsLast30d: exporter ? 7 + Math.floor(r() * 9) : Math.floor(r() * 3),
      exportColumns: exporter ? COLUMNS.filter((_, k) => k < 3 || r() > 0.7) : [],
      playbooksStarted: started,
      playbooksFinished: stalled ? Math.floor(started * 0.2) : Math.ceil(started * (0.6 + r() * 0.4)),
      championChangedDaysAgo: champion,
      renewalInDays: 20 + Math.floor(r() * 300),
      tickets90d: (i % 11 === 0 ? 1 : 0) + (i % 13 === 5 ? 1 : 0),
      overrides,
    };
  });
}
