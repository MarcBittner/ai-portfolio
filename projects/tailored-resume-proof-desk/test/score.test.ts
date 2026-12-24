import { describe, expect, it } from 'vitest'
import { readPosting, score } from '../src/core/score.ts'
import { postingSpelling } from '../src/core/wording.ts'

const posting = `Senior data analyst
What you need
- Strong SQL and PostgreSQL
- dbt in production
Nice to have
- Airflow
- Looker is a plus`

describe('the score', () => {
  it('reads must and nice terms from the posting in its own spelling', () => {
    expect(readPosting(posting).map((t) => [t.shown, t.must])).toEqual([
      ['SQL', true], ['PostgreSQL', true], ['dbt', true], ['Airflow', false], ['Looker', false],
    ])
  })
  it('treats a line that says plus as nice even under the needs heading', () => {
    expect(readPosting('Requirements\n- SQL\n- Tableau is a plus').map((t) => t.must)).toEqual([true, false])
  })
  it('weighs must 3 and nice 1, and reads spelling literally', () => {
    // must: SQL 3 + dbt 3 of 9, PostgreSQL missed as "Postgres"; nice: Airflow 1 of 2. 7 / 11 = 64
    const s = score(readPosting(posting), [{ text: 'SQL, dbt, Postgres and Airflow', unbacked: [] }])
    expect(s.written).toBe(64)
    expect(s.terms.find((t) => t.key === 'PostgreSQL')!.state).toBe('spelling')
  })
  it('gives nothing for a term the resume does not back', () => {
    const text = 'SQL, dbt and Airflow'
    const s = score(readPosting(posting), [{ text, unbacked: [{ start: text.indexOf('Airflow'), end: text.length }] }])
    expect([s.written, s.backed]).toEqual([64, 55]) // 7/11 and 6/11
    expect(s.terms.find((t) => t.key === 'Airflow')!.state).toBe('unbacked')
  })
  it('asks for only one of "Tableau or Power BI"', () => {
    const terms = readPosting('Requirements\n- SQL\n- Tableau or Power BI')
    const s = score(terms, [{ text: 'SQL and Power BI', unbacked: [] }])
    expect(s.written).toBe(100)
    expect(s.terms.map((t) => t.state)).toEqual(['met', 'covered', 'met'])
    expect(score(terms, [{ text: 'SQL', unbacked: [] }]).written).toBe(50)
  })
  it('has no score when the posting names nothing it knows', () => {
    expect(score(readPosting('Be nice.'), []).written).toBeNull()
  })
  it('takes the spelling of the posting without adding a fact', () => {
    expect(postingSpelling('Moved reports to Postgres', readPosting(posting))).toBe('Moved reports to PostgreSQL')
  })
})
