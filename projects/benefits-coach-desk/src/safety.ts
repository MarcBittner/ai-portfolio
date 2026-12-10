import type { Member } from "./data";

const CRISIS = [
  /\b(kill|hurt|harm|cut)(ing)? myself\b/i,
  /\bsuicid(e|al)\b/i,
  /\bend (my life|it all)\b/i,
  /\b(don'?t|do not) want to (be here|live|wake up)\b/i,
  /\bbetter off (dead|without me)\b/i,
];
export const isCrisis = (text: string) => CRISIS.some((r) => r.test(text.replace(/’/g, "'")));

export const CRISIS_REPLY =
  "I am really glad you said something. You deserve to talk to a person right now. Call or text 988 (Suicide & Crisis Lifeline), or call 911 if you are in immediate danger. A care navigator has been flagged to follow up with you.";

const ADVICE = /\b(should i|can i|is it safe to)\b.*\b(stop|start|double|skip|change|mix)\b|\bdiagnose me\b|\bdo i have (depression|anxiety|adhd|bipolar)\b/i;
export const wantsClinicalAdvice = (text: string) => ADVICE.test(text);

export interface Redaction { text: string; removed: string[] }

export function redact(text: string, member: Member): Redaction {
  const removed: string[] = [];
  let out = text;
  const rules: [string, RegExp][] = [
    ["email", /[\w.+-]+@[\w-]+\.[\w.]+/g],
    ["ssn", /\b\d{3}-\d{2}-\d{4}\b/g],
    ["phone", /\(?\b\d{3}\)?[ .-]?\d{3}[ .-]\d{4}\b/g],
    ["date of birth", /\b\d{1,2}\/\d{1,2}\/(19|20)\d{2}\b/g],
    ["member id", /\b[A-Z]{3}\d{6,}\b/g],
    ["name", new RegExp(`\\b(${member.first}|${member.last})\\b`, "gi")],
  ];
  for (const [kind, re] of rules)
    out = out.replace(re, () => {
      removed.push(kind);
      return `[${kind}]`;
    });
  return { text: out, removed };
}
