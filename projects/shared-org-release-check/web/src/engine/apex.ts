import { tokenize, type Token } from './tokens';
import type { Effect, Value } from './types';
import { get, isBlank, keyOf, same, type Context } from './values';

/**
 * Runs the small part of Apex that a simple record trigger uses. Anything else is refused by
 * name, so a save that depends on it is never reported as good.
 */
export class Unsupported extends Error {}

type Expr =
  | { kind: 'lit'; value: Value }
  | { kind: 'field'; field: string; old: boolean }
  | { kind: 'context'; name: string }
  | { kind: 'blank'; arg: Expr; negate: boolean }
  | { kind: 'not'; arg: Expr }
  | { kind: 'op'; op: string; left: Expr; right: Expr };

type Statement =
  | { kind: 'if'; cond: Expr; then: Statement[]; otherwise: Statement[] }
  | { kind: 'set'; field: string; value: Expr }
  | { kind: 'error'; message: Expr };

export interface Trigger {
  name: string;
  object: string;
  events: string[];
  /** Null when the body uses something this tool cannot run. */
  body: Statement[] | null;
  problem: string;
}

const PRECEDENCE: Record<string, number> = { '||': 1, '&&': 2, '==': 3, '!=': 3, '<>': 3, '<': 4, '>': 4, '<=': 4, '>=': 4 };

function reader(tokens: Token[]) {
  let at = 0;
  return {
    peek: (ahead = 0) => tokens[at + ahead],
    take(text?: string): Token {
      const t = tokens[at++];
      if (!t || (text && t.text.toLowerCase() !== text.toLowerCase())) {
        throw new Unsupported(`line ${t?.line ?? '?'}: expected "${text}", found "${t?.text ?? 'the end'}"`);
      }
      return t;
    },
    is: (text: string, ahead = 0) => tokens[at + ahead]?.text.toLowerCase() === text.toLowerCase(),
    done: () => at >= tokens.length,
  };
}

export function parseTrigger(source: string): Trigger {
  const r = reader(tokenize(source));
  r.take('trigger');
  const name = r.take().text;
  r.take('on');
  const object = r.take().text;
  r.take('(');
  const events: string[] = [];
  while (!r.done() && !r.is(')')) {
    events.push(`${r.take().text} ${r.take().text}`.toLowerCase());
    if (r.is(',')) r.take();
  }
  r.take(')');
  try {
    return { name, object, events, body: body(r), problem: '' };
  } catch (e) {
    if (!(e instanceof Unsupported)) throw e;
    return { name, object, events, body: null, problem: e.message };
  }
}

