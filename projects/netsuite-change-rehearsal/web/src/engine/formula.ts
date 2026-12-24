import type { Row } from './csv'

/** A file or expression this tool does not understand. Callers must hold the change, not skip the rule. */
export class Unreadable extends Error {}

/** SQL truth: null is "unknown" and lets nothing through. */
export type Truth = boolean | null

type Operand = { field: string } | { value: string }
export type Cond =
  | { op: 'and' | 'or'; parts: Cond[]; text: string }
  | { op: 'not'; part: Cond; text: string }
  | { op: 'test'; left: Operand; test: string; right: Operand[]; text: string }

interface Token {
  kind: 'field' | 'word' | 'number' | 'string' | 'sign'
  value: string
  from: number
  to: number
}

const TOKEN = /\s+|\{([\w.]+)\}|([A-Za-z_][\w.]*)|(-?\d+(?:\.\d+)?)|'((?:[^']|'')*)'|(<=|>=|<>|!=|[=<>(),])/y

function tokens(text: string): Token[] {
  const out: Token[] = []
  TOKEN.lastIndex = 0
  while (TOKEN.lastIndex < text.length) {
    const from = TOKEN.lastIndex
    const m = TOKEN.exec(text)
    if (!m) throw new Unreadable(`Cannot read the condition at "${text.slice(from, from + 24)}".`)
    const to = TOKEN.lastIndex
    if (m[1] !== undefined) out.push({ kind: 'field', value: m[1].toLowerCase(), from, to })
    else if (m[2] !== undefined) out.push({ kind: 'word', value: m[2], from, to })
    else if (m[3] !== undefined) out.push({ kind: 'number', value: m[3], from, to })
    else if (m[4] !== undefined) out.push({ kind: 'string', value: m[4].replaceAll("''", "'"), from, to })
    else if (m[5] !== undefined) out.push({ kind: 'sign', value: m[5], from, to })
  }
  return out
}

const KEYWORDS = new Set(['AND', 'OR', 'NOT', 'IN', 'IS', 'NULL', 'BETWEEN'])

export function parseCondition(text: string): Cond {
  const list = tokens(text)
  let at = 0
  let depth = 0
  const peek = () => list[at]
  const isWord = (w: string, t = peek()) => t?.kind === 'word' && t.value.toUpperCase() === w
  const isSign = (s: string) => peek()?.kind === 'sign' && peek().value === s
  const fail = (): never => {
    const t = peek()
    throw new Unreadable(t ? `Cannot read the condition at "${text.slice(t.from, t.from + 24)}".` : `The condition "${text.trim().slice(0, 40)}" ends too early.`)
  }
  const word = (w: string) => (isWord(w) ? (at++, true) : false)
  const sign = (s: string) => (isSign(s) ? (at++, true) : false)
  const span = (from: number) => text.slice(list[from].from, list[at - 1].to)

  const operand = (): Operand => {
    const t = peek() ?? fail()
    if (t.kind === 'field') return at++, { field: t.value }
    if (t.kind === 'number' || t.kind === 'string') return at++, { value: t.value }
    // In SuiteQL "tl.location" is column location of alias tl; the alias does not matter for one order.
    if (t.kind === 'word' && !KEYWORDS.has(t.value.toUpperCase()))
      return at++, { field: t.value.toLowerCase().split('.').pop()! }
    return fail()
  }
  const predicate = (): Cond => {
    const from = at
    if (sign('(')) {
      if (++depth > 50) throw new Unreadable('Cannot read a condition with more than 50 nested brackets.')
      const inner = or()
      depth--
      if (!sign(')')) fail()
      return { ...inner, text: span(from) }
    }
    const left = operand()
    if (word('IS')) {
      const not = word('NOT')
      if (!word('NULL')) fail()
      return { op: 'test', left, test: not ? 'notnull' : 'null', right: [], text: span(from) }
    }
    const not = word('NOT')
    if (word('IN')) {
      if (!sign('(')) fail()
      const right = [operand()]
      while (sign(',')) right.push(operand())
      if (!sign(')')) fail()
      return { op: 'test', left, test: not ? 'notin' : 'in', right, text: span(from) }
    }
    if (word('BETWEEN')) {
      const low = operand()
      if (!word('AND')) fail()
      const right = [low, operand()]
      return { op: 'test', left, test: not ? 'notbetween' : 'between', right, text: span(from) }
    }
    const t = peek()
    if (not || t?.kind !== 'sign' || '(),'.includes(t.value)) fail()
    at++
    return { op: 'test', left, test: t.value === '!=' ? '<>' : t.value, right: [operand()], text: span(from) }
  }
  const unary = (): Cond => {
    const from = at
    if (!word('NOT')) return predicate()
    if (++depth > 50) throw new Unreadable('Cannot read a condition with more than 50 nested NOTs.')
    const part = unary()
    depth--
    return { op: 'not', part, text: span(from) }
  }
  const chain = (op: 'and' | 'or', next: () => Cond): Cond => {
    const from = at
    const parts = [next()]
    while (word(op.toUpperCase())) parts.push(next())
    return parts.length === 1 ? parts[0] : { op, parts, text: span(from) }
  }
  const and = () => chain('and', unary)
  const or = (): Cond => chain('or', and)

  if (!list.length) throw new Unreadable('The condition is empty.')
  const result = or()
  if (at < list.length) fail()
  return result
}

