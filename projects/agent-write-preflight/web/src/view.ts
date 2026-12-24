import type { Comparison, Report, ToolRow } from "./types";

export type TourStep = { title: string; text: string; target: string; tool?: string };

export const TOUR: TourStep[] = [
  { title: "Check the sample agent", target: "check",
    text: "Press Check the sample agent. The table fills, one row for each tool. Read the sentence above it." },
  { title: "One tool, two sides", target: "sides", tool: "resolve_incident",
    text: "This is resolve_incident. Compare the form and the API for Close notes. Below them: what else the write sets off, with the script lines that do it." },
  { title: "Let the agent do it", target: "agent", tool: "resolve_incident",
    text: "Press Let the agent do it. It resolves INC0010023 without notes. Compare Predicted with Happened, then open the outbox." },
  { title: "Put the gate in front", target: "agent", tool: "resolve_incident",
    text: "Press Put the gate in front, then Let the agent do it. When the gate asks for a person, press Link one more ticket and then Approve: the approval no longer fits. Approve the new number." },
  { title: "A tool not to connect", target: "repair", tool: "approve_change",
    text: "approve_change can approve its own change. The repair takes the field out of the tool and lists the data policy to add." },
  { title: "What could not be read", target: "unread", tool: "update_server_record",
    text: "A script is missing from the export. Press Show the script, then Use this script, then Check again. The verdict changes." },
  { title: "Your own export", target: "own",
    text: "Download the two sample files to see the shape, or choose your own. They are read in memory and not kept." },
];

export const tone = (verdict: string) => ({ ready: "ok", "needs a gate": "gate" })[verdict] ?? "stop";

export const place = (e: { script: string; rule: string; line: number | null }) =>
  e.line ? `${e.script || e.rule}, line ${e.line}` : e.rule;

export const unreadCell = (t: ToolRow) => t.unread.map((u) => u.what).join("; ") || "nothing";

export const skippedCell = (t: ToolRow) =>
  t.skipped.map((s) => `${s.label} (${s.form})`).join(", ") || "none";

export const args = (a: Record<string, unknown> = {}) =>
  Object.entries(a).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(", ");

export function agreement(c: Comparison): { ok: boolean; text: string } {
  if (c.surprises.length)
    return { ok: false, text: `${c.surprises.length} effects happened that were not predicted. This is a fault in the tool.` };
  if (c.excused.length)
    return { ok: false, text: `${c.excused.length} effects came from code listed under "could not read".` };
  if (c.unread.length)
    return { ok: false, text: "Nothing unpredicted was seen, but a part could not be read, so this proves little." };
  return { ok: true, text: "Everything that happened was predicted." };
}

export const predicted = (r: Comparison["rows"][number]) =>
  r.predicted === r.at_most ? String(r.predicted) : `${r.predicted} to ${r.at_most}`;

export const missing = (r: Report) => [...new Set(r.tools.flatMap((t) => t.unread)
  .filter((u) => u.why.includes("not in the export") && /^[A-Za-z_$][\w$]*$/.test(u.what)).map((u) => u.what))];

export function save(name: string, content: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(content, null, 2)], { type: "application/json" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const measuredLine = (m: Report["measured"]) =>
  `Measured in this check: ${m.records} records read, ` +
  (m.scripts ? `${m.scripts} scripts parsed, ${m.share}% of them fully understood, ` : "no scripts in the export, ") +
  `${m.ms} ms.`;

export const ignoredLine = (ignored: Report["ignored"]) => ignored.map((i) => `${i.what} (${i.count})`).join(", ");
