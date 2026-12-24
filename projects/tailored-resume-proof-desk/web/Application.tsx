import { useRef, useState } from 'react'
import { checkLine } from '../src/core/check.ts'
import { correctionNote, type DeskResumeLine, type ReadCopy, type ReadLine } from '../src/core/desk.ts'
import type { TermState } from '../src/core/score.ts'
import * as api from './api.ts'
import type { Run } from './App.tsx'
import { Marked, Reasons } from './Marked.tsx'

const TERM: Record<TermState, [string, string]> = {
  met: ['good', 'on the page'],
  covered: ['', 'one of the choices is enough'],
  unbacked: ['bad', 'claimed, not in your resume'],
  spelling: ['warn', 'there, but spelled differently'],
  unused: ['warn', 'in your resume, not on this page'],
  missing: ['', 'not in your resume'],
}

interface Props {
  copy: ReadCopy
  resume: DeskResumeLine[]
  model: boolean
  busy: boolean
  run: Run
  prove: (resumeLine: number, claim: string) => void
}

const day = (iso: string) => new Date(iso).toLocaleDateString('en-US', { month: 'long', day: 'numeric' })

export function Application({ copy, resume, model, busy, run, prove }: Props) {
  const page = useRef<HTMLOListElement>(null)
  const { score, held } = copy

  async function send() {
    const versions = Object.fromEntries(copy.lines.map((l) => [l.id, l.version]))
    if (!(await run(() => api.send(copy.id, versions)))) {
      page.current?.querySelector<HTMLElement>('.held')?.scrollIntoView({ block: 'center' })
    }
  }
  function download() {
    const text = copy.lines.filter((l) => !l.leftOut).map((l) => (l.source.kind === 'bullet' ? `- ${l.text}` : l.source.kind === 'role' ? `\n${l.text}` : `\n${l.text}`)).join('\n').trim()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([`${text}\n`], { type: 'text/plain' }))
    a.download = `resume-${copy.employer.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.txt`
    a.click()
    // Some phone browsers read the file after the click returns.
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000)
  }

  return (
    <article>
      <div className="top">
        <div>
          <h2>{copy.title}, {copy.employer}</h2>
          <p className={held.length ? 'verdict bad' : 'verdict good'}>
            {copy.sentAt
              ? held.length
                ? `Sent on ${day(copy.sentAt)}. ${held.length === 1 ? 'One line' : `${held.length} lines`} in it no longer ${held.length === 1 ? 'matches' : 'match'} your resume.`
                : `Sent on ${day(copy.sentAt)}. It still matches your resume.`
              : held.length
                ? `Not ready to send. ${held.length === 1 ? '1 line says' : `${held.length} lines say`} more than your resume does.`
                : 'Ready to send. The check found nothing your resume does not say.'}
          </p>
          {!copy.sentAt && held.length > 0 && <p>On each red line, press Suggest wording or change it yourself. The words in question are underlined.</p>}
        </div>
        <div className="row">
          {!copy.sentAt && <button className="primary" disabled={busy} onClick={() => void send()}>Mark as sent</button>}
          {held.length === 0 && <button onClick={download}>Download as text</button>}
        </div>
      </div>

      <section className="score" aria-label="Match with the posting">
        <dl>
          <div><dt>Score as written</dt><dd>{score.written ?? '–'}<small> of 100</small></dd></div>
          <div className={score.backed !== score.written ? 'bad' : ''}><dt>Score you can back up</dt><dd>{score.backed ?? '–'}<small> of 100</small></dd></div>
        </dl>
        <div>
          {score.terms.length ? (
            <ul className="terms">
              {score.terms.map((t) => (
                <li key={t.key} className={TERM[t.state][0]}>
                  <strong>{t.shown}</strong> {TERM[t.state][1]}{!t.must && <em> (nice to have)</em>}
                </li>
              ))}
            </ul>
          ) : <p>The posting names no skill on this app's list, so there is no score. The lines are still checked.</p>}
          <details>
            <summary>How this is scored, and the posting</summary>
            <p>The score is the share of the posting's skills found on the page in the posting's own spelling, the way a strict keyword filter reads it. A need counts three times as much as a nice-to-have. Real applicant tracking systems (ATS) differ.</p>
            <pre>{copy.posting}</pre>
          </details>
        </div>
      </section>

      {copy.sentAt && held.length > 0 && <Note copy={copy} />}

      <ol className="page" ref={page}>
        {copy.lines.map((l) => (
          <Line key={l.id} line={l} copy={copy} resume={resume} model={model} busy={busy} run={run} prove={prove} />
        ))}
      </ol>
    </article>
  )
}

