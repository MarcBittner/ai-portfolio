import { isDate, KEYWORDS, type Type, type Value } from "./data";

export type Lit = { k: "lit"; type: Type; value: Value; pos: number };
export type Path = { k: "path"; segs: string[]; pos: number };
export type Operand =
  | Lit
  | Path
  | { k: "today"; pos: number }
  | { k: "add"; sign: 1 | -1; left: Operand; right: Operand; pos: number }
  | { k: "coalesce"; args: Operand[]; pos: number }
  | { k: "count"; rel: string[]; where: Expr | null; pos: number };
export type CmpOp = "=" | "!=" | "<" | "<=" | ">" | ">=";
export type Expr =
  | { k: "and" | "or"; items: Expr[] }
  | { k: "not"; item: Expr }
  | { k: "cmp"; op: CmpOp; left: Operand; right: Operand }
  | { k: "null"; operand: Operand; not: boolean }
  | { k: "in"; operand: Operand; list: Operand[]; not: boolean }
  | { k: "like"; operand: Operand; pattern: string; not: boolean }
  | { k: "exists"; rel: string[]; where: Expr | null; pos: number };
export type Query = { select: Path[]; where: Expr };

export class QueryError extends Error {
  constructor(message: string, public pos: number) {
    super(message);
  }
}

const MAX_LENGTH = 4000;
const MAX_DEPTH = 40;
type Tok = { t: "word" | "num" | "str" | "sym" | "end"; v: string; pos: number };

function tokenize(s: string): Tok[] {
  if (s.length > MAX_LENGTH) throw new QueryError(`The query is too long. The limit is ${MAX_LENGTH} characters.`, MAX_LENGTH);
  const out: Tok[] = [];
  let i = 0;
  while (i < s.length) {
    const c = s[i];
    const pos = i;
    if (/\s/.test(c)) { i++; continue; }
    if (s.startsWith("--", i)) { while (i < s.length && s[i] !== "\n") i++; continue; }
    if (/[a-z_]/i.test(c)) {
      while (i < s.length && /\w/.test(s[i])) i++;
      out.push({ t: "word", v: s.slice(pos, i), pos });
    } else if (/\d/.test(c)) {
      while (i < s.length && /[\d.]/.test(s[i])) i++;
      const v = s.slice(pos, i);
      if (!/^\d{1,9}(\.\d{1,6})?$/.test(v)) throw new QueryError(`"${v.slice(0, 30)}" is not a number this desk reads. Dates go in single quotes: '2026-03-02'.`, pos);
      out.push({ t: "num", v, pos });
    } else if (c === "'") {
      let v = "";
      i++;
      for (;;) {
        if (i >= s.length) throw new QueryError("This text is never closed. Add a single quote at its end.", pos);
        if (s[i] === "'" && s[i + 1] === "'") { v += "'"; i += 2; }
        else if (s[i] === "'") { i++; break; }
        else v += s[i++];
      }
      out.push({ t: "str", v, pos });
    } else if (c === '"' || c === "\u2018" || c === "\u2019" || c === "\u201c" || c === "\u201d") {
      throw new QueryError("Put text in plain single quotes: 'ACTIVE'.", pos);
    } else {
      const two = s.slice(i, i + 2);
      const sym = ["<=", ">=", "!=", "<>"].includes(two) ? two : c;
      if (!"<=>=!=<>(),.+-*;".includes(sym)) throw new QueryError(`"${c}" has no meaning here.`, pos);
      i += sym.length;
      out.push({ t: "sym", v: sym === "<>" ? "!=" : sym, pos });
    }
  }
  out.push({ t: "end", v: "", pos: s.length });
  return out;
}

