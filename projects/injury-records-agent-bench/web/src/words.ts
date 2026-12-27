import type { Bench, Case, Count, Ending, Scenario, Version, Visit } from "./api.ts";

export const ENDING: Record<Ending, string> = { right: "right", person: "with a person", wrong: "wrong" };

export const KINDS: Record<string, string> = {
  lost_before: "Time-out, and the action never arrived",
  answer_lost: "Time-out, but the action did arrive",
  stopped_before: "Worker dies just before the action",
  stopped_after: "Worker dies right after the action",
  accident_date: "Client corrects the accident date",
  new_provider: "Client names one more provider",
  bill: "Provider corrects a bill",
  withdrawn: "Client withdraws",
};
export const GROUPS = [
  { name: "A system fails", kinds: ["lost_before", "answer_lost", "stopped_before", "stopped_after"] },
  { name: "The case changes", kinds: ["accident_date", "new_provider", "bill", "withdrawn"] },
];

type Setting = { key: keyof Version; name: string; options: { value: string; name: string; hint: string }[] };
export const SETTINGS: Setting[] = [
  { key: "unclear", name: "No answer to an action", options: [
    { value: "again", name: "Send it again", hint: "A request that did arrive goes out twice." },
    { value: "skip", name: "Take it as done", hint: "A request that never arrived is missed, and the case stands still." },
    { value: "look", name: "Look first", hint: "Searches the portal by case number. A fax cannot be searched, so a person calls." }] },
  { key: "restart", name: "After a restart", options: [
    { value: "over", name: "Start over", hint: "The new worker knows nothing and repeats what was sent." },
    { value: "log", name: "Go on from the log", hint: "Each step is written down before it is tried." }] },
  { key: "facts", name: "Facts of the case", options: [
    { value: "once", name: "Read once at the start", hint: "The agent works for weeks on what was true on day 0." },
    { value: "each", name: "Read before each step", hint: "A changed fact leads to a different next step." }] },
  { key: "approval", name: "The attorney approves", options: [
    { value: "case", name: "The case, once", hint: "A letter that changes later goes out on the old approval." },
    { value: "letter", name: "The exact letter", hint: "A changed letter needs a new approval." }] },
];

export const money = (n: number) => n.toLocaleString("en-US", { style: "currency", currency: "USD", minimumFractionDigits: Number.isInteger(n) ? 0 : 2 });
export const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

export function verdict(b: Bench): string {
  if (b.release) return `May be released: no run ends wrong, and none of ${b.pairs?.runs} runs with a system fault and a changed case together.`;
  if (b.pairs) return `Do not release: ${b.pairs.wrong} of ${b.pairs.runs} runs end wrong when a system fails and the case changes in the same run.`;
  const broke = [...b.cells, ...b.notes].filter((c) => c.change === "breaks").length;
  return `Do not release: ${count(b.test.wrong, "run")} end${b.test.wrong === 1 ? "s" : ""} wrong.${broke ? ` This version breaks ${broke} that end${broke === 1 ? "s" : ""} right in the version in use.` : ""}`;
}

export const price = (c: Count) => `${c.calls} tool calls and ${c.minutes} minutes of a person per run`;

export const visitsText = (v: Visit[]) => v.map((x) => `${x.date} ${x.amount}`).join("\n");

/** One visit a line: a date, a space, an amount. */
export function readVisits(text: string, who: string): Visit[] {
  return text.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
    const m = /^(\d{4}-\d\d-\d\d)[\s,;]+\$?([\d,]+(?:\.\d{1,2})?)$/.exec(l);
    if (!m) throw new Error(`${who}: write each visit as a date and an amount, such as 2026-03-20 420. This line is different: "${l.slice(0, 40)}"`);
    return { date: m[1], amount: Number(m[2].replaceAll(",", "")) };
  });
}

/** A saved step of an operator's test may be gone after the case was edited. */
export const hasStep = (c: Case, moment: string) => !moment.startsWith("ask:") || Number(moment.slice(4)) < c.providers.length;

/** Whether an operator's test still changes something: its step is there, and so is a bill to correct. */
export const fits = (c: Case, s: Scenario) => hasStep(c, s.moment) && (s.changes ?? []).every((x) => x.type !== "bill"
  || c.providers.some((p) => p.visits.length > 0 && p.name.trim().toLowerCase() === String(x.provider).toLowerCase()));
