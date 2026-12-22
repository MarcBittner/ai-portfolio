// Every account, person, figure and price here is invented.
export const PRODUCTS = ["Workers", "Workers AI", "R2", "KV", "Durable Objects", "Pages"] as const;
export type Product = (typeof PRODUCTS)[number];
export const STAGES = ["Identified", "Evaluating", "Pilot", "Ramping", "In production"] as const;
export type Stage = (typeof STAGES)[number];
export type BlockerKind = "Security review" | "Procurement" | "Legal" | "Product limit" | "Pricing" | "Engineering";

export interface Blocker { id: string; kind: BlockerKind; note: string; owner: string; daysOpen: number; ask?: string }
export interface Workload {
  name: string; product: Product; stage: Stage; incumbent: string; monthlyAtScale: number; blocker?: Blocker;
}
export interface Account {
  id: string; name: string; sector: string; engineers: number; sponsor: string; ae: string; architect: string;
  annualCommit: number; monthsIntoYear: number; usedThisYear: number;
  history: Partial<Record<Product, number[]>>;
  workloads: Workload[];
}

const run = (from: number, to: number): number[] =>
  Array.from({ length: 6 }, (_, i) => Math.round(from * Math.pow(to / from, i / 5)));

export const ACCOUNTS: Account[] = [
  {
    id: "northwind", name: "Northwind Streaming", sector: "Media", engineers: 4200,
    sponsor: "VP Engineering, Playback", ae: "R. Okafor", architect: "M. Ilves",
    annualCommit: 2_400_000, monthsIntoYear: 7, usedThisYear: 1_010_000,
    history: { Workers: run(78_000, 112_000), R2: run(31_000, 58_000), KV: run(9_000, 11_000) },
    workloads: [
      { name: "Playback session routing", product: "Workers", stage: "In production", incumbent: "Self-run edge", monthlyAtScale: 140_000 },
      { name: "Video segment origin storage", product: "R2", stage: "Ramping", incumbent: "Hyperscaler object storage", monthlyAtScale: 120_000 },
      { name: "Live watch-party state", product: "Durable Objects", stage: "Pilot", incumbent: "Self-run Redis", monthlyAtScale: 45_000,
        blocker: { id: "nw-do", kind: "Product limit", note: "Peak events need more requests per second per object than the pilot sustained", owner: "M. Ilves", daysOpen: 41, ask: "Higher per-object throughput, or a supported sharding pattern" } },
    ],
  },
  {
    id: "harbor", name: "Harbor Bank Technology", sector: "Financial services", engineers: 9500,
    sponsor: "CIO office and Head of Platform", ae: "T. Lindqvist", architect: "P. Raman",
    annualCommit: 1_800_000, monthsIntoYear: 5, usedThisYear: 560_000,
    history: { Workers: run(64_000, 71_000), KV: run(22_000, 24_000), Pages: run(8_000, 8_500) },
    workloads: [
      { name: "Customer API gateway logic", product: "Workers", stage: "In production", incumbent: "Hyperscaler API gateway", monthlyAtScale: 110_000 },
      { name: "Fraud-screening inference at the edge", product: "Workers AI", stage: "Evaluating", incumbent: "Hyperscaler model service", monthlyAtScale: 90_000,
        blocker: { id: "hb-sec", kind: "Security review", note: "Model data handling and region pinning not yet approved", owner: "P. Raman", daysOpen: 63 } },
      { name: "Statement document storage", product: "R2", stage: "Identified", incumbent: "Hyperscaler object storage", monthlyAtScale: 35_000,
        blocker: { id: "hb-proc", kind: "Procurement", note: "Storage is not on the master agreement; needs an order form", owner: "T. Lindqvist", daysOpen: 18 } },
    ],
  },
  {
    id: "quillon", name: "Quillon Commerce", sector: "Retail platform", engineers: 3100,
    sponsor: "CTO", ae: "D. Moreau", architect: "S. Abara",
    annualCommit: 1_200_000, monthsIntoYear: 8, usedThisYear: 990_000,
    history: { Workers: run(72_000, 118_000), "Durable Objects": run(12_000, 31_000), "Workers AI": run(4_000, 19_000) },
    workloads: [
      { name: "Storefront rendering", product: "Workers", stage: "In production", incumbent: "Serverless functions on a hyperscaler", monthlyAtScale: 150_000 },
      { name: "Cart and inventory coordination", product: "Durable Objects", stage: "Ramping", incumbent: "Self-run database locks", monthlyAtScale: 60_000 },
      { name: "Product search assistant", product: "Workers AI", stage: "Ramping", incumbent: "Third-party model API", monthlyAtScale: 55_000,
        blocker: { id: "qc-price", kind: "Pricing", note: "Finance wants a predictable ceiling on inference spend before holiday traffic", owner: "D. Moreau", daysOpen: 12, ask: "A committed-use rate with a spend cap for inference" } },
    ],
  },
  {
    id: "meridian", name: "Meridian Mobility", sector: "Transportation", engineers: 2600,
    sponsor: "VP Infrastructure", ae: "J. Sato", architect: "L. Ferreira",
    annualCommit: 900_000, monthsIntoYear: 6, usedThisYear: 270_000,
    history: { Workers: run(52_000, 33_000), R2: run(14_000, 14_500), Pages: run(3_000, 3_100) },
    workloads: [
      { name: "Driver app API", product: "Workers", stage: "Ramping", incumbent: "Hyperscaler containers", monthlyAtScale: 80_000,
        blocker: { id: "mm-eng", kind: "Engineering", note: "A reorganisation moved half the services back to containers; no owner for the rest", owner: "L. Ferreira", daysOpen: 74 } },
      { name: "Trip telemetry archive", product: "R2", stage: "In production", incumbent: "Hyperscaler cold storage", monthlyAtScale: 18_000 },
    ],
  },
  {
    id: "atlas", name: "Atlas Cloudworks", sector: "Enterprise software", engineers: 6800,
    sponsor: "SVP Engineering", ae: "R. Okafor", architect: "S. Abara",
    annualCommit: 600_000, monthsIntoYear: 3, usedThisYear: 118_000,
    history: { Workers: run(21_000, 34_000), KV: run(5_000, 9_000) },
    workloads: [
      { name: "Per-tenant customer code", product: "Workers", stage: "Pilot", incumbent: "Self-run sandbox fleet", monthlyAtScale: 160_000,
        blocker: { id: "at-legal", kind: "Legal", note: "Terms for running their customers' code need a rider", owner: "R. Okafor", daysOpen: 29 } },
      { name: "Tenant configuration store", product: "KV", stage: "In production", incumbent: "Self-run cache", monthlyAtScale: 14_000 },
      { name: "Agent session memory", product: "Durable Objects", stage: "Evaluating", incumbent: "Hyperscaler database", monthlyAtScale: 40_000 },
    ],
  },
];
