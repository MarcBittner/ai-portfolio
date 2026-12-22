import { useCallback, useEffect, useState } from 'react'
import { call, type Summary } from './api'
import { CareTeam } from './CareTeam'
import { Patient } from './Patient'

export function App() {
  const [tab, setTab] = useState<'patient' | 'care'>('patient')
  const [orders, setOrders] = useState<Summary[]>([])
  const [selected, setSelected] = useState(1)
  const [round, setRound] = useState(0)
  const [error, setError] = useState('')

  const refresh = useCallback(() => {
    call<Summary[]>('/api/orders').then(setOrders).catch((e: Error) => setError(e.message))
  }, [])

  useEffect(refresh, [refresh, round])

  async function reset() {
    setError('')
    try {
      await call('/api/reset', {})
      setSelected(1)
      setRound((n) => n + 1)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <>
      <header className="top">
        <strong>Where is my genetic test?</strong>
        <nav>
          <button aria-pressed={tab === 'patient'} onClick={() => setTab('patient')}>Patient view</button>
          <button aria-pressed={tab === 'care'} onClick={() => setTab('care')}>Care team view</button>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main>
        <p className="note">Demo with invented patients. Not medical advice.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <div className="people" role="group" aria-label="Patient">
          {orders.map((o) => (
            <button key={o.id} aria-pressed={o.id === selected} onClick={() => setSelected(o.id)}>
              <b>{o.firstName} {o.lastName}</b>
              <span>{o.needs || o.stage}</span>
            </button>
          ))}
        </div>
        {tab === 'patient'
          ? <Patient key={`${selected}-${round}`} id={selected} onChange={refresh} onError={setError} />
          : <CareTeam key={`${selected}-${round}`} id={selected} onChange={refresh} onError={setError} />}
      </main>
    </>
  )
}
