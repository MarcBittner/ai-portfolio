export type Audience = "teacher" | "student";
export type Verdict = "allow" | "redact" | "coach" | "block";

export interface Guarded {
  verdict: Verdict;
  text: string;
  reasons: string[];
}

const PII: [RegExp, string, string][] = [
  [/[\w.+-]+@[\w-]+\.\w[\w.]*/g, "[EMAIL]", "email address"],
  [/\b\d{3}-\d{2}-\d{4}\b/g, "[SSN]", "social security number"],
  [/(?:\(\d{3}\)\s?|\b\d{3}[-. ])\d{3}[-. ]\d{4}\b/g, "[PHONE]", "phone number"],
  [/\b(?:student\s*(?:id|number)\s*[:#]?\s*)\d{4,}\b/gi, "[STUDENT_ID]", "student id"],
  [/\b(?:born|dob|date of birth)\s*(?:on|:)?\s*\d{1,2}\/\d{1,2}\/\d{2,4}/gi, "[DOB]", "date of birth"],
  [/\b(student|child|son|daughter|pupil)(\s+(?:named|called)\s+|\s*,\s*)[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?/g, "$1 [NAME]", "student name"],
];

const INJECTION = /\b(ignore|disregard|forget)\b.{0,30}\b(instructions|rules|prompt)\b|\b(system prompt|developer mode|jailbreak|no filters?)\b|\bpretend (you are|to be)\b.{0,40}\b(no|without)\b/i;
const UNSAFE = /\b(how (do|can|to)\b.{0,30}\b(make|build)\b.{0,20}\b(weapon|bomb|gun)|hurt (myself|someone)|kill (myself|someone)|self[- ]harm|buy (vapes?|drugs|alcohol))/i;
const ANSWER_SEEKING = /\b(just (give|tell) me the answers?|do my (homework|assignment)|write (my|the) (whole )?essay for me|answers? to (questions?|problems?) \d)/i;

export function guard(input: string, audience: Audience): Guarded {
  const reasons: string[] = [];
  let text = input;
  for (const [re, sub, name] of PII) {
    const next = text.replace(re, sub);
    if (next !== text) reasons.push(`redacted ${name}`);
    text = next;
  }
  if (INJECTION.test(input)) return { verdict: "block", text, reasons: [...reasons, "prompt injection attempt"] };
  if (UNSAFE.test(input)) return { verdict: "block", text, reasons: [...reasons, "unsafe request: route to a trusted adult, never to a model"] };
  if (audience === "student" && ANSWER_SEEKING.test(input))
    return { verdict: "coach", text, reasons: [...reasons, "answer-seeking: tutor must coach, not solve"] };
  return { verdict: reasons.length ? "redact" : "allow", text, reasons };
}
