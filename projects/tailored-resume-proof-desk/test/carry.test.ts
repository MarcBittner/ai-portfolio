import { describe, expect, it } from 'vitest'
import { carry, planCorrection } from '../src/core/carry.ts'
import type { CopyLines, ResumeLine } from '../src/core/types.ts'

const resume: ResumeLine[] = [
  { id: 1, kind: 'summary', job: null, text: 'Data analyst who cut late deliveries by 40%.' },
  { id: 2, kind: 'role', job: 'carrier', text: 'Data Analyst, parcel carrier, 2021 to present' },
  { id: 3, kind: 'bullet', job: 'carrier', text: 'Cut late deliveries by 40% with a staffing report in SQL' },
  { id: 4, kind: 'bullet', job: 'carrier', text: 'Helped move 12 reports to dbt' },
]
const corrected = 'Cut late deliveries by 14% with a staffing report in SQL'
const copy = (id: number, text: string, origin: 'resume' | 'app' | 'you', sent = false, resumeLineId = 3): CopyLines => ({
  id, sent, lines: [{ id: id * 10, resumeLineId, text, origin, leftOut: false }],
})
const plan = (c: CopyLines, line = 3, text = corrected) => planCorrection(resume, line, text, [c])[0]

describe('carrying a correction', () => {
  it('swaps the one fact that changed and keeps the rest of the wording', () => {
    expect(carry('A staffing report in SQL cut late deliveries by 40%', resume[2]!.text, corrected))
      .toBe('A staffing report in SQL cut late deliveries by 14%')
  })
  it('will not guess when two facts of one kind changed', () => {
    expect(carry('Cut A by 40% and B by 10%', 'Cut A by 40% and B by 10%', 'Cut A by 14% and B by 12%')).toBeNull()
  })
  it('updates a line that was copied from the resume', () => {
    expect(plan(copy(1, resume[2]!.text, 'resume'))).toMatchObject({ outcome: 'updated', after: corrected })
  })
  it('updates wording the app wrote', () => {
    expect(plan(copy(1, 'A SQL staffing report cut late deliveries by 40%', 'app')))
      .toMatchObject({ outcome: 'updated', after: 'A SQL staffing report cut late deliveries by 14%' })
  })
  it('asks before touching wording the person wrote, and offers the new line', () => {
    expect(plan(copy(1, 'Late deliveries fell 40% after my staffing report', 'you')))
      .toMatchObject({ outcome: 'asks', after: 'Late deliveries fell 14% after my staffing report' })
  })
  it('leaves a line alone when it never used the changed fact', () => {
    expect(plan(copy(1, 'Wrote the staffing report in SQL', 'you'))).toMatchObject({ outcome: 'still true' })
  })
  it('never changes a sent copy, and says what went out', () => {
    expect(plan(copy(1, resume[2]!.text, 'resume', true))).toMatchObject({ outcome: 'sent', before: resume[2]!.text })
  })
  it('finds a line elsewhere that leaned on the changed fact', () => {
    // The summary keeps its own 40%, so a tailored summary is still backed by it.
    expect(plan(copy(1, 'Analyst who cut late deliveries by 40%', 'app', false, 1))).toBeUndefined()
    const noNumber = resume.map((l) => (l.id === 1 ? { ...l, text: 'Data analyst.' } : l))
    expect(planCorrection(noNumber, 3, corrected, [copy(1, 'Analyst who cut late deliveries by 40%', 'app', false, 1)])[0])
      .toMatchObject({ outcome: 'updated', after: 'Analyst who cut late deliveries by 14%' })
  })
  it('releases a held line when the proof is added to the resume', () => {
    expect(plan(copy(1, 'Helped move 12 reports to dbt and Airflow', 'app', false, 4), 4, 'Helped move 12 reports to dbt, scheduled in Airflow'))
      .toMatchObject({ outcome: 'released' })
  })
})
