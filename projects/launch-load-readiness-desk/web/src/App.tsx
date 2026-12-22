import { useEffect, useState } from 'react'
import { PILOT, count, status, summary, type Design, type Result, type Row } from './model'

async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, body === undefined ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  })
  if (!response.ok) throw new Error(response.status === 400 ? 'Partitions and consumers go from 1 to 48, rows per write from 1 to 500.' : `The server answered ${response.status}.`)
  return response.json() as Promise<T>
}

const tone = (result: Result | null) => (result === null ? 'none' : result.ready ? 'ok' : 'bad')

export default function App() {
  const [rows, setRows] = useState<Row[]>([])
  const [selected, setSelected] = useState('bike')
  const [design, setDesign] = useState<Design>(PILOT)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const act = async (work: () => Promise<void>) => {
    setBusy(true)
    setError('')
    try {
      await work()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const load = async () => setRows(await call<Row[]>('/api/programs'))
  useEffect(() => { void act(load) }, [])

  const row = rows.find((r) => r.program.id === selected)
  const number = (key: 'partitions' | 'consumers' | 'batchSize', label: string, max: number) => (
    <label>{label}
      <input type="number" min={1} max={max} value={design[key]} onChange={(e) => setDesign({ ...design, [key]: Number(e.target.value) })} />
    </label>
  )
  const flag = (key: 'skipDuplicates' | 'deadLetter', label: string) => (
    <label className="check">
      <input type="checkbox" checked={design[key]} onChange={(e) => setDesign({ ...design, [key]: e.target.checked })} />{label}
    </label>
  )

  return (
    <main>
      <header>
        <h1>Will the pilot design survive launch day?</h1>
        <p>Three connected-product programs work well in pilot. Test each design against its launch fleet before the client ships.</p>
        <button className="quiet" disabled={busy} onClick={() => act(async () => { setRows(await call<Row[]>('/api/reset', {})); setDesign(PILOT) })}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <section className="programs">
        {rows.map(({ program, latest }) => (
          <button key={program.id} className={program.id === selected ? 'card on' : 'card'} onClick={() => { setSelected(program.id); setDesign(latest?.design ?? PILOT) }}>
            <strong>{program.name}</strong>
            <span>for {program.client}</span>
            <span>Pilot {count(program.pilotDevices)} devices, launch {count(program.launchDevices)}</span>
            <span className={`pill ${tone(latest)}`}>{status(latest)}</span>
          </button>
        ))}
      </section>

      {row && (
        <>
          <section>
            <h2>{row.program.name}: design</h2>
            <p>Each device sends {row.program.measures} every {row.program.secondsBetweenReadings} seconds. The client's promise: “{row.program.promise}”</p>
            <div className="design">
              {number('partitions', 'Kafka partitions', 48)}
              {number('consumers', 'Java consumers', 48)}
              {number('batchSize', 'Rows per database write', 500)}
              {flag('skipDuplicates', 'Skip repeats')}
              {flag('deadLetter', 'Park unreadable messages')}
            </div>
            <div className="actions">
              <button disabled={busy} onClick={() => act(async () => { await call(`/api/programs/${selected}/runs`, design); await load() })}>
                {busy ? 'Running…' : 'Run launch-day test'}
              </button>
              <button className="quiet" disabled={busy} onClick={() => setDesign(PILOT)}>Use pilot design</button>
            </div>
          </section>

          {row.latest && (
            <section aria-live="polite">
              <h2 className={row.latest.ready ? 'ok-text' : 'bad-text'}>{row.latest.ready ? 'Ready to launch' : 'Not ready to launch'}</h2>
              <div className="scroll">
                <table>
                  <thead><tr><th>Check</th><th>Result</th><th>What was found</th><th>Change</th></tr></thead>
                  <tbody>
                    {row.latest.gates.map((g) => (
                      <tr key={g.name}>
                        <td>{g.name}</td>
                        <td><span className={`pill ${g.passed ? 'ok' : 'bad'}`}>{g.passed ? 'Pass' : 'Fail'}</span></td>
                        <td>{g.finding}</td>
                        <td>{g.change || 'None'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <dl>
                <div><dt>Sample sent</dt><dd>{count(row.latest.sent)}</dd></div>
                <div><dt>Stored once</dt><dd>{count(row.latest.stored)}</dd></div>
                <div><dt>Counted twice</dt><dd>{count(row.latest.duplicates)}</dd></div>
                <div><dt>Parked</dt><dd>{count(row.latest.parked)}</dd></div>
                <div><dt>Stuck</dt><dd>{count(row.latest.blocked)}</dd></div>
                <div><dt>Estimate per consumer</dt><dd>{count(row.latest.ratePerConsumer)}/s</dd></div>
              </dl>
              <p className="note">The counts come from a real run of the sample. Capacity is an estimate, not a load test: each database write is assumed to take 4 ms plus 0.2 ms per row, times the consumers that have a partition.</p>
              <h3>Summary for the client</h3>
              <p className="summary">{summary(row.program, row.latest)}</p>
            </section>
          )}
        </>
      )}
    </main>
  )
}
