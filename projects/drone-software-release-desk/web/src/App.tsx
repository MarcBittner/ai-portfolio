import { useCallback, useEffect, useState } from 'react'
import { flightState, statusOf, type Release, type Snapshot } from './model'

async function call(url: string, body?: unknown, method = 'POST') {
  const res = await fetch(url, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined })
  const data = res.status === 204 ? null : await res.json()
  if (!res.ok) throw new Error(data?.error ?? `request failed (${res.status})`)
  return data
}

export function App() {
  const [snap, setSnap] = useState<Snapshot | null>(null)
  const [choice, setChoice] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async (version: string | null) => {
    setSnap(await call(`/api/state${version ? `?version=${version}` : ''}`, undefined, 'GET'))
  }, [])

  useEffect(() => { load(null).catch(e => setError(e.message)) }, [load])

  async function act(fn: () => Promise<unknown>, next = choice) {
    setBusy(true)
    setError('')
    try {
      await fn()
    } catch (e) {
      setError((e as Error).message)
    }
    await load(next).catch(e => setError(e.message))
    setBusy(false)
  }

  if (!snap) return <main><h1>Drone software release desk</h1><p>{error || 'Loading the fleet...'}</p></main>

  const { rollout } = snap
  const running = rollout?.state === 'RUNNING'
  const selected = choice ?? snap.selectedVersion
  const release = snap.releases.find(r => r.version === selected)!
  const orders = new Map((rollout?.version === selected ? snap.orders : []).map(o => [o.droneId, o]))
  const waiting = snap.orders.some(o => o.status === 'SENT')
  const count = (tone: string) => snap.fleet.filter(f => statusOf(f, selected, orders.get(f.drone.id)).tone === tone).length

  return (
    <main>
      <header>
        <h1>Drone software release desk</h1>
        <p>Send new flight software only to aircraft that are safe to update, a few first, and pull it back if one fails its self-test. All aircraft and releases are invented.</p>
      </header>

      <section className="card">
        <div className="row">
          <label>
            Release{' '}
            <select value={selected} disabled={busy} onChange={e => { setChoice(e.target.value); act(async () => {}, e.target.value) }}>
              {snap.releases.map(r => <option key={r.version} value={r.version}>{r.version}: {r.notes}</option>)}
            </select>
          </label>
        </div>
        <Checks release={release} />
        <div className="row">
          <button className="primary" disabled={busy || running} onClick={() => act(() => call('/api/rollouts', { version: selected }))}>Start canary</button>
          <button disabled={busy || !running || waiting} onClick={() => act(() => call(`/api/rollouts/${rollout!.id}/advance`))}>Send to the rest</button>
          <button disabled={busy || !waiting} onClick={() => act(() => call('/api/sample/report'))}>Aircraft report back</button>
          <button className="quiet" disabled={busy} onClick={() => { setChoice(null); act(() => call('/api/sample/reset'), null) }}>Reset sample data</button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {rollout && (
          <p className={`banner ${rollout.state.toLowerCase()}`} role="status">
            Rollout of {rollout.version}: <strong>{rollout.state.toLowerCase()}</strong>
            {rollout.state === 'HALTED' && '. An aircraft failed its self-test, so updated aircraft went back to their previous software.'}
            {running && (waiting ? `. The ${rollout.stage} update is sent; waiting for self-test results.` : `. The ${rollout.stage} results are in.`)}
          </p>
        )}
      </section>

      <section className="card">
        <h2>Fleet</h2>
        <p>{count('ok')} ready or updated, {count('wait')} waiting, {count('hold')} held, {count('bad')} rolled back</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Aircraft</th><th>Update status for {selected}</th><th>Hardware</th><th>Software</th><th>State</th><th>Battery</th><th>Link</th></tr></thead>
            <tbody>
              {snap.fleet.map(f => {
                const s = statusOf(f, selected, orders.get(f.drone.id))
                return (
                  <tr key={f.drone.id}>
                    <td><strong>{f.drone.id}</strong><br /><small>{f.drone.unit}</small></td>
                    <td><span className={`tag ${s.tone}`}>{s.text}</span></td>
                    <td>{f.drone.hardware}</td>
                    <td>{f.drone.firmware}</td>
                    <td>{flightState(f.drone)}</td>
                    <td>{f.drone.battery}%</td>
                    <td>{f.drone.link}%</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card">
        <h2>Release log</h2>
        {snap.audit.length === 0 ? <p>Nothing sent yet.</p> : (
          <ul>{snap.audit.map(a => <li key={a.id}><time>{new Date(a.at).toLocaleTimeString()}</time> {a.message}</li>)}</ul>
        )}
      </section>
    </main>
  )
}

function Checks({ release }: { release: Release }) {
  const checks: [string, boolean][] = [['Unit tests', release.unitTests], ['Simulated flight', release.simFlight], ['Bench test on real hardware', release.benchTest]]
  return (
    <ul className="checks" aria-label="Build pipeline results">
      {checks.map(([name, ok]) => <li key={name} className={`tag ${ok ? 'ok' : 'bad'}`}>{name}: {ok ? 'passed' : 'failed'}</li>)}
      <li className="tag">Needs battery {release.minBattery}% or more</li>
    </ul>
  )
}