function body(r: ReturnType<typeof reader>): Statement[] {
  let variable = '';

  const fail = (what: string): never => {
    const t = r.peek();
    throw new Unsupported(`line ${t?.line ?? '?'}: ${what}`);
  };

  function primary(): Expr {
    const t = r.take();
    if (t.type === 'string') return { kind: 'lit', value: t.text };
    if (t.type === 'number') return { kind: 'lit', value: Number(t.text) };
    if (t.text === '!') return { kind: 'not', arg: primary() };
    if (t.text === '(') {
      const inner = expression(0);
      r.take(')');
      return inner;
    }
    const word = t.text.toLowerCase();
    if (word === 'true' || word === 'false') return { kind: 'lit', value: word === 'true' };
    if (word === 'null') return { kind: 'lit', value: null };
    if (word === variable && r.is('.')) {
      r.take('.');
      return { kind: 'field', field: r.take().text, old: false };
    }
    if (word === 'string' && r.is('.')) {
      r.take('.');
      const method = r.take().text.toLowerCase();
      if (method !== 'isblank' && method !== 'isnotblank') fail(`String.${method}() is not one this tool can run`);
      r.take('(');
      const arg = expression(0);
      r.take(')');
      return { kind: 'blank', arg, negate: method === 'isnotblank' };
    }
    if (word === 'trigger' && r.is('.')) {
      r.take('.');
      const member = r.take().text.toLowerCase();
      if (member === 'oldmap') {
        r.take('.'); r.take('get'); r.take('('); r.take(variable); r.take('.'); r.take('Id'); r.take(')'); r.take('.');
        return { kind: 'field', field: r.take().text, old: true };
      }
      if (['isinsert', 'isupdate', 'isbefore', 'isafter'].includes(member)) return { kind: 'context', name: member };
      fail(`Trigger.${member} is not one this tool can run`);
    }
    throw new Unsupported(`line ${t.line}: "${t.text}" is outside the part of Apex this tool can run`);
  }

  function expression(min: number): Expr {
    let left = primary();
    for (;;) {
      const op = r.peek()?.text;
      const level = op === undefined ? undefined : PRECEDENCE[op];
      if (level === undefined || level <= min) return left;
      r.take();
      left = { kind: 'op', op: op!, left, right: expression(level) };
    }
  }

  const block = (): Statement[] => {
    if (!r.is('{')) return statement();
    r.take('{');
    const out: Statement[] = [];
    while (!r.done() && !r.is('}')) out.push(...statement());
    r.take('}');
    return out;
  };

  function statement(): Statement[] {
    if (r.is('for')) {
      if (variable) fail('a loop inside a loop');
      r.take(); r.take('(');
      r.take();
      variable = r.take().text.toLowerCase();
      r.take(':'); r.take('Trigger'); r.take('.'); r.take('new'); r.take(')');
      const inner = block();
      variable = '';
      return inner;
    }
    if (r.is('if')) {
      r.take(); r.take('(');
      const cond = expression(0);
      r.take(')');
      const then = block();
      const otherwise = r.is('else') ? (r.take(), block()) : [];
      return [{ kind: 'if', cond, then, otherwise }];
    }
    if (variable && r.is(variable) && r.is('.', 1)) {
      r.take(); r.take('.');
      const member = r.take().text;
      if (member.toLowerCase() === 'adderror') {
        r.take('(');
        const message = expression(0);
        r.take(')'); r.take(';');
        return [{ kind: 'error', message }];
      }
      r.take('=');
      const value = expression(0);
      r.take(';');
      return [{ kind: 'set', field: member, value }];
    }
    const t = r.peek();
    const call = r.is('.', 1) ? `${t.text}.${r.peek(2)?.text}` : t.text;
    return fail(`"${call}" is outside the part of Apex this tool can run`);
  }

  r.take('{');
  const out: Statement[] = [];
  while (!r.done() && !r.is('}')) out.push(...statement());
  r.take('}');
  return out;
}

export function runTrigger(
  trigger: Trigger,
  ctx: Context,
  phase: 'before' | 'after',
): Effect[] {
  const effects: Effect[] = [];
  const read = (e: Expr): Value => {
    switch (e.kind) {
      case 'lit': return e.value;
      case 'field': return e.old ? (ctx.before ? get(ctx.before, e.field) : null) : get(ctx.record, e.field);
      case 'context': return { isinsert: ctx.before === null, isupdate: ctx.before !== null, isbefore: phase === 'before', isafter: phase === 'after' }[e.name]!;
      case 'blank': return String(read(e.arg) ?? '').trim().length === 0 !== e.negate;
      case 'not': return read(e.arg) !== true;
      case 'op': {
        const a = read(e.left);
        if (e.op === '&&') return a === true && read(e.right) === true;
        if (e.op === '||') return a === true || read(e.right) === true;
        const b = read(e.right);
        // Apex compares strings without regard to case; formulas do not.
        const equal = typeof a === 'string' && typeof b === 'string' ? a.toLowerCase() === b.toLowerCase() : same(a, b);
        if (e.op === '==') return equal;
        if (e.op === '!=' || e.op === '<>') return !equal;
        if (isBlank(a) || isBlank(b)) return false;
        return e.op === '<' ? a! < b! : e.op === '>' ? a! > b! : e.op === '<=' ? a! <= b! : a! >= b!;
      }
    }
  };
  const run = (statements: Statement[]) => {
    for (const s of statements) {
      if (s.kind === 'if') run(read(s.cond) === true ? s.then : s.otherwise);
      else if (s.kind === 'error') effects.push({ kind: 'error', text: String(read(s.message)) });
      else if (phase === 'after') {
        effects.push({ kind: 'error', text: `Record is read-only: ${trigger.name} assigns ${s.field} in an after trigger.` });
      } else {
        const key = keyOf(ctx.record, s.field);
        const to = read(s.value);
        const from = ctx.record[key] ?? null;
        ctx.record[key] = to;
        if (!same(from, to)) effects.push({ kind: 'set', field: key, from, to });
      }
    }
  };
  run(trigger.body ?? []);
  return effects;
}
