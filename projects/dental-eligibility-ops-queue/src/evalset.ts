import { readNoteByRules } from "./domain.js";

type Case = { note: string; referral: boolean; priorAuth: boolean; limit: number | null };

export const CASES: Case[] = [
  { note: "No referral required.", referral: false, priorAuth: false, limit: null },
  { note: "A referral from the general dentist is required before the first visit.", referral: true, priorAuth: false, limit: null },
  { note: "Referral is not required. Up to 12 visits per calendar year.", referral: false, priorAuth: false, limit: 12 },
  { note: "Prior authorization is required for all crowns and bridges.", referral: false, priorAuth: true, limit: null },
  { note: "No referral or prior authorization needed.", referral: false, priorAuth: false, limit: null },
  { note: "Member must obtain a referral from the primary dentist; limit of 3 visits per year.", referral: true, priorAuth: false, limit: 3 },
  { note: "Pre-authorization applies after the sixth encounter.", referral: false, priorAuth: true, limit: null },
  { note: "Members are limited to six visits per calendar year.", referral: false, priorAuth: false, limit: 6 },
  { note: "Covered with referral. Prior authorization waived.", referral: true, priorAuth: false, limit: null },
  { note: "Benefit maximum is 20 periodontal maintenance sessions annually.", referral: false, priorAuth: false, limit: 20 },
  { note: "Your dentist has to send us a referral first.", referral: true, priorAuth: false, limit: null },
  { note: "Coverage allows a half dozen cleanings yearly.", referral: false, priorAuth: false, limit: 6 },
];

export function runEval() {
  const rows = CASES.map((c) => {
    const r = readNoteByRules(c.note);
    return { c, referral: r.referralRequired === c.referral, priorAuth: r.priorAuthRequired === c.priorAuth, limit: r.visitLimit === c.limit, r };
  });
  const score = (k: "referral" | "priorAuth" | "limit") => ({ correct: rows.filter((x) => x[k]).length, total: rows.length });
  const missedRequirements = rows.filter(
    (x) => (x.c.referral && !x.r.referralRequired) || (x.c.priorAuth && !x.r.priorAuthRequired),
  ).length;
  return {
    referral: score("referral"),
    priorAuth: score("priorAuth"),
    visitLimit: score("limit"),
    missedRequirements,
    gate: missedRequirements === 0 ? "pass" : "fail",
    misses: rows.filter((x) => !(x.referral && x.priorAuth && x.limit)).map((x) => x.c.note),
  };
}
