import { type Frac, Refused, add, cmp, div, eq, fmt, frac, isInt, mul, neg, pow, roundTo, sub } from "./fraction.ts";
import type { Num, Op, Rel, Tok } from "./lex.ts";
import { type Unit, combine, sameDims } from "./units.ts";

export type Expr =
  | { k: "num"; num: Num }
  | { k: "bin"; op: Op; a: Expr; b: Expr }
  | { k: "neg"; a: Expr }
  | { k: "group"; a: Expr; unit: Unit | null }
  | { k: "rem"; q: Expr; r: Expr };

export type Val = { v: Frac; unit: Unit | null; rem?: { q: Frac; r: Frac }; division?: { a: Frac; b: Frac } };
export type Division = { a: Frac; b: Frac };
export type Trace = { literals: { num: Num; v: Frac }[]; values: Val[]; divisions: Division[] };

export class Unreadable extends Error {}
export class ZeroDivision extends Error {}

const MAX_DEPTH = 32;
const LEVEL: Partial<Record<Op, number>> = { and: 1, "less than": 1, "+": 1, "-": 1, "×": 2, "÷": 2, of: 3, "^": 5 };

/** One side of an equals sign. Usual order of work: brackets, powers, "of", × and ÷, then + and −, left to right. */
export function parse(toks: Tok[]): Expr {
  let i = 0;
  const level = (min: number, depth: number): Expr => {
    if (depth > MAX_DEPTH) throw new Refused(`more than ${MAX_DEPTH} brackets inside each other`);
    let a = unary(depth);
    for (;;) {
      const t = toks[i];
      if (t?.t === "open" && min <= 2) { a = { k: "bin", op: "×", a, b: unary(depth) }; continue; }
      if (t?.t !== "op") return a;
      const l = LEVEL[t.op]!;
      if (l < min) return a;
      i++;
      const b = level(l + 1, depth);
      const after = toks[i];
      if (t.op === "^" && after?.t === "op" && after.op === "^") throw new Unreadable();
      a = t.op === "less than" ? { k: "bin", op: "-", a: b, b: a } : { k: "bin", op: t.op === "and" ? "+" : t.op, a, b };
    }
  };
  const unary = (depth: number): Expr => {
    const t = toks[i++];
    if (t?.t === "op" && (t.op === "-" || t.op === "+")) {
      if (toks[i]?.t === "op") throw new Unreadable();
      const a = level(5, depth);
      return t.op === "-" ? { k: "neg", a } : a;
    }
    if (t?.t === "num") return { k: "num", num: t };
    if (t?.t === "open") {
      const a = level(1, depth + 1);
      const c = toks[i++];
      if (c?.t !== "close") throw new Unreadable();
      return { k: "group", a, unit: c.unit };
    }
    throw new Unreadable();
  };
  let e = level(1, 0);
  if (toks[i]?.t === "rem") { i++; e = { k: "rem", q: e, r: level(1, 0) }; }
  if (i < toks.length) throw new Unreadable();
  return e;
}

export function evaluate(e: Expr, trace: Trace): Val {
  const val = (x: Expr): Val => {
    switch (x.k) {
      case "num":
        trace.literals.push({ num: x.num, v: x.num.v });
        return { v: x.num.v, unit: x.num.unit };
      case "neg": {
        const at = trace.literals.length;
        const a = val(x.a);
        if (x.a.k === "num") trace.literals[at]!.v = neg(a.v);
        return { v: neg(a.v), unit: a.unit };
      }
      case "group": {
        const a = val(x.a);
        return x.unit ? { v: a.v, unit: x.unit } : { v: a.v, unit: a.unit };
      }
      case "rem": {
        const q = val(x.q);
        const r = val(x.r);
        return { v: q.v, unit: q.unit, rem: { q: q.v, r: r.v } };
      }
      case "bin": {
        const a = val(x.a);
        const b = val(x.b);
        if (a.rem || b.rem) throw new Unreadable();
        const out = apply(x.op, a, b, trace);
        trace.values.push(out);
        return out;
      }
    }
  };
  return val(e);
}

