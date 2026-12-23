import { useCallback, useEffect, useState } from 'react'
import { api, type Employee, type Estimate, type Filing, type Scenario, type Summary, type Survivor } from './api'
import { day, defaultDates, money, span } from './format'

const letters = ['A', 'B', 'C']
const planName = (plan: string) => plan.toUpperCase()
const fresh = (e: Employee): Scenario[] => defaultDates(e.milestones).map((date) => ({ date, survivor: 'None' }))

export function App() {
  const [people, setPeople] = useState<Summary[]>([])
  const [employee, setEmployee] = useState<Employee | null>(null)
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [estimates, setEstimates] = useState<Estimate[]>([])
  const [filing, setFiling] = useState<Filing | null>(null)
  const [error, setError] = useState('')

  const attempt = useCallback(async (work: () => Promise<void>) => {
    try {
      setError('')
      await work()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [])

  const open = useCallback(
    (id: string) =>
      attempt(async () => {
        const next = await api.employee(id)
        setEmployee(next)
        setScenarios(fresh(next))
        setEstimates([])
        setFiling(null)
      }),
    [attempt],
  )

  useEffect(() => {
    void attempt(async () => {
      const list = await api.employees()
      setPeople(list)
      await open(list[0].id)
    })
  }, [attempt, open])

  useEffect(() => {
    if (!employee || scenarios.some((s) => !s.date)) return
    let current = true
    void attempt(async () => {
      const result = await api.estimates(employee.id, scenarios)
      if (current) setEstimates(result)
    })
    return () => {
      current = false
    }
  }, [employee, scenarios, attempt])

  const change = (i: number, patch: Partial<Scenario>) => {
    setFiling(null)
    setScenarios((list) => list.map((s, j) => (j === i ? { ...s, ...patch } : s)))
  }

  const correct = (finding: string, on: boolean) =>
    attempt(async () => {
      setFiling(null)
      setEmployee(await api.correct(employee!.id, finding, on))
    })

  const openItems = employee?.findings.filter((f) => f.blocking && !f.resolved).length ?? 0
  const best = Math.max(0, ...estimates.map((e) => e.monthly))

  return (
    <div className="page">
      <header>
        <h1>Plan your retirement date, then check your record</h1>
        <p>Compare three ways to retire and fix what is wrong in your record before you file. Every person and number here is invented.</p>
        <div className="who">
          <label className="usa-label" htmlFor="who">Employee</label>
          <select className="usa-select" id="who" value={employee?.id ?? ''} onChange={(e) => void open(e.target.value)}>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                {p.id} · {p.title} · {planName(p.plan)}
              </option>
            ))}
          </select>
        </div>
        <button
          type="button"
          className="usa-button usa-button--unstyled margin-top-1"
          onClick={() => void attempt(async () => { await api.reset(); await open(employee?.id ?? people[0].id) })}
        >
          Reset sample data
        </button>
      </header>

      {error && (
        <div className="usa-alert usa-alert--error usa-alert--slim margin-top-2" role="alert">
          <div className="usa-alert__body"><p className="usa-alert__text">{error}</p></div>
        </div>
      )}

      {employee && (
        <main>
          <section aria-labelledby="compare">
            <h2 id="compare">1. Compare retirement dates</h2>
            {openItems > 0 && (
              <p>
                <a className="usa-link" href="#record">
                  {openItems} {openItems === 1 ? 'item in your record changes' : 'items in your record change'} these numbers.
                </a>
              </p>
            )}
            <div className="scenarios">
              {scenarios.map((s, i) => {
                const e = estimates[i]
                return (
                  <div className="scenario" key={i} role="group" aria-label={`Scenario ${letters[i]}`}>
                    <h3>Scenario {letters[i]}</h3>
                    <label className="usa-label" htmlFor={`date-${i}`}>Retirement date</label>
                    <input className="usa-input" id={`date-${i}`} type="date" value={s.date} onChange={(ev) => change(i, { date: ev.target.value })} />
                    <label className="usa-label" htmlFor={`survivor-${i}`}>Survivor benefit</label>
                    <select className="usa-select" id={`survivor-${i}`} value={s.survivor} onChange={(ev) => change(i, { survivor: ev.target.value as Survivor })}>
                      <option value="None">None</option>
                      <option value="Partial">Partial</option>
                      <option value="Full">Full</option>
                    </select>
                    {e && (
                      <div aria-live="polite">
                        <p className="amount">{e.eligible ? `${money(e.monthly)} a month` : 'Not eligible'}</p>
                        {e.eligible && e.monthly === best && <span className="usa-tag">Highest monthly</span>}
                        <p>
                          {e.rule}. Age {e.age}, {span(e.serviceMonths)} of service.
                          {e.ageReductionPercent > 0 && <strong> Reduced {e.ageReductionPercent}% for age.</strong>}
                        </p>
                        {e.supplementMonthly > 0 && <p>Plus {money(e.supplementMonthly)} a month until age 62.</p>}
                        {e.survivorMonthly > 0 && <p>Your survivor would get {money(e.survivorMonthly)} a month.</p>}
                        <details>
                          <summary>How this was worked out</summary>
                          <ul>{e.steps.map((step) => <li key={step}>{step}</li>)}</ul>
                        </details>
                        <button
                          type="button"
                          className="usa-button usa-button--outline margin-top-2"
                          disabled={!e.eligible || openItems > 0}
                          onClick={() => void attempt(async () => setFiling(await api.file(employee.id, s)))}
                        >
                          Prepare filing with {letters[i]}
                        </button>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
            {openItems > 0 && <p>Filing opens when the items below are closed.</p>}
            {filing && (
              <div className="usa-alert usa-alert--success margin-top-2" role="status">
                <div className="usa-alert__body">
                  <h3 className="usa-alert__heading">Ready to file {filing.form}</h3>
                  <p className="usa-alert__text">
                    Retire {day(filing.estimate.date)} at {money(filing.estimate.monthly)} a month, survivor benefit: {filing.estimate.survivor.toLowerCase()}.
                    {filing.documents.length > 0 && ` Attach: ${filing.documents.join('; ')}.`} Nothing was sent.
                  </p>
                </div>
              </div>
            )}
          </section>

          <section aria-labelledby="record">
            <h2 id="record">2. Check your record</h2>
            {employee.findings.length === 0 && <p>No problems found.</p>}
            {employee.findings.map((f) => (
              <div key={f.id} className={`finding ${f.resolved ? 'done' : f.blocking ? '' : 'info'}`}>
                <div>
                  <h3 className="margin-y-0">{f.title}</h3>
                  <p className="margin-y-05">
                    <span className="usa-tag">{f.resolved ? 'Added to estimate' : f.blocking ? 'Needs action' : 'For your information'}</span>
                  </p>
                  <p className="margin-y-05">{f.detail}</p>
                  {f.monthlyEffect !== 0 && (
                    <p className="margin-y-05">
                      <strong>
                        {f.monthlyEffect > 0 ? '+' : '-'}{money(Math.abs(f.monthlyEffect))} a month
                      </strong>{' '}
                      if you retire at 62.
                    </p>
                  )}
                </div>
                {f.document && (
                  <div className="flex-0">
                    <button type="button" className={`usa-button ${f.resolved ? 'usa-button--outline' : ''}`} onClick={() => void correct(f.id, !f.resolved)}>
                      {f.resolved ? 'Undo' : `I have the ${f.document}`}
                    </button>
                  </div>
                )}
              </div>
            ))}
            <h3>Service on file</h3>
            <div className="scroll" tabIndex={0} role="region" aria-label="Service on file">
              <table className="usa-table">
                <thead>
                  <tr><th scope="col">From</th><th scope="col">To</th><th scope="col">Type</th><th scope="col">Where</th><th scope="col">Counts</th></tr>
                </thead>
                <tbody>
                  {employee.service.map((p) => (
                    <tr key={p.start + p.kind}>
                      <td>{day(p.start)}</td>
                      <td>{p.end ? day(p.end) : 'Today'}</td>
                      <td>{p.kind}</td>
                      <td>{p.office}</td>
                      <td>{p.counted ? 'Yes' : 'No'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details>
              <summary>Record as the old personnel system sends it</summary>
              <pre tabIndex={0}>{employee.legacyExtract}</pre>
            </details>
          </section>
        </main>
      )}
      <footer className="margin-top-4">
        <p>A demonstration with simplified rules. It is not a government site and not advice about a real retirement.</p>
      </footer>
    </div>
  )
}
