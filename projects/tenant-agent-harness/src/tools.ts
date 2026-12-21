import { REPORTS, REPUTATION } from "./data";
import { Report } from "./types";

export const findReport = (id: string): Report | null => REPORTS.find((r) => r.id === id) ?? null;

export function searchIntel(tenant: string, query: string): Report[] {
  const q = query.toLowerCase();
  return REPORTS.filter((r) => r.tenant === tenant && (r.sector === q || r.title.toLowerCase().includes(q) || r.body.toLowerCase().includes(q)));
}

export const enrich = (ioc: string): string => REPUTATION[ioc] ?? "no reputation data";
