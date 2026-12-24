import { parse, parseExpressionAt } from "acorn";

export type LabelKind = "field" | "other" | "source" | "mixed" | "clientcol" | "ai" | "approval";

/** What a value may contain. `verbatim` is false once anything has changed the text. */
export interface Label {
  kind: LabelKind;
  name: string;
  verbatim: boolean;
}
export type Labels = Map<string, Label>;

export interface Ref {
  /** A named step, or null for the item handed over by the step before. */
  node: string | null;
  path: string[];
  start: number;
  end: number;
}

export interface Segment {
  kind: "text" | "code";
  start: number;
  end: number;
  ast?: Ast;
}

// acorn's node union adds noise here; only `type`, `start`, `end` and children are used.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Ast = any;

const OPTIONS = { ecmaVersion: "latest", sourceType: "script" } as const;

export const label = (kind: LabelKind, name: string, verbatim = true): Labels =>
  new Map([[`${kind}:${name}`, { kind, name, verbatim }]]);

export function union(...all: Labels[]): Labels {
  const out: Labels = new Map();
  for (const labels of all) {
    for (const [key, l] of labels) {
      const known = out.get(key);
      out.set(key, known ? { ...l, verbatim: l.verbatim && known.verbatim } : l);
    }
  }
  return out;
}

export const altered = (labels: Labels): Labels =>
  new Map([...labels].map(([key, l]) => [key, { ...l, verbatim: false }]));

export const isExpression = (value: string) => value.startsWith("=");

const known = new Map<string, Segment[]>();

/** Splits `=Hello {{ $json.name }}` into text and code. Code that cannot be read has no `ast`. */
export function segments(value: string): Segment[] {
  const seen = known.get(value);
  if (seen) return seen;
  if (known.size > 5000) known.clear();
  const out = split(value);
  known.set(value, out);
  return out;
}

function split(value: string): Segment[] {
  if (!isExpression(value)) return [{ kind: "text", start: 0, end: value.length }];
  const out: Segment[] = [];
  let at = 1;
  while (at < value.length) {
    const open = value.indexOf("{{", at);
    if (open < 0) break;
    if (open > at) out.push({ kind: "text", start: at, end: open });
    let ast: Ast;
    let close = -1;
    try {
      ast = parseExpressionAt(value, open + 2, OPTIONS);
      const rest = /^[\s;]*\}\}/.exec(value.slice(ast.end));
      if (rest) close = ast.end + rest[0].length;
    } catch {
      // handled below: the segment is kept without an ast
    }
    if (close < 0) {
      ast = undefined;
      const next = value.indexOf("}}", open);
      close = next < 0 ? value.length : next + 2;
    }
    out.push({ kind: "code", start: open + 2, end: close - 2, ast });
    at = close;
  }
  if (at < value.length) out.push({ kind: "text", start: at, end: value.length });
  return out;
}

type Op = { prop: string; end: number } | { call: Ast[]; end: number } | { computed: Ast; end: number };

function unwind(ast: Ast): { base: Ast; ops: Op[] } {
  const ops: Op[] = [];
  let at = ast;
  for (;;) {
    if (at.type === "ChainExpression") at = at.expression;
    else if (at.type === "MemberExpression") {
      const literal = at.computed ? at.property.type === "Literal" : true;
      if (literal) ops.unshift({ prop: String(at.computed ? at.property.value : at.property.name), end: at.end });
      else ops.unshift({ computed: at.property, end: at.end });
      at = at.object;
    } else if (at.type === "CallExpression" && at.callee.type !== "Identifier") {
      ops.unshift({ call: at.arguments, end: at.end });
      at = at.callee;
    } else return { base: at, ops };
  }
}

const isProp = (op: Op | undefined, name?: string): op is { prop: string; end: number } =>
  !!op && "prop" in op && (name === undefined || op.prop === name);

/** Reads `$json.a.b`, `$input.first().json.a`, `$('Step').item.json.a` and `$node["Step"].json.a`. */
function readRef(base: Ast, ops: Op[]): { ref: Ref; rest: Op[] } | null {
  let node: string | null = null;
  let i = 0;
  let end = base.end;
  let json = false;
  const named = base.type === "CallExpression" && ["$", "$items"].includes(base.callee.name);
  if (base.type === "Identifier" && base.name === "$json") json = true;
  else if (base.type === "Identifier" && base.name === "$input") node = null;
  else if (named) {
    if (base.arguments[0]?.type !== "Literal") return null;
    node = String(base.arguments[0].value);
  } else if (base.type === "Identifier" && base.name === "$node" && isProp(ops[0])) {
    node = ops[0].prop;
    i = 1;
  } else return null;

  while (!json && i < ops.length) {
    const op = ops[i];
    if (isProp(op, "json")) {
      json = true;
      end = op.end;
    } else if (
      !(isProp(op) && (["item", "first", "last", "all", "itemMatching"].includes(op.prop) || /^\d+$/.test(op.prop))) &&
      !("call" in op && isProp(ops[i - 1]) && !op.call.some((a) => a.type.includes("Function")))
    ) {
      break;
    }
    i++;
  }
  const path: string[] = [];
  if (json) {
    while (i < ops.length && isProp(ops[i]) && !(ops[i + 1] && "call" in ops[i + 1])) {
      const op = ops[i] as { prop: string; end: number };
      path.push(op.prop);
      end = op.end;
      i++;
    }
  }
  return { ref: { node, path, start: base.start, end }, rest: ops.slice(i) };
}

