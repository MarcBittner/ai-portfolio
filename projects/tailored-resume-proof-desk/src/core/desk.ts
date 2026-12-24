import { offer } from './carry.ts'
import { checkLine } from './check.ts'
import { findSkills } from './skills.ts'
import { readPosting, type Score, score } from './score.ts'
import type { CopyLine, CopyLines, Finding, ResumeLine } from './types.ts'

export interface DeskResumeLine extends ResumeLine {
  rev: number
  /** Earlier wordings, oldest first. */
  earlier: string[]
}
export interface DeskLine extends CopyLine {
  version: number
  resumeRev: number
}
export interface DeskCopy {
  id: number
  title: string
  employer: string
  posting: string
  sentAt: string | null
  lines: DeskLine[]
}
export interface Desk {
  /** True when this visit started from a new sample. */
  fresh: boolean
  model: boolean
  resume: DeskResumeLine[]
  copies: DeskCopy[]
}

export interface ReadLine extends DeskLine {
  source: DeskResumeLine
  findings: Finding[]
  /** The same wording with a corrected fact in it, when an earlier correction is why it is held. */
  offer: string | null
}
export interface ReadCopy extends Omit<DeskCopy, 'lines'> {
  lines: ReadLine[]
  score: Score
  /** Lines that would go out and say more than the resume does. */
  held: ReadLine[]
}

export const asCopyLines = (c: DeskCopy): CopyLines => ({ id: c.id, sent: c.sentAt !== null, lines: c.lines })

export function readCopy(copy: DeskCopy, resume: DeskResumeLine[]): ReadCopy {
  const history = new Map(resume.map((l) => [l.id, l.earlier]))
  const lines = copy.lines.map((l): ReadLine => {
    const findings = checkLine(l.text, l.resumeLineId, resume)
    return {
      ...l,
      findings,
      source: resume.find((r) => r.id === l.resumeLineId)!,
      offer: findings.length ? offer(l.text, l.resumeLineId, resume, history) : null,
    }
  })
  const going = lines.filter((l) => !l.leftOut)
  return {
    ...copy,
    lines,
    held: going.filter((l) => l.findings.length > 0),
    score: score(readPosting(copy.posting), going.map((l) => ({ text: l.text, unbacked: l.findings })), resume.flatMap((l) => findSkills(l.text).map((h) => h.skill.name))),
  }
}

/** The letter for an employer who already holds a line that turned out wrong. */
export function correctionNote(title: string, lines: { sent: string; now: string }[]): string {
  const one = lines.length === 1
  return [
    'Hello,',
    `I applied for the ${title} job. ${one ? 'One line' : `${lines.length} lines`} in the resume I sent ${one ? 'is' : 'are'} wrong, and I want to correct ${one ? 'it' : 'them'}.`,
    ...lines.map((l) => `It said: ${l.sent}\nIt should say: ${l.now}`),
    'I am sorry for the mistake. Thank you for your time.',
  ].join('\n\n')
}
