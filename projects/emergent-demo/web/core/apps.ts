export type AppType = "landing page" | "booking form" | "CRM table" | "dashboard" | "sign-up form";
export type BuildStatus = "published" | "built" | "building" | "failed";

export interface GalleryApp {
  id: number;
  name: string;
  type: AppType;
  status: BuildStatus;
  sizeKb: number;
}

export const APP_TYPES: readonly AppType[] = ["landing page", "booking form", "CRM table", "dashboard", "sign-up form"];
const STATUSES: readonly BuildStatus[] = ["published", "published", "built", "building", "failed"];
const ADJ = ["Amber", "Brisk", "Calm", "Daring", "Eager", "Fable", "Gentle", "Harbor", "Ivory", "Juniper", "Keen", "Lumen"];
const NOUN = ["Studio", "Bakery", "Clinic", "Atlas", "Roster", "Garage", "Market", "Pilot", "Orchard", "Ledger", "Canvas", "Depot"];

export function seededRandom(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function generateApps(count = 5000, seed = 24): GalleryApp[] {
  const rnd = seededRandom(seed);
  const pick = <T,>(xs: readonly T[]): T => xs[Math.floor(rnd() * xs.length)]!;
  return Array.from({ length: count }, (_, i) => ({
    id: i + 1,
    name: `${pick(ADJ)} ${pick(NOUN)} ${i + 1}`,
    type: pick(APP_TYPES),
    status: pick(STATUSES),
    sizeKb: 40 + Math.floor(rnd() * 860),
  }));
}
