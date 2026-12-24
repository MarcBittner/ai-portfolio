import { runTrigger } from './apex';
import { runFlow } from './flow';
import { evaluate } from './formula';
import type { Component } from './org';
import type { Effect, Fields, Outcome, Save, Step } from './types';
import { get, keyOf, same, type Context } from './values';

type Orders = Record<string, Component[]>;

interface Run {
  record: Fields;
  errors: string[];
  blockers: string[];
  trace: Step[];
  reasons: string[];
}

const PHASES = {
  beforeFlow: 'Before-save flow',
  beforeTrigger: 'Before trigger',
  rules: 'Validation rule',
  afterTrigger: 'After trigger',
  afterFlow: 'After-save flow',
};

const SECOND = ' (second save)';

function applicable(org: Component[], save: Save, event: 'insert' | 'update'): Orders {
  const on = (c: Component) => c.object.toLowerCase() === save.object.toLowerCase();
  const triggers = (when: string) =>
    org.filter((c) => c.kind === 'trigger' && !c.unreadable && on(c) && c.trigger!.events.includes(`${when} ${event}`) && !c.off);
  const flows = (timing: string) =>
    org
      .filter((c) => c.kind === 'flow' && c.flow?.active && on(c) && c.flow.timing === timing && c.flow.events.includes(event))
      .sort((a, b) => (a.flow!.order ?? 1000) - (b.flow!.order ?? 1000) || a.name.localeCompare(b.name));
  return {
    beforeFlow: flows('before'),
    beforeTrigger: triggers('before'),
    rules: org.filter((c) => c.kind === 'rule' && !c.unreadable && on(c) && c.rule!.active).sort((a, b) => a.name.localeCompare(b.name)),
    afterTrigger: triggers('after'),
    afterFlow: flows('after'),
  };
}

/** One pass over the order of execution. An after-save update starts a second, shorter pass. */
function execute(org: Component[], save: Save, order: (phase: string, list: Component[]) => Component[]): Run {
  const before = save.before ? { ...save.before } : null;
  const record: Fields = { ...(save.before ?? {}) };
  for (const [field, value] of Object.entries(save.values)) record[keyOf(record, field)] = value;
  const run: Run = { record, errors: [], blockers: [], trace: [], reasons: [] };
  let updated = false;
  const ran = new Set<Component>();
  let stored: Fields | null = null;

  const step = (phase: string, c: Component, effects: Effect[]) => {
    run.trace.push({ phase, component: c.name, set: c.set, effects });
    for (const e of effects) {
      if (e.kind !== 'error') continue;
      run.errors.push(e.text!);
      run.blockers.push(c.name);
    }
  };
  const cannot = (phase: string, c: Component, why: string) => {
    run.trace.push({ phase, component: c.name, set: c.set, effects: [{ kind: 'note', text: `Not simulated: ${why}` }] });
    run.reasons.push(`${c.name}: ${why}`);
  };

  const pass = (event: 'insert' | 'update', prior: Fields | null, recursive: boolean) => {
    const parts = applicable(org, save, event);
    const ctx: Context = { record: run.record, before: prior, user: save.user };
    const suffix = recursive ? SECOND : '';
    const triggers = (phase: 'beforeTrigger' | 'afterTrigger') => {
      for (const c of order(phase, parts[phase])) {
        const label = PHASES[phase] + suffix;
        if (!c.trigger!.body) cannot(label, c, c.trigger!.problem);
        else step(label, c, runTrigger(c.trigger!, ctx, phase === 'beforeTrigger' ? 'before' : 'after'));
      }
    };
    const flows = (phase: 'beforeFlow' | 'afterFlow') => {
      for (const c of order(phase, parts[phase])) {
        // An after-save flow is not started again by its own update of the record.
        if (recursive && phase === 'afterFlow' && ran.has(c)) continue;
        const label = PHASES[phase] + suffix;
        if (c.flow!.problem) { cannot(label, c, c.flow!.problem); continue; }
        try {
          const out = runFlow(c.flow!, ctx);
          ran.add(c);
          if (recursive && out.updated && phase === 'afterFlow') run.reasons.push(`${c.name}: starts a third save, which this tool does not run`);
          updated ||= phase === 'afterFlow' && out.updated;
          step(label, c, out.effects);
        } catch (e) {
          cannot(label, c, (e as Error).message);
        }
      }
    };

    flows('beforeFlow');
    triggers('beforeTrigger');
    if (run.errors.length) return;
    for (const c of parts.rules) {
      const label = PHASES.rules + suffix;
      const rule = c.rule!;
      if (!rule.tree) { cannot(label, c, rule.problem); continue; }
      try {
        const fires = evaluate(rule.tree, ctx) === true;
        step(label, c, fires ? [{ kind: 'error', text: rule.message }] : []);
      } catch (e) {
        cannot(label, c, (e as Error).message);
      }
    }
    if (run.errors.length) return;
    triggers('afterTrigger');
    if (run.errors.length) return;
    stored = { ...run.record };
    flows('afterFlow');
  };

  const event = save.before ? 'update' : 'insert';
  pass(event, before, false);
  if (updated && !run.errors.length) pass('update', stored, true);
  return run;
}

