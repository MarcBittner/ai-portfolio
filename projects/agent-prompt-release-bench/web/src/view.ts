import type { Case, Definition, Earlier, Report, Row, Sample, Step, StepResult, Value, Workspace } from "./types";

export const STEP_NAMES: Record<Step, string> = {
  read: "Read request", lookup: "Find rule", decide: "Decide route", reply: "Write reply",
};
export const STEPS: Step[] = ["read", "lookup", "decide", "reply"];

export const money = (n: number) => "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function getAt(d: Definition, path: string): Value {
  return path.split(".").reduce<unknown>((o, k) => (o as Record<string, unknown>)[k], d) as Value;
}

export function setAt<T>(o: T, path: string, value: Value): T {
  const [head, ...rest] = path.split(".");
  const inner = (o as Record<string, unknown>)[head];
  return { ...o, [head]: rest.length ? setAt(inner, rest.join("."), value) : value };
}

const list = (names: string[]) => names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;

/** One sentence that says where to look first. */
export function verdictOf(row: Row): string {
  if (row.passed) return "Every step gives the right answer.";
  const names = (s: StepResult[]) => list(s.map((x) => STEP_NAMES[x.step]));
  const faults = row.steps.filter((s) => s.status === "fault");
  const carried = row.steps.filter((s) => s.status === "carried");
  let text = faults.map((s) => `${STEP_NAMES[s.step]} is at fault (${list(s.wrong)}).`).join(" ");
  if (carried.length) text += ` ${names(carried)} ${carried.length > 1 ? "are" : "is"} wrong only because of ${faults.length > 1 ? "that" : "it"}.`;
  if (row.route_right) text += " The route is still right, by luck.";
  return text;
}

export type Tag = "Broken" | "Still fails" | "Fixed" | "Passes";
export function tagOf(id: string, r: Report): Tag {
  if (r.broken.includes(id)) return "Broken";
  if (r.still_failing.includes(id)) return "Still fails";
  return r.fixed.includes(id) ? "Fixed" : "Passes";
}
const ORDER: Tag[] = ["Broken", "Still fails", "Fixed", "Passes"];
export function ordered(r: Report): Row[] {
  return [...r.after].sort((a, b) => ORDER.indexOf(tagOf(a.id, r)) - ORDER.indexOf(tagOf(b.id, r)) || a.id.localeCompare(b.id, "en", { numeric: true }));
}

/** Cuts the email at the marked spans. Overlapping marks keep the first one. */
export function marked(email: string, marks: Record<string, [number, number]> = {}): { text: string; mark?: string }[] {
  const out: { text: string; mark?: string }[] = [];
  let at = 0;
  for (const [mark, [from, to]] of Object.entries(marks).sort((a, b) => a[1][0] - b[1][0])) {
    if (from < at) continue;
    if (from > at) out.push({ text: email.slice(at, from) });
    out.push({ text: email.slice(from, to), mark });
    at = to;
  }
  if (at < email.length) out.push({ text: email.slice(at) });
  return out;
}

const MOST = 1e9;

/** "2026-03-01, Vendor Name, 8,900" per line. */
export function parseEarlier(text: string): { rows: Earlier[]; error: string } {
  const rows: Earlier[] = [];
  for (const [i, line] of text.split("\n").entries()) {
    if (!line.trim()) continue;
    const m = line.match(/^\s*(\d{4}-\d{2}-\d{2})\s*,\s*(.+?)\s*,\s*\$?\s*(\d[\d,]*(?:\.\d{1,2})?)\s*$/);
    const amount = m ? Number(m[3].replaceAll(",", "")) : 0;
    if (!m || !amount) return { rows: [], error: `Line ${i + 1} of the earlier orders must read: 2026-03-01, Vendor name, 8900` };
    const day = new Date(m[1] + "T00:00:00Z");
    if (Number.isNaN(+day) || day.toISOString().slice(0, 10) !== m[1]) return { rows: [], error: `Line ${i + 1} of the earlier orders has a date that does not exist: ${m[1]}` };
    if (amount > MOST || m[2].length > 120) return { rows: [], error: `Line ${i + 1} of the earlier orders is too long or too large.` };
    if (rows.length === 20) return { rows: [], error: "Give at most 20 earlier orders." };
    rows.push({ on: m[1], vendor: m[2], amount });
  }
  return { rows, error: "" };
}

export function parseTotal(text: string): number | null | undefined {
  const plain = text.replace(/[$,\s]/g, "");
  if (!plain) return null;
  return /^\d+(\.\d{1,2})?$/.test(plain) && Number(plain) > 0 && Number(plain) <= MOST ? Number(plain) : undefined;
}

export function nextId(cases: Case[]): string {
  const top = Math.max(0, ...cases.map((c) => Number(c.id.replace(/\D/g, "")) || 0));
  return "R" + String(top + 1).padStart(2, "0");
}

export function lineDiff(before: string, after: string): { text: string; kind: "same" | "old" | "new" }[] {
  const a = before.split("\n"), b = after.split("\n");
  const out: { text: string; kind: "same" | "old" | "new" }[] = [];
  let j = 0;
  for (const line of a) {
    const at = b.indexOf(line, j);
    if (at < 0) { out.push({ text: line, kind: "old" }); continue; }
    while (j < at) out.push({ text: b[j++], kind: "new" });
    out.push({ text: line, kind: "same" });
    j++;
  }
  while (j < b.length) out.push({ text: b[j++], kind: "new" });
  return out;
}

export const fresh = (s: Sample): Workspace => ({ versions: s.versions, draft: s.draft, reason: s.reason, cases: s.cases });

/** Saved work from this browser, or nothing when it is missing or from another shape of the app. */
export function restore(raw: string | null): Workspace | null {
  try {
    const w = JSON.parse(raw ?? "") as Workspace;
    const ok = Array.isArray(w.versions) && w.versions.length > 0 && w.versions.every((v) => v.number > 0 && v.definition?.read)
      && Array.isArray(w.cases) && w.cases.length > 0 && !!w.draft?.read?.words && !!w.draft.lookup && !!w.draft.decide && !!w.draft.reply;
    return ok ? w : null;
  } catch {
    return null;
  }
}
