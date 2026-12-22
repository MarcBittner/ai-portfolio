import { useEffect, useState } from 'react'
import { call, type PatientView } from './api'
import { range } from './words'

type Props = { id: number; onChange: () => void; onError: (m: string) => void }

export function Patient({ id, onChange, onError }: Props) {
  const [view, setView] = useState<PatientView | null>(null)
  const [slot, setSlot] = useState('')

  useEffect(() => {
    call<PatientView>(`/api/orders/${id}/patient-view`).then(setView).catch((e: Error) => onError(e.message))
  }, [id, onError])

  if (!view) return <p>Loading your test…</p>

  async function book() {
    try {
      setView(await call<PatientView>(`/api/orders/${id}/${view!.action}`, { slot }))
      onChange()
    } catch (e) {
      onError((e as Error).message)
    }
  }

  return (
    <article>
      <section className={`hero ${view.action === 'redraw' ? 'attention' : ''}`}>
        <p className="kicker">{view.testName} · ordered by {view.clinic}</p>
        <h1>{view.firstName}, {view.headline.charAt(0).toLowerCase() + view.headline.slice(1)}</h1>
        <p>{view.detail}</p>
        {view.expectedFrom && view.expectedTo && (
          <p className="expected">Results expected <b>{range(view.expectedFrom, view.expectedTo)}</b></p>
        )}
        {view.booked && <p className="booked" role="status">{view.booked}</p>}
        {view.action && (
          <fieldset>
            <legend>{view.action === 'redraw' ? 'Pick a time for a new blood draw' : 'Pick a time to talk with a genetic counselor'}</legend>
            {view.slots.map((s) => (
              <label key={s} className={s === slot ? 'picked' : ''}>
                <input type="radio" name="slot" checked={s === slot} onChange={() => setSlot(s)} />
                {s}
              </label>
            ))}
            <button className="primary" disabled={!slot} onClick={book}>
              {view.action === 'redraw' ? 'Book blood draw' : 'Book counselor call'}
            </button>
          </fieldset>
        )}
      </section>
      <ol className="steps" aria-label="Progress">
        {view.steps.map((s) => (
          <li key={s.label} className={`${s.done ? 'done' : ''} ${s.current ? 'current' : ''}`} aria-current={s.current ? 'step' : undefined}>
            {s.label}
          </li>
        ))}
      </ol>
    </article>
  )
}
