import { createHash } from "node:crypto";
import { classifyExact, classifyKeyword, classifyRules } from "./classify";
import { Coded, Mapped, Segment } from "./types";

export const VERSIONS = ["v0-exact-name", "v1-phrase-rules", "v2-any-keyword"] as const;
export const PRODUCTION = "v1-phrase-rules";
export const REVIEW_CAP = 0.3;

const c = (text: string, label: Mapped, minutes: number) => ({ text, label, minutes });
export const LABELLED = [
  c("DTT on receptive labels", "97153", 60), c("1:1 session, skill acquisition targets", "97153", 90), c("Natural environment teaching at the park", "97153", 45),
  c("Behavior reduction plan, ABA session", "97153", 60), c("Social skills group with two peers", "97153", 60), c("Mand training with picture cards", "97153", 30), c("Direct therapy block", "97153", 120),
  c("BCBA protocol modification with client", "97155", 45), c("Supervisor modified the toileting protocol", "97155", 30), c("Updated the program with the child, BCBA observing", "97155", 45),
  c("Parent training on token boards", "97156", 45), c("Caregiver training: bedtime routine", "97156", 45), c("Parent coaching during dinner", "97156", 30), c("Caregiver guidance on prompting", "97156", 30),
  c("Initial assessment with VB-MAPP", "97151", 90), c("Functional behavior assessment interview", "97151", 60), c("ABLS-R assessment", "97151", 60),
  c("Lunch break", "NONE", 30), c("Drive to client home", "NONE", 20), c("Travel between sites", "NONE", 30), c("Parent canceled, child sick", "NONE", 60), c("No show, waited 15 min", "NONE", 15),
  c("Session notes and data entry", "NONE", 20), c("Room setup and cleanup", "NONE", 15), c("Paperwork with insurance forms", "NONE", 30), c("Nap time", "NONE", 45),
  c("Worked on mands and tacts with tablet reinforcers", "97153", 45), c("Practiced waiting and turn taking with the child", "97153", 30),
  c("Went over sleep schedule with mom, gave handout", "97156", 30), c("Talked with dad about the weekend routine", "97156", 20),
  c("BCBA tweaked the feeding protocol with client", "97155", 45), c("Parent training over lunch", "97156", 30), c("Parent called to reschedule", "NONE", 10),
];

const CLASSIFIERS: Record<string, (s: Segment) => Coded> = { "v0-exact-name": classifyExact, "v1-phrase-rules": classifyRules, "v2-any-keyword": classifyKeyword };

export interface VersionScore {
  version: string; n: number; correct: number; review: number; wrong: number; reviewRate: number; minutesBilledInError: number; accuracyOfResolved: number;
  wrongRows: { text: string; label: Mapped; got: Mapped }[];
}

const round3 = (x: number) => Math.round(x * 1000) / 1000;

export function scoreVersion(version: string): VersionScore {
  const classify = CLASSIFIERS[version];
  let correct = 0, review = 0, wrong = 0, minutes = 0;
  const wrongRows: VersionScore["wrongRows"] = [];
  for (const row of LABELLED) {
    const r = classify({ start: "00:00", end: "00:00", minutes: row.minutes, text: row.text });
    if (r.code === null) { review++; continue; }
    if (r.code === row.label) { correct++; continue; }
    wrong++;
    wrongRows.push({ text: row.text, label: row.label, got: r.code });
    if (r.code !== "NONE") minutes += row.minutes;
  }
  const n = LABELLED.length;
  const resolved = correct + wrong;
  return { version, n, correct, review, wrong, reviewRate: round3(review / n), minutesBilledInError: minutes, accuracyOfResolved: resolved ? round3(correct / resolved) : 1, wrongRows };
}

export function gate(candidate: string): { version: string; passed: boolean; reasons: string[] } {
  const s = scoreVersion(candidate);
  const prod = scoreVersion(PRODUCTION);
  const reasons: string[] = [];
  if (s.wrong > 0) reasons.push(`${s.wrong} line(s) coded wrong, ${s.minutesBilledInError} minutes billed in error (${s.wrongRows.map((w) => `"${w.text}" as ${w.got}`).join("; ")})`);
  if (s.reviewRate > REVIEW_CAP) reasons.push(`${Math.round(s.reviewRate * 100)}% of lines need staff review, over the ${REVIEW_CAP * 100}% cap`);
  if (s.correct < prod.correct) reasons.push(`fewer lines coded correctly than production (${s.correct} vs ${prod.correct})`);
  return { version: candidate, passed: reasons.length === 0, reasons };
}

export function report() {
  const versions = VERSIONS.map(scoreVersion);
  const digest = createHash("sha256").update(JSON.stringify(versions)).digest("hex").slice(0, 12);
  return { production: PRODUCTION, versions, gates: Object.fromEntries(VERSIONS.map((v) => [v, gate(v)])), digest };
}
