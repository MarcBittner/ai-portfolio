import type { Entry, LiveState, Run } from "./types";

export interface Preset {
  label: string;
  apply: (source: string) => string;
}

export const PRESETS: Preset[] = [
  {
    label: "Sort by account, units as a number",
    apply: (s) =>
      s.replace(/orderByFields: \["at", "id"\]/, 'orderByFields: ["accountId", "at"]').replace(/\bunits: string;/, "units: UInt64;"),
  },
  { label: "Rename region to dataRegion", apply: (s) => s.replace(/\bregion: /, "dataRegion: ") },
  {
    label: "Add a plan column",
    apply: (s) => (/\bplan\??:/.test(s) ? s : s.replace(/\n}/, '\n  plan: WithDefault<LowCardinality<string>, "free">;\n}')),
  },
  { label: "Rename event to kind", apply: (s) => s.replace(/\bevent: /, "kind: ") },
];

export const nf = new Intl.NumberFormat("en-US");

/** Line numbers (from 1) that are not in the live model. */
export function changedLines(live: string, proposed: string): number[] {
  const left = new Map<string, number>();
  for (const l of live.split("\n")) left.set(l, (left.get(l) ?? 0) + 1);
  return proposed.split("\n").flatMap((l, i) => {
    const n = left.get(l) ?? 0;
    left.set(l, n - 1);
    return n > 0 ? [] : [i + 1];
  });
}

export type StepState = "waiting" | "running" | "done" | "failed";

export interface StepView {
  key: string;
  title: string;
  state: StepState;
  note: string;
}

export interface PartView {
  id: string;
  rows: number;
  state: StepState;
  retried: boolean;
}

const REBUILD: [string, string][] = [
  ["prepare", "Create the new table"],
  ["cut", "Draw the line, send new events to both"],
  ["copy", "Copy the old rows"],
  ["check", "Compare every row"],
  ["swap", "Swap the tables"],
  ["clean", "Clear up"],
];
const IN_PLACE: [string, string][] = [
  ["alter", "Change the table"],
  ["settle", "Wait for the background rewrite"],
];

/** The text to start with: a rollout that is not finished keeps its own proposal, also after a reload. */
export function firstText(s: Pick<LiveState, "source" | "version" | "run">): string {
  const open = s.run && s.run.phase !== "done" && s.run.phase !== "abandoned";
  const proposed = open ? s.run?.journal[0]?.data?.["to"] : undefined;
  if (typeof proposed === "string") return proposed;
  return s.version === 1 && !s.run ? PRESETS[0]!.apply(s.source) : s.source;
}

/** What the journal says about each step. Only entries since the last restart count. */
export function readJournal(run: Run): { steps: StepView[]; parts: PartView[]; inPlace: boolean } {
  const inPlace = run.journal[0]?.data?.["in_place"] === true;
  const from = run.journal.map((e) => e.step).lastIndexOf("restart");
  const entries = run.journal.slice(from + 1);
  const last = (step: string): Entry | undefined => entries.filter((e) => e.step === step).at(-1);
  const stopped = run.phase !== "running" && run.phase !== "done";
  const toState = (e: Entry | undefined): StepState => {
    if (!e) return "waiting";
    if (e.state === "done") return "done";
    return e.state === "failed" || stopped ? "failed" : "running";
  };
  const listed = (last("cut")?.data?.["partitions"] ?? []) as [string, number][];
  const parts = listed.map(([id, rows]) => ({
    id,
    rows,
    state: toState(last(`copy:${id}`)),
    retried: entries.filter((e) => e.step === `copy:${id}` && e.state === "start").length > 1,
  }));
  const steps = (inPlace ? IN_PLACE : REBUILD).map(([key, title]): StepView => {
    if (key !== "copy") return { key, title, state: toState(last(key)), note: last(key)?.note ?? "" };
    const done = parts.filter((p) => p.state === "done");
    const rows = done.reduce((n, p) => n + p.rows, 0);
    const active = parts.find((p) => p.state === "failed" || p.state === "running");
    const state = parts.length > 0 && done.length === parts.length ? "done" : (active?.state ?? (done.length ? "running" : "waiting"));
    return { key, title, state, note: done.length ? `${nf.format(rows)} rows, ${done.length} of ${parts.length} partitions.` : "" };
  });
  return { steps, parts, inPlace };
}

export interface Lookup {
  column: string;
  read: number;
  of: number;
}

/** Rows read to find one value of the new first sort field, before and after. */
export function lookups(run: Run): { before: Lookup; after: Lookup } | null {
  const get = (step: string) =>
    run.journal.filter((e) => e.step === step && e.state === "done").at(-1)?.data?.["lookup"] as Lookup | null | undefined;
  const before = get("prepare");
  const after = get("clean");
  return before && after ? { before, after } : null;
}

export function longestHold(run: Run): number {
  return Math.max(0, ...run.journal.filter((e) => e.step.endsWith(":held")).map((e) => Number(e.data?.["ms"] ?? 0)));
}
