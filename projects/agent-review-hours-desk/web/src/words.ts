import type { Answer, AreaRow, Decision, Desk, Sample, TestRun, Tables } from "./types.ts";

export const count = (n: number, one: string, many = `${one}s`) => `${+n.toFixed(2)} ${n === 1 ? one : many}`;
export const listed = (x: string[]) => (x.length < 2 ? x.join("") : `${x.slice(0, -1).join(", ")} and ${x[x.length - 1]}`);
export const start = (x: string) => x.charAt(0).toUpperCase() + x.slice(1);
export const percent = (x: number) => `${Math.round(x * 100)}%`;
export const days = (x: number) => (x < 1 ? x.toFixed(2) : x.toFixed(1));
export const hours = (x: number) => `${+x.toFixed(2)} h`;

export function sayDate(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).replace(",", "");
}

/** Puts the counts of one run into the tests table, in place of older rows for that version. */
export function withRun(tests: string, version: string, run: TestRun): string {
  const kept = tests.trimEnd().split("\n").filter((l, i) => i === 0 || l.split(",")[0].trim() !== version);
  return [...kept, ...Object.entries(run.areas).map(([a, n]) => `${version},${a},${n.caught},${n.missed},${n.false_alarms}`)].join("\n") + "\n";
}

export type Step = "switch" | "test" | "hours" | "update";
export function nextStep(d: Desk, a: Answer, s: Sample): Step {
  if (!d.own && d.version !== s.next_version) return "switch";
  if (!d.own && !d.run) return "test";
  return a.missing && Object.keys(a.missing).length ? "hours" : "update";
}

export function addHours(a: Answer): Record<string, number> {
  return Object.fromEntries(a.people.filter((p) => a.missing?.[p.name]).map((p) => [p.name, p.hours + a.missing![p.name]]));
}

export const switchLabel = (version: string) => `Switch to agent version ${version}`;
export const hoursLabel = (missing: Record<string, number>) => `Add ${listed(Object.entries(missing).map(([n, h]) => `${count(h, "hour")} for ${n}`))}`;

/** Hurrying is called no help only when the visitor's own record says so. */
export const hurried = ({ quick, full }: Answer["catch"]) => (quick[0] / quick[1] < full[0] / full[1] ? "Hurrying does not help: with" : "With");

/** The releases with nothing in their way, and how the changes that block them get through. */
export function canFreeze(a: Answer): { title: string; text: string } | null {
  const name = (d: Decision) => d.release || "the release";
  const blocks = a.decisions.filter((d) => d.blocks && !a.held.includes(name(d)));
  if (!blocks.length) return null;
  const names = [...new Set(blocks.map(name))];
  const people = blocks.filter((d) => d.kind === "person").length;
  const ways = [[people, "with a reviewer who has the time"], [blocks.length - people, "on the agent's word"]].filter(([n]) => n);
  return {
    title: `${start(listed(names))} can freeze once the reviews are done.`,
    text: `${count(blocks.length, "change")} ${blocks.length === 1 ? "blocks" : "block"} ${names.length === 1 ? "it" : "them"}: `
      + `${listed(ways.map(([n, how]) => `${n} ${how}`))}.`,
  };
}

/** The arithmetic behind one area, with the counts it starts from. */
export function worked(r: AreaRow): string[] {
  const seen = r.caught + r.missed;
  const passed = r.defect_rate * r.miss_rate;
  return [
    `How often the work has a defect: ${r.defects} of ${r.stories} settled changes. With one hit and one miss added, (${r.defects} + 1) / (${r.stories} + 2) = ${percent(r.defect_rate)}.`,
    seen
      ? `How often this agent version misses one: ${r.missed} of ${seen}. With one hit and one miss added, (${r.missed} + 1) / (${seen} + 2) = ${percent(r.miss_rate)}.`
      : "How often this agent version misses one: no record, so it counts as a coin toss, 50%.",
    `Of 100 changes ${(passed * 100).toFixed(1)} get past the agent with a defect and ${((1 - r.defect_rate) * 100).toFixed(1)} are clean. So ${(r.hidden * 100).toFixed(1)}% of what it passes hides a defect.`,
    `One defect costs ${count(r.repair_days, "day")} to repair after release: ${(r.hidden * 100).toFixed(1)}% x ${r.repair_days} = ${days(r.days)} days to expect for each change.`,
  ];
}

/** What it would take before the agent's word is enough in an area. */
export function wouldTake(r: AreaRow): string {
  if (r.always) return "Your rule: always a person.";
  if (r.word) return "Its word is enough.";
  if (r.needed === null || r.needed > 40) return "No test of a sensible size would do. Keep a person here.";
  return `${count(r.needed, "more known bug")} caught without a miss.`;
}

export const sameTables = (a: Tables, b: Tables) => (Object.keys(a) as (keyof Tables)[]).every((k) => a[k] === b[k]);
