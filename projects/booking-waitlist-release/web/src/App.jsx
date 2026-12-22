import { useCallback, useEffect, useState } from 'react'
import { booked, seatSummary, waiting } from './seats.js'

const CHANGES = [
  {
    kind: 'New feature',
    title: 'Waitlist with automatic move-up',
    before: 'A full class says "Sorry, this class is full" and the customer leaves.',
    after: 'They join the waitlist. A cancellation moves the next party that fits into the class.',
  },
  {
    kind: 'Redesign',
    title: 'Booking screen',
    before: 'One dropdown form. Seats left are not shown until the booking is refused.',
    after: 'A card per class with seats left, a seat bar and the waitlist on it.',
  },
  {
    kind: 'Removal',
    title: 'Expired promo code field',
    before: 'Anything typed in "Promo code" blocks the booking.',
    after: 'The field, its database column and its check are gone.',
  },
  {
    kind: 'Bug fix',
    title: 'Classes oversold',
    before: 'Capacity counts bookings, not seats. A party of 3 counts as one.',
    after: 'Capacity counts seats, inside one transaction.',
  },
]

async function request(url, data) {
  const res = await fetch(url, data && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
  const json = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(json.error || `Request failed (${res.status})`)
  return json
}

const EMPTY = { name: '', email: '', seats: 1, promo_code: '' }

function Fields({ form, set }) {
  const bind = (key) => ({ value: form[key], onChange: (e) => set({ ...form, [key]: e.target.value }) })
  return (
    <>
      <label>Name<input {...bind('name')} required maxLength={60} /></label>
      <label>Email<input {...bind('email')} required type="email" maxLength={120} /></label>
      <label>Seats
        <select value={form.seats} onChange={(e) => set({ ...form, seats: Number(e.target.value) })}>
          {[1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}
        </select>
      </label>
    </>
  )
}

function Roster({ session, onCancel }) {
  return (
    <ul className="roster">
      {[...booked(session), ...waiting(session)].map((b) => (
        <li key={b.id} className={b.status}>
          <span>{b.name} · {b.seats} {b.seats === 1 ? 'seat' : 'seats'}{b.position ? ` · waitlist #${b.position}` : ''}</span>
          <button className="link" onClick={() => onCancel(b)} aria-label={`Cancel ${b.name}`}>Cancel</button>
        </li>
      ))}
    </ul>
  )
}

function OldScreen({ sessions, onBook, onCancel }) {
  const [form, set] = useState(EMPTY)
  const [id, setId] = useState('')
  const chosen = id || sessions[0]?.id
  return (
    <div className="old">
      <form onSubmit={(e) => { e.preventDefault(); onBook(chosen, form) }}>
        <h2>Book a class</h2>
        <label>Class
          <select value={chosen} onChange={(e) => setId(Number(e.target.value))}>
            {sessions.map((s) => <option key={s.id} value={s.id}>{s.title}, {s.when}</option>)}
          </select>
        </label>
        <Fields form={form} set={set} />
        <label>Promo code<input value={form.promo_code} onChange={(e) => set({ ...form, promo_code: e.target.value })} maxLength={20} /></label>
        <button type="submit">Submit booking</button>
      </form>
      <section>
        <h2>Front desk list</h2>
        {sessions.map((s) => (
          <div key={s.id} className="oldclass" data-testid={s.title}>
            <h3>{s.title} <span className={seatSummary(s).tone}>{s.seats_booked} booked of {s.capacity}</span></h3>
            <Roster session={s} onCancel={onCancel} />
          </div>
        ))}
      </section>
    </div>
  )
}

function ClassCard({ session, onBook, onCancel }) {
  const [open, setOpen] = useState(false)
  const [form, set] = useState(EMPTY)
  const summary = seatSummary(session)
  const full = summary.tone !== 'open'
  const queue = waiting(session).length
  const submit = async (e) => {
    e.preventDefault()
    if (await onBook(session.id, form)) { setOpen(false); set(EMPTY) }
  }
  return (
    <article data-testid={session.title}>
      <header>
        <h3>{session.title}</h3>
        <p>{session.when} · with {session.coach}</p>
      </header>
      <div className="meter"><i className={summary.tone} style={{ width: `${Math.min(100, (session.seats_booked / session.capacity) * 100)}%` }} /></div>
      <p><strong className={summary.tone}>{summary.text}</strong> · {session.seats_booked}/{session.capacity} seats{queue ? ` · ${queue} waiting` : ''}</p>
      <Roster session={session} onCancel={onCancel} />
      {open ? (
        <form onSubmit={submit}>
          <Fields form={form} set={set} />
          <button type="submit">Confirm</button>
          <button type="button" className="link" onClick={() => setOpen(false)}>Close</button>
        </form>
      ) : (
        <button className={full ? 'wait' : ''} onClick={() => setOpen(true)}>{full ? 'Join waitlist' : 'Book'}</button>
      )}
    </article>
  )
}

export default function App() {
  const [release, setRelease] = useState('after')
  const [sessions, setSessions] = useState([])
  const [note, setNote] = useState(null)

  const load = useCallback(async (which) => {
    try {
      setSessions((await request(`/api/${which}/sessions`)).sessions)
    } catch (err) {
      setNote({ bad: true, text: err.message })
    }
  }, [])

  useEffect(() => { setSessions([]); setNote(null); load(release) }, [release, load])

  const act = async (url, data, describe) => {
    let ok = true
    try {
      setNote({ text: describe(await request(url, data)) })
    } catch (err) {
      ok = false
      setNote({ bad: true, text: err.message })
    }
    await load(release)
    return ok
  }
  const onBook = (id, form) =>
    act(`/api/${release}/sessions/${id}/bookings`, form, (r) => (r.status === 'waitlisted' ? `${r.name} is on the waitlist.` : `${r.name} is booked.`))
  const onCancel = (b) =>
    act(`/api/${release}/bookings/${b.id}/cancel`, {}, (r) => `${r.cancelled} cancelled.${r.promoted.length ? ` ${r.promoted.join(', ')} moved up from the waitlist.` : ''}`)

  return (
    <main>
      <h1>One squad release on a client product, before and after</h1>
      <p className="lede">A class booking start-up is losing customers at full classes and overselling others. This release builds a waitlist, redesigns the booking screen, removes a dead promo field and fixes the overselling bug, in React and Django. Switch between the two versions and try both. All people and classes are invented.</p>
      <nav>
        <div role="group" aria-label="Release">
          <button aria-pressed={release === 'before'} onClick={() => setRelease('before')}>Before the release</button>
          <button aria-pressed={release === 'after'} onClick={() => setRelease('after')}>After the release</button>
        </div>
        <button className="link" onClick={() => act('/api/reset', {}, () => 'Sample data reset.')}>Reset sample data</button>
      </nav>
      <ul className="changes">
        {CHANGES.map((c) => (
          <li key={c.title}>
            <small>{c.kind}</small>
            <h4>{c.title}</h4>
            <p>{release === 'before' ? c.before : c.after}</p>
          </li>
        ))}
      </ul>
      <p role="status" className={note ? (note.bad ? 'note bad' : 'note') : 'note empty'}>{note?.text}</p>
      {sessions.length > 0 && (release === 'before' ? (
        <OldScreen sessions={sessions} onBook={onBook} onCancel={onCancel} />
      ) : (
        <div className="cards">{sessions.map((s) => <ClassCard key={s.id} session={s} onBook={onBook} onCancel={onCancel} />)}</div>
      ))}
    </main>
  )
}