function apply(op: Op, a: Val, b: Val, trace: Trace): Val {
  switch (op) {
    case "+":
    case "-": {
      if (a.unit && b.unit && !sameDims(a.unit, b.unit)) throw new Unreadable();
      const bv = a.unit && b.unit ? mul(b.v, div(b.unit.factor, a.unit.factor)) : b.v;
      return { v: op === "+" ? add(a.v, bv) : sub(a.v, bv), unit: a.unit ?? b.unit };
    }
    case "×":
    case "of": {
      const { unit, scale } = combine(a.unit, b.unit, 1);
      return { v: mul(mul(a.v, b.v), unit ? frac(1) : a.unit || b.unit ? scale : frac(1)), unit };
    }
    case "÷": {
      if (b.v.n === 0n) throw new ZeroDivision();
      trace.divisions.push({ a: a.v, b: b.v });
      const { unit, scale } = combine(a.unit, b.unit, -1);
      return { v: mul(div(a.v, b.v), unit ? frac(1) : scale), unit, division: { a: a.v, b: b.v } };
    }
    case "^":
      if (a.unit) throw new Unreadable();
      return { v: pow(a.v, b.v), unit: null };
    default:
      throw new Unreadable();
  }
}

export type Side = { expr: Expr; val: Val; text: string; plain: boolean; trace: Trace };
/** A run of maths in a line: sides joined by relations. One side alone claims nothing. */
export type Run = { sides: Side[]; rels: { rel: Rel; soft: boolean }[]; cut: boolean; asks: boolean; labelled: boolean };
export type Reading = {
  runs: Run[];
  /** every number named in the line, with a minus sign where one belongs to it */
  numbers: { v: Frac; unit: Unit | null; text: string; next: string }[];
  odd: string[];
  den: bigint[];
  /** maths that is there but could not be read */
  unread: string[];
  words: boolean;
};

export function sideOf(toks: Tok[]): Side {
  const expr = parse(toks);
  const trace: Trace = { literals: [], values: [], divisions: [] };
  const val = evaluate(expr, trace);
  return { expr, val, text: render(expr), plain: isPlain(expr), trace };
}

const isPlain = (e: Expr): boolean => e.k === "num" || e.k === "rem" || (e.k === "neg" && isPlain(e.a)) || (e.k === "group" && isPlain(e.a));

/** Splits the tokens of a line into runs of maths and reads each one. */
export function read(toks: Tok[]): Reading {
  const out: Reading = { runs: [], numbers: [], odd: [], den: [], unread: [], words: false };
  const isValue = (t: Tok | undefined) => t?.t === "num" || t?.t === "close";
  toks.forEach((t, i) => {
    if (t.t === "num") {
      const p = toks[i - 1];
      const minus = p?.t === "op" && p.op === "-" && !isValue(toks[i - 2]);
      const nx = toks[i + 1];
      out.numbers.push({ v: minus ? neg(t.v) : t.v, unit: t.unit, text: (minus ? "−" : "") + numText(t), next: nx?.t === "word" ? nx.text : "" });
    } else if (t.t === "odd") out.odd.push(t.text);
    else if (t.t === "den") out.den.push(t.d);
    else if (t.t === "word") out.words = true;
  });

  let run: Tok[] = [];
  let cutLeft = false;
  let nouns = new Set<string>();
  const flush = (cutRight: boolean) => {
    if (run.length) addRun(run, cutLeft, cutRight, out);
    if (nouns.size > 1 && run.some((t) => t.t === "op" && (t.op === "+" || t.op === "-"))) out.unread.push("a sum of different things");
    run = [];
    nouns = new Set();
    cutLeft = false;
  };
  for (let i = 0; i < toks.length; i++) {
    const t = toks[i]!;
    if (t.t === "stop") { flush(false); continue; }
    if (t.t === "odd" || t.t === "den") { flush(true); cutLeft = true; continue; }
    if (t.t === "word") {
      let j = i;
      while (toks[j]?.t === "word" && j - i < 3) j++;
      const next = toks[j];
      const joins = next?.t === "rel" || next?.t === "rem" || (next?.t === "op" && next.op !== "and");
      if (run.length && joins && (isValue(run.at(-1)) || run.at(-1)?.t === "rel")) {
        if (run.at(-1)?.t === "rel" && next?.t === "rel") i = j; else i = j - 1;
        nouns.add(t.text.replace(/(es|s)$/, ""));
        continue;
      }
      flush(false);
      cutLeft = true;
      continue;
    }
    if (t.t === "num" && isValue(run.at(-1))) flush(false);
    run.push(t);
  }
  flush(false);
  return out;
}