const NUMBER = /^-?\d+(\.\d+)?$/

function read(o: Operand, rec: Row): string | null {
  if ('value' in o) return o.value === '' ? null : o.value
  if (!Object.hasOwn(rec, o.field)) throw new Unreadable(`Field "${o.field}" is not in the orders or the files.`)
  return rec[o.field] === '' ? null : rec[o.field]
}

function compare(a: string | null, test: string, b: string | null): Truth {
  if (a === null || b === null) return null
  const order = NUMBER.test(a) && NUMBER.test(b) ? Number(a) - Number(b) : a < b ? -1 : a > b ? 1 : 0
  switch (test) {
    case '=': return order === 0
    case '<>': return order !== 0
    case '<': return order < 0
    case '<=': return order <= 0
    case '>': return order > 0
    default: return order >= 0
  }
}

const invert = (t: Truth): Truth => (t === null ? null : !t)

export function evaluate(c: Cond, rec: Row): Truth {
  if (c.op === 'not') return invert(evaluate(c.part, rec))
  if (c.op !== 'test') {
    // Every part is read even when the answer is known, so an unknown field cannot hide behind OR.
    const parts = c.parts.map((p) => evaluate(p, rec))
    const decisive = c.op === 'or'
    if (parts.includes(decisive)) return decisive
    return parts.includes(null) ? null : !decisive
  }
  const left = read(c.left, rec)
  const right = c.right.map((o) => read(o, rec))
  const anyOf = (): Truth => {
    const hits = right.map((r) => compare(left, '=', r))
    return hits.includes(true) ? true : hits.includes(null) ? null : false
  }
  const between = (): Truth => {
    const ends = [compare(left, '>=', right[0]), compare(left, '<=', right[1])]
    return ends.includes(false) ? false : ends.includes(null) ? null : true
  }
  switch (c.test) {
    case 'null': return left === null
    case 'notnull': return left !== null
    case 'in': return anyOf()
    case 'notin': return invert(anyOf())
    case 'between': return between()
    case 'notbetween': return invert(between())
    default: return compare(left, c.test, right[0])
  }
}

/** The parts of an AND that did not hold, in the words of the file. */
export function unmet(c: Cond, rec: Row): string[] {
  if (c.op === 'and') return c.parts.flatMap((p) => unmet(p, rec))
  return evaluate(c, rec) === true ? [] : [c.text]
}

/** Reads the filter of a SuiteQL query on transactions: its WHERE and the ON of inner joins. */
export function parseFeed(sql: string): Cond {
  const text = sql
    .replace(/\/\*[\s\S]*?\*\//g, ' ')
    .replace(/--.*$/gm, ' ')
    .replace(/;\s*$/, '')
    .trim()
  const plain = text.replace(/'(?:[^']|'')*'/g, (s) => 'x'.repeat(s.length))
  const bad = /\b(UNION|GROUP\s+BY|HAVING|LEFT|RIGHT|FULL|OUTER|CROSS|EXISTS|FETCH|ROWNUM|DISTINCT|INTERSECT|MINUS|WITH)\b/i.exec(plain)
  if (bad) throw new Unreadable(`Cannot read a feed that uses ${bad[0].toUpperCase()}.`)
  const m = /^SELECT\b[\s\S]*?\bFROM\s+transaction\b(?:\s+(?:AS\s+)?(?!WHERE\b|JOIN\b|INNER\b|ORDER\b)\w+)?/i.exec(plain)
  if (!m || (plain.match(/\bSELECT\b/gi) ?? []).length > 1)
    throw new Unreadable('Cannot read the feed: it must be one SELECT on transaction without a query inside it.')
  let rest = plain.length
  const order = /\bORDER\s+BY\b/i.exec(plain)
  if (order) rest = order.index
  const where = /\bWHERE\b/i.exec(plain)
  const joinEnd = where ? where.index : rest
  const conditions: string[] = []
  const joins = plain.slice(m[0].length, joinEnd)
  const JOIN = /\s*(?:INNER\s+)?JOIN\s+transactionline\b(?:\s+(?:AS\s+)?(?!ON\b)\w+)?\s+ON\b([\s\S]*?)(?=\b(?:INNER\s+)?JOIN\b|$)/iy
  while (JOIN.lastIndex < joins.length && joins.slice(JOIN.lastIndex).trim()) {
    const j = JOIN.exec(joins)
    if (!j) throw new Unreadable('Cannot read the feed: only an inner JOIN to transactionline is understood.')
    const end = m[0].length + JOIN.lastIndex
    conditions.push(text.slice(end - j[1].length, end))
  }
  if (where) conditions.push(text.slice(where.index + 5, rest))
  if (!conditions.length) throw new Unreadable('The feed has no WHERE, so it would send each transaction.')
  const parts = conditions.map(parseCondition)
  return parts.length === 1 ? parts[0] : { op: 'and', parts, text: conditions.join(' AND ') }
}
