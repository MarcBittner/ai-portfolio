import type { Email, Option, Point, Result } from "./types";

export type Column = { options: Option[]; email: Email | null };

const same = (a: Email | null, b: Email | null) => JSON.stringify(a) === JSON.stringify(b);

/** Spreadsheets on Windows often save CSV in an older encoding. Read as UTF-8, their accents would be lost. */
export function decode(bytes: ArrayBuffer): string {
  try { return new TextDecoder("utf-8", { fatal: true }).decode(bytes); } catch { return new TextDecoder("windows-1252").decode(bytes); }
}

/** One column for each different email. Options that lead to the same email share a column. */
export function columns(point: Point): Column[] {
  const out: Column[] = [];
  for (const o of point.options) {
    if (!o.likely && o.value !== point.answer) continue;
    const found = out.find((c) => same(c.email, o.email) && c.options[0].breaks.join() === o.breaks.join());
    if (found) found.options.push(o);
    else out.push({ options: [o], email: o.email });
  }
  return out;
}

/** Lines that are not in every column: these are what the answer decides. */
export function onlySome(cols: Column[]): Set<string> {
  const all = cols.map((c) => [...(c.email?.lines ?? []), ...(c.email?.notes ?? [])]);
  return new Set(all.flat().filter((line) => !all.every((lines) => lines.includes(line))));
}

export const isOpen = (p: Point) => p.answer === null || (p.id === "missing:accounts" && p.answer === "wait");

export const labelOf = (p: Point, value: string | null) => p.options.find((o) => o.value === value)?.label ?? "";

/** What the next install on this customer needs to know, and what still has to be asked. */
export function notes(r: Result): string {
  const answered = r.points.filter((p) => !isOpen(p));
  const open = r.points.filter(isOpen);
  const ready = r.sellers.filter((s) => s.ready).length;
  return [
    `Install notes, ${r.today}: ${ready} of ${r.sellers.length} sellers can get the first morning email.`,
    "",
    "Decided:",
    ...(answered.length ? answered.map((p) =>
      `- ${p.title} ${labelOf(p, p.answer)}.${p.answer === p.suggestion && p.reason ? ` ${p.reason}` : " Decided by hand."}`) : ["- nothing yet"]),
    "",
    "Settled by the files themselves:",
    ...(r.settled.length ? r.settled.map((s) => `- ${s.text}`) : ["- nothing"]),
    ...(open.length ? ["", "To ask the customer:", ...open.map((p) => `- ${p.title} ${p.why}`)] : []),
    ...(r.sellers.some((s) => s.problem) ? ["", "Held back:", ...r.sellers.filter((s) => s.problem).map((s) => `- ${s.name}: ${s.problem}`)] : []),
  ].join("\n");
}
