import { giveAnswer, type Answers } from "./answers";
import { LOAD_COLUMNS, loadFile } from "./load";
import { makePlan } from "./plan";
import { CAUSE, DEFAULT_POLICY, WORKS_HERE } from "./policy";
import { readAll } from "./read";
import { buildRoster, validInput } from "./roster";
import { SAMPLE, WEDNESDAY } from "./sample";
import type { Data, FileKey, Hold, Kind, Plan, Policy, Roster, Texts } from "./types";

export interface State {
  texts: Texts;
  policy: Policy;
  answers: Answers;
  holds: Record<string, Hold>;
  /** The file that was replaced last, to show what a new export changed. */
  before?: { file: FileKey; text: string };
  lastFile?: Record<string, string>;
}
export interface Arrival { file: FileKey; added: string[]; changed: string[]; removed: string[]; reopened: string[]; kept: number }
export interface Desk {
  state: State; data: Data; roster: Roster; plan: Plan; arrival?: Arrival; fileChanges: string[];
  causes: { kind: Kind; people: number; minutes: number; atRisk: number }[];
}

export const fresh = (): State => ({ texts: { ...SAMPLE }, policy: structuredClone(DEFAULT_POLICY), answers: {}, holds: {} });
export const isSample = (s: State) => s.texts.payroll === SAMPLE.payroll && s.texts.sheet === SAMPLE.sheet;

export function compute(state: State): Desk {
  const { data, errors } = readAll(state.texts);
  if (!data) throw new Error(errors.join(" "));
  const roster = buildRoster(data, state.policy, state.answers, state.holds);
  const plan = makePlan(data, roster, state.policy, state.answers, state.holds);
  const desk: Desk = { state, data, roster, plan, arrival: arrivalOf(state, data, roster), fileChanges: [], causes: causesOf(roster) };
  if (state.lastFile) {
    const now = loadFile(desk, state.policy), was = state.lastFile;
    const name = (k: string) => k.slice(k.indexOf(" ") + 1);
    const divisionIn = (row: string) => row.split("|")[LOAD_COLUMNS.indexOf("division")];
    const gone = [...new Set(Object.values(was).map(divisionIn))].filter((d) => !now.divisions.includes(d));
    const still = Object.keys(was).filter((k) => !gone.includes(divisionIn(was[k])));
    desk.fileChanges = [
      ...gone.map((d) => {
        const who = roster.questions.filter((q) => q.divisions.includes(d)).map((q) => q.who);
        return `${d} is in it and is not ready any more${who.length ? `, because of ${who.join(", ")}` : ""}`;
      }),
      ...still.filter((k) => !(k in now.fingerprint)).map((k) => `${name(k)} is in it and should not load`),
      ...still.filter((k) => k in now.fingerprint && was[k] !== now.fingerprint[k]).map((k) => `${name(k)} has changed`),
      ...Object.keys(now.fingerprint).filter((k) => !(k in was) && still.some((o) => divisionIn(was[o]) === divisionIn(now.fingerprint[k]))).map((k) => `${name(k)} is missing from it`),
    ];
  }
  return desk;
}

function arrivalOf(state: State, data: Data, roster: Roster): Arrival | undefined {
  if (!state.before) return undefined;
  const { file, text } = state.before;
  if (file === "divisions") return undefined;
  const old = readAll({ ...state.texts, [file]: text }).data;
  if (!old) return undefined;
  const rows = (d: Data) => new Map(d.recs.filter((r) => r.src === file).map((r) => [r.id, { name: `${r.name.given} ${r.name.surname}`.trim(), body: JSON.stringify({ ...r, line: 0, no: file === "sheet" ? "" : r.no }) }]));
  const was = rows(old), now = rows(data);
  const reopened = roster.questions.filter((q) => q.reopened).map((q) => q.who);
  return {
    file, added: [...now].filter(([k]) => !was.has(k)).map(([, v]) => v.name), removed: [...was].filter(([k]) => !now.has(k)).map(([, v]) => v.name),
    changed: [...now].filter(([k, v]) => was.has(k) && was.get(k)!.body !== v.body).map(([, v]) => v.name), reopened, kept: Object.keys(state.answers).length - reopened.length - roster.unused.length,
  };
}

function causesOf(roster: Roster) {
  const by = new Map<Kind, { kind: Kind; people: number; minutes: number; atRisk: number }>();
  for (const q of roster.questions) {
    const c = by.get(q.kind) ?? { kind: q.kind, people: 0, minutes: 0, atRisk: 0 };
    c.people++; c.minutes += q.minutes; c.atRisk += q.atRisk;
    by.set(q.kind, c);
  }
  return [...by.values()].filter((c) => CAUSE[c.kind]).sort((a, b) => b.atRisk - a.atRisk || b.minutes - a.minutes);
}

export function answer(state: State, key: string, choice: string, value?: string): State {
  const q = compute(state).roster.questions.find((x) => x.key === key);
  if (!q) throw new Error("This question is already closed.");
  if (choice === "own" && !(q.input && validInput(q.input.kind, value ?? ""))) throw new Error(q.input?.kind === "date" ? "Give a full date." : "Give a yearly amount in dollars, digits only.");
  return { ...state, answers: giveAnswer(state.answers, q, choice, value) };
}
export function takeBack(state: State, key: string): State {
  const { [key]: _, ...answers } = state.answers;
  return { ...state, answers };
}
export function hold(state: State, personKey: string): State {
  const { roster, plan } = compute(state);
  const p = roster.people.find((x) => x.key === personKey);
  const d = plan.divisions.find((x) => x.id === p?.division);
  if (!p || !d) throw new Error("Give this person a division first.");
  if (p.held) return state;
  if (p.open.some((k) => WORKS_HERE.has(k.split("|")[0]))) throw new Error(`First ask whether ${p.name} does still work here.`);
  if (d.held + 1 > d.holdLimit) throw new Error(`${d.id} may hold out ${d.holdLimit} of ${d.size} people, and ${d.held} ${d.held === 1 ? "is" : "are"} held already.`);
  return { ...state, holds: { ...state.holds, [p.key]: { id: p.key, who: p.name, division: d.id, minutes: state.policy.holdMinutes } } };
}
export function putBack(state: State, id: string): State {
  const { [id]: _, ...holds } = state.holds;
  return { ...state, holds };
}
export function replaceFile(state: State, file: FileKey, text: string): State {
  const texts = { ...state.texts, [file]: text };
  const { errors } = readAll(texts);
  if (errors.length) throw new Error(errors.join(" "));
  return { ...state, texts, before: { file, text: state.texts[file] } };
}
export function bringWednesday(state: State): State {
  return { ...replaceFile(state, "payroll", WEDNESDAY.payroll), policy: { ...state.policy, asOf: WEDNESDAY.asOf } };
}
export const hadWednesday = (state: State) => state.texts.payroll === WEDNESDAY.payroll;
