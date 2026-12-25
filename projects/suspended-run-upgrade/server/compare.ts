import { type Definition, type Step, oldId } from "./definition.js";
import { type Dict, type Json, Missing, canonical, fill, lookUp, refs, same } from "./resolve.js";
import { dateOf } from "./tools.js";

export type Entry = {
  step: string;
  kind: Step["kind"];
  state: "done" | "skipped";
  input: Json;
  output: Dict;
  tokens: number;
  by: string;
  at: string;
};
/** What one yes stands for: the card the person saw and every outside action it lets through. */
export type Covers = { to: string; show: Dict; releases: { step: string; tool: string; input: Dict }[]; later?: Dict };
export type Sleeper = { waiting: string; input: Dict; journal: Entry[]; asked: Covers | null };
export type Fate = "kept" | "again" | "new" | "do" | "skipped" | "clash" | "back" | "asleep" | "ahead";
export type Change = { what: string; from: string | null; to: string | null };
export type Outcome = {
  verdict: "moves" | "ask" | "stays";
  reason: string;
  marks: { step: string; fate: Fate }[];
  changes: Change[];
  journal: Entry[];
  effects: { step: string; tool: string; input: Dict }[];
  waiting: string;
  until: string | null;
  asks: Covers | null;
  modelCalls: number;
};
export type Call = (step: Step, input: Dict) => Promise<{ output: Dict; tokens: number; by: string }>;

export const outputs = (input: Dict, journal: Entry[]): Dict => ({
  input,
  ...Object.fromEntries(journal.filter((e) => e.state === "done").map((e) => [e.step, e.output])),
});

export function applies(step: Step, known: Dict): boolean {
  if (!step.when) return true;
  const value = fill(step.when.value, known);
  return step.when.over !== undefined ? Number(value) > step.when.over : same(value, step.when.is);
}

export const inputOf = (step: Step, known: Dict): Json =>
  step.kind === "wait" ? { until: fill(step.until!, known) } : step.kind === "model" ? { model: step.model!, task: step.task!, returns: step.returns!, ...fill(step.with, known) } : fill(step.with, known);

export function coversOf(def: Definition, at: number, known: Dict): Covers {
  const step = def.steps[at];
  const later: Dict = {};
  // A value nobody knows yet is replaced by the way it will be worked out, so a change there counts too.
  const open = (path: string): string => {
    const head = path.split(".")[0];
    if (!(head in later)) {
      later[head] = null;
      const s = def.steps.find((x) => x.id === head);
      later[head] = s ? { how: s.model ? `${s.model}: ${s.task}` : (s.tool ?? s.to ?? s.until!), with: fill(s.with, known, open) } : "missing";
    }
    return `{{${path}}}`;
  };
  const show = fill(step.show!, known, open);
  const releases: Covers["releases"] = [];
  for (const s of def.steps.slice(at + 1)) {
    const undecided = !!s.when && refs(s.when.value).some((r) => lookUp(r, known) === undefined);
    if (s.when && !undecided && !applies(s, known)) continue;
    if (s.kind === "approval" && !undecided) break;
    if (s.kind === "effect") releases.push({ step: s.id, tool: s.tool!, input: fill(s.with, known, open) });
  }
  return { to: step.to!, show, releases, ...(Object.keys(later).length && { later }) };
}

const action = (r: Covers["releases"][number]) => canonical([r.tool, r.input]);

/** A yes holds for the same card and the same approver, and for the same actions or fewer. */
export const holds = (given: Covers, now: Covers) =>
  given.to === now.to &&
  same(given.show, now.show) &&
  now.releases.every((r) => given.releases.some((g) => action(g) === action(r))) &&
  Object.entries(now.later ?? {}).every(([k, v]) => same(given.later?.[k], v));

const dayOf = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const text = (v: Json | undefined) => (v === undefined ? null : typeof v === "string" ? v : typeof v === "number" ? String(v) : canonical(v));

