import { findSkills } from './skills.ts'
import type { Term } from './score.ts'

/** Same facts, in the posting's spelling: "Postgres" becomes "PostgreSQL" when the posting says so. */
export function postingSpelling(text: string, terms: Term[]): string {
  let out = text
  for (const h of findSkills(text).toReversed()) {
    const t = terms.find((x) => x.key === h.skill.name)
    if (!t || h.skill.phrase || out.slice(h.start, h.end).toLowerCase() === t.shown.toLowerCase()) continue
    out = out.slice(0, h.start) + t.shown + out.slice(h.end)
  }
  return out
}
