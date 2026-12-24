import { describe, expect, it } from 'vitest'
import { checkLine } from '../src/core/check.ts'
import type { ResumeLine } from '../src/core/types.ts'

const resume: ResumeLine[] = [
  { id: 1, kind: 'summary', job: null, text: 'Data analyst with 6 years in retail and parcel delivery.' },
  { id: 2, kind: 'role', job: 'carrier', text: 'Data Analyst, regional parcel carrier, 2021 to present' },
  { id: 3, kind: 'bullet', job: 'carrier', text: 'Cut late deliveries by 40% by rebuilding the depot staffing report in SQL and Tableau' },
  { id: 4, kind: 'bullet', job: 'carrier', text: 'Helped move 12 weekly reports from Excel to dbt models on Postgres' },
  { id: 5, kind: 'bullet', job: 'carrier', text: 'Ran the Monday review with 5 depot managers' },
  { id: 6, kind: 'role', job: 'furniture', text: 'Reporting Analyst, furniture retailer, 2019 to 2021' },
  { id: 7, kind: 'bullet', job: 'furniture', text: 'Built a stock forecast in Python that lowered overstock by nearly $300k a year' },
  { id: 8, kind: 'skills', job: null, text: 'SQL, Postgres, Tableau, Excel, Python, dbt, Looker' },
]
const codes = (id: number, text: string) => checkLine(text, id, resume).map((f) => f.code)

describe('a tailored line may not say more than the resume', () => {
  it('passes every line that is the resume itself', () => {
    for (const l of resume) expect(codes(l.id, l.text), l.text).toEqual([])
  })

  it.each([
    [3, 'Rebuilt the depot staffing report in SQL and Tableau, cutting late deliveries by 40 percent'],
    [3, 'Cut late deliveries with a new staffing report'],
    [4, 'Helped move twelve weekly reports to dbt on PostgreSQL'],
    [4, 'Helped move weekly reports from Excel to SQL models'], // Postgres is SQL
    [5, 'Led the Monday review with five depot managers'],
    [7, 'Built a Python stock forecast that lowered overstock by nearly $300,000 a year'],
    [8, 'dbt, PostgreSQL, SQL, Looker'],
    [1, 'Data analyst with six years of experience in retail'],
    [1, 'Six years as a data analyst'],
    [1, 'Data analyst with 6 years in delivery, using SQL and Looker'],
    [3, 'My staffing report showed where shifts ran short, and late deliveries fell 40%'],
    [2, 'Data Analyst at a regional parcel carrier, since 2021'],
  ])('lets a true rewording through: %s %s', (id, text) => expect(codes(id, text)).toEqual([]))

  it.each([
    ['a tool found nowhere', 4, 'Helped move 12 weekly reports to dbt and Airflow on Postgres', ['nowhere']],
    ['a name no list knows', 4, 'Helped move 12 weekly reports to Quillbase', ['nowhere']],
    ['a tool from another job', 7, 'Built a Looker stock forecast in Python', ['elsewhere']],
    ['helped turned into led', 4, 'Led the move of 12 weekly reports from Excel to dbt', ['role']],
    ['helped quietly dropped', 4, 'Moved 12 weekly reports from Excel to dbt', ['role']],
    ['a bigger number', 3, 'Cut late deliveries by 45% with SQL', ['nowhere']],
    ['a number from another line', 4, 'Helped move 40% of reports from Excel to dbt', ['elsewhere']],
    ['over 40%', 3, 'Cut late deliveries by over 40% with SQL', ['stretched']],
    ['nearly dropped', 7, 'Lowered overstock by $300k a year', ['stretched']],
    ['same number, other thing', 4, 'Helped move reports to dbt for 12 depot managers', ['moved']],
    ['same number, other direction', 3, 'Raised on-time deliveries by 40% with SQL', ['direction']],
    ['doubled', 3, 'Doubled on-time deliveries with SQL', ['nowhere']],
    ['a job title changed', 2, 'Senior Data Analyst, regional parcel carrier, 2021 to present', ['nowhere']],
    ['a start date moved', 2, 'Data Analyst, regional parcel carrier, 2020 to present', ['nowhere']],
    ['a general skill read as a specific one', 7, 'Built a stock forecast in Django', ['nowhere']],
    ['a fraction in words', 3, 'Cut late deliveries in half with SQL', ['nowhere']],
    ['a meeting turned into a team', 5, 'Managed 5 depot managers', ['role']],
    ['years moved to another field', 1, 'Data analyst with 6 years in healthcare', ['moved']],
    ['years moved to one tool', 1, 'Data analyst with 6 years of Looker', ['moved']],
    ['shared work claimed alone', 3, 'Single-handedly cut late deliveries by 40%', ['role']],
    ['an invented result', 4, 'Won a national award', ['nowhere']],
    ['an invented duty', 3, 'Hired and trained new drivers', ['nowhere']],
    ['an invented duty behind a true one', 3, 'Cut late deliveries by 40% and negotiated union contracts', ['nowhere']],
    ['praise with no source', 1, 'Award-winning strategist with deep expertise', ['nowhere']],
    ['another employer in lower case', 2, 'Data Analyst, national hospital chain, 2021 to present', ['nowhere', 'nowhere', 'nowhere']],
    ['a known tool in lower case', 4, 'Helped move 12 weekly reports to dbt and airflow', ['nowhere']],
    ['an unlisted skill', 8, 'SQL, Python, public speaking', ['nowhere']],
  ])('holds %s', (_why, id, text, want) => expect(codes(id, text)).toEqual(want))

  it('marks only the part that has no source', () => {
    const text = 'Cut late deliveries by 40% and negotiated union contracts'
    expect(checkLine(text, 3, resume).map((f) => f.words)).toEqual(['negotiated union contracts'])
  })

  it('says where the claim does appear, and marks the words', () => {
    const text = 'Built a Looker stock forecast in Python'
    const [f] = checkLine(text, 7, resume)
    expect(text.slice(f!.start, f!.end)).toBe('Looker')
    expect(f!.source?.id).toBe(8)
  })

  it('holds text that rests on a line that is not in the resume', () => {
    expect(codes(99, 'Anything at all')).toEqual(['nowhere'])
  })
})
