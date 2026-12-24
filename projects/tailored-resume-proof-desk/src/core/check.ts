import { type Claim, contentWords, names, numbers, skills, stem, stems, vocabulary, words } from './claims.ts'
import { proven, remember } from './skills.ts'
import type { Finding, FindingCode, LineKind, ResumeLine } from './types.ts'

const CLAUSE_START = String.raw`(?:^|[,;.]\s|\b(?:and|who|then|while)\s)`
const LED = new RegExp(`${CLAUSE_START}(led|managed|owned|headed|directed|spearheaded|oversaw|championed)\\b`, 'i')
const LED_TOO = new RegExp(`${CLAUSE_START}(led|managed|owned|headed|directed|spearheaded|oversaw|championed|ran|chaired|supervised)\\b`, 'i')
const HELPED = /\b(helped|helping|assisted|assisting|contributed to|participated in|took part in|part of the team)\b/i
const PEOPLE = String.raw`(?:teams?|people|staff|managers|analysts|engineers|developers|designers|employees|assistants|interns)`
const LED_PEOPLE = new RegExp(String.raw`\b(led|managed|headed|directed|oversaw|supervised)\s(?:(?!with|for|to|of|at|in|on|from|by)[\w-]+\s){0,4}${PEOPLE}\b`, 'i')
const ALONE = /\b(single-handedly|solely|on my own|by myself|from scratch)\b/i
const RANK = /\b(senior|principal|staff engineer|lead|head of|director|manager|expert|certified|licensed)\b/gi

/** Lines whose facts may be used anywhere, so the whole resume backs them. */
const OPEN: LineKind[] = ['summary', 'skills', 'education']

/** Where one statement in a line ends and the next begins. */
const STATEMENT = /[,;:.]\s+|\s(?:and|while|then|which|who|but)\s/gi

const knows = remember((text: string) => proven(skills(text).map((s) => s.key)))
const share = (a: Set<string>, b: Set<string>) => a.size === 0 || b.size === 0 || [...a].some((w) => b.has(w))
const place = (l: ResumeLine) => ({ summary: 'your summary', role: 'a job title line', bullet: 'another line', skills: 'your skills line', education: 'your education' })[l.kind]

/**
 * What a tailored line claims that the resume does not back: numbers, tools, names, level of
 * responsibility, and whole statements that share no word with the resume. It works by rules, so
 * no findings means that none of these was seen, not that the line is proved true.
 */
export function checkLine(text: string, resumeLineId: number | null, resume: ResumeLine[], as?: LineKind): Finding[] {
  const rest = resume.find((l) => l.id === resumeLineId)
  const kind = as ?? rest?.kind
  if (!kind || (!rest && !OPEN.includes(kind))) {
    return [{ code: 'nowhere', words: text, start: 0, end: text.length, message: 'No line in your resume says anything like this.' }]
  }
  if (rest?.text === text) return []

  const open = OPEN.includes(kind)
  const own = open ? resume : [rest!]
  const job = open ? resume : resume.filter((l) => l.id === rest!.id || (rest!.job !== null && l.job === rest!.job))
  const found: Finding[] = []
  const add = (code: FindingCode, c: { start: number; end: number }, message: string, source?: ResumeLine) => {
    if (found.some((f) => c.start < f.end && f.start < c.end)) return
    found.push({ code, words: text.slice(c.start, c.end), start: c.start, end: c.end, message, ...(source && { source: { id: source.id, text: source.text } }) })
  }

  for (const c of numbers(text)) checkNumber(text, c, own, resume, add)

  const named = skills(text)
  for (const c of named) {
    const word = text.slice(c.start, c.end)
    const has = (l: ResumeLine) => knows(l.text).has(c.key)
    if (job.some(has)) continue
    const other = resume.find(has)
    if (other) add('elsewhere', c, `${word} is in ${place(other)}, but not under this job.`, other)
    else add('nowhere', c, `${word} is nowhere in your resume.`)
  }

  const taken = [...numbers(text), ...named]
  const inJob = (key: string) => job.some((l) => vocabulary(l.text).has(key))
  // In a job title line every word is a fact: the title, the employer and the dates.
  const unknown: { key: string; start: number; end: number }[] = kind === 'role' ? contentWords(text, taken) : names(text, taken)
  for (const m of text.matchAll(RANK)) {
    if (kind === 'role' || kind === 'summary') unknown.push({ key: stem(m[0].split(' ')[0]!), start: m.index, end: m.index + m[0].length })
  }
  for (const c of unknown) {
    if (inJob(c.key)) continue
    const word = text.slice(c.start, c.end)
    const other = resume.find((l) => vocabulary(l.text).has(c.key))
    if (other) add('elsewhere', c, `"${word}" is in ${place(other)}, but not under this job.`, other)
    else add('nowhere', c, `"${word}" is nowhere in your resume.`)
  }

  if (kind === 'skills') {
    for (const m of text.matchAll(/[^,;|•·]+/g)) {
      const item = m[0].replace(/^[^:]*:/, '').trim()
      const start = text.indexOf(item, m.index)
      if (!item || skills(item).length || words(item).every((w) => inJob(stem(w)))) continue
      add('nowhere', { start, end: start + item.length }, `"${item}" is nowhere in your resume.`)
    }
  }

  checkRole(text, kind, own, add)
  if (kind !== 'skills' && kind !== 'role') {
    for (const part of statements(text)) {
      const said = contentWords(text.slice(part.start, part.end), taken.map((c) => ({ start: c.start - part.start, end: c.end - part.start })))
      // One word on its own is too little to judge: it is often the tail of a list.
      if (said.length < 2 || said.some((w) => inJob(w.key))) continue
      add('nowhere', part, open ? 'Your resume does not mention this.' : 'Your resume does not mention this under this job.')
    }
  }
  return found.sort((a, b) => a.start - b.start)
}

