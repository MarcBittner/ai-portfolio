import { checkLine } from './check.ts'
import { allClaims } from './claims.ts'
import type { CopyLines, Effect, ResumeLine } from './types.ts'

/**
 * Move a corrected fact into other wording: the claim that left the resume line is swapped for the
 * one that came in. Null when that takes a guess, or when the wording never used the fact.
 */
export function carry(text: string, was: string, now: string): string | null {
  const [old, fresh, here] = [allClaims(was), allClaims(now), allClaims(text)]
  const gone = old.filter((c) => !fresh.some((f) => f.key === c.key && f.hedge === c.hedge))
  const came = fresh.filter((c) => !old.some((o) => o.key === c.key && o.hedge === c.hedge))
  const swaps: { from: number; end: number; put: string }[] = []
  for (const g of gone) {
    const uses = here.filter((c) => c.key === g.key)
    if (!uses.length) continue
    const into = came.filter((c) => c.unit === g.unit)
    if (uses.length > 1 || into.length !== 1 || gone.filter((c) => c.unit === g.unit).length !== 1) return null
    swaps.push({ from: uses[0]!.from, end: uses[0]!.end, put: now.slice(into[0]!.from, into[0]!.end) })
  }
  if (!swaps.length) return null
  return swaps.sort((a, b) => b.from - a.from).reduce((t, s) => t.slice(0, s.from) + s.put + t.slice(s.end), text)
}

/** What correcting one resume line does to every tailored copy. Used by the preview and by the save. */
export function planCorrection(resume: ResumeLine[], resumeLineId: number, now: string, copies: CopyLines[]): Effect[] {
  const was = resume.find((l) => l.id === resumeLineId)!.text
  const next = resume.map((l) => (l.id === resumeLineId ? { ...l, text: now } : l))
  const effects: Effect[] = []
  for (const copy of copies) {
    for (const l of copy.lines) {
      if (l.leftOut && copy.sent) continue
      const rests = l.resumeLineId === resumeLineId
      const put = (outcome: Effect['outcome'], after: string | null = null) =>
        effects.push({ copyId: copy.id, lineId: l.id, outcome, before: l.text, after })
      const before = checkLine(l.text, l.resumeLineId, resume).length
      const after = checkLine(l.text, l.resumeLineId, next).length

      if (copy.sent) {
        if (after > before) put('sent')
      } else if (rests && l.text === was) {
        if (now !== was) put('updated', now)
      } else if (after === 0) {
        if (before > 0) put('released')
        else if (rests) put('still true')
      } else if (after > before) {
        const swapped = carry(l.text, was, now)
        const clean = swapped !== null && checkLine(swapped, l.resumeLineId, next).length === 0
        if (clean && l.origin !== 'you') put('updated', swapped)
        else if (!l.leftOut) put('asks', clean ? swapped : null)
      }
    }
  }
  return effects
}

/** For a line held by an earlier correction: the same wording with today's fact, if there is one. */
export function offer(text: string, resumeLineId: number, resume: ResumeLine[], history: Map<number, string[]>): string | null {
  const ownFirst = [...resume].sort((a, b) => Number(b.id === resumeLineId) - Number(a.id === resumeLineId))
  for (const line of ownFirst) {
    for (const old of history.get(line.id) ?? []) {
      const swapped = text === old && line.id === resumeLineId ? line.text : carry(text, old, line.text)
      if (swapped && checkLine(swapped, resumeLineId, resume).length === 0) return swapped
    }
  }
  return null
}
