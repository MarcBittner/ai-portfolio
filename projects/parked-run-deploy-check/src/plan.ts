import { holds, lookup, MissingValue, money, refs, same, stepInput, type Context, type Definition, type Step } from './definition';
import { TOOLS, type Fields } from './tools';

export interface Entry {
  step: string;
  kind: Step['kind'];
  tool?: string;
  effect: 'read' | 'write';
  input: Fields;
  output: Fields;
  cost: number;
}
export interface ParkedRun {
  id: string;
  event: Fields;
  journal: Entry[];
  /** The question the run waits on, as it was put to the approver. */
  parked: { step: string; input: Fields };
}
export type Verdict = 'moves' | 'asks_again' | 'stays';
export interface Change { step: string; field: string; was: string; now: string }
export interface Plan {
  run: string;
  verdict: Verdict;
  reasons: string[];
  changes: Change[];
  /** First step that has to run (again) before the person is asked. */
  backTo?: string;
  /** Finished steps whose results no longer count. Never a write. */
  drop: string[];
  rerunCost: number;
}
export interface Tally { repeated: number; repeatedUsd: number; unapproved: number; skipped: number; asked: number; old: number }

export const show = (tool: string | undefined, field: string, v: unknown) =>
  v === undefined ? 'nothing' : tool && TOOLS[tool]?.money === field ? money(v) : typeof v === 'object' ? JSON.stringify(v) : String(v);

function diff(step: string, tool: string | undefined, was: Fields, now: Fields): Change[] {
  return [...new Set([...Object.keys(was), ...Object.keys(now)])]
    .filter((k) => !same(was[k], now[k]))
    .map((field) => ({ step, field, was: show(tool, field, was[field]), now: show(tool, field, now[field]) }));
}

function questionDiff(was: Fields, now: Fields): Change[] {
  const a = was.action as { step: string; tool: string; input: Fields };
  const b = now.action as typeof a;
  const out = diff(b.step, b.tool, a.input, b.input);
  if (a.tool !== b.tool) out.unshift({ step: b.step, field: 'tool', was: a.tool, now: b.tool });
  if (was.ask !== now.ask) out.unshift({ step: b.step, field: 'who is asked', was: String(was.ask), now: String(now.ask) });
  return out;
}

function changesOf(step: Step, was: Fields, now: Fields): Change[] {
  if (step.kind === 'approval') return questionDiff(was, now);
  if (step.kind === 'tool') return diff(step.id, step.tool, was, now);
  const inputs = diff(step.id, undefined, was.with as Fields, now.with as Fields);
  return inputs.length ? inputs : diff(step.id, undefined, { ...was, with: 0 }, { ...now, with: 0 });
}

const text = (c: Change) => `${c.field} was ${c.was} and would be ${c.now}`;

/**
 * Replays what a parked run has done against a new definition.
 * A finished write is never undone or repeated, so any doubt about one keeps the run on its old version.
 */