function statements(text: string) {
  const parts: { start: number; end: number }[] = []
  let start = 0
  for (const m of [...text.matchAll(STATEMENT), { index: text.replace(/[.\s]+$/, '').length, 0: '' }]) {
    if (m.index > start) parts.push({ start, end: m.index })
    start = m.index + m[0].length
  }
  return parts
}

type Add = (code: FindingCode, at: { start: number; end: number }, message: string, source?: ResumeLine) => void

function checkNumber(text: string, c: Claim, own: ResumeLine[], resume: ResumeLine[], add: Add) {
  const shown = text.slice(c.start, c.end)
  const same = (lines: ResumeLine[]) => lines.flatMap((l) => numbers(l.text).filter((n) => n.key === c.key).map((n) => ({ l, n })))
  let left = same(own)
  if (!left.length) {
    const other = same(resume)[0]
    if (other) return add('elsewhere', c, `${shown} belongs to another line of your resume.`, other.l)
    const alike = own.length === 1 ? numbers(own[0]!.text).filter((n) => n.unit === c.unit) : []
    const says = alike.length === 1 ? own[0]!.text.slice(alike[0]!.from, alike[0]!.end) : null
    return add('nowhere', c, says ? `Your resume says ${says}, not ${shown}.` : `${shown} is nowhere in your resume.`, own.length === 1 ? own[0] : undefined)
  }
  const first = left[0]!
  const quote = first.l.text.slice(first.n.from, first.n.end)

  left = left.filter(({ n }) => (c.hedge !== 'over' || n.hedge === 'over') && (n.hedge !== 'under' || c.hedge === 'under'))
  if (!left.length) return add('stretched', { start: c.from, end: c.end }, `Your resume says ${quote}. This says more.`, first.l)

  left = left.filter(({ l, n }) => share(c.years ? stems(l.text) : n.about, c.about))
  if (!left.length) return add('moved', c, `In your resume ${quote} is about something else.`, first.l)

  if (!left.some(({ n }) => !n.direction || !c.direction || n.direction === c.direction)) {
    const [was, now] = c.direction === 'up' ? ['down', 'up'] : ['up', 'down']
    add('direction', c, `Your resume says something went ${was} by ${shown}. This says something went ${now} by ${shown}.`, first.l)
  }
}

function checkRole(text: string, kind: LineKind, own: ResumeLine[], add: Add) {
  const only = own.length === 1 ? own[0] : undefined
  const people = LED_PEOPLE.exec(text)
  if (people && !own.some((l) => LED_PEOPLE.test(l.text))) {
    return add('role', { start: people.index, end: people.index + people[1]!.length }, `Your resume does not say you ${people[1]!.toLowerCase()} people.`, only)
  }
  const alone = ALONE.exec(text)
  if (alone && !own.some((l) => ALONE.test(l.text))) {
    return add('role', { start: alone.index, end: alone.index + alone[0].length }, `Your resume does not say you did this ${alone[0].toLowerCase()}.`, only)
  }
  const led = LED.exec(text)
  if (led && !own.some((l) => LED_TOO.test(l.text))) {
    const end = led.index + led[0].length
    const helped = only && HELPED.exec(only.text)?.[0]
    const message = helped ? `Your resume says "${helped}". This says you ${led[1]!.toLowerCase()} it.` : `Your resume does not say you ${led[1]!.toLowerCase()} this.`
    return add('role', { start: end - led[1]!.length, end }, message, only)
  }
  const helped = kind === 'bullet' ? HELPED.exec(own[0]!.text) : null
  // A line that no longer touches the shared work owes no "helped".
  if (helped && !HELPED.test(text) && share(stems(own[0]!.text), stems(text))) {
    const first = /^\S+/.exec(text)
    add('role', { start: 0, end: first?.[0].length ?? 0 }, `Your resume says "${helped[0]}". This reads as if you did it alone.`, own[0])
  }
}
