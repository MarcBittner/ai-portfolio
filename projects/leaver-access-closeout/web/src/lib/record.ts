import { csvLines } from "./csv";
import { show } from "./dates";
import type { Desk, LeaverView } from "./desk";
import { sha256 } from "./sha256";
import { SYSTEMS, type ExportFile } from "./systems";

const prints = new WeakMap<ExportFile, string>();
const fingerprint = (f: ExportFile) => {
  if (f.sha256) return f.sha256;
  if (!prints.has(f)) prints.set(f, sha256(f.text));
  return prints.get(f)!;
};
// A spreadsheet runs a cell that starts with one of these as a formula.
const inert = (v: string) => (/^[=+\-@\t]/.test(v) ? `'${v}` : v);

export function buildRecord(d: Desk, l: LeaverView, signed: { by: string; at: number }): string {
  const { person: p } = l;
  const rows: string[][] = [
    ["Closing record", p.name, p.id], ["Last day", p.lastDay === null ? "" : show(p.lastDay)], ["Ticket", p.ticket],
    ["Signed by", signed.by, show(signed.at)],
    ["Used after the last day", l.usedAfter.length ? l.usedAfter.map((x) => `${x.label} on ${show(x.usedAt!)}`).join("; ") + ". Passed to the security lead." : "No sign-in seen"],
    ["Not covered (no export loaded)", SYSTEMS.filter((s) => !d.files[s.id]).map((s) => s.name).join("; ") || "Nothing"], [],
    ["System", "Way in", "Matched", "Result", "Reason", "Export", "Line", "Taken", "SHA-256"],
  ];
  for (const x of l.paths) {
    const f = d.files[x.system];
    rows.push([SYSTEMS.find((s) => s.id === x.system)!.name, x.label, x.how, x.state === "accepted" ? "Accepted, not closed" : "Closed", x.why, f?.name ?? "",
      x.evidence?.line ? String(x.evidence.line) : "", f ? show(f.takenAt) : "", f ? fingerprint(f) : ""]);
  }
  rows.push([], ["Sent", "Step", "Given to"]);
  for (const a of d.actions.filter((a) => a.person === p.id || a.paths.some((id) => l.paths.some((x) => x.id === id)))) rows.push([show(a.at), a.title, a.pick ?? ""]);
  return csvLines(rows.map((r) => r.map(inert)));
}

export const closingRecord = (d: Desk, person: string): string => d.signed[person]?.record ?? "";
