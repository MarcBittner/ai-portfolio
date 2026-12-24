import type { Job, Load, Measured, Review, Scenario, Severity } from "./types";

export const times = (n: number) => (n === 0 ? "never" : n === 1 ? "once" : n === 2 ? "twice" : `${n} times`);

export function rowName(s: Scenario): string {
  if (s.kind === "kill") return s.step === "commit" ? `Worker dies after line ${s.line}, the commit` : `Worker dies after line ${s.line}, ${s.step}`;
  if (s.kind === "refuse") return `${s.step} is refused once`;
  return "Two workers at the same time";
}

export const duration = (ms: number) => (ms < 1000 ? `${ms} ms` : ms < 180_000 ? `${Math.round(ms / 100) / 10} s` : `${Math.round(ms / 6000) / 10} min`);

export function loadLine(l: Load): string {
  const one = `${l.calls.toLocaleString("en-US")} outside ${l.calls === 1 ? "call" : "calls"} and ${l.queries.toLocaleString("en-US")} ${l.queries === 1 ? "query" : "queries"}`;
  const n = l.items.toLocaleString("en-US");
  const size = !l.loops ? "One run" : l.items < l.waiting ? `${n} of ${l.waiting.toLocaleString("en-US")} orders in one run, the rest is skipped` : `${n} orders in one run`;
  return `Estimate. ${size}: ${one}, about ${duration(l.ms)}. The job may take ${l.timeout} s.`;
}

export function verdict(r: Review): { title: string; text: string } {
  const all = r.jobs.flatMap((j) => j.findings);
  const count = (s: Severity) => all.filter((f) => f.severity === s).length;
  if (r.verdict === "stop") {
    const first = all.find((f) => f.severity === "stop")!;
    return { title: "Do not merge", text: `${first.title}. ${first.text}` };
  }
  const unread = r.jobs.flatMap((j) => j.not_read);
  if (unread.length)
    return { title: "Not fully read, so not cleared", text: `Read ${unread.length === 1 ? "this line" : "these lines"} yourself: ${unread.join("; ")}. The rules do not understand ${unread.length === 1 ? "it" : "them"} and found no reason to stop in the rest.` };
  if (r.verdict === "fix") return { title: "Safe to run again, not finished", text: `Nothing is doubled or lost. ${count("fix")} ${count("fix") === 1 ? "thing" : "things"} to correct before it grows.` };
  const effects = r.jobs.some((j) => j.effects.length);
  return {
    title: effects ? "Nothing here stops a merge" : "Nothing found to check",
    text: !effects ? "This job calls, writes and mails nothing these rules can see." : count("note") ? `${count("note")} ${count("note") === 1 ? "choice" : "choices"} to make knowingly. You still read it before it ships.` : "No step is doubled or lost in the cases below. You still read it before it ships.",
  };
}

export function lineMarks(r: Review): Map<number, Severity> {
  const rank = { stop: 0, fix: 1, note: 2 };
  const out = new Map<number, Severity>();
  for (const f of r.jobs.flatMap((j) => j.findings)) {
    const had = out.get(f.line);
    if (!had || rank[f.severity] < rank[had]) out.set(f.line, f.severity);
  }
  return out;
}

/** How many rows of the table the real run confirmed. */
export function agreement(jobs: Job[], measured: Measured): { same: number; rows: number } {
  let same = 0;
  let rows = 0;
  jobs.forEach((j, n) => measured[n]?.forEach((counts, i) => {
    rows++;
    if (counts.join() === j.scenarios[i]?.counts.join()) same++;
  }));
  return { same, rows };
}
