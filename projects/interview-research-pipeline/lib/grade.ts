import { CURRENT_YEAR, MAX_AGE, type Doc } from "./corpus";
import type { Claim } from "./extract";

export type Reason = "ok" | "quote_not_in_source" | "stale" | "wrong_company" | "promotional";
export interface Checks { grounding: boolean; staleness: boolean; company: boolean; promo: boolean }
export const ALL_CHECKS: Checks = { grounding: true, staleness: true, company: true, promo: true };

/** Code, not a model, decides whether a claim may reach the report. */
export function gradeClaim(c: Claim, docs: Doc[], target: string, checks: Checks = ALL_CHECKS): Reason {
  const doc = docs.find((d) => d.id === c.docId);
  if (!doc) return "quote_not_in_source";
  if (checks.grounding && doc.text.slice(c.start, c.end) !== c.quote) return "quote_not_in_source";
  if (checks.company && doc.company !== target) return "wrong_company";
  if (checks.promo && doc.promo) return "promotional";
  if (checks.staleness && CURRENT_YEAR - doc.year > MAX_AGE) return "stale";
  return "ok";
}

export type Status = "corroborated" | "single" | "conflict";
export interface Finding { value: string; status: Status; sources: string[]; quote: string; rivals: string[] }

/** One finding per value; corroborated needs two distinct sites. */
export function aggregate(claims: Claim[], docs: Doc[], additive = false): Finding[] {
  const byValue = new Map<string, Claim[]>();
  for (const c of claims) byValue.set(c.value, [...(byValue.get(c.value) ?? []), c]);
  const site = (id: string) => docs.find((d) => d.id === id)!.site;
  const best = [...byValue.entries()].map(([value, cs]) => ({ value, cs, sites: new Set(cs.map((c) => site(c.docId))).size }));
  const topSites = Math.max(0, ...best.map((b) => b.sites));
  return best
    .sort((a, b) => b.sites - a.sites || a.value.localeCompare(b.value))
    .map((b) => {
      const status: Status = b.sites >= 2 ? "corroborated" : !additive && best.length > 1 && b.sites < topSites ? "conflict" : "single";
      return {
        value: b.value,
        status,
        sources: [...new Set(b.cs.map((c) => c.docId))],
        quote: b.cs[0].quote,
        rivals: additive ? [] : best.filter((x) => x.value !== b.value).map((x) => x.value),
      };
    });
}
