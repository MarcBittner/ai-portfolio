import { checkLine } from './check.ts'
import { allClaims, stems } from './claims.ts'
import { remember } from './skills.ts'
import type { Finding, LineKind, ResumeLine } from './types.ts'

const HEADINGS: [LineKind, RegExp][] = [
  ['summary', /^(professional )?(summary|profile|objective|about( me)?)$/i],
  ['bullet', /^((work|professional|relevant) )?(experience|employment|history|employment history|work history)$/i],
  ['skills', /^((technical|key|core) )?(skills|tools|technologies|competencies)$/i],
  ['education', /^(education|training|certifications?|education and training)$/i],
  ['bullet', /^(projects|volunteering)$/i],
]
const BULLET = /^\s*[-•*–·▪◦]\s*/
const DATED = /\b(19|20)\d\d\b|\bpresent\b/i

/** Splits a pasted resume into lines, and puts each achievement under the job it was written for. */
export function readResume(text: string): ResumeLine[] {
  const out: ResumeLine[] = []
  let section: LineKind = 'summary'
  let job: string | null = null
  let jobs = 0
  let open = false
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.replace(BULLET, '').replace(/\s+/g, ' ').trim()
    if (!line) {
      open = false
      continue
    }
    const heading = HEADINGS.find(([, re]) => re.test(line.replace(/:$/, '')))
    if (heading) {
      section = heading[0]
      job = null
      open = false
      continue
    }
    const bullet = BULLET.test(raw)
    const last = out.at(-1)
    if (open && last && !bullet && /^[a-z0-9(&]/.test(line) && !DATED.test(line)) {
      last.text += ` ${line}`
      continue
    }
    let kind = section
    if (!bullet && DATED.test(line) && line.length < 120 && (section === 'bullet' || (section === 'summary' && /[,|–-]/.test(line)))) {
      kind = 'role'
      section = 'bullet'
      job = `job ${++jobs}`
    }
    out.push({ id: out.length + 1, kind, job: kind === 'role' || kind === 'bullet' ? job : null, text: line })
    open = true
  }
  return out
}

export interface Compared {
  text: string
  kind: LineKind
  source: ResumeLine | null
  findings: Finding[]
}

const features = remember((text: string) => new Set([...stems(text), ...allClaims(text).map((c) => c.key)]))

function closest(text: string, among: ResumeLine[]): ResumeLine | null {
  const mine = features(text)
  let best: ResumeLine | null = null
  let most = 0.2
  for (const l of among) {
    const theirs = features(l.text)
    let both = 0
    for (const f of mine) if (theirs.has(f)) both++
    const alike = l.text === text ? 2 : (2 * both) / (mine.size + theirs.size || 1)
    if (alike > most) [best, most] = [l, alike]
  }
  return best
}

/** Holds a pasted tailored resume against the pasted original, line by line. */
export function compare(original: string, tailored: string): Compared[] {
  const resume = readResume(original)
  let job: string | null = null
  return readResume(tailored).map((l) => {
    if (l.kind === 'role') {
      const source = closest(l.text, resume.filter((r) => r.kind === 'role'))
      job = source?.job ?? null
      return { text: l.text, kind: l.kind, source, findings: checkLine(l.text, source?.id ?? null, resume, l.kind) }
    }
    const same = resume.filter((r) => r.kind === l.kind && (l.kind !== 'bullet' || job === null || r.job === job))
    const source = closest(l.text, same) ?? closest(l.text, resume.filter((r) => r.kind === 'bullet' || r.kind === l.kind))
    // A line above all headings may hold several facts, but it is still one line of the original.
    const kind = l.kind === 'summary' && !resume.some((r) => r.kind === 'role') ? 'bullet' : l.kind
    return { text: l.text, kind: l.kind, source, findings: checkLine(l.text, source?.id ?? null, resume, kind) }
  })
}
