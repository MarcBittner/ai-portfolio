import { latestRound, hqFact, openRoles, sectorFact, STALE_DAYS, ageDays, type Evidence } from "./facts";
import type { Criterion } from "./intent";
import { index } from "./retrieval";
import { COMPANIES, STAGE_LABEL, type Company } from "./universe";

export type ChipStatus = "supported" | "not_found";
export interface Chip {
  field: Criterion["field"];
  label: string;
  status: ChipStatus;
  value: string | null;
  confidence: number | null;
  evidence: Evidence | null;
}
export interface Result {
  rank: number;
  id: string;
  name: string;
  sector: string;
  score: number;
  complete: boolean;
  reason: string;
  chips: Chip[];
  stale: boolean;
}

const nf = (c: Criterion): Chip => ({ field: c.field, label: c.label, status: "not_found", value: null, confidence: null, evidence: null });

function check(co: Company, c: Criterion): Chip | "contradicted" {
  if (c.field === "sector") {
    const f = sectorFact(co.id);
    if (!f) return nf(c);
    return f.value === c.value ? { field: c.field, label: c.label, status: "supported", value: f.value, confidence: f.confidence, evidence: f.evidence } : "contradicted";
  }
  if (c.field === "stage") {
    const f = latestRound(co.id);
    if (!f) return nf(c);
    if (f.value.stage !== c.value) return "contradicted";
    const v = `${STAGE_LABEL[f.value.stage]} $${f.value.amt}M, ${f.value.ym}`;
    return { field: c.field, label: c.label, status: "supported", value: v, confidence: f.confidence, evidence: f.evidence };
  }
  if (c.field === "hq") {
    const f = hqFact(co.id);
    if (!f) return nf(c);
    return f.value.split(",")[0] === c.value ? { field: c.field, label: c.label, status: "supported", value: f.value, confidence: f.confidence, evidence: f.evidence } : "contradicted";
  }
  const roles = openRoles(co.id);
  if (!roles.length) return nf(c);
  return { field: c.field, label: c.label, status: "supported", value: `${roles.length} open role${roles.length > 1 ? "s" : ""}`, confidence: 0.8, evidence: roles[0] };
}

export function searchUniverse(query: string, criteria: Criterion[]): { results: Result[]; excluded: number } {
  const lex = index().scoreByCompany(query);
  const rows: Omit<Result, "rank">[] = [];
  let excluded = 0;
  for (const co of COMPANIES) {
    const chips: Chip[] = [];
    let bad = false;
    for (const c of criteria) {
      const r = check(co, c);
      if (r === "contradicted") { bad = true; break; }
      chips.push(r);
    }
    if (bad) { excluded++; continue; }
    const sum = chips.reduce((s, c) => s + (c.status === "supported" ? (c.evidence!.stale ? 0.7 : 1) : 0), 0);
    const score = Math.round(((sum / Math.max(criteria.length, 1)) + 0.15 * (lex.get(co.id) ?? 0)) * 10000) / 10000;
    const missing = chips.filter((c) => c.status === "not_found").map((c) => c.label);
    const parts = chips.filter((c) => c.status === "supported" && c.field !== "sector").map((c) => c.value!);
    const stale = chips.some((c) => c.evidence?.stale);
    const reason =
      `${co.sector}${parts.length ? "; " + parts.join("; ") : ""}` +
      (missing.length ? `. Not found in any source: ${missing.join(", ")}.` : ".") +
      (stale ? " Sources are older than 13 months." : "");
    rows.push({ id: co.id, name: co.name, sector: co.sector, score, complete: missing.length === 0, reason, chips, stale });
  }
  rows.sort((a, b) => Number(b.complete) - Number(a.complete) || b.score - a.score || (a.name < b.name ? -1 : 1));
  return { results: rows.map((r, i) => ({ ...r, rank: i + 1 })), excluded };
}

export const isStale = (date: string) => ageDays(date) > STALE_DAYS;
