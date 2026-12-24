import { findSkills, remember } from './skills.ts'

export type Hedge = 'over' | 'under' | null
export type Direction = 'up' | 'down' | null

export interface Claim {
  type: 'number' | 'skill' | 'name'
  /** Claims with one key say the same thing: "40 percent" and "40%" are both `%:40`. */
  key: string
  /** A correction may only swap a claim for another of the same unit. */
  unit: string
  start: number
  end: number
  /** Where the hedge in front begins, so "nearly 40%" is swapped as a whole. */
  from: number
  hedge: Hedge
  direction: Direction
  /** What the number counts or measures, as word stems. */
  about: Set<string>
  /** A length of service, which the whole resume line describes. */
  years?: boolean
}

const SMALL = 'two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(' ')
const TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split(' ')
const TIMES: [RegExp, number][] = [[/^doubl/i, 2], [/^tripl/i, 3], [/^quadrupl/i, 4], [/hal[fv]/i, 0.5]]
const SCALE: Record<string, number> = { k: 1e3, thousand: 1e3, m: 1e6, million: 1e6, b: 1e9, bn: 1e9, billion: 1e9 }

const DIGITS = /(?<![\w.])([$€£])?(\d+(?:,\d{3})*(?:\.\d+)?)(?:(k|m|bn|b)(?![a-z])|\s(thousand|million|billion)\b)?(\s?%|\s?percent\b|x\b)?(\+)?(?!\w)/gi
const WORDS = new RegExp(`\\b(?:(${TENS.join('|')})(?:-(one|${SMALL.slice(0, 8).join('|')}))?|(${SMALL.join('|')})|(a dozen))\\b(\\s?percent\\b|%)?`, 'gi')
const VAGUE = /\b(dozens|hundreds|thousands|millions|billions|doubl(?:ed|ing|e)|tripl(?:ed|ing|e)|quadrupl(?:ed|ing|e)|halv(?:ed|ing|e)|(?:in|by) half)\b/gi

const OVER = /\b(?:over|more than|above|at least|upwards of|exceeding)\s+$/i
const UNDER = /\b(?:nearly|almost|up to|close to|just under|under|less than|as many as|as much as)\s+$/i

const DOWN = /\b(?:cut|cuts|cutting|reduc\w+|lower\w*|decreas\w+|drop\w*|fell|falling|shr[iau]nk\w*|trim\w*|slash\w*|halv\w+|sav(?:ed|ing)|down)\b/i
const UP = /\b(?:rais\w+|grew|grow\w*|increas\w+|lift\w*|boost\w*|gain\w*|rose|rising|up|doubl\w+|tripl\w+)\b/i

const STOP = new Set(
  ('a an the and or of to in on at by for from with into over under per as is was were be been it its this that these those my our their who which while then ' +
    'about around nearly almost up down more less than least each every all via using use used after before across within so ' +
    'helped help built build made make did do ran run led managed improved improving improve drove').split(' '),
)
const NOUN_PHRASE_ENDS = new Set('a an the and or of to in on at by for from with into per as who which while then each every via using after before across within'.split(' '))

