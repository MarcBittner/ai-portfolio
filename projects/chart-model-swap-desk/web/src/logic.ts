import type { Case, Desk, Look, Question, Review } from "./types";

export const money = (n: number) => (n < 0 ? "-$" : "$") + Math.abs(Math.round(n)).toLocaleString("en-US");
export const num = (n: number) => n.toLocaleString("en-US");

export const HEADS = {
  switch: "Move to the candidate", keep: "Keep the current model", open: "Keep the current model: not shown to be safe", none: "Not decided yet",
};
export const head = (l: Look) => HEADS[l.verdict ?? "none"];

/** The note cut at the marks, so that it can be shown without building HTML from text.
 *  The server counts whole characters, so an emoji is one here too. */
export function pieces(note: string, spans: [number, number][]): { text: string; marked: boolean }[] {
  const letters = Array.from(note), cut = (a: number, b?: number) => letters.slice(a, b).join("");
  const out = [];
  let at = 0;
  for (const [a, b] of spans) {
    if (a > at) out.push({ text: cut(at, a), marked: false });
    out.push({ text: cut(a, b), marked: true });
    at = b;
  }
  if (at < letters.length) out.push({ text: cut(at), marked: false });
  return out;
}

export function whoWasRight(q: Question, c: Case): string {
  if (c.answer === null || c.answer === "unclear") return "open";
  const right = c.candidate === c.answer ? "Candidate" : "Current model";
  const wrong = c.candidate === c.answer ? "current model" : "candidate";
  return `${right}. The ${wrong}'s "${c.answer === "yes" ? "no" : "yes"}" was ${c.answer !== q.harmful ? "a harmful miss" : "needless work"}.`;
}

export function hours([low, high]: [number, number]): string {
  const one = (h: number) => (h === 0 ? "0 h" : `${num(Math.abs(h))} h ${h < 0 ? "less" : "more"}`);
  return low === high ? one(low) : `${one(low)} to ${one(high)}`;
}

export function changes(before: Review, after: Review, desk: Desk): string[] {
  const out = after.questions.flatMap((q) => {
    const was = before.questions.find((x) => x.id === q.id);
    if (!was || was.verdict === q.verdict) return [];
    return [`${desk.questions.find((x) => x.id === q.id)!.name}: from "${head(was)}" to "${head(q)}". ${q.why}`];
  });
  if (after.saves !== before.saves) out.push(`Saving: ${money(before.saves)} → ${money(after.saves)} a month.`);
  return out;
}