function addRun(toks: Tok[], cutLeft: boolean, cutRight: boolean, out: Reading) {
  let labelled = false;
  while (toks[0]?.t === "rel" || (toks[0]?.t === "op" && !["-", "+"].includes(toks[0].op)) || toks[0]?.t === "rem") {
    if (toks[0].t === "rel") labelled = true;
    else { out.unread.push("a sum with its first number missing"); }
    toks = toks.slice(1);
  }
  let asks = false;
  if (toks.at(-1)?.t === "blank" && toks.at(-2)?.t === "rel") { toks = toks.slice(0, -2); asks = true; }
  if (toks.at(-1)?.t === "rel") { toks = toks.slice(0, -1); asks = true; }
  if (!toks.length) return;
  const firstRel = toks.findIndex((t) => t.t === "rel");
  const and = toks.findIndex((t, i) => t.t === "op" && t.op === "and" && (firstRel < 0 || i > firstRel));
  if (and >= 0) {
    addRun(toks.slice(0, and), cutLeft, false, out);
    addRun(toks.slice(and + 1), false, cutRight, out);
    return;
  }
  const parts: Tok[][] = [[]];
  const rels: Run["rels"] = [];
  for (const t of toks) {
    if (t.t === "rel") { rels.push({ rel: t.rel, soft: t.soft }); parts.push([]); } else parts.at(-1)!.push(t);
  }
  if (toks.some((t) => t.t === "blank")) { out.unread.push("a missing number"); return; }
  try {
    out.runs.push({ sides: parts.map(sideOf), rels, cut: cutLeft || cutRight, asks, labelled });
  } catch (e) {
    if (e instanceof Unreadable) out.unread.push("a sum the rules cannot read");
    else throw e;
  }
}

export const numText = (n: Num) => (n.form === "word" ? withUnit(fmt(n.v, n.places > 0), n.unit) : n.unit && !/[a-z°²]/i.test(n.text) && "$€£".includes(n.unit.label) ? n.text : n.text.replace(/\s+/g, " "));

function withUnit(s: string, u: Unit | null) {
  if (!u) return s;
  return "$€£".includes(u.label) ? u.label + s : `${s} ${u.label}`;
}

export function render(e: Expr): string {
  switch (e.k) {
    case "num": return numText(e.num);
    case "neg": return `−${render(e.a)}`;
    case "group": return `(${render(e.a)})${e.unit ? ` ${e.unit.label}` : ""}`;
    case "rem": return `${render(e.q)} remainder ${render(e.r)}`;
    case "bin": return `${render(e.a)} ${e.op === "-" ? "−" : e.op} ${render(e.b)}`;
  }
}

const usesDecimal = (t: Trace) => t.literals.some((l) => l.num.form === "dec" || l.num.places > 0 || l.num.text.includes("$"));

export function showVal(s: Side): string {
  if (s.val.rem) return `${fmt(s.val.rem.q)} remainder ${fmt(s.val.rem.r)}`;
  return withUnit(fmt(s.val.v, usesDecimal(s.trace)), s.val.unit);
}

export type Same = { ok: true } | { ok: false; why: "value" | "unit" | "unknown" };