export function stem(word: string): string {
  const w = word.toLowerCase().replace(/['’]s$/, '')
  if (w.length > 4 && w.endsWith('ies')) return w.slice(0, -3) + 'y'
  let s = w
  if (s.length > 5 && s.endsWith('ing')) s = s.slice(0, -3)
  else if (s.length > 4 && s.endsWith('ed')) s = s.slice(0, -2)
  else if (s.length > 3 && s.endsWith('s') && !s.endsWith('ss')) s = s.slice(0, -1)
  if (s !== w && /([b-df-hj-np-tv-z])\1$/.test(s) && !/(ss|ll)$/.test(s)) s = s.slice(0, -1)
  return s.length > 3 && s.endsWith('e') ? s.slice(0, -1) : s
}

export const words = (text: string) => text.match(/[A-Za-z][A-Za-z'’]*/g) ?? []

const DIRECTION = new RegExp(`^(?:${DOWN.source}|${UP.source})$`, 'i')
export const stems = remember((text: string) => new Set(words(text).filter((w) => !STOP.has(w.toLowerCase()) && !DIRECTION.test(w)).map(stem)))

/** The words of a line that carry meaning, with every plain filler word left out. */
const FILLER = new Set([...STOP, ...'also both such where what how since until present i we he she they'.split(' ')])
export function contentWords(text: string, taken: { start: number; end: number }[] = []) {
  return [...text.matchAll(/[A-Za-z][A-Za-z'’]*/g)]
    .map((m) => ({ key: stem(m[0]), start: m.index, end: m.index + m[0].length }))
    .filter((w) => !FILLER.has(text.slice(w.start, w.end).toLowerCase()) && !taken.some((c) => w.start < c.end && c.start < w.end))
}

/** Every word stem of a line. */
export const vocabulary = remember((text: string) => new Set(words(text).map(stem)))

const BREAK = /[,;:.()]\s|\s(?:and|while|then|which)\s|\s(?=by\s\w+ing\b)/gi

/** The part of the sentence the number sits in. */
function clause(text: string, start: number, end: number): string {
  let [from, to] = [0, text.length]
  for (const m of text.matchAll(BREAK)) {
    if (m.index + m[0].length <= start) from = m.index + m[0].length
    else if (m.index >= end) {
      to = m.index
      break
    }
  }
  return text.slice(from, to)
}

/** The things a plain count counts: "12 weekly reports from Excel" gives "weekly reports". */
function counted(text: string, end: number): string {
  const out: string[] = []
  for (const m of text.slice(end).matchAll(/([A-Za-z][A-Za-z'’]*)|[,;:.()\d]/g)) {
    if (!m[1] || NOUN_PHRASE_ENDS.has(m[1].toLowerCase())) break
    out.push(m[1])
  }
  return out.join(' ')
}

function numberClaim(text: string, unit: string, value: number | string, start: number, end: number, plus = false): Claim {
  const before = text.slice(0, start)
  const over = OVER.exec(before)
  const under = UNDER.exec(before)
  const part = clause(text, start, end)
  const count = unit === 'n'
  const years = count && /^\s*(?:years?|yrs?)\b/i.test(text.slice(end))
  return {
    type: 'number',
    key: `${unit}:${value}`,
    unit,
    start,
    end,
    from: (over ?? under)?.index ?? start,
    hedge: over || plus ? 'over' : under ? 'under' : null,
    direction: count || unit === 'year' ? null : DOWN.test(part) ? 'down' : UP.test(part) ? 'up' : null,
    about: unit === 'year' ? new Set() : stems(years ? part.slice(part.lastIndexOf(text.slice(start, end))).replace(/\b(?:years?|yrs?|experience)\b/gi, '') : count ? counted(text, end) : part),
    years,
  }
}

export const numbers = remember((text: string): Claim[] => {
  const out: Claim[] = []
  for (const m of text.matchAll(DIGITS)) {
    const [all, money, digits, letter, word, suffix, plus] = m
    const scale = SCALE[(letter ?? word ?? '').toLowerCase()] ?? 1
    // Rounding hides the float noise of 1.2 * 1e6 and the like.
    const value = Number((Number(digits!.replaceAll(',', '')) * scale).toPrecision(12))
    const year = !money && !letter && !word && !suffix && !plus && /^(19|20)\d\d$/.test(digits!)
    const unit = money ?? (suffix ? (suffix.toLowerCase() === 'x' ? 'x' : '%') : year ? 'year' : 'n')
    out.push(numberClaim(text, unit, value, m.index, m.index + all.length, !!plus))
  }
  for (const m of text.matchAll(WORDS)) {
    const [all, tens, one, small, , percent] = m
    const units = one ? (one.toLowerCase() === 'one' ? 1 : SMALL.indexOf(one.toLowerCase()) + 2) : 0
    const value = tens ? (TENS.indexOf(tens.toLowerCase()) + 2) * 10 + units : small ? SMALL.indexOf(small.toLowerCase()) + 2 : 12
    out.push(numberClaim(text, percent ? '%' : 'n', value, m.index, m.index + all.length))
  }
  for (const m of text.matchAll(VAGUE)) {
    const times = TIMES.find(([re]) => re.test(m[0]))
    out.push(numberClaim(text, times ? 'x' : 'vague', times ? times[1] : m[0].toLowerCase(), m.index, m.index + m[0].length))
  }
  return out.sort((a, b) => a.start - b.start)
})

const plain = { hedge: null, direction: null, about: new Set<string>() } as const

export const skills = remember((text: string): Claim[] =>
  findSkills(text).map((h) => ({ type: 'skill', key: h.skill.name, unit: 'skill', start: h.start, end: h.end, from: h.start, ...plain })))

/**
 * Words written as names that the skill list does not know: a capital inside a sentence, capitals
 * throughout, or a mixed form such as "eBay". With `everyWord` a capital at the start counts too.
 */
export function names(text: string, taken: Claim[], everyWord = false): Claim[] {
  const out: Claim[] = []
  for (const m of text.matchAll(/[A-Za-z][A-Za-z0-9'’]*/g)) {
    const [start, end] = [m.index, m.index + m[0].length]
    if (m[0] === 'I' || (m[0] === 'A' && !everyWord)) continue
    if (taken.some((c) => start < c.end && c.start < end)) continue
    const opens = start === 0 || /[.!?:]\s*$/.test(text.slice(0, start))
    const capital = /^[A-Z]/.test(m[0]) && (everyWord || !opens)
    if (capital || /[a-z0-9][A-Z]/.test(m[0]) || /^[A-Z]{2,}/.test(m[0])) {
      out.push({ type: 'name', key: stem(m[0]), unit: 'name', start, end, from: start, ...plain })
    }
  }
  return out
}

export function allClaims(text: string): Claim[] {
  const known = [...numbers(text), ...skills(text)]
  return [...known, ...names(text, known)].sort((a, b) => a.start - b.start)
}
