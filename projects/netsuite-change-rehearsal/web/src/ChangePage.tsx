import { useEffect, useState } from 'react'
import { edited } from './engine/note'
import { mapOf } from './engine/rehearse'
import type { Change, Finding, Input, Report, Verdict } from './engine/types'
import { Diff, Files } from './Files'
import { count, listed, money } from './state'

const STAGES = { enters: 'Entering NetSuite', approved: 'Approval', warehouse: 'Warehouse feed' }

function Problem({ finding }: { finding: Finding }) {
  const [all, setAll] = useState(false)
  const { orders } = finding
  const shown = all ? orders : orders.slice(0, 6)
  const reasons = [...new Set(orders.map((o) => o.why))]
  const late = orders[0]?.shipdate
  return (
    <section className="problem">
      <h3>{finding.text}</h3>
      {orders.length > 0 && (
        <>
          <p>
            {money(orders.reduce((s, o) => s + o.total, 0))} of orders. {reasons.slice(0, 3).join('. ')}.{reasons.length > 3 && ` And ${count(reasons.length - 3, 'other reason')}.`}
          </p>
          <div className="scroll" tabIndex={0}>
            <table className="stops">
              <thead>
                <tr><th>Order</th><th>Channel</th><th>Customer</th><th className="n">Value</th>{late && <th>Ship by</th>}<th>Stops at</th></tr>
              </thead>
              <tbody>
                {shown.map((o) => (
                  <tr key={o.id}>
                    <td>{o.id}</td><td>{o.source}</td><td className="who">{o.customer}</td><td className="n">{money(o.total)}</td>
                    {late && <td data-label="Ship by">{o.shipdate}</td>}
                    <td data-label="Stops at">{finding.kind === 'stopped' ? STAGES[o.stage] : 'Does not stop'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {orders.length > 6 && (
            <button type="button" className="plain" onClick={() => setAll(!all)}>
              {all ? 'Show the first 6' : `Show all ${orders.length} orders`}
            </button>
          )}
        </>
      )}
      {finding.file && <p className="quiet">Cause: {finding.file}</p>}
    </section>
  )
}

function Acceptance({ change, onSave }: { change: Change; onSave: (c: Change) => void }) {
  const [draft, setDraft] = useState(change)
  useEffect(() => setDraft(change), [change])
  const same = (['title', 'asks', 'who', 'then', 'mayWait'] as const).every((k) => draft[k] === change[k])
  const text = (key: 'title' | 'who' | 'then', label: string, hint: string, max: number) => (
    <label>
      {label}
      <input className={key === 'title' ? '' : 'code'} value={draft[key]} maxLength={max} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
      <small>{hint}</small>
    </label>
  )
  return (
    <form className="stack" onSubmit={(e) => { e.preventDefault(); onSave({ ...draft, title: draft.title.trim() || 'Untitled change' }) }}>
      {text('title', 'Name of the change', 'A few words for the list and the release note.', 90)}
      <label>
        What was asked for
        <textarea rows={2} maxLength={400} value={draft.asks} onChange={(e) => setDraft({ ...draft, asks: e.target.value })} />
      </label>
      {text('who', 'Orders that should change', 'A condition on the order columns. Blank means every order.', 400)}
      {text('then', 'True afterwards', "Can also use {sent}, {entered} and {orderstatus}. Blank means the change should not touch orders.", 400)}
      <label className="check">
        <input type="checkbox" checked={draft.mayWait} onChange={(e) => setDraft({ ...draft, mayWait: e.target.checked })} />
        These orders may stop before the warehouse
      </label>
      <div className="row"><button type="submit" disabled={same}>Rehearse with this test</button></div>
    </form>
  )
}

interface Props {
  change: Change
  input: Input
  /** What the verdict on screen was worked out from; one step behind the input while a rehearsal runs. */
  rehearsed: Input
  report: Report | null
  verdict?: Verdict
  busy: boolean
  next?: Verdict
  onChange: (c: Change) => void
  onRemove: () => void
}

export function ChangePage({ change, input, rehearsed, report, verdict, busy, next, onChange, onRemove }: Props) {
  const production = mapOf(input.production)
  const [filesOpen, setFilesOpen] = useState(!change.files.length)
  const fix = verdict?.correction
  const target = fix && input.changes.find((c) => c.id === fix.target)
  const edits = edited(change)
  const put = () => target && fix && onChange({ ...target, files: fix.files })
  const headline =
    !verdict || !report ? (busy ? 'Rehearsing' : 'Not rehearsed') :
    verdict.kind === 'release' ? 'May go live tonight' :
    verdict.kind === 'wait' ? `Fine alone, but not together with ${listed(verdict.clash)}` :
    verdict.findings[0]?.kind === 'unreadable' ? 'Hold. It could not be judged' : 'Hold. Not safe tonight'
  return (
    <article className={busy ? 'busy' : ''}>
      <p><a href="#">Back to the release</a></p>
      <header className="change-head">
        <h1>{change.id}: {change.title}</h1>
        <p>{change.asks}</p>
      </header>
      <p className={`verdict ${verdict?.kind ?? ''}`} role="status">{headline}</p>
      {verdict?.kind === 'release' && report && (
        <p>
          With {report.release.length > 1 ? `${listed(report.release)} live` : 'it live'}, {report.advice.sent} of {count(report.advice.arrived, 'order')} reach the warehouse and {report.advice.stopped} stop by mistake.
          {verdict.needs.length > 0 && ` It is only safe together with ${listed(verdict.needs)}.`}
        </p>
      )}
      {verdict?.findings.map((f) => <Problem key={f.kind + f.file + f.text} finding={f} />)}

      {fix && target && (
        <section className="fix">
          <h2>A correction that passed the rehearsal</h2>
          {fix.explains.map((e) => <p key={e}>{e}</p>)}
          {target.id !== change.id && <p>This edits {target.id}, because its file goes in last.</p>}
          {fix.changed.map((name) => (
            <div key={name}>
              <h4>{name}</h4>
              <Diff before={mapOf(rehearsed.changes.find((c) => c.id === target.id)?.files ?? []).get(name) ?? production.get(name) ?? ''} after={mapOf(fix.files).get(name) ?? ''} />
            </div>
          ))}
          <button type="button" className="main" disabled={busy} onClick={put}>{busy ? 'Rehearsing...' : 'Put in the correction'}</button>
        </section>
      )}
      {verdict && verdict.kind !== 'release' && !fix && change.files.length > 0 && verdict.findings.length > 0 && (
        <p>No correction could be worked out that passes. Edit the files or the acceptance test below, or send it back.</p>
      )}
      {edits.length > 0 && (
        <section className="edited">
          <p>Edited here: {listed(edits.map((e) => e.name))}. {change.own ? 'The release note lists the edits.' : 'The partner still has to make these edits. The release note lists them.'}</p>
          <button type="button" className="plain" onClick={() => onChange({ ...change, files: change.received })}>{change.own ? 'Undo the correction' : "Back to the partner's files"}</button>
        </section>
      )}
      {verdict?.kind === 'release' && (
        <p>{next ? <a className="button main" href={`#${next.id}`}>Next on hold: {next.id}</a> : <a className="button main" href="#">Back to the release</a>}</p>
      )}

      <details open={filesOpen} onToggle={(e) => setFilesOpen(e.currentTarget.open)}>
        <summary>Files in this change ({change.files.length})</summary>
        <Files files={change.files} baseline={production} save="Rehearse my edit" onChange={(files) => onChange({ ...change, files, received: change.own ? files : change.received })} />
      </details>
      <details>
        <summary>Acceptance test: which orders should change, and how</summary>
        <Acceptance change={change} onSave={onChange} />
      </details>
      <p><button type="button" className="plain" onClick={onRemove}>Take {change.id} off the list</button></p>
    </article>
  )
}
