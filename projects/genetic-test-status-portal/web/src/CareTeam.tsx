import { useCallback, useEffect, useState } from 'react'
import { call, type CareView } from './api'
import { eventNames, nextEvent, outcomeNames } from './words'

type Props = { id: number; onChange: () => void; onError: (m: string) => void }
type Sent = { eventId: string; type: string; sampleNo: number }

export function CareTeam({ id, onChange, onError }: Props) {
  const [view, setView] = useState<CareView | null>(null)
  const [last, setLast] = useState<Sent | null>(null)
  const [answer, setAnswer] = useState('')

  const load = useCallback(() => {
    call<CareView>(`/api/orders/${id}/care-view`).then(setView).catch((e: Error) => onError(e.message))
  }, [id, onError])

  useEffect(load, [load])

  if (!view) return <p>Loading the order…</p>

  async function send(event: Sent) {
    try {
      const { outcome } = await call<{ outcome: string }>(`/api/orders/${id}/events`, event)
      setLast(event)
      setAnswer(`${eventNames[event.type]}: ${outcomeNames[outcome]}`)
      load()
      onChange()
    } catch (e) {
      onError((e as Error).message)
    }
  }

  const fresh = (type: string): Sent => ({ eventId: crypto.randomUUID(), type, sampleNo: view.sampleNo })
  const next = nextEvent(view.stage)
  const canReject = view.stage === 'Sample received' || view.stage === 'Being analyzed'

  return (
    <article className="care">
      <section>
        <h2>{view.patient}</h2>
        <p>{view.testName} · {view.stage} · tube {view.sampleNo}{view.needs && <> · <b>{view.needs}</b></>}</p>
        <h3>Send a lab event</h3>
        <div className="actions">
          <button className="primary" disabled={!next} onClick={() => next && send(fresh(next))}>
            {next ? `Send "${eventNames[next]}"` : 'No further lab step'}
          </button>
          <button disabled={!canReject} onClick={() => send(fresh('SAMPLE_REJECTED'))}>Reject sample</button>
          <button disabled={!last} onClick={() => last && send(last)}>Send the same event again</button>
          <button disabled={view.sampleNo < 2} onClick={() => send({ ...fresh('RESULTS_RELEASED'), sampleNo: view.sampleNo - 1 })}>
            Send late results for the old tube
          </button>
        </div>
        <p className="answer" role="status">{answer}</p>
      </section>
      <section>
        <h3>Lab events</h3>
        <div className="scroll">
          <table>
            <thead><tr><th>Event</th><th>Tube</th><th>Result</th></tr></thead>
            <tbody>
              {view.events.map((e) => (
                <tr key={e.eventId}><td>{eventNames[e.type]}</td><td>{e.sampleNo}</td><td>{outcomeNames[e.outcome]}</td></tr>
              ))}
              {view.events.length === 0 && <tr><td colSpan={3}>No events yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <h3>Messages to the patient</h3>
        <ul>
          {view.messages.map((m, i) => <li key={i}>{m.body} <small>{m.sent ? 'sent' : 'queued'}</small></li>)}
          {view.messages.length === 0 && <li>None yet.</li>}
        </ul>
      </section>
      <section>
        <h3>Who opened this record</h3>
        <div className="scroll">
          <table>
            <thead><tr><th>Who</th><th>What</th><th>When</th></tr></thead>
            <tbody>
              {view.access.map((a, i) => (
                <tr key={i}><td>{a.actor}</td><td>{a.action}</td><td>{new Date(a.at).toLocaleTimeString()}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </article>
  )
}
