import { StrictMode, useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import type { Plan, Request } from '../src/plan'
import type { Change, Difference } from '../src/release'
import type { Release } from '../src/app'
import { REASON_NAMES, STATE_NAMES } from '../src/rules'
import './style.css'

type Shown = Plan & { version: number }
interface RulesState { version: number; values: Change; history: Release[] }

async function call<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, body === undefined ? undefined : { method: 'POST', body: JSON.stringify(body) })
  const data = await res.json()
  if (!res.ok) throw new Error(data.error)
  return data as T
}

const money = (n: number) => `$${n.toLocaleString('en-US')}`
const day = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })

const START: Request = { reason: 'new-child', state: 'cedar', firstDay: '2027-03-01', weeks: 16, monthsEmployed: 26, hoursLastYear: 1900, nearbyStaff: 140, weeklyPay: 1900 }

const NUMBERS: [keyof Request, string][] = [
  ['weeks', 'Weeks away'],
  ['monthsEmployed', 'Months at the company'],
  ['hoursLastYear', 'Hours worked in the past year'],
  ['nearbyStaff', 'Coworkers within 75 miles'],
  ['weeklyPay', 'Weekly pay before tax ($)'],
]

function Employee({ version }: { version: number }) {
  const [form, setForm] = useState<Request>(START)
  const [plan, setPlan] = useState<Shown>()
  const [error, setError] = useState('')

  const show = useCallback((request: Request) => {
    call<Shown>('/api/plan', request)
      .then((p) => { setPlan(p); setError('') })
      .catch((e: Error) => { setPlan(undefined); setError(e.message) })
  }, [])

  useEffect(() => show(START), [show])

  const set = (key: keyof Request, value: string | number) => setForm({ ...form, [key]: value })
  const max = Math.max(1, ...(plan?.weeks.map((w) => w.stateP + w.company) ?? []))

  return (
    <div className="columns">
      <form className="card" onSubmit={(e) => { e.preventDefault(); show(form) }}>
        <h2>Your leave</h2>
        <label>Why are you going on leave?
          <select value={form.reason} onChange={(e) => set('reason', e.target.value)}>
            {Object.entries(REASON_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label>Where do you work?
          <select value={form.state} onChange={(e) => set('state', e.target.value)}>
            {Object.entries(STATE_NAMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label>First day away
          <input type="date" required value={form.firstDay} onChange={(e) => set('firstDay', e.target.value)} />
        </label>
        {NUMBERS.map(([key, text]) => (
          <label key={key}>{text}
            <input type="number" required value={form[key]} onChange={(e) => set(key, e.target.value === '' ? '' : Number(e.target.value))} />
          </label>
        ))}
        <button className="primary">Show my plan</button>
      </form>

      <section aria-live="polite">
        {error && <p className="card alert">{error}</p>}
        {plan && (
          <>
            <div className="card">
              <p className="headline">{plan.headline}</p>
              <ul>{plan.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
              <p className="muted">Answered with rules version {plan.version}{plan.version !== version && '. The rules have changed since: press Show my plan.'}</p>
            </div>
            {plan.needsPerson.length > 0 && (
              <div className="card alert">
                <h2>A person should look at this</h2>
                <ul>{plan.needsPerson.map((r) => <li key={r}>{r}</li>)}</ul>
              </div>
            )}
            <div className="card">
              <h2>What to send, and by when</h2>
              <div className="scroll">
                <table>
                  <thead><tr><th>By</th><th>What</th><th>To</th></tr></thead>
                  <tbody>{plan.tasks.map((t) => <tr key={t.what}><td>{day(t.by)}</td><td>{t.what}</td><td>{t.to}</td></tr>)}</tbody>
                </table>
              </div>
            </div>
            <div className="card">
              <h2>Week by week</h2>
              <p className="legend"><span className="dot state" />State pay <span className="dot company" />Company pay</p>
              <div className="scroll">
                <table>
                  <thead><tr><th>Week</th><th>Starts</th><th>Job</th><th>Pay</th><th className="barcell" /></tr></thead>
                  <tbody>
                    {plan.weeks.map((w) => (
                      <tr key={w.number}>
                        <td>{w.number}</td>
                        <td>{day(w.starts)}</td>
                        <td>{w.protected ? 'Protected' : <strong className="warn">Not protected</strong>}</td>
                        <td>{w.stateP + w.company ? money(w.stateP + w.company) : 'Unpaid'}</td>
                        <td className="barcell">
                          <div className="bar">
                            <span className="state" style={{ width: `${(w.stateP / max) * 100}%` }} />
                            <span className="company" style={{ width: `${(w.company / max) * 100}%` }} />
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  )
}

const FIELDS: [keyof Change, string][] = [
  ['cedarHealthWeeks', 'Cedar: paid weeks for own health'],
  ['larchPayRate', 'Larch: percent of pay covered'],
  ['companyParentalWeeks', 'Company: full-pay parental weeks'],
  ['federalMinHours', 'Federal: hours needed to qualify'],
]

function RuleChange({ rules, onRules }: { rules: RulesState; onRules: (r: RulesState) => void }) {
  const [draft, setDraft] = useState<Change>(rules.values)
  const [result, setResult] = useState<{ checked: number; differences: Difference[] }>()
  const [note, setNote] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => { setDraft(rules.values); setResult(undefined); setNote('') }, [rules])

  const preview = () => call<typeof result>('/api/preview', draft)
    .then((r) => { setResult(r); setMessage('') })
    .catch((e: Error) => setMessage(e.message))

  const publish = () => call<RulesState>('/api/publish', { ...draft, note })
    .then((r) => { onRules(r); setMessage(`Published version ${r.version}. The employee view now uses it.`) })
    .catch((e: Error) => setMessage(e.message))

  const worse = result?.differences.filter((d) => d.worse).length ?? 0

  return (
    <div className="columns">
      <form className="card" onSubmit={(e) => { e.preventDefault(); preview() }}>
        <h2>Draft change</h2>
        <p className="muted">Live rules: version {rules.version}</p>
        {FIELDS.map(([key, text]) => (
          <label key={key}>{text}
            <input type="number" required value={draft[key]} onChange={(e) => { setDraft({ ...draft, [key]: e.target.value === '' ? '' : Number(e.target.value) }); setResult(undefined) }} />
          </label>
        ))}
        <button className="primary">Check who is affected</button>
      </form>

      <section aria-live="polite">
        {message && <p className="card notice">{message}</p>}
        {result && (
          <div className="card">
            <p className="headline">{result.differences.length} of {result.checked} sample cases change. {worse} get less.</p>
            {result.differences.length > 0 && (
              <>
                <div className="scroll">
                  <table className="cases">
                    <thead><tr><th>Case (12 weeks away)</th><th>Today</th><th>After the change</th></tr></thead>
                    <tbody>
                      {result.differences.map((d) => (
                        <tr key={d.id}>
                          <td>{d.label}</td>
                          <td>{d.before}</td>
                          <td>{d.worse && <strong className="warn">Less: </strong>}{d.after}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <label>Sign-off note {worse ? '(required, someone gets less)' : '(optional)'}
                  <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} placeholder="Who approved it and why" />
                </label>
                <button type="button" className="primary" onClick={publish}>Publish change</button>
              </>
            )}
          </div>
        )}
        <div className="card">
          <h2>Published versions</h2>
          <ul>{[...rules.history].reverse().map((h) => <li key={h.version}>Version {h.version}: {h.note}</li>)}</ul>
          <button type="button" onClick={() => call<RulesState>('/api/reset', {}).then((r) => { onRules(r); setMessage('Rules reset to version 1.') })}>Reset rules</button>
        </div>
      </section>
    </div>
  )
}

function App() {
  const [tab, setTab] = useState<'employee' | 'rules'>('employee')
  const [rules, setRules] = useState<RulesState>()

  useEffect(() => { call<RulesState>('/api/rules').then(setRules) }, [])

  return (
    <main>
      <header>
        <h1>Going on leave: your time off and your pay</h1>
        <p>One answer for how long your job is held, what you are paid each week, and what to send. Sample rules and invented people, not legal advice.</p>
        <nav>
          <button aria-pressed={tab === 'employee'} onClick={() => setTab('employee')}>Plan my leave</button>
          <button aria-pressed={tab === 'rules'} onClick={() => setTab('rules')}>Release a rule change</button>
        </nav>
      </header>
      <div hidden={tab !== 'employee'}><Employee version={rules?.version ?? 1} /></div>
      {rules && <div hidden={tab !== 'rules'}><RuleChange rules={rules} onRules={setRules} /></div>}
    </main>
  )
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