export function parse(text: string): Query {
  const toks = tokenize(text);
  let n = 0;
  let depth = 0;
  const peek = () => toks[n];
  const isWord = (w: string) => peek().t === "word" && peek().v.toLowerCase() === w;
  const isSym = (v: string) => peek().t === "sym" && peek().v === v;
  const name = (t: Tok) => (t.t === "end" ? "the end of the query" : `"${t.v.slice(0, 30)}"`);
  const fail = (msg: string, tok = peek()): never => { throw new QueryError(msg, tok.pos); };
  const takeWord = (w: string) => (isWord(w) ? (n++, true) : false);
  const takeSym = (v: string) => (isSym(v) ? (n++, true) : false);
  const need = (v: string) => { if (!takeSym(v)) fail(`Expected "${v}" before ${name(peek())}.`); };
  const nest = <T,>(f: () => T): T => {
    if (++depth > MAX_DEPTH) fail(`The brackets are nested more than ${MAX_DEPTH} deep.`);
    const r = f();
    depth--;
    return r;
  };

  const path = (): Path => {
    const first = peek();
    const segs: string[] = [];
    do {
      const t = peek();
      if (t.t !== "word" || (segs.length === 0 && KEYWORDS.has(t.v.toLowerCase()))) fail(`Expected a field name before ${name(t)}.`);
      segs.push(t.v.toLowerCase());
      n++;
      if (segs.length > 6) fail("A path can have six parts at most.", first);
    } while (takeSym("."));
    return { k: "path", segs, pos: first.pos };
  };
  const relation = (): { rel: string[]; where: Expr | null } => {
    need("(");
    const rel = path().segs;
    const where = takeWord("where") ? nest(or) : null;
    need(")");
    return { rel, where };
  };
  const unit = (): Operand => {
    const t = peek();
    if (t.t === "str") { n++; return { k: "lit", type: "text", value: t.v, pos: t.pos }; }
    if (t.t === "num") { n++; return { k: "lit", type: "number", value: Number(t.v), pos: t.pos }; }
    if (takeSym("-")) {
      const d = peek();
      if (d.t !== "num") fail("Expected a number after the minus sign.");
      n++;
      return { k: "lit", type: "number", value: -Number(d.v), pos: t.pos };
    }
    if (isWord("true") || isWord("false")) { n++; return { k: "lit", type: "bool", value: t.v.toLowerCase() === "true", pos: t.pos }; }
    if (takeWord("date")) {
      const d = peek();
      if (d.t !== "str" || !isDate(d.v)) fail("DATE needs a real date: DATE '2026-03-02'.");
      n++;
      return { k: "lit", type: "date", value: d.v, pos: t.pos };
    }
    if (takeWord("today")) {
      if (takeSym("(")) need(")");
      return { k: "today", pos: t.pos };
    }
    if (takeWord("coalesce")) {
      need("(");
      const args = [nest(operand)];
      while (takeSym(",")) args.push(nest(operand));
      need(")");
      if (args.length < 2) fail("COALESCE needs two values or more.", t);
      return { k: "coalesce", args, pos: t.pos };
    }
    if (takeWord("count")) return { k: "count", ...relation(), pos: t.pos };
    if (isWord("null")) fail("Nothing equals NULL. Write IS NULL or IS NOT NULL.");
    return path();
  };
  const operand = (): Operand => {
    let left = unit();
    while (isSym("+") || isSym("-")) {
      const t = peek();
      n++;
      left = { k: "add", sign: t.v === "+" ? 1 : -1, left, right: unit(), pos: t.pos };
    }
    return left;
  };
  const predicate = (): Expr => {
    if (isWord("exists")) {
      const pos = peek().pos;
      n++;
      return { k: "exists", ...relation(), pos };
    }
    if (takeSym("(")) {
      const e = nest(or);
      need(")");
      return e;
    }
    const left = operand();
    if (takeWord("is")) {
      const not = takeWord("not");
      if (!takeWord("null")) fail(`Expected NULL before ${name(peek())}.`);
      return { k: "null", operand: left, not };
    }
    const not = takeWord("not");
    if (takeWord("in")) {
      need("(");
      const list = [unit()];
      while (takeSym(",")) list.push(unit());
      need(")");
      return { k: "in", operand: left, list, not };
    }
    if (takeWord("like")) {
      const p = peek();
      if (p.t !== "str") fail("LIKE needs a pattern in single quotes: LIKE 'A%'.");
      n++;
      return { k: "like", operand: left, pattern: p.v, not };
    }
    if (takeWord("between")) {
      const low = operand();
      if (!takeWord("and")) fail("BETWEEN needs AND: BETWEEN 1 AND 5.");
      const high = operand();
      const both: Expr = { k: "and", items: [{ k: "cmp", op: ">=", left, right: low }, { k: "cmp", op: "<=", left, right: high }] };
      return not ? { k: "not", item: both } : both;
    }
    if (not) fail("After NOT this desk reads IN, LIKE or BETWEEN.");
    const op = peek();
    if (op.t !== "sym" || !["=", "!=", "<", "<=", ">", ">="].includes(op.v)) fail(`Expected a comparison such as = or < before ${name(op)}.`);
    n++;
    return { k: "cmp", op: op.v as CmpOp, left, right: operand() };
  };
  const negation = (): Expr => {
    if (takeWord("not")) return { k: "not", item: nest(negation) };
    return predicate();
  };
  const chain = (word: "and" | "or", next: () => Expr): Expr => {
    const items = [next()];
    while (takeWord(word)) items.push(next());
    return items.length === 1 ? items[0] : { k: word, items: items.flatMap((i) => (i.k === word ? i.items : [i])) };
  };
  const and = (): Expr => chain("and", negation);
  const or = (): Expr => chain("or", and);

  if (!takeWord("select")) fail("The query must begin with SELECT. This desk only reads data.");
  if (isWord("distinct")) fail("DISTINCT hides double rows instead of removing their cause. Use EXISTS(relation WHERE ...).");
  const select: Path[] = [];
  if (isSym("*")) { select.push({ k: "path", segs: ["name"], pos: peek().pos }); n++; }
  else do select.push(path()); while (takeSym(","));
  if (select.length > 12) fail("Twelve columns at most.");
  if (!takeWord("from")) fail(`Expected FROM before ${name(peek())}.`);
  if (!takeWord("employees")) fail("This desk proves lists of people, so write FROM employees. Reach the rest through reports, trainings, devices and manager.");
  if (!takeWord("where")) fail("Add a WHERE. Without one the query lists everybody.");
  const where = or();
  takeSym(";");
  if (peek().t !== "end") {
    const w = peek().v.toUpperCase();
    fail(["ORDER", "LIMIT", "GROUP", "HAVING", "JOIN"].includes(w) ? `${w} is not supported. The proof is about who is on the list.` : `Did not expect ${name(peek())} here. Is an AND or OR missing?`);
  }
  return { select, where };
}

