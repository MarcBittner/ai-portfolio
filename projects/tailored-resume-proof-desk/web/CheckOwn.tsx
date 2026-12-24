import { useMemo, useState } from 'react'
import { compare } from '../src/core/paste.ts'
import { Marked, Reasons } from './Marked.tsx'

const MINE = `Summary
Bookkeeper with 4 years in construction

Experience
Bookkeeper, roofing contractor, 2021 - present
- Closed the monthly books in QuickBooks and cut invoice errors by 30%
- Helped set up payroll for 18 roofers
Accounts Assistant, garden centre, 2019 - 2021
- Matched 200 supplier invoices a month in Excel

Skills
QuickBooks, Excel, payroll`

const TAILORED = `Summary
Senior bookkeeper with 4 years in construction

Experience
Bookkeeper, roofing contractor, 2021 - present
- Cut invoice errors by over 30% and closed the monthly books in QuickBooks
- Managed payroll for 18 roofers in NetSuite
Accounts Assistant, garden centre, 2019 - 2021
- Checked 200 supplier invoices a month in Excel

Skills
QuickBooks, Excel, payroll`

export function CheckOwn() {
  const [mine, setMine] = useState('')
  const [tailored, setTailored] = useState('')
  const lines = useMemo(() => (mine.trim() && tailored.trim() ? compare(mine, tailored) : null), [mine, tailored])
  const held = lines?.filter((l) => l.findings.length) ?? []
  return (
    <main className="own">
      <h2>Check your own</h2>
      <p>Paste your resume and a tailored version of it. Both stay in this browser: nothing on this screen is sent anywhere or kept.</p>
      <div className="two">
        <label>Your resume<textarea rows={14} maxLength={20000} value={mine} onChange={(e) => setMine(e.target.value)} /></label>
        <label>The tailored version<textarea rows={14} maxLength={20000} value={tailored} onChange={(e) => setTailored(e.target.value)} /></label>
      </div>
      <div className="row">
        <button onClick={() => { setMine(MINE); setTailored(TAILORED) }}>Fill in an example</button>
        <button className="link" onClick={() => { setMine(''); setTailored('') }}>Clear both</button>
      </div>
      {lines && (
        <section aria-live="polite">
          <p className={`verdict ${held.length ? 'bad' : 'good'}`}>
            {held.length ? `${held.length} of ${lines.length} lines ${held.length === 1 ? 'says' : 'say'} more than your resume does.` : `All ${lines.length} lines are backed by your resume.`}
          </p>
          <ol className="page">
            {lines.map((l, i) => (
              <li key={i} className={`line ${l.kind} ${l.findings.length ? 'held' : ''}`}>
                <div className="words">
                  <p className="text"><Marked text={l.text} findings={l.findings} /></p>
                  {l.source && l.source.text !== l.text && <p className="from"><span>In your resume:</span> {l.source.text}</p>}
                </div>
                <div className="margin">{l.findings.length > 0 && <Reasons findings={l.findings} />}</div>
              </li>
            ))}
          </ol>
        </section>
      )}
    </main>
  )
}
