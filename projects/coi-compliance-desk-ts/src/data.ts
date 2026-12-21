import type { Certificate, Tenant } from "./types.ts";
import { addDays } from "./rules.ts";

export const TENANTS: Tenant[] = [
  {
    id: "harbor-properties",
    name: "Harbor Properties",
    kind: "company",
    expiringWithinDays: 30,
    requirements: [
      { coverage: "general_liability", minLimit: 1_000_000, additionalInsured: true },
      { coverage: "workers_comp", minLimit: 500_000, additionalInsured: false },
      { coverage: "auto", minLimit: 1_000_000, additionalInsured: false },
    ],
  },
  {
    id: "riverton-city",
    name: "City of Riverton",
    kind: "government",
    expiringWithinDays: 45,
    requirements: [
      { coverage: "general_liability", minLimit: 2_000_000, additionalInsured: true },
      { coverage: "workers_comp", minLimit: 1_000_000, additionalInsured: false },
      { coverage: "auto", minLimit: 1_000_000, additionalInsured: true },
      { coverage: "umbrella", minLimit: 5_000_000, additionalInsured: true },
    ],
  },
  {
    id: "lakeview-county",
    name: "Lakeview County",
    kind: "government",
    expiringWithinDays: 60,
    requirements: [
      { coverage: "general_liability", minLimit: 1_000_000, additionalInsured: true },
      { coverage: "workers_comp", minLimit: 1_000_000, additionalInsured: false },
    ],
  },
];

const SIZES: Record<string, number> = { "harbor-properties": 30_000, "riverton-city": 14_000, "lakeview-county": 6_000 };
const LIMITS = [500_000, 1_000_000, 2_000_000, 5_000_000];
const WORDS = ["Cedar", "Summit", "Atlas", "Keystone", "Bluebird", "Ironwood", "Northgate", "Redfern", "Alder", "Pioneer", "Granite", "Willow", "Harvest", "Tidewater", "Copper"];
const TRADES = ["Electric", "Roofing", "HVAC", "Paving", "Janitorial", "Plumbing", "Security", "Landscaping", "Elevator", "Fire Protection"];

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export function vendorName(i: number): string {
  return `${WORDS[i % WORDS.length]} ${TRADES[Math.floor(i / WORDS.length) % TRADES.length]} ${Math.floor(i / (WORDS.length * TRADES.length)) + 1}`;
}

export function seedCertificates(today: string): Certificate[] {
  const out: Certificate[] = [];
  const r = rng(20261219);
  for (const t of TENANTS) {
    const n = SIZES[t.id];
    const vendors = Math.floor(n / 3);
    for (let i = 0; i < n; i++) {
      const req = t.requirements[Math.floor(r() * t.requirements.length)];
      const cov = req.coverage;
      const offset = Math.floor(r() * 460) - 55;
      let limit = req.minLimit;
      if (r() < 0.07) limit = LIMITS[Math.floor(r() * 2)] / 2;
      out.push({
        _id: `${t.id.slice(0, 3)}-${String(i).padStart(5, "0")}`,
        tenantId: t.id,
        vendor: vendorName(Math.floor(r() * vendors)),
        coverage: cov,
        limit,
        additionalInsured: r() > 0.08,
        expiresOn: addDays(today, offset),
      });
    }
  }
  return out;
}