/** Equal by value. When both sides name a unit, the unit must agree too. */
export function same(a: Val, b: Val): Same {
  if (a.rem && b.rem) return a.rem.q.n === b.rem.q.n && a.rem.r.n === b.rem.r.n ? { ok: true } : { ok: false, why: "value" };
  if (a.rem || b.rem) {
    const rem = (a.rem ?? b.rem)!;
    const other = a.rem ? b : a;
    const d = other.division;
    if (!d || !isInt(d.a) || !isInt(d.b)) return rem.r.n === 0n && eq(rem.q, other.v) ? { ok: true } : { ok: false, why: d ? "unknown" : "value" };
    const ok = isInt(rem.q) && isInt(rem.r) && rem.r.n >= 0n && rem.r.n < d.b.n && rem.q.n * d.b.n + rem.r.n === d.a.n;
    return ok ? { ok: true } : { ok: false, why: "value" };
  }
  if (a.unit && b.unit) {
    if (!sameDims(a.unit, b.unit)) return { ok: false, why: "unit" };
    return eq(mul(a.v, a.unit.factor), mul(b.v, b.unit.factor)) ? { ok: true } : { ok: false, why: eq(a.v, b.v) ? "unit" : "value" };
  }
  return eq(a.v, b.v) ? { ok: true } : { ok: false, why: "value" };
}

export type Claim = { ok: true } | { ok: false; reason: string; unsure: boolean; chain: boolean };

/** Is every relation of a run true? The first false one gives the reason. */
export function checkRun(run: Run): Claim {
  for (let i = 0; i < run.rels.length; i++) {
    const a = run.sides[i]!;
    const b = run.sides[i + 1]!;
    const { rel, soft } = run.rels[i]!;
    const chain = run.rels.length > 1;
    const bad = (reason: string, unsure = false): Claim => ({ ok: false, reason, unsure, chain });
    if (rel === "=" || rel === "≠") {
      const s = same(a.val, b.val);
      if (rel === "≠" ? !s.ok : s.ok) continue;
      if (rel === "≠") return bad(`${a.text} and ${b.text} are the same.`);
      if (!s.ok && s.why === "unknown") return bad(`The rules cannot compare ${a.text} with ${b.text}.`, true);
      if (!s.ok && s.why === "unit") return bad(`${a.plain ? a.text : `${a.text} is ${showVal(a)}`}, not ${b.text}. The units are different.`);
      if (soft && a.plain && b.plain) return bad(`${a.text} is not ${b.text}.`, true);
      // "30% is 3 × 8 = 24" names a thing, it does not say that 30% equals 24
      return bad(falseEquals(a, b), soft && a.plain);
    }
    const base = (s: Side) => (a.val.unit && b.val.unit ? mul(s.val.v, s.val.unit!.factor) : s.val.v);
    const c = cmp(base(a), base(b));
    if (rel === "≈") {
      if (c === 0) continue;
      const lit = b.expr.k === "num" ? b.expr.num : null;
      if (!lit) return bad(`The rules cannot tell how close ${b.text} has to be.`, true);
      let place = -lit.places;
      if (!lit.places && isInt(lit.v)) while (place < 12 && lit.v.n !== 0n && lit.v.n % 10n ** BigInt(place + 1) === 0n) place++;
      if (eq(roundTo(base(a), place), base(b))) continue;
      return lit.places ? bad(`${a.text} rounded to ${lit.places} decimal ${lit.places === 1 ? "place" : "places"} is ${fmt(roundTo(base(a), place), true)}, not ${b.text}.`) : bad(`The rules cannot tell if ${b.text} is close enough to ${a.text}.`, true);
    }
    const holds = rel === "<" ? c < 0 : rel === ">" ? c > 0 : rel === "≤" ? c <= 0 : c >= 0;
    if (!holds) return bad(`${a.text} ${rel} ${b.text} is not true.`);
  }
  return { ok: true };
}

function falseEquals(a: Side, b: Side): string {
  const d = a.val.division;
  if (d && isInt(d.a) && isInt(d.b) && d.b.n > 0n && d.a.n >= 0n && b.plain && d.a.n % d.b.n !== 0n) {
    return `${a.text} is ${d.a.n / d.b.n} remainder ${d.a.n % d.b.n}, not ${b.text}.`;
  }
  if (b.plain && !a.plain) return `${a.text} is ${showVal(a)}, not ${b.text}.`;
  if (a.plain && !b.plain) return `${b.text} is ${showVal(b)}, not ${a.text}.`;
  if (a.plain) return `${a.text} is not equal to ${b.text}.`;
  return `${a.text} is ${showVal(a)}, but ${b.text} is ${showVal(b)}. Both sides of an equals sign must have the same value.`;
}
