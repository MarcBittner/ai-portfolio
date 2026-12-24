import type { Event, Receipt, Report, Work } from "./types";

export type Verdict = { tone: "stop" | "go" | "done"; title: string; reasons: string[]; example: string[]; next: "rule" | "questions" | "load" | "again" };

const count = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;

/** The first screen in words: may it load, why not, and one record or batch that shows it. */
export function verdict(r: Report, work: Work): Verdict {
  if (work.receipts.length) {
    return { tone: "done", title: "Loaded into production", reasons: work.receipts.map((x, i) => `${i ? `Run ${i + 1} of the same load` : "This load"}: ${receiptText(x)}`), example: [], next: "again" };
  }
  const reasons: string[] = [];
  if (r.rule_error) reasons.push(`The load rule stopped: ${r.rule_error}`);
  if (r.runs_failing) reasons.push(`The load rule stores wrong records in ${r.runs_failing} of ${r.runs.length} runs.`);
  if (r.open) reasons.push(`${count(r.open, "question")} about the files ${r.open === 1 ? "is" : "are"} open.`);
  if (r.can_load) return { tone: "go", title: "Ready to load", reasons: ["Each of the 6 runs ends with the same records the sources sent, and no question is open."], example: [], next: "load" };
  return { tone: "stop", title: "Do not load yet", reasons, example: example(r), next: r.rule_error || r.runs_failing ? "rule" : "questions" };
}

function example(r: Report): string[] {
  const lied = r.batches.find((b) => r.runs[0]?.wrong && b.should && b.after?.answer !== b.should.answer);
  if (lied) return [`Batch ${lied.batch_id} would read`, lied.after?.answer ?? "Not in the table", "but the newest records say", lied.should!.answer];
  const run = r.runs.find((x) => x.wrong);
  if (run) return [`Run "${run.name}", record ${run.records[0].record_id}`, `${run.records[0].problem}: ${run.records[0].have}`, "should be", run.records[0].should];
  return [];
}

export const receiptText = (x: Receipt) => `${x.added} added, ${x.changed} changed, ${x.deleted} deleted, ${x.same} left as they were.`;

export const day = (iso: string) =>
  new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

export function eventText(e: Event): string {
  const n = e.amount === null ? "" : e.amount.toLocaleString("en-US");
  if (e.kind === "order") return `Order as last changed: ${n} units of ${e.label}, ${e.unit}`;
  if (e.kind === "filled") return `Filled: ${n} good units`;
  if (e.kind === "lab test") return `${e.label} ${n} ${e.unit}, limit ${e.limit}`;
  if (e.kind === "shipped") return `Left the cold store, highest ${n} ${e.unit}, limit ${e.limit}`;
  return `Complaint: ${e.label}`;
}

/** Work kept in the browser. Anything that does not look like it is ignored. */
export function restore(text: string | null): Work | null {
  try {
    const w = JSON.parse(text ?? "null");
    const ok = w && Array.isArray(w.files) && w.files.every((f: Record<string, unknown>) => typeof f?.name === "string" && typeof f.text === "string" && typeof f.feed === "string")
      && typeof w.rule === "string" && w.decisions && typeof w.decisions === "object" && Array.isArray(w.receipts);
    return ok ? w : null;
  } catch {
    return null;
  }
}
