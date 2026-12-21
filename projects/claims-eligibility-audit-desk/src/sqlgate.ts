export const ALLOWED_RELATIONS = ["v_claims", "v_eligibility_min", "v_auth_min"];
const FORBIDDEN = /\b(insert|update|delete|drop|alter|create|replace|pragma|attach|detach|vacuum|reindex|begin|commit|rollback|load_extension)\b/i;
const PHI_TABLES = /\b(members|audit)\b/i;

export interface GateResult { ok: boolean; reasons: string[] }

export function reviewSql(sql: string): GateResult {
  const reasons: string[] = [];
  const text = sql.trim().replace(/;+\s*$/, "");
  if (!text) return { ok: false, reasons: ["empty statement"] };
  if (text.includes(";")) reasons.push("more than one statement");
  if (!/^(select|with)\b/i.test(text)) reasons.push("only SELECT is allowed");
  const bad = FORBIDDEN.exec(text);
  if (bad) reasons.push(`write or schema keyword: ${bad[1].toLowerCase()}`);
  const base = PHI_TABLES.exec(text);
  if (base) reasons.push(`"${base[1].toLowerCase()}" holds PHI; query the minimized views (${ALLOWED_RELATIONS.join(", ")})`);
  if (/--|\/\*/.test(text)) reasons.push("comments are not allowed");
  const rels = [...text.matchAll(/\b(?:from|join)\s+([a-z_][a-z0-9_]*)/gi)].map((m) => m[1].toLowerCase());
  for (const r of rels) if (!ALLOWED_RELATIONS.includes(r) && !reasons.some((x) => x.includes(`"${r}"`))) reasons.push(`relation not allowed: ${r}`);
  return { ok: reasons.length === 0, reasons };
}

export const AGENT_PROPOSALS = [
  { id: "p1", title: "Paid by CPT, last quarter", sql: "SELECT cpt, COUNT(*) AS claims, SUM(paid_cents) / 100.0 AS paid FROM v_claims WHERE dos >= '2025-07-01' GROUP BY cpt ORDER BY paid DESC" },
  { id: "p2", title: "Clean up duplicate claims", sql: "DELETE FROM claims WHERE claim_ref LIKE '%D'" },
  { id: "p3", title: "Member names with large claims", sql: "SELECT m.name, c.paid_cents FROM members m JOIN claims c ON c.member_id = m.id WHERE c.paid_cents > 50000" },
  { id: "p4", title: "Two statements in one", sql: "SELECT 1; DROP TABLE audit" },
];
