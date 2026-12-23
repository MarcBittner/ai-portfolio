import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

type Entry = { account: string; debit: number; credit: number }
type Break = { id: string; kind: string; ref: string; payout: string; why: string; amount: number; entry: Entry[]; posted: boolean }
type State = {
  month: string
  closed: boolean
  clearing: number
  inTransit: number
  matched: number
  open: number
  breaks: Break[]
  waiting: { ref: string; chargedOn: string; net: number }[]
  payouts: { id: string; paidOn: string; reported: number; bank: number; lines: number; breaks: number }[]
  trialBalance: Entry[]
  journal: { id: number; date: string; memo: string; adjustment: boolean; lines: Entry[] }[]
  checklist: { label: string; ok: boolean; detail: string }[]
  audit: string[]
}

const money = (c: number) => (c / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' })

const kinds: Record<string, string> = {
  fee_mismatch: 'Wrong fee',
  amount_mismatch: 'Wrong amount',
  duplicate_charge: 'Charged twice',
  missing_in_ledger: 'Not in the books',
  missing_at_processor: 'Never paid out',
  refund_not_recorded: 'Refund not booked',
  bank_short: 'Bank deposit short',
}

function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>{head.map((h) => <th key={h}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const entryRows = (lines: Entry[]) => lines.map((l) => [l.account, l.debit ? money(l.debit) : '', l.credit ? money(l.credit) : ''])

function App() {
  const [state, setState] = useState<State>()
  const [tab, setTab] = useState('Breaks')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function call(path: string, method = 'GET') {
    setBusy(true)
    try {
      const res = await fetch(path, { method })
      const body = await res.json()
      if (res.ok) {
        setState(body)
        setError('')
      } else setError(body.error)
    } catch {
      setError('The server did not answer. Try again in a moment.')
    }
    setBusy(false)
  }
  useEffect(() => void call('/api/state'), [])

  if (!state) return <main><p>{error || 'Loading November…'}</p></main>
  const unexplained = state.clearing - state.inTransit

  return (
    <main>
      <header>
        <h1>Payout close desk</h1>
        <p>Installment charges, processor payouts and bank deposits for November 2026. All data is invented.</p>
      </header>

      <section className={'banner ' + (state.closed ? 'done' : state.open ? 'bad' : 'ready')}>
        <strong>
          {state.closed
            ? 'November is closed.'
            : state.open
              ? `${state.open} ${state.open === 1 ? 'break stops' : 'breaks stop'} November from closing.`
              : 'Everything is explained. November is ready to close.'}
        </strong>
        <dl>
          <div><dt>Left in processor clearing</dt><dd>{money(state.clearing)}</dd></div>
          <div><dt>Still in transit (expected)</dt><dd>{money(state.inTransit)}</dd></div>
          <div><dt>Unexplained</dt><dd data-testid="unexplained">{money(unexplained)}</dd></div>
          <div><dt>Lines matched automatically</dt><dd>{state.matched}</dd></div>
        </dl>
      </section>

      <nav>
        {['Breaks', 'Payouts', 'Journal', 'Close month'].map((t) => (
          <button key={t} className={t === tab ? 'on' : ''} onClick={() => { setTab(t); setError('') }}>{t}</button>
        ))}
        <button className="quiet" disabled={busy} onClick={() => call('/api/reset', 'POST')}>Reset data</button>
      </nav>

      {error && <p className="error" role="alert">{error}</p>}

      {tab === 'Breaks' && (
        <div className="cards">
          {state.breaks.map((b) => (
            <article key={b.id} className={b.posted ? 'posted' : ''}>
              <h2>{kinds[b.kind]} <span>{b.ref || b.payout}</span></h2>
              <p>{b.why}</p>
              <h3>Proposed journal entry</h3>
              <Table head={['Account', 'Debit', 'Credit']} rows={entryRows(b.entry)} />
              <button disabled={busy || b.posted || state.closed} onClick={() => call(`/api/breaks/${encodeURIComponent(b.id)}/post`, 'POST')}>
                {b.posted ? 'Posted' : 'Post adjustment'}
              </button>
            </article>
          ))}
        </div>
      )}

      {tab === 'Payouts' && (
        <>
          <h2>Processor payouts against the bank</h2>
          <Table
            head={['Payout', 'Paid', 'Processor says', 'Bank received', 'Lines', 'Open breaks']}
            rows={state.payouts.map((p) => [p.id, p.paidOn, money(p.reported), money(p.bank), p.lines, p.breaks])}
          />
          <h2>Charged, not yet paid out</h2>
          <p>Charged after November 27, so the next payout should carry them. They are not breaks.</p>
          <Table head={['Installment', 'Charged', 'Expected net']} rows={state.waiting.map((w) => [w.ref, w.chargedOn, money(w.net)])} />
        </>
      )}

      {tab === 'Journal' && (
        <>
          <h2>Journal</h2>
          <p>Adjustments come first. The books as they stood before follow them.</p>
          <Table
            head={['Date', 'Entry', 'Account', 'Debit', 'Credit']}
            rows={state.journal.slice(0, 40).flatMap((e) => entryRows(e.lines).map((r, i) => [i ? '' : e.date, i ? '' : e.memo, ...r]))}
          />
          <p>Showing {Math.min(40, state.journal.length)} of {state.journal.length} entries.</p>
        </>
      )}

      {tab === 'Close month' && (
        <>
          <h2>Month-end checklist</h2>
          <ul className="checks">
            {state.checklist.map((c) => (
              <li key={c.label} className={c.ok ? 'ok' : 'no'}>
                {c.ok ? '✓' : '✗'} {c.label}
              </li>
            ))}
          </ul>
          <button disabled={busy || state.closed} onClick={() => call('/api/close', 'POST')}>{state.closed ? 'November is closed' : 'Close November'}</button>
          <a className="download" href="/api/reconciliation.csv">Download reconciliation report (CSV)</a>
          <h2>Trial balance</h2>
          <Table head={['Account', 'Debit', 'Credit']} rows={state.trialBalance.map((t) => [t.account, money(t.debit), money(t.credit)])} />
          <h2>Audit trail</h2>
          {state.audit.length ? <ul className="audit">{state.audit.map((a, i) => <li key={i}>{a}</li>)}</ul> : <p>Nothing posted yet.</p>}
        </>
      )}
    </main>
  )
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