export function planRun(run: ParkedRun, to: Definition): Plan {
  const done = new Map(run.journal.map((e) => [e.step, e]));
  const recorded: Context = { event: run.event, ...Object.fromEntries(run.journal.map((e) => [e.step, e.output])) };
  const stays: string[] = [];
  const again: string[] = [];
  const changes: Change[] = [];
  const kept = new Set<string>();
  let backTo: string | undefined;
  const back = (id: string, why: string) => { backTo ??= id; again.push(why); };
  const result = (verdict: Verdict, reasons: string[]): Plan => {
    const drop = verdict === 'stays' ? [] : run.journal.filter((e) => !kept.has(e.step)).map((e) => e.step);
    return {
      run: run.id, verdict, reasons, changes, drop,
      backTo: verdict === 'asks_again' ? backTo : undefined,
      rerunCost: verdict === 'asks_again' ? run.journal.filter((e) => drop.includes(e.step)).reduce((n, e) => n + e.cost, 0) : 0,
    };
  };

  const at = to.steps.findIndex((s) => s.id === run.parked.step && s.kind === 'approval');
  if (at < 0) return result('stays', [`The new version has no question ${run.parked.step}. The run would go on without the answer it waits for.`]);

  for (const step of to.steps) {
    for (const path of refs(step)) {
      if (!path.startsWith('event.')) continue;
      try { lookup(path, { event: run.event }); } catch { stays.push(`${step.id} needs ${path}, and the event that started this run does not have it.`); }
    }
  }
  if (stays.length) return result('stays', stays);

  for (const step of to.steps.slice(0, at)) {
    const e = done.get(step.id);
    const write = e?.effect === 'write';
    let runs: boolean, input: Fields | undefined;
    try {
      runs = holds(step.if, recorded);
      input = runs ? stepInput(to, step, recorded) : undefined;
    } catch (err) {
      if (!(err instanceof MissingValue)) throw err;
      // The value comes from a step this run has not done yet, so that step already sent the run back.
      if (write) stays.push(`${step.id} is already done, and the new version decides it from ${err.path}, which this run does not have.`);
      else back(step.id, `${step.id} needs ${err.path} first.`);
      continue;
    }
    if (!runs) {
      if (write) stays.push(`${step.id} is already done, and the new version would skip it.`);
      continue;
    }
    if (!e) { back(step.id, `The new version runs ${step.id} before this question. It has not run here.`); continue; }
    const altered = e.kind !== step.kind || e.tool !== step.tool || !same(e.input, input);
    const what = altered && e.kind === step.kind ? changesOf(step, e.input, input!) : [];
    changes.push(...what);
    const detail = what.length ? what.map(text).join('; ') : 'it is another kind of step';
    if (write) {
      if (altered) stays.push(`${step.id} is already done and cannot be taken back: ${detail}.`);
      else if (backTo) stays.push(`${step.id} is already done, and the new version puts ${backTo} before it.`);
      else kept.add(step.id);
    } else if (altered) {
      back(step.id, step.kind === 'approval' ? `The answer to ${step.id} was given for something else: ${detail}.` : `${step.id} would come out differently: ${detail}.`);
    } else if (!backTo) kept.add(step.id);
  }
  for (const e of run.journal) {
    if (e.effect !== 'write' || to.steps.slice(0, at).some((s) => s.id === e.step)) continue;
    stays.push(to.steps.some((s) => s.id === e.step)
      ? `${e.step} is already done, and the new version does it only after this question.`
      : `${e.step} is already done, and the new version does not have it.`);
  }

  const question = to.steps[at];
  try {
    if (!holds(question.if, recorded)) {
      stays.push(`The new version would not ask ${question.id} here. The run would go on without the answer it waits for.`);
    } else {
      const now = stepInput(to, question, recorded);
      if (!same(run.parked.input, now)) {
        const what = questionDiff(run.parked.input, now);
        changes.push(...what);
        backTo ??= question.id;
        again.unshift(`The question itself changes: ${what.map(text).join('; ')}.`);
      }
    }
  } catch (err) {
    if (!(err instanceof MissingValue)) throw err;
    back(question.id, `${question.id} needs ${err.path} first.`);
  }
  const unique = changes.filter((c, i) => changes.findIndex((d) => same(c, d)) === i);
  changes.splice(0, changes.length, ...unique);

  if (stays.length) return result('stays', stays);
  if (backTo) return result('asks_again', again);
  return result('moves', [run.journal.length ? 'What it did and what it asks are the same in the new version.' : 'Nothing has run yet.']);
}

/** The usual ways to ship a workflow change while runs wait, applied to the same runs. */
export function compareOptions(runs: ParkedRun[], to: Definition, plans = runs.map((r) => planRun(r, to))) {
  const zero = (): Tally => ({ repeated: 0, repeatedUsd: 0, unapproved: 0, skipped: 0, asked: 0, old: 0 });
  const restart = zero(), carryOn = zero(), leave = zero(), check = zero();
  restart.asked = runs.length;
  leave.old = runs.length;
  check.asked = plans.filter((p) => p.verdict === 'asks_again').length;
  check.old = plans.filter((p) => p.verdict === 'stays').length;
  for (const run of runs) {
    const recorded: Context = { event: run.event, ...Object.fromEntries(run.journal.map((e) => [e.step, e.output])) };
    const attempt = <T>(f: () => T): T | undefined => { try { return f(); } catch (e) { if (e instanceof MissingValue) return undefined; throw e; } };
    const at = to.steps.findIndex((s) => s.id === run.parked.step);
    to.steps.forEach((step, i) => {
      if (!attempt(() => holds(step.if, recorded))) return;
      const e = run.journal.find((x) => x.step === step.id);
      if (e?.effect === 'write') {
        restart.repeated += 1;
        const m = TOOLS[step.tool ?? '']?.money;
        if (m) restart.repeatedUsd += Number(attempt(() => stepInput(to, step, recorded))?.[m] ?? 0);
      }
      if (i < at && !e) carryOn.skipped += 1;
    });
    const asked = run.parked.input.action as { step: string; tool: string; input: Fields };
    const target = to.steps.find((s) => s.id === asked.step);
    const now = target && attempt(() => ({ tool: target.tool, input: stepInput(to, target, recorded) }));
    if (now && !same(now, { tool: asked.tool, input: asked.input })) carryOn.unapproved += 1;
  }
  return { restart, carryOn, leave, check };
}
