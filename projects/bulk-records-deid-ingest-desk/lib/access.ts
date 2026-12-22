import type { Platform } from "./pipeline";
import type { CleanRow } from "./deid";

export class HttpError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export type Role = "analyst" | "lab_reviewer";
export function readRows(p: Platform, role: string, who: string, category: string | null, limit: number, visitor = ""): { rows: CleanRow[]; total: number } {
  if (role !== "analyst" && role !== "lab_reviewer") throw new HttpError(400, "unknown role");
  const run = p.run;
  if (!run?.released) {
    p.audit.add(who, "read.denied", "dataset not released");
    throw new HttpError(409, "No dataset has been released: the PII gate has to pass first.");
  }
  if (role === "lab_reviewer" && !run.grants.has(`${visitor}/${who}`)) {
    p.audit.add(who, "read.denied", `no grant for run ${run.id}`);
    throw new HttpError(403, `${who} has no access grant for this dataset.`);
  }
  let rows = [...run.clean.values()];
  if (category) rows = rows.filter((r) => r.category === category);
  p.audit.add(who, "read.rows", `${role}: ${Math.min(limit, rows.length)} of ${rows.length} rows${category ? ` in ${category}` : ""}`);
  return { rows: rows.slice(0, Math.min(Math.max(limit, 1), 50)), total: rows.length };
}

export function grant(p: Platform, role: string, who: string, visitor = ""): void {
  if (role !== "analyst") {
    p.audit.add(who, "grant.denied", "only an analyst can grant access");
    throw new HttpError(403, "Only an analyst can grant dataset access.");
  }
  if (!p.run?.released) throw new HttpError(409, "No dataset has been released.");
  p.run.grants.add(`${visitor}/lab-a`);
  p.audit.add(who, "grant.add", `lab-a granted read on run ${p.run.id}`);
}

export function rawLayer(p: Platform, who: string): never {
  p.audit.add(who, "raw.denied", "raw layer is not exposed by any API");
  throw new HttpError(403, "The raw layer is never served: it exists only inside the ingest workers and is gone when a chunk commits.");
}
