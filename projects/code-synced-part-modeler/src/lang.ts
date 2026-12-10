export interface Span { from: number; to: number }
export type Expr =
  | { kind: "num"; value: number; span: Span }
  | { kind: "ref"; name: string; span: Span }
  | { kind: "bin"; op: "+" | "-" | "*" | "/"; left: Expr; right: Expr; span: Span };
export interface Arg { name: string; value: Expr }
export type Statement =
  | { kind: "let"; name: string; value: Expr; span: Span }
  | { kind: "feature"; name: string; shape: Shape; args: Arg[]; span: Span };
export type Shape = "box" | "cylinder" | "hole";
export interface ParseError { message: string; span: Span }
export interface Program { statements: Statement[] }

export const PARAMS: Record<Shape, string[]> = {
  box: ["x", "y", "z", "width", "depth", "height"],
  cylinder: ["x", "y", "z", "radius", "height"],
  hole: ["x", "y", "z", "radius", "height"],
};
export const POSITIVE = new Set(["width", "depth", "height", "radius"]);

interface Token { text: string; from: number; to: number }

function tokenize(source: string): Token[] {
  const out: Token[] = [];
  const re = /\s+|\/\/[^\n]*|(\d+(?:\.\d+)?|[A-Za-z_]\w*|[=(),:+\-*/])|(.)/g;
  for (let m = re.exec(source); m; m = re.exec(source)) {
    if (m[2]) throw fail(`Unexpected character "${m[2]}"`, { from: m.index, to: m.index + 1 });
    if (m[1]) out.push({ text: m[1], from: m.index, to: m.index + m[1].length });
  }
  return out;
}

class LangError extends Error {
  constructor(message: string, readonly span: Span) { super(message); }
}
const fail = (message: string, span: Span) => new LangError(message, span);

export type ParseResult = { ok: true; program: Program } | { ok: false; error: ParseError };

export function parse(source: string): ParseResult {
  try {
    const tokens = tokenize(source);
    let i = 0;
    const end = { from: source.length, to: source.length };
    const peek = () => tokens[i]?.text;
    const next = (): Token => {
      const t = tokens[i++];
      if (!t) throw fail("The program ends too early", end);
      return t;
    };
    const expect = (text: string): Token => {
      const t = next();
      if (t.text !== text) throw fail(`Expected "${text}", found "${t.text}"`, t);
      return t;
    };
    const ident = (): Token => {
      const t = next();
      if (!/^[A-Za-z_]/.test(t.text)) throw fail(`Expected a name, found "${t.text}"`, t);
      return t;
    };
    const atom = (): Expr => {
      const t = next();
      if (t.text === "-") {
        const inner = atom();
        const span = { from: t.from, to: inner.span.to };
        if (inner.kind === "num") return { kind: "num", value: -inner.value, span };
        return { kind: "bin", op: "-", left: { kind: "num", value: 0, span }, right: inner, span };
      }
      if (t.text === "(") {
        const inner = expr();
        const close = expect(")");
        return { ...inner, span: { from: t.from, to: close.to } };
      }
      if (/^\d/.test(t.text)) return { kind: "num", value: Number(t.text), span: { from: t.from, to: t.to } };
      if (/^[A-Za-z_]/.test(t.text)) return { kind: "ref", name: t.text, span: { from: t.from, to: t.to } };
      throw fail(`Expected a value, found "${t.text}"`, t);
    };
    const binary = (ops: string[], operand: () => Expr) => (): Expr => {
      let left = operand();
      while (ops.includes(peek() ?? "")) {
        const op = next().text as "+";
        const right = operand();
        left = { kind: "bin", op, left, right, span: { from: left.span.from, to: right.span.to } };
      }
      return left;
    };
    const expr: () => Expr = binary(["+", "-"], binary(["*", "/"], atom));

    const statements: Statement[] = [];
    const names = new Set<string>();
    while (i < tokens.length) {
      const name = ident();
      if (names.has(name.text)) throw fail(`"${name.text}" is defined twice`, name);
      names.add(name.text);
      expect("=");
      const head = tokens[i];
      if (head && tokens[i + 1]?.text === "(" && /^[A-Za-z_]/.test(head.text)) {
        next();
        if (!(head.text in PARAMS)) throw fail(`Unknown shape "${head.text}"`, head);
        const shape = head.text as Shape;
        expect("(");
        const args: Arg[] = [];
        while (peek() !== ")") {
          const key = ident();
          if (!PARAMS[shape].includes(key.text)) throw fail(`${shape} has no parameter "${key.text}"`, key);
          if (args.some((a) => a.name === key.text)) throw fail(`"${key.text}" is given twice`, key);
          expect(":");
          args.push({ name: key.text, value: expr() });
          if (peek() !== ")") expect(",");
        }
        const close = expect(")");
        statements.push({ kind: "feature", name: name.text, shape, args, span: { from: name.from, to: close.to } });
      } else {
        const value = expr();
        statements.push({ kind: "let", name: name.text, value, span: { from: name.from, to: value.span.to } });
      }
    }
    return { ok: true, program: { statements } };
  } catch (e) {
    if (e instanceof LangError) return { ok: false, error: { message: e.message, span: e.span } };
    throw e;
  }
}

export interface Solid { id: string; shape: Shape; x: number; y: number; z: number; width: number; depth: number; height: number; radius: number }
export type RunResult = { ok: true; solids: Solid[] } | { ok: false; error: ParseError };

export function run(source: string): RunResult {
  const parsed = parse(source);
  if (!parsed.ok) return parsed;
  const vars = new Map<string, number>();
  const solids: Solid[] = [];
  try {
    const value = (e: Expr): number => {
      if (e.kind === "num") return e.value;
      if (e.kind === "ref") {
        const v = vars.get(e.name);
        if (v === undefined) throw fail(`"${e.name}" is not defined yet`, e.span);
        return v;
      }
      const a = value(e.left), b = value(e.right);
      const r = e.op === "+" ? a + b : e.op === "-" ? a - b : e.op === "*" ? a * b : a / b;
      if (!Number.isFinite(r)) throw fail("This does not work out to a number", e.span);
      return r;
    };
    for (const s of parsed.program.statements) {
      if (s.kind === "let") { vars.set(s.name, value(s.value)); continue; }
      const solid: Solid = { id: s.name, shape: s.shape, x: 0, y: 0, z: 0, width: 10, depth: 10, height: 10, radius: 5 };
      for (const a of s.args) {
        const v = value(a.value);
        if (POSITIVE.has(a.name) && !(v > 0 && v <= 1000)) throw fail(`${a.name} must be between 0 and 1000, got ${v}`, a.value.span);
        if (Math.abs(v) > 1000) throw fail(`${a.name} is out of range`, a.value.span);
        solid[a.name as "x"] = v;
      }
      solids.push(solid);
    }
  } catch (e) {
    if (e instanceof LangError) return { ok: false, error: { message: e.message, span: e.span } };
    throw e;
  }
  return { ok: true, solids };
}

export const featureAt = (program: Program, pos: number): string | undefined =>
  program.statements.find((s) => s.kind === "feature" && pos >= s.span.from && pos <= s.span.to)?.name;
