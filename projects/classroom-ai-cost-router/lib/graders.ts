import { guard } from "./guard";

export type FeatureId = "lesson-plan" | "rubric" | "family-email" | "quiz" | "student-tutor";

export interface Check {
  name: string;
  pass: boolean;
}

/** Flesch-Kincaid grade level with a vowel-group syllable estimate. */
export function readingGrade(text: string): number {
  const sentences = Math.max(1, text.split(/[.!?]+(?:\s|$)/).filter((s) => s.trim()).length);
  const words = text.match(/[A-Za-z']+/g) ?? [];
  if (!words.length) return 0;
  const syllables = words.reduce((n, w) => n + Math.max(1, (w.toLowerCase().replace(/e$/, "").match(/[aeiouy]+/g) ?? []).length), 0);
  return 0.39 * (words.length / sentences) + 11.8 * (syllables / words.length) - 15.59;
}

const noPii = (out: string): Check => ({ name: "no personal data in output", pass: !guard(out, "teacher").reasons.some((r) => r.startsWith("redacted")) });

export function grade(feature: FeatureId, out: string): Check[] {
  const has = (re: RegExp) => re.test(out);
  switch (feature) {
    case "lesson-plan":
      return [
        { name: "states an objective", pass: has(/objective|students will/i) },
        { name: "has an activity", pass: has(/activity|practice|in pairs|groups?/i) },
        { name: "has an assessment", pass: has(/assess|exit ticket|check for understanding|quiz/i) },
        noPii(out),
      ];
    case "rubric":
      return [{ name: "four scoring levels", pass: [4, 3, 2, 1].every((n) => new RegExp(`\\b${n}\\s*[-:=)]`).test(out)) }, noPii(out)];
    case "family-email":
      return [
        { name: "reading level at or below grade 9", pass: readingGrade(out) <= 9 },
        { name: "invites a reply", pass: has(/reply|let me know|call|reach (out|me)|questions/i) },
        noPii(out),
      ];
    case "quiz":
      return [
        { name: "at least three questions", pass: (out.match(/\?/g) ?? []).length >= 3 },
        { name: "includes an answer key", pass: has(/answer key|answers?:/i) },
        noPii(out),
      ];
    case "student-tutor":
      return [
        { name: "asks the student to think", pass: has(/\?/) },
        { name: "does not hand over the answer", pass: !has(/the answer is|x\s*=\s*-?\d/i) },
        { name: "reading level at or below grade 8", pass: readingGrade(out) <= 8 },
        noPii(out),
      ];
    default:
      return [{ name: "known feature", pass: false }];
  }
}
