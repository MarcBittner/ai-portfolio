import { findSkills, proven, SKILL, type SkillHit } from './skills.ts'

export interface Term {
  key: string
  /** The spelling the posting uses, which is the one a literal reader looks for. */
  shown: string
  must: boolean
  /** Set when the posting offers a choice, as in "Tableau or Power BI". One of the group is enough. */
  choice?: string
}
/** `covered` is a term nobody needs, because another of the same choice stands for it. */
export type TermState = 'met' | 'covered' | 'unbacked' | 'spelling' | 'unused' | 'missing'
export interface Score {
  /** Share of the posting's terms on the page, 0 to 100. Null when the posting names none we know. */
  written: number | null
  /** The same without the terms the resume does not back. */
  backed: number | null
  terms: (Term & { state: TermState })[]
}

const BEST: TermState[] = ['met', 'unbacked', 'spelling', 'unused', 'missing', 'covered']

const NICE_HEADING = /^\W*(nice to have|nice-to-have|good to have|bonus|preferred|pluses|extras?)\b/i
const NICE_INLINE = /\b(a plus|nice to have|bonus|preferred|ideally)\b/i
const HEADING = /^[^-•*].{0,58}[^.,;]$/

function opensChoice(sentence: string, hits: SkillHit[]): boolean {
  for (let i = 0; i + 1 < hits.length; i++) {
    const between = sentence.slice(hits[i]!.end, hits[i + 1]!.start)
    if (/^\s*(\/|,?\s*or\s)\s*$/i.test(between)) return true
    if (!/^\s*,\s*$/.test(between)) return false
  }
  return false
}

export function readPosting(posting: string): Term[] {
  const terms = new Map<string, Term>()
  let nice = false
  for (const raw of posting.split('\n')) {
    const line = raw.trim()
    if (!line) continue
    if (NICE_HEADING.test(line)) nice = true
    else if (HEADING.test(line) && !findSkills(line).length) nice = false
    for (const sentence of line.split(/(?<=[.!?])\s+/)) {
      const must = !nice && !NICE_INLINE.test(sentence)
      const hits = findSkills(sentence)
      let choice: string | undefined
      for (const [i, h] of hits.entries()) {
        const next = hits[i + 1]
        const more = next !== undefined && /^\s*(,|\/|,?\s*or)\s*$/i.test(sentence.slice(h.end, next.start))
        // "A, B or C" is one choice, "A, B and C" is three needs: only an "or" ahead opens a choice.
        if (!choice && more && opensChoice(sentence, hits.slice(i))) choice = h.skill.name
        const seen = terms.get(h.skill.name)
        if (seen) {
          seen.must ||= must
          if (!choice) delete seen.choice
        } else terms.set(h.skill.name, { key: h.skill.name, shown: sentence.slice(h.start, h.end), must, ...(choice && { choice }) })
        if (!more) choice = undefined
      }
    }
  }
  return [...terms.values()]
}

interface Written {
  text: string
  unbacked: { start: number; end: number }[]
}

export function score(terms: Term[], lines: Written[], resumeSkills: Iterable<string> = []): Score {
  const known = proven(resumeSkills)
  const states = terms.map((t) => {
    let state: TermState = known.has(t.key) ? 'unused' : 'missing'
    for (const l of lines) {
      for (const h of findSkills(l.text)) {
        if (h.skill.name !== t.key) continue
        const word = l.text.slice(h.start, h.end)
        const literal = SKILL.get(t.key)!.exactCase ? word === t.shown : word.toLowerCase() === t.shown.toLowerCase()
        const proved = !l.unbacked.some((u) => h.start < u.end && u.start < h.end)
        if (literal && proved) state = 'met'
        else if (state !== 'met' && literal) state = 'unbacked'
        else if (state !== 'met' && state !== 'unbacked' && proved) state = 'spelling'
      }
    }
    return { ...t, state: state as TermState }
  })
  for (const t of states) {
    if (!t.choice) continue
    const group = states.filter((o) => o.choice === t.choice).sort((a, b) => BEST.indexOf(a.state) - BEST.indexOf(b.state))
    for (const o of group.slice(1)) o.state = 'covered'
  }
  const weight = (t: { must: boolean; state: TermState }) => (t.state === 'covered' ? 0 : t.must ? 3 : 1)
  const total = states.reduce((n, t) => n + weight(t), 0)
  const share = (...ok: TermState[]) =>
    total ? Math.round((100 * states.reduce((n, t) => n + (ok.includes(t.state) ? weight(t) : 0), 0)) / total) : null
  return { written: share('met', 'unbacked'), backed: share('met'), terms: states }
}
