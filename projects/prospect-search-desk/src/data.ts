export interface Contact {
  id: number;
  name: string;
  title: string;
  seniority: Seniority;
  company: string;
  industry: string;
  size: SizeBand;
  state: string;
  email: EmailStatus;
  verifiedDaysAgo: number;
}
export type Seniority = "ic" | "manager" | "director" | "vp" | "c-level";
export type SizeBand = "1-50" | "51-200" | "201-1000" | "1000+";
export type EmailStatus = "valid" | "risky" | "invalid";

export const SENIORITIES: Seniority[] = ["ic", "manager", "director", "vp", "c-level"];
export const INDUSTRIES = ["software", "healthcare", "logistics", "fintech", "retail", "manufacturing", "energy", "education"];
export const STATES = ["CA", "TX", "NY", "FL", "WA", "IL", "MA", "CO", "GA", "NC"];
export const SIZES: SizeBand[] = ["1-50", "51-200", "201-1000", "1000+"];

const FIRST = ["Ada", "Ben", "Cora", "Dev", "Elena", "Femi", "Gus", "Hana", "Ivan", "Jules", "Kira", "Leo", "Mina", "Noor", "Omar", "Pia", "Quinn", "Rosa", "Sam", "Tara", "Uma", "Vik", "Wren", "Yara", "Zed"];
const LAST = ["Alvarez", "Brandt", "Chen", "Dubois", "Eze", "Fischer", "Garcia", "Haddad", "Ito", "Jensen", "Khan", "Lopez", "Moreau", "Nakamura", "Okafor", "Patel", "Quist", "Rossi", "Singh", "Tanaka", "Ueda", "Varga", "Walsh", "Yilmaz", "Zhou"];
const CO_A = ["North", "Blue", "Iron", "Bright", "Summit", "Harbor", "Cedar", "Atlas", "Pine", "Delta", "Vector", "Lumen", "Anchor", "Prairie", "Signal", "Ridge"];
const CO_B = ["works", "labs", "grid", "forge", "path", "point", "stack", "line", "ware", "bridge", "loop", "yard"];
const TITLES: Record<Seniority, string[]> = {
  ic: ["Account Executive", "Sales Development Representative", "Software Engineer", "Data Analyst", "Operations Specialist"],
  manager: ["Sales Manager", "Engineering Manager", "Marketing Manager", "Operations Manager", "Revenue Operations Manager"],
  director: ["Director of Sales", "Director of Engineering", "Director of Marketing", "Director of Operations", "Director of Revenue Operations"],
  vp: ["VP of Sales", "VP of Engineering", "VP of Marketing", "VP of Operations", "VP of Revenue"],
  "c-level": ["Chief Executive Officer", "Chief Technology Officer", "Chief Revenue Officer", "Chief Operating Officer", "Chief Marketing Officer"],
};

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function generateContacts(n: number, seed = 7): Contact[] {
  const r = rng(seed);
  const pick = <T>(xs: readonly T[]) => xs[Math.floor(r() * xs.length)]!;
  const companies = Array.from({ length: Math.max(50, Math.floor(n / 40)) }, (_, i) => ({
    name: `${pick(CO_A)}${pick(CO_B)} ${i}`,
    industry: pick(INDUSTRIES),
    size: pick(SIZES),
    state: pick(STATES),
  }));
  const out: Contact[] = [];
  for (let id = 0; id < n; id++) {
    const co = companies[Math.floor(r() * r() * companies.length)]!;
    const u = r();
    const seniority: Seniority = u < 0.55 ? "ic" : u < 0.8 ? "manager" : u < 0.92 ? "director" : u < 0.97 ? "vp" : "c-level";
    const e = r();
    out.push({
      id,
      name: `${pick(FIRST)} ${pick(LAST)}`,
      title: pick(TITLES[seniority]),
      seniority,
      company: co.name,
      industry: co.industry,
      size: co.size,
      state: co.state,
      email: e < 0.72 ? "valid" : e < 0.9 ? "risky" : "invalid",
      verifiedDaysAgo: Math.floor(r() * r() * 400),
    });
  }
  return out;
}
