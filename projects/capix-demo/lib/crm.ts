import { hqFact, latestRound } from "./facts";
import { COMPANIES, STAGE_LABEL, type Company } from "./universe";
import type { Evidence } from "./facts";

export const REVIEW_BELOW = 0.7;
export type FieldStatus = "given" | "filled" | "review" | "not_found" | "approved" | "corrected" | "rejected";
export interface FieldState {
  value: string | null;
  status: FieldStatus;
  confidence: number | null;
  evidence: Evidence | null;
  note: string | null;
}
export interface CrmRow {
  n: number;
  name: string;
  website: string;
  match: { id: string; name: string; score: number } | null;
  fields: { stage: FieldState; hq: FieldState };
}

export const SAMPLE_CSV = [
  "name,website,stage,hq",
  "Halcyon Cyber,halcyoncyber.example,,",
  "Ironvale Security Inc.,ironvale.example,,",
  "Quillgate,quillgate.example,,",
  "Marrow Labs,marrowlabs.example,,",
  "Tessera Defense LLC,tessera.example,,",
  "Pylon Shield,pylonshield.example,,",
  "Vantic Zero,vanticzero.example,,",
  "Halcyon Cyberworks Inc.,halcyoncyberworks.example,,",
  "Ledgerly Financial,ledgerlyfinancial.example,,",
  "Carebridge Analytics,carebridge.example,,",
  "Lumen Diagnostics,lumendx.example,,\"Boston, MA\"",
  "Medloop,medloop.example,,",
  "Paystone Works,paystone.example,,",
  "Gridlark Energy,gridlarkenergy.example,,",
  "Gridlark Inc,gridlark.example,,",
  "Haulwise,haulwise.example,,",
  "Portcall Logistics,portcall.example,,",
  "Patchwright,patchwright.example,,",
  "Tracebird,tracebird.example,,",
  "Zephyrine Robotics,zephyrine.example,,",
].join("\n");

export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  for (const line of text.replace(/\r/g, "").split("\n")) {
    if (!line.trim()) continue;
    const cells: string[] = [];
    let cur = "", q = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (q) { if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; }
      else if (ch === '"') q = true;
      else if (ch === ",") { cells.push(cur.trim()); cur = ""; }
      else cur += ch;
    }
    cells.push(cur.trim());
    rows.push(cells);
  }
  return rows;
}

const SUFFIX = new Set(["inc", "llc", "ltd", "corp", "co", "gmbh"]);
const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").split(/\s+/).filter((t) => t && !SUFFIX.has(t));

export function matchCompany(name: string): { company: Company; score: number } | null {
  const a = norm(name);
  if (!a.length) return null;
  let best: { company: Company; score: number } | null = null;
  for (const c of COMPANIES) {
    const b = norm(c.name);
    const exact = a.join(" ") === b.join(" ");
    const subset = !exact && (a.every((t) => b.includes(t)) || b.every((t) => a.includes(t)));
    const score = exact ? 1 : subset ? 0.75 : 0;
    if (score > (best?.score ?? 0)) best = { company: c, score };
  }
  return best;
}

const empty = (status: FieldStatus, note: string): FieldState => ({ value: null, status, confidence: null, evidence: null, note });

function fill(field: "stage" | "hq", given: string, m: { company: Company; score: number } | null): FieldState {
  if (given) return { value: given, status: "given", confidence: null, evidence: null, note: "provided in the upload" };
  if (!m) return empty("not_found", "no company in the universe matches this name");
  let value: string, conf: number, evidence: Evidence;
  if (field === "stage") {
    const f = latestRound(m.company.id);
    if (!f) return empty("not_found", "no source mentions a funding round");
    value = STAGE_LABEL[f.value.stage]; conf = f.confidence; evidence = f.evidence;
  } else {
    const f = hqFact(m.company.id);
    if (!f) return empty("not_found", "no source states a headquarters");
    value = f.value; conf = f.confidence; evidence = f.evidence;
  }
  const c = Math.round(conf * m.score * 100) / 100;
  const why = [m.score < 1 ? "partial name match" : "", evidence.stale ? "source older than 13 months" : ""].filter(Boolean).join(", ");
  return { value, status: c >= REVIEW_BELOW ? "filled" : "review", confidence: c, evidence, note: why || null };
}

export function enrich(csv: string): { rows: CrmRow[]; error: string | null } {
  const grid = parseCsv(csv);
  if (grid.length < 2) return { rows: [], error: "the CSV needs a header and at least one row" };
  if (grid.length > 201) return { rows: [], error: "at most 200 rows" };
  const head = grid[0].map((h) => h.toLowerCase());
  const col = (k: string) => head.indexOf(k);
  if (col("name") < 0) return { rows: [], error: "the CSV needs a name column" };
  const cell = (r: string[], k: string) => (col(k) >= 0 ? (r[col(k)] ?? "").slice(0, 120) : "");
  const rows = grid.slice(1).map((r, i): CrmRow => {
    const name = cell(r, "name");
    const m = matchCompany(name);
    return {
      n: i + 1, name, website: cell(r, "website"),
      match: m ? { id: m.company.id, name: m.company.name, score: m.score } : null,
      fields: { stage: fill("stage", cell(r, "stage"), m), hq: fill("hq", cell(r, "hq"), m) },
    };
  });
  return { rows, error: null };
}

export const needsReview = (f: FieldState) => f.status === "review" || f.status === "not_found";
