import { DatabaseSync } from "node:sqlite";
import { AUTH_CPTS } from "./db";

export interface Report { id: string; title: string; why: string; sql: string }

const authList = AUTH_CPTS.map((c) => `'${c}'`).join(",");

export const REPORTS: Report[] = [
  {
    id: "no-eligibility",
    title: "Claims with no eligibility on the date of service",
    why: "These would be denied or clawed back. Count them before the payer does.",
    sql: `SELECT c.claim_ref, c.member_ref, c.dos, c.cpt, c.paid_cents FROM v_claims c
WHERE NOT EXISTS (SELECT 1 FROM v_eligibility_min e WHERE e.member_ref = c.member_ref AND c.dos BETWEEN e.start_date AND e.end_date)
ORDER BY c.dos`,
  },
  {
    id: "missing-auth",
    title: "Authorization-required procedures with no covering authorization",
    why: "MRI, joint replacement and inpatient admission need a prior authorization on file for that CPT and date.",
    sql: `SELECT c.claim_ref, c.member_ref, c.dos, c.cpt, c.paid_cents FROM v_claims c
WHERE c.cpt IN (${authList})
AND NOT EXISTS (SELECT 1 FROM v_auth_min a WHERE a.member_ref = c.member_ref AND a.cpt = c.cpt AND c.dos BETWEEN a.start_date AND a.end_date)
ORDER BY c.dos`,
  },
  {
    id: "numbers-wrong",
    title: "Numbers that look wrong",
    why: "Paid above allowed, allowed above billed, or the same member, date and procedure twice.",
    sql: `SELECT claim_ref, member_ref, dos, cpt, billed_cents, allowed_cents, paid_cents,
  CASE WHEN paid_cents > allowed_cents THEN 'paid > allowed'
       WHEN allowed_cents > billed_cents THEN 'allowed > billed'
       ELSE 'duplicate' END AS problem
FROM v_claims c
WHERE paid_cents > allowed_cents OR allowed_cents > billed_cents
   OR (SELECT COUNT(*) FROM v_claims d WHERE d.member_ref = c.member_ref AND d.dos = c.dos AND d.cpt = c.cpt) > 1
ORDER BY problem, claim_ref`,
  },
  {
    id: "paid-by-plan",
    title: "Paid by plan",
    why: "The report every clinic lead asks for. Dirty plan text splits one plan into several rows until the migration is finished.",
    sql: `SELECT plan, COUNT(*) AS claims, SUM(paid_cents) AS paid_cents FROM v_claims GROUP BY plan ORDER BY paid_cents DESC`,
  },
];

export interface QueryResult { columns: string[]; rows: Record<string, unknown>[]; truncated: boolean }

const LIMIT = 100;

export function run(db: DatabaseSync, sql: string): QueryResult {
  const text = sql.trim().replace(/;+\s*$/, "");
  const all = db.prepare(`SELECT * FROM (${text}) LIMIT ${LIMIT + 1}`).all() as Record<string, unknown>[];
  const rows = all.slice(0, LIMIT);
  return { columns: rows.length ? Object.keys(rows[0]) : [], rows, truncated: all.length > LIMIT };
}

export function runSandboxed(db: DatabaseSync, sql: string): QueryResult {
  const box = new DatabaseSync(":memory:");
  try {
    for (const v of ["v_claims", "v_eligibility_min", "v_auth_min"]) {
      const rows = db.prepare(`SELECT * FROM ${v}`).all() as Record<string, unknown>[];
      const cols = Object.keys(rows[0] ?? {});
      box.exec(`CREATE TABLE ${v} (${cols.map((c) => `"${c}"`).join(",")})`);
      const ins = box.prepare(`INSERT INTO ${v} VALUES (${cols.map(() => "?").join(",")})`);
      for (const r of rows) ins.run(...(cols.map((c) => r[c]) as (string | number)[]));
    }
    return run(box, sql);
  } finally {
    box.close();
  }
}
