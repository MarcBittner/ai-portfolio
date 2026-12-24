import { useEffect, useRef, useState } from 'react'
import { planCorrection } from '../src/core/carry.ts'
import { asCopyLines, type Desk, type DeskResumeLine, type ReadCopy } from '../src/core/desk.ts'
import type { Effect } from '../src/core/types.ts'
import * as api from './api.ts'
import type { Run } from './App.tsx'

const OUTCOME: Record<Effect['outcome'], string> = {
  updated: 'Updated for you',
  'still true': 'Still true, left alone',
  released: 'Now backed by your resume',
  asks: 'You wrote it, so you decide',
  sent: 'Already sent, cannot change',
}

interface Props {
  desk: Desk
  copies: ReadCopy[]
  busy: boolean
  run: Run
  proof: { line: number; claim: string; back: number } | null
  back: () => void
  openCopy: (id: number) => void
}

const tidy = (s: string) => s.replace(/\s+/g, ' ').trim()

export function Resume({ desk, copies, busy, run, proof, back, openCopy }: Props) {
  const [editing, setEditing] = useState<number | null>(proof?.line ?? null)
  const [done, setDone] = useState<Effect[] | null>(null)
  const nameOf = (id: number) => copies.find((c) => c.id === id)!.employer

  return (
    <main className="resume">
      <h2>My resume</h2>
      <p>The facts are kept here. Correct a line, and each tailored copy is checked against it again.</p>
      {done && (
        <section className="note">
          <h3>Saved</h3>
          <Effects effects={done} nameOf={nameOf} openCopy={openCopy} />
        </section>
      )}
      <ol className="page">
        {desk.resume.map((l) => (
          <li key={l.id} className={`line ${l.kind}`}>
            {editing === l.id ? (
              <Correct line={l} claim={proof?.line === l.id ? proof.claim : null} back={back} desk={desk} busy={busy} nameOf={nameOf} close={() => setEditing(null)}
                save={async (text, effects) => {
                  if (await run(() => api.correct(l.id, { text, rev: l.rev }))) {
                    setEditing(null)
                    setDone(effects)
                    window.scrollTo({ top: 0 })
                  }
                }} />
            ) : (
              <>
                <div className="words">
                  <p className="text">{l.text}</p>
                  {l.earlier.length > 0 && <p className="from"><span>Before:</span> {l.earlier.at(-1)}</p>}
                </div>
                <div className="margin"><button className="link" onClick={() => { setEditing(l.id); setDone(null) }}>Correct this line</button></div>
              </>
            )}
          </li>
        ))}
      </ol>
    </main>
  )
}

function Correct({ line, claim, back, desk, busy, nameOf, save, close }: {
  line: DeskResumeLine
  claim: string | null
  back: () => void
  desk: Desk
  busy: boolean
  nameOf: (id: number) => string
  save: (text: string, effects: Effect[]) => Promise<void>
  close: () => void
}) {
  const [text, setText] = useState(line.text)
  const box = useRef<HTMLTextAreaElement>(null)
  useEffect(() => {
    box.current?.focus({ preventScroll: true })
    box.current?.form?.scrollIntoView({ block: 'center' })
  }, [])
  const now = tidy(text)
  const changed = now !== '' && now !== line.text
  // The same plan the server runs on save, so the preview needs no request.
  const effects = changed ? planCorrection(desk.resume, line.id, now, desk.copies.map(asCopyLines)) : []
  return (
    <form className="correct" onSubmit={(e) => { e.preventDefault(); void save(now, effects) }}>
      {claim && (
        <p className="notice">Not in your resume: <strong>{claim}</strong>. If it is true, add it to this line. If it is not, <button type="button" className="link" onClick={back}>go back</button> and change the tailored line.</p>
      )}
      <label>
        Corrected line
        <textarea ref={box} rows={3} maxLength={400} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <h3>What this changes</h3>
      {changed ? <Effects effects={effects} nameOf={nameOf} /> : <p className="hint">Change the line to see what happens to each application.</p>}
      <div className="row">
        <button className="primary" disabled={busy || !changed}>Save correction</button>
        <button type="button" onClick={close}>Cancel</button>
      </div>
    </form>
  )
}

function Effects({ effects, nameOf, openCopy }: { effects: Effect[]; nameOf: (id: number) => string; openCopy?: (id: number) => void }) {
  if (!effects.length) return <p>No tailored copy is affected.</p>
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Application</th><th>What happens</th><th>The line</th></tr></thead>
        <tbody>
          {effects.map((e) => (
            <tr key={e.lineId}>
              <td>{openCopy ? <button className="link" onClick={() => openCopy(e.copyId)}>{nameOf(e.copyId)}</button> : nameOf(e.copyId)}</td>
              <td className={{ updated: 'good', released: 'good', 'still true': '', asks: 'warn', sent: 'bad' }[e.outcome]}>{OUTCOME[e.outcome]}</td>
              <td>{e.outcome === 'updated' ? e.after : e.before}{e.outcome === 'asks' && e.after && <span className="from">Offered: {e.after}</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
