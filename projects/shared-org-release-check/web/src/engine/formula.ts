import { tokenize, type Token } from './tokens';
import type { Value } from './types';
import { get, isBlank, same, type Context } from './values';

export type Node =
  | { kind: 'lit'; value: Value }
  | { kind: 'field'; name: string }
  | { kind: 'call'; fn: string; args: Node[] }
  | { kind: 'op'; op: string; left: Node; right: Node }
  | { kind: 'not'; arg: Node };

const ARITY: Record<string, [number, number]> = {
  AND: [1, 99], OR: [1, 99], NOT: [1, 1], IF: [3, 3], ISBLANK: [1, 1], ISNULL: [1, 1], TEXT: [1, 1],
  ISPICKVAL: [2, 2], ISNEW: [0, 0], ISCHANGED: [1, 1], PRIORVALUE: [1, 1], CONTAINS: [2, 2],
  BEGINS: [2, 2], LEN: [1, 1],
};
const PRECEDENCE: Record<string, number> = {
  '||': 1, '&&': 2, '=': 3, '==': 3, '!=': 3, '<>': 3, '<': 4, '>': 4, '<=': 4, '>=': 4,
  '&': 5, '+': 5, '-': 5, '*': 6, '/': 6,
};

export function parseFormula(source: string): Node {
  const tokens = tokenize(source);
  let at = 0;
  const peek = () => tokens[at];
  const take = (text?: string): Token => {
    const t = tokens[at++];
    if (!t || (text && t.text !== text)) throw new Error(`formula: expected ${text ?? 'more'} near "${t?.text ?? 'end'}"`);
    return t;
  };

  function primary(): Node {
    const t = take();
    if (t.type === 'string') return { kind: 'lit', value: t.text };
    if (t.type === 'number') return { kind: 'lit', value: Number(t.text) };
    if (t.text === '(') {
      const inner = expression(0);
      take(')');
      return inner;
    }
    if (t.text === '!') return { kind: 'not', arg: primary() };
    if (t.type !== 'name') throw new Error(`formula: unexpected "${t.text}"`);
    const word = t.text.toUpperCase();
    if (word === 'TRUE' || word === 'FALSE') return { kind: 'lit', value: word === 'TRUE' };
    if (word === 'NULL') return { kind: 'lit', value: null };
    if (peek()?.text === '(') {
      take('(');
      const args: Node[] = [];
      while (peek() && peek().text !== ')') {
        args.push(expression(0));
        if (peek()?.text !== ')') take(',');
      }
      take(')');
      const arity = ARITY[word];
      if (!arity) throw new Error(`formula: ${word}() is not one this tool can run`);
      if (args.length < arity[0] || args.length > arity[1]) throw new Error(`formula: ${word}() has ${args.length} arguments`);
      return { kind: 'call', fn: word, args };
    }
    let name = t.text;
    while (peek()?.text === '.') {
      take('.');
      name += `.${take().text}`;
    }
    return { kind: 'field', name };
  }

  function expression(min: number): Node {
    let left = primary();
    for (;;) {
      const op = peek()?.text;
      const level = op === undefined ? undefined : PRECEDENCE[op];
      if (level === undefined || level <= min) return left;
      take();
      left = { kind: 'op', op: op!, left, right: expression(level) };
    }
  }

  const tree = expression(0);
  if (at < tokens.length) throw new Error(`formula: unexpected "${tokens[at].text}"`);
  return tree;
}

function readField(name: string, ctx: Context): Value {
  const parts = name.split('.');
  if (parts.length === 1) return get(ctx.record, name);
  const head = parts[0].toLowerCase();
  if (head === '$permission') return ctx.user.permissions.some((p) => p.toLowerCase() === parts[1].toLowerCase());
  if (head === '$profile' && parts[1].toLowerCase() === 'name') return ctx.user.profile;
  throw new Error(`formula: ${name} reaches outside this record`);
}

const fieldName = (node: Node) => {
  if (node.kind !== 'field') throw new Error('formula: this function needs a field');
  return node.name;
};

export function evaluate(node: Node, ctx: Context): Value {
  if (node.kind === 'lit') return node.value;
  if (node.kind === 'field') return readField(node.name, ctx);
  if (node.kind === 'not') return evaluate(node.arg, ctx) !== true;
  if (node.kind === 'op') {
    const a = evaluate(node.left, ctx);
    if (node.op === '&&') return a === true && evaluate(node.right, ctx) === true;
    if (node.op === '||') return a === true || evaluate(node.right, ctx) === true;
    const b = evaluate(node.right, ctx);
    switch (node.op) {
      case '=': case '==': return same(a, b);
      case '!=': case '<>': return !same(a, b);
      case '&': return `${a ?? ''}${b ?? ''}`;
    }
    if (isBlank(a) || isBlank(b)) return node.op === '<' || node.op === '>' || node.op === '<=' || node.op === '>=' ? false : null;
    const [x, y] = [Number(a), Number(b)];
    if (Number.isNaN(x) || Number.isNaN(y)) throw new Error(`formula: "${node.op}" needs numbers`);
    switch (node.op) {
      case '<': return x < y;
      case '>': return x > y;
      case '<=': return x <= y;
      case '>=': return x >= y;
      case '+': return x + y;
      case '-': return x - y;
      case '*': return x * y;
      default: return x / y;
    }
  }
  const arg = (i: number) => evaluate(node.args[i], ctx);
  switch (node.fn) {
    case 'AND': return node.args.every((_, i) => arg(i) === true);
    case 'OR': return node.args.some((_, i) => arg(i) === true);
    case 'NOT': return arg(0) !== true;
    case 'IF': return arg(0) === true ? arg(1) : arg(2);
    case 'ISBLANK': case 'ISNULL': return isBlank(arg(0));
    case 'TEXT': return String(arg(0) ?? '');
    case 'ISPICKVAL': return same(arg(0), arg(1));
    case 'ISNEW': return ctx.before === null;
    case 'ISCHANGED': return ctx.before !== null && !same(get(ctx.before, fieldName(node.args[0])), get(ctx.record, fieldName(node.args[0])));
    case 'PRIORVALUE': return ctx.before === null ? arg(0) : get(ctx.before, fieldName(node.args[0]));
    case 'CONTAINS': return String(arg(0) ?? '').includes(String(arg(1) ?? ''));
    case 'BEGINS': return String(arg(0) ?? '').startsWith(String(arg(1) ?? ''));
    default: return String(arg(0) ?? '').length;
  }
}

/** Record fields a formula reads, without $Permission and $Profile. */
export function fieldsRead(node: Node, out = new Set<string>()): Set<string> {
  if (node.kind === 'field' && !node.name.includes('.')) out.add(node.name);
  if (node.kind === 'call') node.args.forEach((a) => fieldsRead(a, out));
  if (node.kind === 'not') fieldsRead(node.arg, out);
  if (node.kind === 'op') { fieldsRead(node.left, out); fieldsRead(node.right, out); }
  return out;
}