function differences(from: Dict, to: Dict): Change[] {
  return [...new Set([...Object.keys(from), ...Object.keys(to)])]
    .filter((k) => !same(from[k], to[k]))
    .map((k) => ({ what: k, from: text(from[k]), to: text(to[k]) }));
}

function coverChanges(from: Covers, to: Covers): Change[] {
  const found = differences({ "asked of": from.to, ...from.show }, { "asked of": to.to, ...to.show });
  if (found.length) return found;
  const added = to.releases.filter((r) => !from.releases.some((f) => action(f) === action(r)));
  return added.flatMap((r) => {
    const before = from.releases.find((f) => f.tool === r.tool);
    return before ? differences(before.input, r.input).map((c) => ({ ...c, what: `${r.tool} ${c.what}` })) : [{ what: r.tool, from: null, to: Object.values(r.input).map(text).join(", ") }];
  });
}

/**
 * Replays the journal of a sleeping run against the next version, without touching anything outside.
 * Reading steps and the model may be called; an action outside is only ever listed.
 */
export async function compare(old: Definition, next: Definition, run: Sleeper, call: Call, now: string): Promise<Outcome> {
  const v = `Version ${next.version}`;
  const past = new Map(run.journal.map((e) => [e.step, e]));
  const marks: Outcome["marks"] = [];
  const journal: Entry[] = [];
  const effects: Outcome["effects"] = [];
  const known: Dict = { input: run.input };
  let modelCalls = 0;

  const rest = (from: number, fate: Fate) => {
    marks.push({ step: next.steps[from].id, fate });
    for (const s of next.steps.slice(from + 1)) marks.push({ step: s.id, fate: acted(past.get(oldId(s))) ? "kept" : "ahead" });
  };
  const stays = (reason: string, at: number | null, changes: Change[] = []): Outcome => {
    if (at !== null) rest(at, "clash");
    return { verdict: "stays", reason, marks, changes, journal: [], effects: [], waiting: run.waiting, until: null, asks: null, modelCalls };
  };
  const acted = (e?: Entry) => e?.kind === "effect" && e.state === "done";
  const actedLater = (i: number) => next.steps.slice(i + 1).find((s) => acted(past.get(oldId(s))));

  const gone = run.journal.find((e) => acted(e) && !next.steps.some((s) => oldId(s) === e.step) && !next.dropped.includes(e.step));
  const sleepsAt = next.steps.findIndex((s) => oldId(s) === run.waiting);
  const behind = new Set(old.steps.slice(old.steps.findIndex((s) => s.id === run.waiting) + 1).map((s) => s.id));

  let answer: Outcome | null = null;
  const sleep = (i: number, o: Pick<Outcome, "verdict" | "reason"> & Partial<Outcome>, fate: Fate = "asleep") => {
    rest(i, fate);
    answer = { marks, changes: [], journal, effects, waiting: next.steps[i].id, until: null, asks: null, modelCalls, ...o };
  };

  if (gone) {
    next.steps.forEach((s) => marks.push({ step: s.id, fate: past.has(oldId(s)) ? "kept" : "ahead" }));
    return stays(`${gone.step} is done, and ${v.toLowerCase()} no longer has that step.`, null);
  }

  for (let i = 0; i < next.steps.length && !answer; i++) {
    const step = next.steps[i];
    const before = past.get(oldId(step));
    const add = (fate: Fate, e: Omit<Entry, "step" | "kind">) => {
      journal.push({ ...e, step: step.id, kind: step.kind });
      if (e.state === "done") known[step.id] = e.output;
      marks.push({ step: step.id, fate });
    };
    const skip = () => add("skipped", { state: "skipped", input: null, output: {}, tokens: 0, by: "", at: now });
    try {
      if (!applies(step, known)) {
        if (acted(before)) return stays(`${step.id} is done, and ${v.toLowerCase()} would leave it out.`, i);
        skip();
        continue;
      }
      if (step.kind === "read" || step.kind === "model") {
        const input = inputOf(step, known);
        const sameStep = before?.state === "done" && before.kind === step.kind && (step.kind === "model" || old.steps.find((s) => s.id === before.step)?.tool === step.tool);
        if (sameStep && same(before.input, input)) {
          add("kept", before);
          continue;
        }
        if (step.kind === "model") modelCalls++;
        const got = await call(step, input as Dict);
        add(before ? "again" : "new", { state: "done", input, output: got.output, tokens: got.tokens, by: got.by, at: now });
      } else if (step.kind === "effect") {
        const input = inputOf(step, known) as Dict;
        if (acted(before)) {
          const tool = old.steps.find((s) => s.id === before!.step)?.tool;
          if ((tool === step.tool && same(before!.input, input)) || step.ifDone) {
            add("kept", before!);
            continue;
          }
          const changes = tool === step.tool ? differences(before!.input as Dict, input) : [{ what: "tool", from: tool ?? null, to: step.tool! }];
          return stays(`${step.id} is done and cannot be done again another way.`, i, changes);
        }
        const later = actedLater(i);
        if (later) {
          if (step.ifMissed) skip();
          else return stays(`${v} has ${step.id} before ${later.id}, but ${later.id} is already done.`, i);
          continue;
        }
        if (sleepsAt < i || behind.has(oldId(step))) return stays(`${v} would run ${step.id} during the move, before the run has woken up.`, i);
        effects.push({ step: step.id, tool: step.tool!, input });
        add("do", { state: "done", input, output: {}, tokens: 0, by: "", at: now });
      } else if (step.kind === "approval") {
        const covers = coversOf(next, i, known);
        const later = actedLater(i);
        if (before?.state === "done") {
          const given = before.input as Covers;
          const open = covers.releases.filter((x) => !acted(past.get(oldId(next.steps.find((s) => s.id === x.step)!))));
          if (holds(given, covers)) add("kept", { ...before, input: covers });
          else if (later && holds(given, { ...covers, to: given.to, show: given.show, releases: open })) add("kept", before);
          else if (later) return stays(`${later.id} was done on this yes, and ${v.toLowerCase()} changes what else the yes lets through.`, i, coverChanges(given, { ...covers, releases: open }));
          else sleep(i, { verdict: "ask", reason: `The yes was for something other than what ${v.toLowerCase()} would do.`, changes: coverChanges(given, covers), asks: covers }, "back");
        } else if (later) {
          if (step.ifMissed) skip();
          else return stays(`${v} asks ${step.to} before ${later.id}, but ${later.id} is already done.`, i);
        } else if (oldId(step) === run.waiting && run.asked) {
          if (holds(run.asked, covers)) sleep(i, { verdict: "moves", reason: "The open question stays the same.", asks: covers });
          else sleep(i, { verdict: "ask", reason: `The open question shows something other than what ${v.toLowerCase()} would do.`, changes: coverChanges(run.asked, covers), asks: covers }, "back");
        } else sleep(i, { verdict: "ask", reason: `${v} asks ${step.to} first.`, changes: [], asks: covers }, "new");
      } else {
        const input = inputOf(step, known) as Dict;
        const until = dateOf(input.until);
        if ((before && same(before.input, input)) || actedLater(i)) add("kept", before ?? { state: "done", input, output: {}, tokens: 0, by: "", at: now });
        else if (until <= now && oldId(step) !== run.waiting) add("kept", { state: "done", input, output: {}, tokens: 0, by: "", at: now });
        else sleep(i, { verdict: "moves", reason: until <= now ? "Its date is over, so it wakes up after the move." : `Sleeps until ${dayOf(until)}.`, until });
      }
    } catch (e) {
      if (e instanceof Missing) return stays(`${step.id} needs ${e.path}, and this run was started without it.`, i);
      return stays(`${step.id} does not work for this run. ${(e as Error).message}`, i);
    }
  }
  return answer ?? stays(`${v} has no place where this run could go on sleeping.`, null);
}
