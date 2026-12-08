import { createHash } from "node:crypto";
import { classifyExact, classifyKeyword, classifyRules } from "./classify";
import { Classified, Line, Mapped } from "./types";

export const VERSIONS = ["v0-exact-name", "v1-phrase-rules", "v2-any-keyword"] as const;
export const PRODUCTION = "v1-phrase-rules";
export const REVIEW_CAP = 0.3;

const c = (text: string, label: Mapped, unitCents: number) => ({ text, label, unitCents });
export const LABELLED = [
  c("Wellness exam", "EXAM", 6500), c("Annual PE", "EXAM", 6500), c("Puppy wellness exam", "EXAM", 6500), c("Physical exam", "EXAM", 6500),
  c("Rabies vaccine", "VAX_RABIES", 2800), c("Rabies 1yr", "VAX_RABIES", 2800), c("Rabies 3yr vaccine", "VAX_RABIES", 2800),
  c("DHPP #2", "VAX_DHPP", 3500), c("DA2PP booster", "VAX_DHPP", 3500), c("FVRCP booster", "VAX_FVRCP", 3200), c("Feline distemper combo", "VAX_FVRCP", 3200),
  c("Bordetella intranasal", "VAX_BORD", 3000), c("Kennel cough vaccine", "VAX_BORD", 3000),
  c("Fecal float", "FECAL", 3600), c("Stool test", "FECAL", 3600), c("Fecal parasite test", "FECAL", 3600),
  c("4DX snap", "HW_TEST", 4800), c("Heartworm test", "HW_TEST", 4800),
  c("Dental cleaning", "DENTAL", 28000), c("Dental prophy / scale + polish", "DENTAL", 28000),
  c("Microchip implant", "MICROCHIP", 4500), c("Senior bloodwork panel", "BLOOD_SENIOR", 9500), c("Senior blood panel", "BLOOD_SENIOR", 9500),
  c("Amoxicillin 250mg x14", "NONE", 2400), c("Dental X-rays", "NONE", 9500), c("Rabies titer", "NONE", 9000), c("Dental prophy w/ 2 extractions", "NONE", 41000),
  c("Spay", "NONE", 38000), c("Boarding 2 nights", "NONE", 9000), c("Heartworm treatment injection", "NONE", 32000),
  c("Cardiac eval", "NONE", 14000), c("Nail trim", "NONE", 1500), c("Ear cleaning", "NONE", 3000), c("Exam room sedation", "NONE", 7500),
];

const CLASSIFIERS: Record<string, (l: Line) => Classified> = {
  "v0-exact-name": classifyExact, "v1-phrase-rules": classifyRules, "v2-any-keyword": classifyKeyword,
};

export interface VersionScore {
  version: string; n: number; correct: number; review: number; wrong: number; reviewRate: number; wrongCoverageCents: number; accuracyOfResolved: number;
  wrongRows: { text: string; label: Mapped; got: Mapped }[];
}

export function scoreVersion(version: string): VersionScore {
  const classify = CLASSIFIERS[version];
  let correct = 0, review = 0, wrong = 0, cents = 0;
  const wrongRows: VersionScore["wrongRows"] = [];
  for (const row of LABELLED) {
    const r = classify({ text: row.text, qty: 1, unitCents: row.unitCents });
    if (r.code === null) { review++; continue; }
    if (r.code === row.label) { correct++; continue; }
    wrong++;
    wrongRows.push({ text: row.text, label: row.label, got: r.code });
    if (r.code !== "NONE") cents += row.unitCents;
  }
  const n = LABELLED.length;
  const resolved = correct + wrong;
  return { version, n, correct, review, wrong, reviewRate: round3(review / n), wrongCoverageCents: cents, accuracyOfResolved: resolved ? round3(correct / resolved) : 1, wrongRows };
}
const round3 = (x: number) => Math.round(x * 1000) / 1000;

export function gate(candidate: string): { version: string; passed: boolean; reasons: string[] } {
  const s = scoreVersion(candidate);
  const prod = scoreVersion(PRODUCTION);
  const reasons: string[] = [];
  if (s.wrong > 0) reasons.push(`${s.wrong} line(s) mapped to the wrong code, $${(s.wrongCoverageCents / 100).toFixed(2)} of coverage granted in error (${s.wrongRows.map((w) => `"${w.text}" as ${w.got}`).join("; ")})`);
  if (s.reviewRate > REVIEW_CAP) reasons.push(`${Math.round(s.reviewRate * 100)}% of lines need staff review, over the ${REVIEW_CAP * 100}% cap`);
  if (s.correct < prod.correct) reasons.push(`fewer lines mapped correctly than production (${s.correct} vs ${prod.correct})`);
  return { version: candidate, passed: reasons.length === 0, reasons };
}

export function report() {
  const versions = VERSIONS.map(scoreVersion);
  const digest = createHash("sha256").update(JSON.stringify(versions)).digest("hex").slice(0, 12);
  return { production: PRODUCTION, versions, gates: Object.fromEntries(VERSIONS.map((v) => [v, gate(v)])), digest };
}