function children(ast: Ast): Ast[] {
  return Object.entries(ast)
    .filter(([key]) => key !== "type")
    .flatMap(([, v]) => (Array.isArray(v) ? v : [v]))
    .filter((v) => v && typeof v === "object" && typeof v.type === "string");
}

const isChain = (ast: Ast) => ["MemberExpression", "CallExpression", "ChainExpression", "Identifier"].includes(ast.type);

export function refsIn(ast: Ast): Ref[] {
  if (isChain(ast)) {
    const { base, ops } = unwind(ast);
    const read = readRef(base, ops);
    if (read) {
      const inner = read.rest.flatMap((op) => ("call" in op ? op.call : "computed" in op ? [op.computed] : []));
      return [read.ref, ...inner.flatMap(refsIn)];
    }
  }
  return children(ast).flatMap(refsIn);
}

const KEEPS_TEXT = ["TemplateLiteral", "BinaryExpression", "LogicalExpression", "ConditionalExpression", "TemplateElement"];

/** `value.replaceAll(field, 'text')` removes that field, as long as its text was never changed. */
function covers(args: Ast[], lookup: (ref: Ref) => Labels): string | null {
  let what = args[0];
  if (what?.type === "LogicalExpression" && what.right.type === "Literal") what = what.left;
  if (!what || !isChain(what) || args[1]?.type !== "Literal") return null;
  const { base, ops } = unwind(what);
  const read = readRef(base, ops);
  if (!read || read.rest.length || !read.ref.path.length) return null;
  const found = [...lookup(read.ref)];
  return found.length === 1 && found[0][1].kind === "field" && found[0][1].verbatim ? found[0][0] : null;
}

/** `value.replaceAll(JSON.stringify(field).slice(1, -1), 'text')` only takes text out, so it adds nothing. */
function coversEscaped(args: Ast[]): boolean {
  const slice = args[0];
  const call = slice?.type === "CallExpression" && slice.callee.type === "MemberExpression" && slice.callee.property.name === "slice" ? slice.callee.object : null;
  return args[1]?.type === "Literal" && call?.type === "CallExpression" && call.callee.type === "MemberExpression"
    && call.callee.object.name === "JSON" && call.callee.property.name === "stringify";
}

export function labelsOf(ast: Ast, lookup: (ref: Ref) => Labels): Labels {
  if (isChain(ast)) {
    const { base, ops } = unwind(ast);
    const read = readRef(base, ops);
    if (read || ops.length) {
      let labels = read ? lookup(read.ref) : labelsOf(base, lookup);
      const rest = read ? read.rest : ops;
      for (let i = 0; i < rest.length; i++) {
        const op = rest[i];
        const next = rest[i + 1];
        if (isProp(op, "replaceAll") && next && "call" in next) {
          if (coversEscaped(next.call)) {
            i++;
            continue;
          }
          const key = covers(next.call, lookup);
          if (key && labels.get(key)?.verbatim) {
            labels = new Map(labels);
            labels.delete(key);
            i++;
            continue;
          }
        }
        const args = "call" in op ? op.call : "computed" in op ? [op.computed] : [];
        labels = altered(union(labels, ...args.map((a) => labelsOf(a, lookup))));
      }
      return labels;
    }
  }
  const inner = union(...children(ast).map((c) => labelsOf(c, lookup)));
  return KEEPS_TEXT.includes(ast.type) ? inner : altered(inner);
}

/** Step names mentioned in code that is not analysed line by line. */
export function namedSteps(code: string): string[] {
  const found = [...code.matchAll(/\$(?:items|node)?\s*[([]\s*(["'`])(.*?)\1\s*[)\]]/g)].map((m) => m[2]);
  const dotted = [...code.matchAll(/\$node\.(\w+)/g)].map((m) => m[1]);
  return [...found, ...dotted];
}

export function parsesAsScript(code: string): boolean {
  try {
    parse(code, { ...OPTIONS, allowReturnOutsideFunction: true, allowAwaitOutsideFunction: true });
    return true;
  } catch {
    return false;
  }
}
