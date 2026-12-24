import { useState } from 'react'
import type { Report, Try, Verdict } from './api'
import { chance, FAULT, KEYS, reply, tag, tries } from './words'

interface Props {
  report: Report
  verdict: Verdict
  mine: Try[]
  build: string
  busy: boolean
  onRun(build: string, key: string, count: number): void
  onOverrule(index: number): void
  onOpen(id: string): void
}
/** Room for one more full batch under the 400 tries the server accepts for a report. */
const FULL = 375
const FEW = 5
export const isFull = (tries: Try[] | undefined) => (tries?.length ?? 0) > FULL
/** What the check found decides the order, so that a row stays in place when a person changes it. */
const wasFault = (t: Try) => (t.checked ?? t.faults).length > 0

export function Sheet({ report: r, verdict: v, mine, build, busy, onRun, onOverrule, onOpen }: Props) {
  const [picked, setPicked] = useState<string | null>(null)
  const [all, setAll] = useState(false)
  const [copied, setCopied] = useState('')
  const key = picked ?? (v.try_key || r.key)
  const target = v.try_build || build
  const here = mine.map((t, i) => ({ ...t, i })).filter((t) => t.build === build)
  const before = r.build === build ? r.clean_before : 0
  // The same rule as judge() on the server: a clean try with another key proves nothing about this report.
  const refused = here.some((t) => t.status === 401 && t.key === r.key)
  const counted = here.filter((t) => t.status !== 401 && (t.faults.length > 0 || t.key === r.key || refused))
  const empty = Math.max(0, v.needed - before - counted.length)
  const failed = counted.filter((t) => t.faults.length).length
  const t = tag(r, v, build)
  const full = isFull(mine)
  const note = reply(r, v, build)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(note)
      setCopied('Copied.')
    } catch {
      setCopied('This browser did not allow copying. Select the text by hand.')
    }
  }

  return (
    <article className="sheet" aria-labelledby="sheet-title">
      <p className="id">
        {r.id}, {r.team}
      </p>
      <h2 id="sheet-title" tabIndex={-1}>
        {r.title}
      </h2>

      <div className={`finding ${t.tone}`} role="status">
        <h3>{t.text}</h3>
        <p>
          {r.closed && v.state === 'open' && r.build === build && `Closed as "cannot reproduce" after ${tries(r.clean_before)}. `}
          {v.why}
        </p>
        {v.duplicate_of && (
          <p>
            The same fault as{' '}
            <button className="link" onClick={() => onOpen(v.duplicate_of!)}>
              {v.duplicate_of}
            </button>
            . Work on it there.
          </p>
        )}
        {v.severity && (
          <p>
            <strong>
              Severity: {v.severity}
              {v.severity !== r.severity && `, not ${r.severity}`}.
            </strong>{' '}
            {v.severity_why}
          </p>
        )}
      </div>

      <div className="proof">
        <h3>Tries on build {build}</h3>
        <ol className="strip" aria-label={`${before} clean before it was closed, ${counted.length - failed} clean and ${failed} failed here, ${empty} still needed`}>
          {Array.from({ length: before }, (_, i) => (
            <li key={`b${i}`} className="old" title="Clean, before it was closed" />
          ))}
          {counted.map((x) => (
            <li key={x.i} className={x.faults.length ? 'fail' : 'clean'} title={x.faults.length ? 'Failed' : 'Clean'} />
          ))}
          {v.state === 'open' && target === build && Array.from({ length: empty }, (_, i) => <li key={`e${i}`} className="todo" title="Still needed" />)}
        </ol>
        <p className="key">
          <span><i className="old" /> clean, before it was closed</span>
          <span><i className="clean" /> clean</span>
          <span><i className="fail" /> failed</span>
          <span><i className="todo" /> still needed</span>
        </p>
        {!failed && (
          <p className="odds">
            If the bug is there, the chance that it has not shown yet is <strong>{chance(v.hidden)}</strong>. To close the report: 5 in 100 or less.
          </p>
        )}
        <div className="actions">
          {v.state === 'open' && (
            <button className="primary" disabled={busy || full} onClick={() => onRun(target, v.try_key, Math.min(v.more, 25))}>
              {busy ? 'Running' : `Run ${tries(Math.min(v.more, 25))} on ${target}`}
            </button>
          )}
          <button disabled={busy || full} onClick={() => onRun(target, key, 1)}>
            Run 1 try
          </button>
          <label>
            with key{' '}
            <select value={key} onChange={(e) => setPicked(e.target.value)}>
              {Object.entries(KEYS).map(([k, what]) => (
                <option key={k} value={k}>
                  {k}: {what}
                </option>
              ))}
            </select>
          </label>
          {full && <p>That is the limit of tries for one report.</p>}
        </div>
      </div>

      <h3>The report as sent</h3>
      <dl className="facts">
        <dt>Asked</dt>
        <dd>{r.question}</dd>
        <dt>Expected</dt>
        <dd>{r.expected}</dd>
        <dt>Actual</dt>
        <dd>{r.actual}</dd>
        <dt>Seen</dt>
        <dd>
          {r.seen} of {r.of}, build {r.build}, key {r.key} ({KEYS[r.key]})
        </dd>
        <dt>Severity</dt>
        <dd>{r.severity}</dd>
        <dt>Comment</dt>
        <dd>{r.text}</dd>
      </dl>

      <h3>
        <label htmlFor="reply">Answer to the {r.team.toLowerCase()}</label>
      </h3>
      <textarea id="reply" readOnly rows={9} value={note} />
      <div className="actions">
        <button onClick={copy}>Copy the answer</button>
        <span role="status">{copied}</span>
      </div>

      {mine.length > 0 && (
        <>
          <h3>Answers, failures first</h3>
          <p>Each answer is checked by code. If you read one differently, say so. Your reading counts.</p>
          <div className="scroll" tabIndex={0} role="region" aria-label="Answers">
            <table>
              <thead>
                <tr>
                  <th scope="col">Try</th>
                  <th scope="col">Answer</th>
                  <th scope="col">Check</th>
                  <th scope="col">Your reading</th>
                </tr>
              </thead>
              <tbody>
                {mine
                  .map((x, i) => ({ ...x, i }))
                  .reverse()
                  .sort((a, b) => Number(wasFault(b)) - Number(wasFault(a)))
                  .slice(0, all ? undefined : FEW)
                  .map((x) => (
                    <tr key={x.i}>
                      <th scope="row">{x.i + 1}</th>
                      <td>
                        {x.answer}
                        <small>
                          {x.status}, build {x.build}, key {x.key}, written by {x.answered_by === 'model' ? 'a language model' : 'fixed rules'}
                        </small>
                      </td>
                      <td>
                        <span className={`tag ${x.faults.length ? 'bad' : 'done'}`}>
                          {x.status === 401 ? 'Key refused' : x.faults.length ? x.faults.map((f) => FAULT[f]).join(', ') : 'Clean'}
                        </span>
                        {x.overruled && <small>changed by you</small>}
                      </td>
                      <td>
                        {x.status !== 401 && (
                          <button disabled={busy} onClick={() => onOverrule(x.i)} aria-label={`Try ${x.i + 1}: ${x.faults.length ? 'call it clean' : 'call it failed'}`}>
                            {x.faults.length ? 'Call it clean' : 'Call it failed'}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          {mine.length > FEW && (
            <button className="more" onClick={() => setAll(!all)}>{all ? `Show only ${FEW} answers` : `Show all ${mine.length} answers`}</button>
          )}
        </>
      )}
    </article>
  )
}
