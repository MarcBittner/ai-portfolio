import { useCallback, useEffect, useMemo, useState } from 'react'
import { type Desk, type ReadCopy, readCopy } from '../src/core/desk.ts'
import { AddJob } from './AddJob.tsx'
import * as api from './api.ts'
import { Application } from './Application.tsx'
import { CheckOwn } from './CheckOwn.tsx'
import { Resume } from './Resume.tsx'

type View = 'applications' | 'resume' | 'own'
export type Run = (work: () => Promise<Desk>) => Promise<boolean>
interface Notice {
  bad: boolean
  text: string
}

function status(c: ReadCopy): [string, string] {
  if (c.sentAt) return c.held.length ? ['bad', 'Sent, now wrong'] : ['done', 'Sent']
  if (c.held.length) return ['bad', `${c.held.length} ${c.held.length === 1 ? 'line needs' : 'lines need'} you`]
  return ['good', 'Ready to send']
}

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null)
  const [view, setView] = useState<View>('applications')
  const [chosen, setChosen] = useState<number | 'new' | null>(null)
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

  const run: Run = async (work) => {
    setBusy(true)
    setNotice(null)
    try {
      setDesk(await work())
      return true
    } catch (e) {
      const status = e instanceof api.Refused ? e.status : 0
      if (status === 410) await load('The sample was cleared after a long pause, so it starts again from the beginning.')
      else {
        say(e)
        // Someone else changed the text: show theirs, and keep what was typed in the open editor.
        if (status === 409) setDesk(await api.open().catch(() => desk))
      }
      return false
    } finally {
      setBusy(false)
    }
  }

  const copies = useMemo(() => desk?.copies.map((c) => readCopy(c, desk.resume)) ?? [], [desk])
  const show = (v: View, copy: number | 'new' | null = chosen) => {
    setView(v)
    setChosen(copy)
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
          <p>A tailored line may never say more than the resume it came from.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => void run(api.reset).then((ok) => ok && (show('applications', null), setNotice({ bad: false, text: 'The sample is back to how it started.' })))}>
          Reset sample data
        </button>
      </header>
      <nav aria-label="Screens">
        {([['applications', 'Applications'], ['resume', 'My resume'], ['own', 'Check your own']] as const).map(([v, label]) => (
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
                if (await run(async () => (made = await api.addCopy(job)))) setChosen(made!.copies.at(-1)!.id)
              }} />
            ) : (
              <Application key={current.id} copy={current} resume={desk.resume} model={desk.model} busy={busy} run={run}
                prove={(line, claim) => { show('resume'); setProof({ line, claim, back: current.id }) }} />
            )}
          </main>
        </div>
      )}
      {view === 'resume' && (
        <Resume desk={desk} copies={copies} busy={busy} run={run} proof={proof} openCopy={(id) => show('applications', id)} />
      )}
      {view === 'own' && <CheckOwn />}
      <footer>The people, employers and postings here are invented. Your changes are yours alone and are deleted after about six hours without a visit.</footer>
    </>
  )
}
