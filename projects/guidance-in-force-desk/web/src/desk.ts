import type { Check, Given } from "./types";

export type Saved = { notices: string[]; answers: Given[] };

export function load(raw: string | null): Saved | null {
  try {
    const d = JSON.parse(raw ?? "");
    const ok = Array.isArray(d.notices) && d.notices.every((n: unknown) => typeof n === "string") && Array.isArray(d.answers) &&
      d.answers.every((a: Given) => Number.isInteger(a.id) && typeof a.question === "string" && typeof a.outcome === "string"
        && Array.isArray(a.trail) && Array.isArray(a.rivals) && Array.isArray(a.removed));
    return ok ? d : null;
  } catch {
    return null;
  }
}

export function add(list: Given[], answer: Given | Omit<Given, "id">, corrects?: number): Given[] {
  const id = Math.max(0, ...list.map((a) => a.id)) + 1;
  return [...list.map((a) => (a.id === corrects ? { ...a, correctedBy: id } : a)), { ...answer, id }].slice(-200);
}

export function outOfDate(list: Given[], checks: Check[]): number[] {
  return list.filter((a, i) => checks[i]?.state === "Out of date" && !a.correctedBy).map((a) => a.id);
}

export const said = (a: Given | Omit<Given, "id">): string =>
  a.outcome === "answered" ? a.answer : a.outcome === "not covered" ? "No rule in force answers this." : `No answer: ${a.outcome}.`;

export function correction(old: Given, now: Given): string {
  return [
    `Correction to answer ${old.id}`, "",
    `Question: ${old.question}`,
    `Case: ${old.program}, action effective ${day(old.action_date)}`, "",
    `We told you: ${said(old)}${old.source ? ` (section ${old.section}, ${old.source})` : ""}`,
    `The rule in force for this case is: ${said(now)}${now.source ? ` (section ${now.section}, ${now.source})` : ""}`,
  ].join("\n");
}

export function highlight(text: string, quote: string): [string, string, string] {
  const words = quote.trim().split(/\s+/).filter(Boolean).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const m = words.length ? new RegExp(words.join("\\s+"), "i").exec(text) : null;
  return m ? [text.slice(0, m.index), m[0], text.slice(m.index + m[0].length)] : [text, "", ""];
}

export function day(iso: string | null): string {
  if (!iso) return "no date";
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}
