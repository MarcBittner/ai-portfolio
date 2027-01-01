// One visitor's season: the plan, the requests and a record that is only ever added to.
// A field's value is the last write that still counts, so undo never copies an old plan back.
import { samplePlan } from './data';
import { applyChanges, harm, limitError, review, setProblem, show } from './rules';
import type { Change, Field, Item, Plan } from './types';

export type Role = 'merchandiser' | 'pricing';
export const ROLE_NAMES: Record<Role, string> = { merchandiser: 'Merchandiser', pricing: 'Pricing lead' };

export type Kind = 'proposed' | 'nothing' | 'question';

export interface Line {
  seq: number;
  who: string;
  kind: 'asked' | 'proposed' | 'said' | 'yes' | 'no' | 'edit' | 'undo' | 'restored';
  text: string;
}

export interface Request {
  id: number;
  text: string;
  kind: Kind;
  say: string;
  changes: Change[];
  answers: Record<number, 'yes' | 'no'>;
  undone: boolean;
}

interface Write {
  by: number | 'hand';
  item: number;
  field: Field;
  value: number | string;
}

export interface Session {
  plan: Plan;
  record: Line[];
  writes: Write[];
  current: Request | null;
  requests: number;
  undone: Set<number>;
}

export type Result = { ok: true; already?: boolean } | { ok: false; status: 403 | 409 | 422; error: string };

const RECORD_LIMIT = 400;
const no = (status: 403 | 409 | 422, error: string): Result => ({ ok: false, status, error });
const FIELD_NAMES: Record<Field, string> = { price: 'price', fabric: 'fabric', month: 'delivery month' };

export const newSession = (): Session => ({
  plan: samplePlan(),
  record: [],
  writes: [],
  current: null,
  requests: 0,
  undone: new Set(),
});

const note = (s: Session, who: string, kind: Line['kind'], text: string) =>
  s.record.push({ seq: s.record.length + 1, who, kind, text });

const full = (s: Session) =>
  s.record.length >= RECORD_LIMIT ? no(409, 'The record is full. Press Reset sample data to start again.') : null;

export const label = (i: Item) => `item ${i.n} (${i.name})`;

export const describe = (s: Session, c: Pick<Change, 'item' | 'field' | 'from' | 'to'>) =>
  `${label(s.plan[c.item - 1]!)}: ${FIELD_NAMES[c.field]} ${show(c.field, c.from)} to ${show(c.field, c.to)}`;

/** Moves the plan to new values, raising the version of each item that changed. */
function settle(s: Session, next: Plan) {
  s.plan = next.map((i, n) => {
    const old = s.plan[n]!;
    const changed = i.price !== old.price || i.fabric !== old.fabric || i.month !== old.month;
    return { ...i, version: old.version + (changed ? 1 : 0) };
  });
}

/** Puts the sample plan back for a new request. The record stays; earlier requests are closed. */
export function restore(s: Session) {
  settle(s, samplePlan());
  s.writes = [];
  s.current = null;
  note(s, 'App', 'restored', 'Put the sample plan back before a new request.');
}

export const isSample = (s: Session) =>
  s.plan.every((i, n) => {
    const o = samplePlan()[n]!;
    return i.price === o.price && i.fabric === o.fabric && i.month === o.month;
  });

export function ask(
  s: Session,
  input: { text: string; who: Role; changes: Omit<Change, 'id' | 'from'>[]; kind: Kind; say: string },
): Result {
  const stop = full(s);
  if (stop) return stop;
  const changes = input.changes.map((c, i) => ({ ...c, id: i + 1, from: s.plan[c.item - 1]![c.field] }));
  s.current = { id: ++s.requests, text: input.text, kind: input.kind, say: input.say, changes, answers: {}, undone: false };
  note(s, ROLE_NAMES[input.who], 'asked', input.text);
  if (changes.length)
    note(s, 'Assistant', 'proposed', `Proposed ${changes.length}: ${changes.map((c) => describe(s, c)).join('; ')}.`);
  else note(s, 'Assistant', 'said', `Changed nothing. ${input.say}`);
  return { ok: true };
}

