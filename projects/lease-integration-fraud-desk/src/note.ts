import type { Chat, Reply } from "./llm.js";
import type { Flag } from "./fraud.js";

export type Note = { text: string; by: "model" | "template"; label: string };

export const template = (name: string, verdict: string, flags: Flag[]) =>
  flags.length
    ? `${name}: ${verdict}. ${flags.map((f) => f.evidence).join("; ")}. Ask the applicant for a document straight from the payroll or bank portal.`
    : `${name}: no document checks fired. Nothing for a reviewer to do.`;

const numbers = (s: string) => s.match(/\d+(?:\.\d+)?/g) ?? [];

export function validNote(text: string, name: string, flags: Flag[]): boolean {
  const known = new Set(numbers(flags.map((f) => f.evidence).join(" ")));
  if (text.length < 20 || text.length > 700) return false;
  if (!text.includes(name.split(" ")[0])) return false;
  if (numbers(text).some((n) => !known.has(n))) return false;
  return !/\b(approve|deny|reject|decline|evict|criminal|fraudster)\b/i.test(text);
}

export async function reviewerNote(chat: Chat, visitor: string, name: string, verdict: string, flags: Flag[]): Promise<Note> {
  const fallback = (label: string): Note => ({ text: template(name, verdict, flags), by: "template", label });
  if (!flags.length) return fallback("Nothing flagged, no model needed.");
  const r: Reply = await chat(
    "You write two-sentence notes for a leasing fraud reviewer. Use only the evidence given. Do not approve or deny anyone and do not add numbers that are not in the evidence.",
    `Applicant: ${name}\nSystem verdict: ${verdict}\nEvidence:\n${flags.map((f) => `- ${f.evidence}`).join("\n")}`,
    visitor, 220,
  );
  if (r.text && validNote(r.text, name, flags)) return { text: r.text.trim(), by: "model", label: r.label };
  return fallback(r.text ? "The model's note failed the check (invented a number, or made a decision); the template was used." : r.label);
}
