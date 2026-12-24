import { useCallback, useEffect, useMemo, useState } from 'react'
import { type Desk, type ReadCopy, readCopy } from '../src/core/desk.ts'
import { AddJob } from './AddJob.tsx'
import * as api from './api.ts'
import { Application } from './Application.tsx'
import { CheckOwn } from './CheckOwn.tsx'
import { Resume } from './Resume.tsx'

type View = 'applications' | 'resume' | 'own'
type Chosen = number | 'new' | null
const TABS: { view: View; label: string }[] = [
  { view: 'applications', label: 'Applications' },
  { view: 'resume', label: 'My resume' },
  { view: 'own', label: 'Check your own' },
]

/** The screen lives in the address, so back, forward and reload work. */
function readAddress(): { view: View; chosen: Chosen } {
  const at = location.hash.slice(1)
  if (at === 'resume' || at === 'own') return { view: at, chosen: null }
  return { view: 'applications', chosen: at === 'new' ? 'new' : Number(/^application-(\d+)$/.exec(at)?.[1]) || null }
}
const address = (view: View, chosen: Chosen) =>
  view !== 'applications' ? `#${view}` : chosen === 'new' ? '#new' : chosen ? `#application-${chosen}` : '#'
export type Run = (work: () => Promise<Desk>) => Promise<boolean>
interface Notice {
  bad: boolean
  text: string
}

function status(c: ReadCopy): [string, string] {
  if (c.sentAt) return c.held.length ? ['bad', 'Sent, now wrong'] : ['done', 'Sent']
  if (c.held.length) return ['bad', `${c.held.length} ${c.held.length === 1 ? 'line' : 'lines'} to fix`]
  return ['good', 'Ready to send']
}

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null)
  const [{ view, chosen }, setPlace] = useState(readAddress)
  /** Kept here so that a look at another screen does not lose what was pasted. */
  const [own, setOwn] = useState({ mine: '', tailored: '' })
  /** The resume line opened for correction, and the claim that is waiting for proof. */
  const [proof, setProof] = useState<{ line: number; claim: string; back: number } | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [busy, setBusy] = useState(false)

  const say = (e: unknown) => setNotice({ bad: true, text: e instanceof Error ? e.message : String(e) })
  const load = useCallback(async (cleared = '') => {
    try {
      const d = await api.open()
      setDesk(d)
      if (cleared || (d.fresh && api.returning)) setNotice({ bad: false, text: cleared || 'The sample started again while you were away, so earlier changes are gone.' })
    } catch (e) {
      say(e)
    }
  }, [])
  useEffect(() => void load(), [load])
  useEffect(() => {
    const moved = () => {
      setPlace(readAddress())
      setNotice(null)
      setProof(null)
    }
    addEventListener('popstate', moved)
    return () => removeEventListener('popstate', moved)
  }, [])

  const run: Run = async (work) => {
    setBusy(true)
    setNotice(null)
    try {
      setDesk(await work())
      return true
    } catch (e) {
      const status = e instanceof api.Refused ? e.status : 0
      if (status === 410) await load('The server cleared the sample in the meantime, so it starts again from the beginning.')
      else {
        say(e)
        // Someone else changed the text: show theirs, and keep what was typed in the open editor.
        if (status === 404 || status === 409) setDesk(await api.open().catch(() => desk))
      }
      return false
    } finally {
      setBusy(false)
    }
  }

  const copies = useMemo(() => desk?.copies.map((c) => readCopy(c, desk.resume)) ?? [], [desk])
  const show = (v: View, copy: Chosen = null) => {
    if (address(v, copy) !== (location.hash || '#')) history.pushState(null, '', address(v, copy))
    setPlace({ view: v, chosen: copy })
    setNotice(null)
    if (v !== 'resume') setProof(null)
  }

  if (!desk) {
    return (
      <div className="opening">
        <p role="status">{notice?.text ?? 'Opening the sample resume…'}</p>
        {notice && <button onClick={() => { setNotice(null); void load() }}>Try again</button>}
      </div>
    )
  }

  const current = copies.find((c) => c.id === chosen) ?? copies[0]!
  return (
    <>
      <header>
        <div>
          <h1>Tailored Resume Proof Desk</h1>
          <p>For job seekers who tailor one resume to many jobs. It checks each tailored line against your own resume and holds back what the resume does not say.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => void run(api.reset).then((ok) => ok && (show('applications', null), setNotice({ bad: false, text: 'The sample is back to how it started.' })))}>
          Reset sample data
        </button>
      </header>
      <nav aria-label="Screens">
        {TABS.map(({ view: v, label }) => (
          <button key={v} aria-current={view === v ? 'page' : undefined} onClick={() => show(v)}>{label}</button>
        ))}
      </nav>
      <div role="status" className={notice ? `notice ${notice.bad ? 'bad' : ''}` : undefined}>
        {notice && <><span>{notice.text}</span><button className="link" onClick={() => setNotice(null)}>Close</button></>}
      </div>
      {view === 'applications' && (
        <div className="desk">
          <aside>
            <h2>Applications</h2>
            <ul className="copies">
              {copies.map((c) => {
                const [tone, words] = status(c)
                return (
                  <li key={c.id}>
                    <button aria-current={chosen !== 'new' && c.id === current.id ? 'true' : undefined} onClick={() => show('applications', c.id)}>
                      <strong>{c.employer}</strong>
                      <span>{c.title}</span>
                      <span className={`state ${tone}`}>{words}</span>
                    </button>
                  </li>
                )
              })}
            </ul>
            <button aria-current={chosen === 'new' ? 'true' : undefined} onClick={() => show('applications', 'new')}>Add a job posting</button>
          </aside>
          <main>
            {chosen === 'new' ? (
              <AddJob busy={busy} add={async (job) => {
                let made: Desk | undefined
                if (await run(async () => (made = await api.addCopy(job)))) show('applications', made!.copies.at(-1)!.id)
              }} />
            ) : (
              <Application key={current.id} copy={current} resume={desk.resume} model={desk.model} busy={busy} run={run}
                prove={(line, claim) => { show('resume'); setProof({ line, claim, back: current.id }) }} />
            )}
          </main>
        </div>
      )}
      {view === 'resume' && (
        <Resume desk={desk} copies={copies} busy={busy} run={run} proof={proof} back={() => proof && show('applications', proof.back)} openCopy={(id) => show('applications', id)} />
      )}
      {view === 'own' && <CheckOwn {...own} set={setOwn} />}
      <footer>The people, employers and postings here are invented. Your changes are yours alone and are deleted after about six hours without a visit.</footer>
    </>
  )
}
