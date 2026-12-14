import type { Contact } from "./data.ts";
import type { Index } from "./search.ts";

export interface Match {
  contact: Contact | null;
  confidence: number;
  reason: string;
  alternatives: number;
}

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();

export function matchProfile(index: Index, name: string, company: string): Match {
  const n = norm(name);
  const co = norm(company);
  if (!n || !co) return { contact: null, confidence: 0, reason: "name and company are both required", alternatives: 0 };
  const first = n.split(" ")[0]!;
  const hits = index.search({ filter: { text: `${n} ${co}` }, limit: 100 }).rows.filter((c) => norm(c.name) === n && norm(c.company) === co);
  if (!hits.length) {
    const loose = index.search({ filter: { text: co }, limit: 100 }).rows.filter((c) => norm(c.name).startsWith(first));
    if (!loose.length) return { contact: null, confidence: 0, reason: "no record at that company", alternatives: 0 };
    return { contact: loose[0]!, confidence: 0.4, reason: "first name and company match; surname differs", alternatives: loose.length - 1 };
  }
  const best = [...hits].sort((a, b) => a.verifiedDaysAgo - b.verifiedDaysAgo)[0]!;
  const fresh = best.verifiedDaysAgo <= 90 ? 0.1 : 0;
  const email = best.email === "valid" ? 0.1 : best.email === "risky" ? 0 : -0.2;
  const dup = hits.length > 1 ? -0.1 : 0;
  return {
    contact: best,
    confidence: Math.round((0.8 + fresh + email + dup) * 100) / 100,
    reason: hits.length > 1 ? `${hits.length} records share this name and company; the most recently verified one is shown` : "exact name and company match",
    alternatives: hits.length - 1,
  };
}