const quote = (v: Value) => (typeof v === "string" ? `'${v.replace(/'/g, "''")}'` : v === null ? "NULL" : String(v).toUpperCase());

export function printOperand(o: Operand): string {
  switch (o.k) {
    case "lit": return quote(o.value);
    case "path": return o.segs.join(".");
    case "today": return "TODAY";
    case "add": return `${printOperand(o.left)} ${o.sign > 0 ? "+" : "-"} ${printOperand(o.right)}`;
    case "coalesce": return `COALESCE(${o.args.map(printOperand).join(", ")})`;
    case "count": return `COUNT(${o.rel.join(".")}${o.where ? ` WHERE ${printExpr(o.where)}` : ""})`;
  }
}

export function printExpr(e: Expr, inside: "and" | "not" | null = null): string {
  switch (e.k) {
    case "or": {
      const s = e.items.map((i) => printExpr(i)).join(" OR ");
      return inside ? `(${s})` : s;
    }
    case "and": {
      const s = e.items.map((i) => printExpr(i, "and")).join(" AND ");
      return inside === "not" ? `(${s})` : s;
    }
    case "not": return `NOT ${printExpr(e.item, "not")}`;
    case "cmp": return `${printOperand(e.left)} ${e.op} ${printOperand(e.right)}`;
    case "null": return `${printOperand(e.operand)} IS ${e.not ? "NOT " : ""}NULL`;
    case "in": return `${printOperand(e.operand)} ${e.not ? "NOT " : ""}IN (${e.list.map(printOperand).join(", ")})`;
    case "like": return `${printOperand(e.operand)} ${e.not ? "NOT " : ""}LIKE ${quote(e.pattern)}`;
    case "exists": return `EXISTS(${e.rel.join(".")}${e.where ? ` WHERE ${printExpr(e.where)}` : ""})`;
  }
}

export const conjuncts = (e: Expr): Expr[] => (e.k === "and" ? e.items : [e]);
export const allOf = (items: Expr[]): Expr => (items.length === 1 ? items[0] : { k: "and", items });

export function printQuery(q: Query): string {
  return `SELECT ${q.select.map(printOperand).join(", ")}\nFROM employees\nWHERE ${conjuncts(q.where).map((c) => printExpr(c, q.where.k === "and" ? "and" : null)).join("\n  AND ")}`;
}
