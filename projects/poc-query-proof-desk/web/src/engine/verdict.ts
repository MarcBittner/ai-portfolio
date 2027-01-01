import type { Proof } from "./proof";
import type { Scenario, Trigger } from "./samples";
import type { Run } from "./workflow";

export type Blocker = { kind: "ask" | "query" | "cases" | "workflow"; text: string };
export type Verdict = { ready: boolean; blockers: Blocker[] };

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;
export const list = (names: string[], most = 3) =>
  names.length > most ? `${names.slice(0, most).join(", ")} and ${names.length - most} more` : names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : names[0] ?? "";

export function judge(proof: Proof, run: Run, scenario: Scenario): Verdict {
  const blockers: Blocker[] = [];
  const wrong = proof.cases.filter((c) => !c.pass);
  if (wrong.length) blockers.push({ kind: "query", text: `${wrong.length} of ${proof.cases.length} named people ${wrong.length === 1 ? "comes" : "come"} out wrong: ${list(wrong.map((c) => c.name))}.` });
  if (proof.repeated.length) {
    blockers.push({ kind: "query", text: `${list(proof.repeated.map((p) => `${p.name} (${p.rows} rows)`))} ${proof.repeated.length === 1 ? "is" : "are"} on the list more than once.` });
  }
  if (proof.open.length) blockers.push({ kind: "ask", text: `${count(proof.open.length, "answer hangs", "answers hang")} on a blank field nobody has asked about: ${list(proof.open.map((p) => p.name))}.` });
  if (!proof.cases.some((c) => c.expect) || !proof.cases.some((c) => !c.expect)) {
    blockers.push({ kind: "cases", text: "Name at least one person who belongs on the list and one who does not. Otherwise a query that lists everybody, or nobody, would pass." });
  }
  if (run.needless) blockers.push({ kind: "workflow", text: `The workflow repeats itself: ${run.needless} of ${run.calls.length} calls in 30 days change nothing.` });
  if (run.stuck.length) {
    const names = new Map(run.tracks.map((t) => [t.id, t.name]));
    blockers.push({ kind: "workflow", text: `${list(run.stuck.map((s) => names.get(s.id)!))} left the list, ${scenario.stuck}.` });
  }
  return { ready: blockers.length === 0, blockers };
}

export const TRIGGERS: { id: Trigger; label: string }[] = [
  { id: "every-day", label: "Every day, for everyone on the list" },
  { id: "on-join", label: "When someone joins the list" },
  { id: "on-join-undo", label: "When someone joins, and undo it when they leave" },
];

export function proofSheet(ask: string, query: string, date: string, trigger: Trigger, scenario: Scenario, proof: Proof, run: Run, verdict: Verdict): string {
  const line = (c: Proof["cases"][number]) =>
    `${c.pass ? "OK   " : "WRONG"}  ${c.name}: you said ${c.expect ? "on the list" : "off the list"}, the query says ${c.listed ? "on" : "off"}${c.rows > 1 ? `, ${c.rows} times` : ""}. ${c.why}`;
  const gaps = proof.untested.map((u) => `- No named person tests "${u.text}".`);
  return [
    verdict.ready ? `PROOF SHEET, data as of ${date}` : `DRAFT, NOT READY TO SHOW, data as of ${date}`,
    "",
    "What you asked for",
    ask,
    "",
    "The query",
    query,
    "",
    `The people you named (${proof.cases.filter((c) => c.pass).length} of ${proof.cases.length} right)`,
    ...proof.cases.map(line),
    "",
    `The workflow, run for 30 days from ${date}`,
    `${TRIGGERS.find((t) => t.id === trigger)!.label}.`,
    `${run.calls.filter((c) => c.kind === "do").length} x ${scenario.action}, ${run.calls.filter((c) => c.kind === "undo").length} x ${scenario.undo}. ${run.needless} calls that change nothing. ${run.stuck.length} left in the wrong state.`,
    "",
    ...(verdict.ready ? [] : ["Still open", ...verdict.blockers.map((b) => `- ${b.text}`), ""]),
    "What this does not prove",
    "- It is right for the people named above and the data used. Another person can still show a new case.",
    "- The 30 days use only the dated changes in the tables. No system was called.",
    ...gaps,
  ].join("\n");
}