function Line({ line, copy, resume, model, busy, run, prove }: Omit<Props, 'copy'> & { line: ReadLine; copy: ReadCopy }) {
  const [draft, setDraft] = useState<string | null>(null)
  const [asked, setAsked] = useState<api.Wording | 'asking' | string | null>(null)
  const sent = copy.sentAt !== null
  const isHeld = !line.leftOut && line.findings.length > 0
  const same = line.text === line.source.text

  const save = async (text: string, origin: 'app' | 'you', leftOut = false) => {
    if (await run(() => api.saveLine(copy.id, line.id, { text, leftOut, origin, version: line.version }))) {
      setDraft(null)
      setAsked(null)
    }
  }
  async function ask() {
    setAsked('asking')
    try {
      setAsked(await api.wording(copy.id, line.id))
    } catch (e) {
      // Cleared, or sent from another tab: the whole screen is out of date, not only this line.
      if (e instanceof api.Refused && [404, 409, 410].includes(e.status)) {
        setAsked(null)
        await run(() => Promise.reject(e))
      } else setAsked(e instanceof Error ? e.message : String(e))
    }
  }

  const live = draft === null ? [] : checkLine(draft, line.resumeLineId, resume)
  return (
    <li className={`line ${line.source.kind} ${isHeld ? 'held' : ''} ${line.leftOut ? 'out' : ''}`}>
      <div className="words">
        {draft === null ? (
          <p className="text"><Marked text={line.text} findings={isHeld ? line.findings : []} /></p>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); void save(draft, 'you') }}>
            <label>
              Your wording
              <textarea rows={3} maxLength={400} autoFocus value={draft} onChange={(e) => setDraft(e.target.value)} />
            </label>
            {live.length ? <Reasons findings={live} /> : draft.trim() && <p className="ok">The check finds nothing here that your resume does not say.</p>}
            <div className="row">
              <button className="primary" disabled={busy || !draft.trim()}>Save line</button>
              <button type="button" onClick={() => setDraft(null)}>Cancel</button>
            </div>
          </form>
        )}
        {!same && <p className="from"><span>In your resume:</span> {line.source.text}</p>}
      </div>
      <div className="margin">
        {isHeld && draft === null && <Reasons findings={line.findings} />}
        {isHeld && !sent && line.offer && draft === null && (
          <div className="offer">
            <p>You wrote this line, so nothing was changed. The same line with the corrected fact:</p>
            <p className="text">{line.offer}</p>
            <button className="primary" disabled={busy} onClick={() => void save(line.offer!, 'you')}>Use the corrected line</button>
          </div>
        )}
        {!sent && draft === null && (
          <div className="row">
            {line.leftOut ? (
              <button className="link" disabled={busy} onClick={() => void save(line.text, line.origin === 'you' ? 'you' : 'app')}>Put back</button>
            ) : (
              <>
                {(isHeld || line.source.kind === 'bullet') && (
                  <button className={isHeld && !line.offer ? '' : 'link'} disabled={busy || asked === 'asking'} onClick={() => void ask()}>{asked === 'asking' ? 'Writing…' : 'Suggest wording'}</button>
                )}
                {isHeld && <button className={line.offer ? 'link' : ''} onClick={() => prove(line.source.id, line.findings.map((f) => f.words).join(', '))}>Add proof</button>}
                <button className="link" onClick={() => setDraft(line.text)}>Edit</button>
                <button className="link" disabled={busy} onClick={() => void save(line.text, line.origin === 'you' ? 'you' : 'app', true)}>Leave out</button>
              </>
            )}
          </div>
        )}
        {asked && asked !== 'asking' && (typeof asked === 'string' ? <p className="reasons">{asked}</p> : (
          <div className="offer">
            <p className="who">{asked.by === 'model' ? `Written by a model (${asked.note}) and checked against your resume.` : `Written by rules, not a model. ${asked.note}`}</p>
            {asked.refused.map((r, i) => (
              <details key={i}>
                <summary>The check refused {asked.refused.length > 1 ? `try ${i + 1}` : 'a first try'}</summary>
                <p className="text">{r.text}</p>
                <p>{r.why.join(' ')}</p>
              </details>
            ))}
            <p className="text">{asked.text}</p>
            <div className="row">
              <button className="primary" disabled={busy} onClick={() => void save(asked.text, 'app')}>Use this wording</button>
              <button className="link" onClick={() => setAsked(null)}>Keep mine</button>
            </div>
          </div>
        ))}
        {model && !sent && isHeld && !asked && <p className="hint">Suggestions come from a model. The same check reads them first.</p>}
      </div>
    </li>
  )
}

function Note({ copy }: { copy: ReadCopy }) {
  const [copied, setCopied] = useState(false)
  const box = useRef<HTMLTextAreaElement>(null)
  const note = correctionNote(copy.title, copy.held.map((l) => ({ sent: l.text, now: l.offer ?? l.source.text })))
  async function take() {
    box.current?.select()
    try {
      await navigator.clipboard.writeText(note)
      setCopied(true)
    } catch {
      // No clipboard permission: the text is selected, ready to copy by hand.
      setCopied(false)
    }
  }
  return (
    <section className="note">
      <h3>Tell the employer</h3>
      <p>A sent resume is a record, so it stays as it went out. This note corrects it. Read it before you use it.</p>
      <textarea ref={box} readOnly rows={11} value={note} aria-label="Correction note" />
      <button onClick={() => void take()}>{copied ? 'Copied' : 'Copy note'}</button>
    </section>
  )
}
