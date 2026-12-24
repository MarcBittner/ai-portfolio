import { useDeferredValue, useMemo } from 'react'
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

interface Both {
  mine: string
  tailored: string
}

export function CheckOwn({ mine, tailored, set }: Both & { set: (both: Both) => void }) {
  // The check may lag a keystroke behind on a slow phone. The typing may not.
  const [a, b] = [useDeferredValue(mine), useDeferredValue(tailored)]
  const lines = useMemo(() => (a.trim() && b.trim() ? compare(a, b) : null), [a, b])
  const held = lines?.filter((l) => l.findings.length) ?? []
  return (
    <main className="own">
      <h2>Check your own</h2>
      <p>Paste your resume and a tailored version of it. Both stay in this browser: nothing on this screen is sent or saved. The check starts when both boxes have text.</p>
      <div className="two">
        <label>Your resume<textarea rows={14} maxLength={20000} value={mine} onChange={(e) => set({ mine: e.target.value, tailored })} /></label>
        <label>The tailored version<textarea rows={14} maxLength={20000} value={tailored} onChange={(e) => set({ mine, tailored: e.target.value })} /></label>
      </div>
      <div className="row">
        <button onClick={() => set({ mine: MINE, tailored: TAILORED })}>Fill in an example</button>
        <button className="link" onClick={() => set({ mine: '', tailored: '' })}>Clear both</button>
      </div>
      {lines && (
        <section aria-live="polite">
          <p className={`verdict ${held.length ? 'bad' : 'good'}`}>
            {held.length ? `${held.length} of ${lines.length} lines ${held.length === 1 ? 'says' : 'say'} more than your resume does.` : `The check found nothing in these ${lines.length} lines that your resume does not say.`}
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