export function decide(
  s: Session,
  input: { change: number; answer: 'yes' | 'no'; role: Role; versions: Record<number, number>; request?: number },
): Result {
  const req = s.current;
  if (!req || (input.request !== undefined && input.request !== req.id))
    return no(409, 'That request is no longer open. Look at the changes now on the page.');
  const change = req.changes.find((c) => c.id === input.change);
  if (!change) return no(422, 'There is no such change.');
  if (req.undone) return no(409, 'This request was undone.');
  const given = req.answers[change.id];
  if (given) return given === input.answer ? { ok: true, already: true } : no(409, `You already said ${given} to this change.`);
  const stop = full(s);
  if (stop) return stop;

  const state = review(s.plan, req.changes, req.answers).get(change.id)!;
  const set =
    input.answer === 'yes' && state.state === 'needs'
      ? [change, ...req.changes.filter((c) => state.with.includes(c.id))]
      : [change];
  if (input.role === 'pricing' && set.some((c) => c.field !== 'price'))
    return no(403, 'The pricing lead may say yes to prices only. This needs the merchandiser.');
  if (set.some((c) => input.versions?.[c.item] !== s.plan[c.item - 1]!.version))
    return no(409, 'The item changed after you looked at it. Read it again, then answer.');

  if (input.answer === 'no') {
    req.answers[change.id] = 'no';
    note(s, ROLE_NAMES[input.role], 'no', `Said no to ${describe(s, change)}.`);
    return { ok: true };
  }
  if (state.state === 'blocked') return no(409, state.why);
  const problem = setProblem(s.plan, set);
  if (problem) return no(409, problem);

  const text = `Said yes to ${set.map((c) => describe(s, c)).join(' and ')}.`;
  for (const c of set) {
    req.answers[c.id] = 'yes';
    s.writes.push({ by: req.id, item: c.item, field: c.field, value: c.to });
  }
  settle(s, applyChanges(s.plan, set));
  note(s, ROLE_NAMES[input.role], 'yes', text);
  return { ok: true };
}

export function edit(
  s: Session,
  input: { item: number; field: Field; value: number | string; role: Role; version: number },
): Result {
  const stop = full(s);
  if (stop) return stop;
  const it = s.plan.find((i) => i.n === input.item);
  if (!it || !(input.field in FIELD_NAMES)) return no(422, 'There is no such item or field.');
  if (input.role === 'pricing' && input.field !== 'price') return no(403, 'The pricing lead may change prices only.');
  if (input.version !== it.version) return no(409, 'The item changed after you looked at it. Read it again.');
  const limit = limitError(s.plan, input.item, input.field, input.value);
  if (limit) return no(409, limit);
  if (it[input.field] === input.value) return { ok: true, already: true };
  const c = { item: input.item, field: input.field, from: it[input.field], to: input.value };
  note(s, ROLE_NAMES[input.role], 'edit', `Changed by hand, ${describe(s, c)}.`);
  s.writes.push({ by: 'hand', item: c.item, field: c.field, value: c.to });
  settle(s, applyChanges(s.plan, [c]));
  return { ok: true };
}

export interface UndoPreview {
  back: Pick<Change, 'item' | 'field' | 'from' | 'to'>[];
  kept: string[];
  /** Why the request cannot go back, or null. */
  blocked: string | null;
}

export function previewUndo(s: Session, request: number): UndoPreview {
  const counts = (w: Write) => w.by === 'hand' || !s.undone.has(w.by);
  const live = s.writes.filter(counts);
  const back: UndoPreview['back'] = [];
  const kept: string[] = [];
  const seen = new Set<string>();
  const base = samplePlan();
  for (const mine of live.filter((w) => w.by === request)) {
    const key = `${mine.item}.${mine.field}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const same = live.filter((w) => w.item === mine.item && w.field === mine.field);
    const last = same[same.length - 1]!;
    const it = s.plan[mine.item - 1]!;
    if (last.by !== request) {
      const how = last.by === 'hand' ? 'by hand' : 'by a later request';
      kept.push(`${label(it)} keeps its ${FIELD_NAMES[mine.field]} of ${show(mine.field, it[mine.field])}: set ${how} since.`);
      continue;
    }
    const earlier = same.filter((w) => w.by !== request).pop();
    const to = earlier ? earlier.value : base[mine.item - 1]![mine.field];
    if (to !== it[mine.field]) back.push({ item: mine.item, field: mine.field, from: it[mine.field], to });
  }
  const problem = harm(s.plan, applyChanges(s.plan, back));
  return { back, kept, blocked: problem ? `Going back is not possible now. ${problem}` : null };
}

export function undo(s: Session, input: { request: number; role: Role }): Result {
  const stop = full(s);
  if (stop) return stop;
  const req = input.request;
  if (s.undone.has(req)) return no(409, 'This request was already undone.');
  if (!s.writes.some((w) => w.by === req)) return no(409, 'Nothing from this request is in the plan.');
  const p = previewUndo(s, req);
  if (input.role === 'pricing' && p.back.some((c) => c.field !== 'price'))
    return no(403, 'The pricing lead may move prices only, and this undo moves more.');
  if (p.blocked) return no(409, p.blocked);
  const text = [
    p.back.length ? `Undid the request: ${p.back.map((c) => describe(s, c)).join('; ')}.` : 'Undid the request; no value had to move.',
    ...p.kept.map((k) => `Kept: ${k}`),
  ].join(' ');
  s.undone.add(req);
  if (s.current?.id === req) s.current.undone = true;
  settle(s, applyChanges(s.plan, p.back));
  note(s, ROLE_NAMES[input.role], 'undo', text);
  return { ok: true };
}

