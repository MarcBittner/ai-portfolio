import type { Breakdown } from "./breakdown.js";
import type { Sql } from "./db.js";

/** Simulated practice management system: one benefit record per patient, versioned so a stale write cannot land. */
export async function writeBenefits(q: Sql, pmsId: string, breakdown: Breakdown, verificationId: number, by: string, note: string | null) {
  const [row] = await q.query(
    `INSERT INTO pms_benefits (pms_id, version, breakdown, verification_id, written_by, note) VALUES ($1,1,$2::text::jsonb,$3,$4,$5)
     ON CONFLICT (pms_id) DO UPDATE SET version = pms_benefits.version + 1, breakdown = excluded.breakdown,
       verification_id = excluded.verification_id, written_by = excluded.written_by, note = excluded.note
     WHERE pms_benefits.verification_id <= excluded.verification_id
     RETURNING version`,
    [pmsId, JSON.stringify(breakdown), verificationId, by, note],
  );
  if (!row) throw new Conflict("A newer verification has already been written for this patient");
  return row.version as number;
}

export class Conflict extends Error {}