function orderings<T>(list: T[]): T[][] {
  if (list.length < 2) return [list];
  // Every pair is still tried both ways round, but not every order.
  if (list.length > 4) return list.flatMap((_, i) => {
    const turned = [...list.slice(i), ...list.slice(0, i)];
    return [turned, [...turned].reverse()];
  });
  return list.flatMap((first, i) => orderings([...list.slice(0, i), ...list.slice(i + 1)]).map((rest) => [first, ...rest]));
}

/** Salesforce gives no order between two triggers. Two flows keep the trigger order they both state. */
const possible = (list: Component[]) =>
  list.every((a, i) => list.slice(i + 1).every((b) => a.flow?.order == null || b.flow?.order == null || a.flow.order <= b.flow.order));

const summary = (r: Run) =>
  JSON.stringify([r.errors.length > 0, Object.entries(r.record).map(([k, v]) => [k, String(v ?? '')]).sort()]);

export function simulate(org: Component[], save: Save): Outcome {
  const run = execute(org, save, (_, list) => list);

  const event = save.before ? 'update' : 'insert';
  const again = run.trace.some((s) => s.phase.endsWith(SECOND)) && event === 'insert';
  const first = applicable(org, save, event);
  const second = again ? applicable(org, save, 'update') : first;
  let orderMatters = false;
  for (const phase of ['beforeFlow', 'beforeTrigger', 'afterFlow']) {
    for (const parts of again ? [first, second] : [first]) {
      const changed = orderings(parts[phase]).filter(possible).find((list) =>
        summary(execute(org, save, (p, l) => (p === phase && l.length === list.length && l.every((c) => list.includes(c)) ? list : l))) !== summary(run));
      if (!changed) continue;
      orderMatters = true;
      run.reasons.push(`${changed.map((c) => c.name).join(' and ')} give different results depending on their order, and Salesforce does not promise one.`);
      break;
    }
  }

  const read = run.reasons.length;
  for (const c of org) {
    const touches = c.object === '' || c.object.toLowerCase() === save.object.toLowerCase();
    if (c.unreadable && touches && !['permset', 'class', 'field', 'permission'].includes(c.kind)) {
      run.reasons.push(`${c.path} could not be read: ${c.unreadable}`);
    }
  }

  const status = run.errors.length ? 'blocked' : 'saved';
  const overwrites: Outcome['overwrites'] = [];
  const writer = new Map<string, { component: string; value: unknown }>();
  for (const s of run.trace) {
    for (const e of s.effects) {
      if (e.kind !== 'set') continue;
      const last = writer.get(e.field!.toLowerCase());
      if (last && last.component !== s.component) {
        overwrites.push({ field: e.field!, from: e.from!, to: e.to!, first: last.component, second: s.component });
      }
      writer.set(e.field!.toLowerCase(), { component: s.component, value: e.to });
    }
  }
  const mismatches = status === 'saved' && save.expect.result === 'saved'
    ? Object.entries(save.expect.fields ?? {})
        .filter(([field, expected]) => !same(get(run.record, field), expected))
        .map(([field, expected]) => ({ field, expected, actual: get(run.record, field) }))
    : [];
  const wrong = status !== save.expect.result || mismatches.length > 0;
  // A refusal is certain only if nothing unread came before it: that could have changed the record.
  const refusedAt = run.trace.findIndex((s) => s.effects.some((e) => e.kind === 'error'));
  const unreadBefore = run.trace.slice(0, refusedAt).some((s) => s.effects.some((e) => e.kind === 'note'));
  const certainRefusal = status === 'blocked' && save.expect.result === 'saved' && !orderMatters && !unreadBefore && run.reasons.length === read;
  const verdict = run.reasons.length && !certainRefusal ? 'unknown' : wrong ? 'fail' : 'pass';
  return { saveId: save.id, verdict, status, ...run, mismatches, overwrites };
}
