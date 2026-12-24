import { type ReactNode, useEffect, useState } from 'react'
import { ChangePage } from './ChangePage'
import { parseOrders } from './engine/csv'
import { edited, releaseNote } from './engine/note'
import { MAX_CHANGES } from './engine/rehearse'
import type { Change, Flow, Input, Report } from './engine/types'
import { Files } from './Files'
import { count, listed, MAX_TEXT, money, useHash, useRehearsal } from './state'

const LABEL = { release: 'Release', hold: 'Hold', wait: 'Wait' }

function NumberField({ label, value, max, onSave }: { label: string; value: number; max: number; onSave: (n: number) => void }) {
  const [text, setText] = useState(String(value))
  useEffect(() => setText(String(value)), [value])
  const n = Number(text)
  const good = /^\d+$/.test(text) && n <= max
  return (
    <>
      <input
        aria-label={label} inputMode="numeric" className="number" value={text} aria-invalid={!good}
        onChange={(e) => {
          setText(e.target.value)
          if (/^\d+$/.test(e.target.value) && Number(e.target.value) <= max) onSave(Number(e.target.value))
        }}
      />
      {!good && <small className="bad">Whole number, 0 to {max.toLocaleString('en-US')}. Still using {value}.</small>}
    </>
  )
}

function FlowTable({ report, total }: { report: Report; total: number }) {
  const rows: [string, Flow][] = [
    ['Today, before any change', report.today],
    [`If ${total === 1 ? 'the change goes' : `all ${total} go`} live`, report.all],
    ['If you follow the advice', report.advice],
  ]
  return (
    <div className="scroll" tabIndex={0}>
      <table className="flow">
        <caption>How far one week of orders gets</caption>
        <thead>
          <tr><th /><th className="n">Arrive</th><th className="n">Enter NetSuite</th><th className="n">Approved</th><th>Reach the warehouse</th><th className="n">Stopped by mistake</th></tr>
        </thead>
        <tbody>
          {rows.map(([name, f]) => (
            <tr key={name}>
              <th>{name}</th>
              <td className="n" data-label="Arrive">{f.arrived}</td><td className="n" data-label="Enter NetSuite">{f.entered}</td><td className="n" data-label="Approved">{f.approved}</td>
              <td data-label="Reach the warehouse"><span className="bar"><i style={{ width: `${(100 * f.sent) / Math.max(1, f.arrived)}%` }} /></span> {f.sent}</td>
              <td data-label="Stopped by mistake" className={f.stopped ? 'n bad' : 'n'}>{f.stopped ? `${f.stopped}, worth ${money(f.stoppedValue)}` : '0'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Note({ input, report }: { input: Input; report: Report }) {
  const [said, setSaid] = useState('')
  const text = releaseNote(input, report)
  useEffect(() => setSaid(''), [text])
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setSaid('Copied.')
    } catch {
      setSaid('The browser did not allow copying. Select the text below instead.')
    }
  }
  return (
    <section>
      <h2>Release note for the partner</h2>
      <p>Written from the rehearsal: what goes, in which order, how to undo it, and why the rest waits.</p>
      <div className="row"><button type="button" onClick={copy}>Copy the release note</button><span role="status">{said}</span></div>
      <pre className="note" tabIndex={0}>{text}</pre>
    </section>
  )
}

function Release({ input, rehearsed, report, busy, setInput }: { input: Input; rehearsed: Input; report: Report; busy: boolean; setInput: (i: Input) => void }) {
  const held = report.verdicts.filter((v) => v.kind !== 'release')
  const first = held.find((v) => v.correction) ?? held[0]
  const save = (c: Change) => setInput({ ...input, changes: input.changes.map((x) => (x.id === c.id ? c : x)) })
  const add = () => {
    const used = input.changes.map((c) => Number(/^CR-(\d+)$/.exec(c.id)?.[1] ?? 0))
    const id = `CR-${Math.max(200, ...used) + 1}`
    setInput({ ...input, changes: [...input.changes, { id, title: 'New change', asks: '', worth: 0, who: '', then: '', mayWait: false, files: [], received: [], own: true }] })
    location.hash = id
  }
  return (
    <div className={busy ? 'busy' : ''}>
      <section className="advice">
        <p className="answer">
          {report.release.length ? `Release ${listed(report.release)}.` : 'Release nothing.'}
          {held.length > 0 && <span> Hold {held.length}.</span>}
        </p>
        {input.changes.length > 0 && (
          <p>
            {report.all.stopped > 0
              ? `If everything went live, ${report.all.stopped} of the ${report.today.sent} orders that ship today would stop by mistake.`
              : held.length ? 'No order would stop by mistake, but something else is wrong with the changes on hold.' : 'No order stops by mistake.'}
          </p>
        )}
        {report.advice.asked > 0 && <p>{count(report.advice.asked, 'order')} that {report.advice.asked === 1 ? 'ships' : 'ship'} today would be held on purpose, as the requests ask.</p>}
        {first
          ? <a className="button main" href={`#${first.id}`}>See why {first.id} is on hold</a>
          : input.changes.length > 0 && <a className="button main" href="#note" onClick={(e) => { e.preventDefault(); document.getElementById('note')?.scrollIntoView({ behavior: 'smooth' }) }}>Go to the release note</a>}
      </section>
      <FlowTable report={report} total={input.changes.length} />
      {report.all.uncertain && <p className="quiet">At least one file could not be judged, so the row for all changes is incomplete.</p>}

      <h2>Changes the partner has ready, in the order they go live</h2>
      <ul className="changes">
        {input.changes.map((c) => {
          const v = report.verdicts.find((x) => x.id === c.id)
          return (
            <li key={c.id} className={v?.kind}>
              <span className={`tag ${v?.kind ?? ''}`}>{v ? LABEL[v.kind] : '...'}</span>
              <div>
                <h3><a href={`#${c.id}`}>{c.id}: {c.title}</a></h3>
                <p>{c.asks}</p>
                {v && <p className="reason">{v.kind === 'release' ? `${edited(c).length && !c.own ? 'With your edits, no' : 'No'} order stops by mistake, no control gets weaker.` : `${v.kind === 'wait' ? `Fine alone. Together with ${listed(v.clash)}: ` : ''}${v.findings[0]?.text ?? ''}`}</p>}
              </div>
              <div className="worth">Worth a month, $<NumberField label={`Worth a month of ${c.id} in dollars`} value={c.worth} max={9_999_999} onSave={(worth) => save({ ...c, worth })} /></div>
            </li>
          )
        })}
      </ul>
      <div className="row">
        <button type="button" className="plain" disabled={input.changes.length >= MAX_CHANGES} onClick={add}>Add a change of your own</button>
        <span className="quiet">Up to {MAX_CHANGES}, because each combination is tried. This advice comes from {report.tried}.</span>
      </div>
      <div className="capacity">
        <span>Orders Finance can approve by hand in a day:</span>
        <NumberField label="Orders Finance can approve by hand in a day" value={input.capacity} max={999} onSave={(capacity) => setInput({ ...input, capacity })} />
      </div>
      <p className="quiet">When two changes are safe apart but not together, the one worth more goes first. A change that would send Finance more approvals in one day than this is held.</p>
      <div id="note"><Note input={rehearsed} report={report} /></div>
    </div>
  )
}

function Orders({ input, onSave }: { input: Input; onSave: (orders: string) => void }) {
  const [draft, setDraft] = useState(input.orders)
  const [error, setError] = useState('')
  useEffect(() => setDraft(input.orders), [input.orders])
  const save = (text: string) => {
    try {
      parseOrders(text)
      setError('')
      onSave(text)
    } catch (e) {
      setError((e as Error).message)
    }
  }
  let table: ReactNode = null
  try {
    const { columns, rows } = parseOrders(input.orders)
    table = (
      <>
        <h2>In use now: {count(rows.length, 'order')}</h2>
        <div className="scroll tall" tabIndex={0}>
          <table>
            <thead><tr>{columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{rows.map((r) => <tr key={r.tranid}>{columns.map((c) => <td key={c}>{r[c]}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </>
    )
  } catch {
    table = null
  }
  return (
    <>
      <h1>The orders used for the rehearsal</h1>
      <p>Replace them with an export of your own week. It is read in this browser and not sent anywhere.</p>
      <p>
        Needed columns: tranid, source, trandate, entity, total, shipstate. The source must match a connector file, or be TYPED for orders entered by hand.
        Other columns can be used in conditions. Customer fields start with "customer.".
      </p>
      <label>
        Orders as CSV
        <textarea className="code" rows={12} spellCheck={false} maxLength={MAX_TEXT} value={draft} onChange={(e) => setDraft(e.target.value)} />
      </label>
      {error && <p className="bad" role="alert">{error} The orders in use were not changed.</p>}
      <div className="row">
        <button type="button" disabled={draft === input.orders} onClick={() => save(draft)}>Rehearse with these orders</button>
        <label className="upload">
          Upload a CSV
          <input type="file" accept=".csv,text/csv" onChange={async (e) => {
            const file = e.target.files?.[0]
            e.target.value = ''
            if (!file) return
            if (file.size > MAX_TEXT) return setError(`${file.name} is larger than ${MAX_TEXT / 1000} KB.`)
            const text = await file.text()
            setDraft(text)
            save(text)
          }} />
        </label>
      </div>
      {table}
    </>
  )
}

export default function App() {
  const { input, setInput, report, rehearsed, error, busy, reset } = useRehearsal()
  const hash = useHash()
  const change = input.changes.find((c) => c.id === hash)
  const view = change ? 'change' : hash === 'orders' || hash === 'production' ? hash : 'release'
  const broken = error ? [error] : (report?.problems ?? [])
  const tab = (id: string, name: string, on: boolean) => <a href={`#${id}`} aria-current={on ? 'page' : undefined}>{name}</a>
  const next = report?.verdicts.find((v) => v.kind !== 'release' && v.id !== change?.id)

  return (
    <>
      <div className="top">
        <strong>NetSuite change rehearsal</strong>
        <nav aria-label="Screens">
          {tab('', 'Release', view === 'release' || view === 'change')}
          {tab('orders', 'Orders', view === 'orders')}
          {tab('production', 'Production today', view === 'production')}
        </nav>
        <button type="button" className="plain" onClick={() => { reset(); location.hash = '' }}>Reset sample data</button>
      </div>
      <main>
        {view === 'release' && (
          <header>
            <h1>Which NetSuite changes can go live tonight?</h1>
            <p className="lead">
              For whoever owns NetSuite. Your partner says {count(input.changes.length, 'change')} {input.changes.length === 1 ? 'is' : 'are'} ready. This replays one week of orders through the partner's own files, and shows which orders would stop before the warehouse. The sample data is invented.
            </p>
          </header>
        )}
        {broken.length > 0 && (
          <div className="alarm" role="alert">
            <strong>No advice right now.</strong>
            <ul>{broken.map((b) => <li key={b}>{b}</li>)}</ul>
            <p>Correct it under <a href="#orders">Orders</a> or <a href="#production">Production today</a>, or press Reset sample data.</p>
          </div>
        )}
        {view === 'release' && !broken.length && (report ? <Release {...{ input, rehearsed, report, busy, setInput }} /> : <p role="status">Replaying the orders...</p>)}
        {change && (
          <ChangePage
            key={change.id} {...{ change, input, rehearsed, busy, next }} report={broken.length ? null : report}
            verdict={broken.length ? undefined : report?.verdicts.find((v) => v.id === change.id)}
            onChange={(c) => setInput({ ...input, changes: input.changes.map((x) => (x.id === c.id ? c : x)) })}
            onRemove={() => { setInput({ ...input, changes: input.changes.filter((c) => c.id !== change.id) }); location.hash = '' }}
          />
        )}
        {busy && report && <p className="pending" role="status">Rehearsing your edit. The result on screen is the one before it.</p>}
        {view === 'orders' && <Orders input={input} onSave={(orders) => setInput({ ...input, orders })} />}
        {view === 'production' && (
          <>
            <h1>What runs in production today</h1>
            <p>
              The baseline each change is compared with. Take the .xml and .js files from your SuiteCloud project. The warehouse feed is a SuiteQL .sql file, and each connector is a .json file with its field mappings.
            </p>
            <Files files={input.production} save="Use as production" onChange={(production) => setInput({ ...input, production })} />
          </>
        )}
      </main>
    </>
  )
}
