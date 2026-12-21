export const COVERAGES = ["GL", "AUTO", "WC", "UMBRELLA"] as const;
export type Coverage = (typeof COVERAGES)[number];

export interface Tenant { _id: string; name: string; requirements: { coverage: Coverage; minLimit: number }[] }
export interface Vendor { _id: string; tenantId: string; name: string; trade: string }
export interface Certificate {
  _id: string; tenantId: string; vendorId: string; coverage: Coverage;
  limit: number; issuedOn: string; expiresOn: string; insurer: string;
}

export const TENANTS: Tenant[] = [
  { _id: "t-county", name: "Lakeside County facilities", requirements: [
    { coverage: "GL", minLimit: 1_000_000 }, { coverage: "AUTO", minLimit: 500_000 }, { coverage: "WC", minLimit: 500_000 } ] },
  { _id: "t-builders", name: "Harbor Builders", requirements: [
    { coverage: "GL", minLimit: 2_000_000 }, { coverage: "WC", minLimit: 1_000_000 }, { coverage: "UMBRELLA", minLimit: 5_000_000 } ] },
  { _id: "t-property", name: "Northgate Property Group", requirements: [
    { coverage: "GL", minLimit: 1_000_000 }, { coverage: "AUTO", minLimit: 1_000_000 } ] },
];

const TRADES = ["Electrical", "HVAC", "Roofing", "Janitorial", "Landscaping", "Plumbing", "Security", "Elevator service"];
const INSURERS = ["Cedar Mutual", "Pinecrest Casualty", "Bayline Indemnity", "Ironwood Assurance"];
const LIMITS = [250_000, 500_000, 1_000_000, 2_000_000, 5_000_000];
const DAY = 86_400_000;

export const iso = (ms: number): string => new Date(ms).toISOString().slice(0, 10);
export const todayIso = (): string => iso(Date.now());

function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface Dataset { tenants: Tenant[]; vendors: Vendor[]; certificates: Certificate[] }

export function generate(today: string, vendorsPerTenant = 250, historyYears = 8): Dataset {
  const rand = rng(20261220);
  const pick = <T>(xs: readonly T[]): T => xs[Math.floor(rand() * xs.length)];
  const base = Date.parse(today);
  const vendors: Vendor[] = [];
  const certificates: Certificate[] = [];
  let certSeq = 0;
  for (const t of TENANTS) {
    for (let i = 0; i < vendorsPerTenant; i++) {
      const v: Vendor = { _id: `${t._id}-v${i}`, tenantId: t._id, name: `${pick(["Anchor", "Brightline", "Cobalt", "Delta", "Evergreen", "Fairway", "Granite", "Harbor"])} ${pick(TRADES)} ${i}`, trade: pick(TRADES) };
      vendors.push(v);
      for (const coverage of COVERAGES) {
        const required = t.requirements.find((r) => r.coverage === coverage);
        if (!required && rand() < 0.5) continue;
        const missing = required && rand() < 0.04;
        if (missing) continue;
        const roll = rand();
        const currentOffset = roll < 0.12 ? -Math.floor(5 + rand() * 120) : roll < 0.3 ? Math.floor(1 + rand() * 30) : Math.floor(31 + rand() * 330);
        const weak = required && rand() < 0.08;
        for (let y = historyYears - 1; y >= 0; y--) {
          const expires = base + (currentOffset - y * 365) * DAY;
          const limit = y === 0 && weak ? Math.max(100_000, required!.minLimit / 2) : pick(LIMITS.filter((l) => l >= (required?.minLimit ?? 250_000)));
          certificates.push({ _id: `c${certSeq++}`, tenantId: t._id, vendorId: v._id, coverage, limit, issuedOn: iso(expires - 365 * DAY), expiresOn: iso(expires), insurer: pick(INSURERS) });
        }
      }
    }
  }
  return { tenants: TENANTS, vendors, certificates };
}
