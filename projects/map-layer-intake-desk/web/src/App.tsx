import { useEffect, useMemo, useRef, useState } from 'react'
import { download, listCsv, STATUS } from './export'
import type { LonLat } from './geo'
import { type Focus, MapView, type View } from './MapView'
import { OwnFileDialog } from './OwnFile'
import { loadStudy, type Study } from './study'
import { Verdict } from './Verdict'
import { asSentText, count, headline } from './words'
import { type Decision, KNOWN, listOf, load, people, type Reviewed, reviewAll, save, START, type State, waiting } from './workspace'

export function App() {
  const [study, setStudy] = useState<Study | null>(null)
  const [error, setError] = useState('')
  const start = () => {
    setError('')
    loadStudy().then(setStudy, () => setError('The map data did not load.'))
  }
  useEffect(start, [])
  if (error)
    return (
      <main className="wait">
        <p role="alert">{error}</p>
        <button className="primary" onClick={start}>
          Try again
        </button>
      </main>
    )
  return study ? <Desk study={study} /> : <main className="wait">Loading the map data</main>
}

function badge(f: Reviewed): { text: string; tone: string } {
  if (f.decision?.status === 'accepted') return { text: f.far === null ? 'On the list' : 'Settled', tone: 'good' }
  if (f.decision?.status === 'returned') return { text: 'Returned', tone: 'bad' }
  if (f.check.kind === 'unsettled') return { text: 'Needs an answer', tone: 'warn' }
  if (f.check.best && f.check.best === f.check.asSent) return { text: 'Ready to add', tone: 'good' }
  return f.check.best ? { text: 'Needs correcting', tone: 'warn' } : { text: 'Cannot be used', tone: 'bad' }
}

function tally(f: Reviewed): string {
  if (f.far !== null) return 'Not part of the list'
  const held = f.placed.filter((p) => p.status === 'held').length
  const added = f.placed.filter((p) => p.status !== 'known').length - held
  return held ? `${added} added, ${held} held` : `${added} added`
}

/** The first look at a file: up close when a small shift moves someone across the edge. */
function firstLook(f: Reviewed): { view: View; at: LonLat | null } {
  if (f.decision || !f.check.best) return { view: f.check.best ? 'read' : 'sent', at: null }
  const id = [...f.wrong.missed, ...f.wrong.needless][0]?.id
  const p = f.placed.find((x) => x.row.id === id)
  const i = f.placed.findIndex((x) => x.row.id === id)
  const from = f.check.asSent?.at[i]
  const near = p?.at && from && Math.abs(from[0] - p.at[0]) < 0.05 && Math.abs(from[1] - p.at[1]) < 0.05
  if (near) return { view: 'read', at: p.at }
  // Without a zone nearby there is nothing to look at until the points are drawn.
  return { view: f.own ? 'read' : 'sent', at: null }
}

export function Desk({ study }: { study: Study }) {
  const [state, setState] = useState<State>(load)
  const [adding, setAdding] = useState(false)
  const [view, setView] = useState<View | null>(null)
  const [focus, setFocus] = useState<Focus | null | undefined>(undefined)
  const [marginText, setMarginText] = useState(String(state.margin))
  const [message, setMessage] = useState('')
  const mapBox = useRef<HTMLDivElement>(null)
  useEffect(() => save(state), [state])

  const files = useMemo(() => reviewAll(state, study.zone), [state, study])
  const file = files.find((f) => f.key === state.open) ?? files[0]
  const list = useMemo(() => listOf(files, study.zone, state.margin), [files, study, state.margin])
  const inside = list.filter((r) => r.status === 'inside')
  const silent = inside.filter((r) => r.people === null).length
  const close = list.filter((r) => r.status === 'close')
  const held = list.filter((r) => r.status === 'held')
  const left = waiting(files)
  const look = useMemo(() => firstLook(file), [file])
  const lookFocus = useMemo(() => (look.at ? { at: look.at, nonce: 0 } : null), [look])
  const shownView = file.check.best ? (view ?? look.view) : 'sent'
  const shownFocus = focus === undefined ? lookFocus : focus

  const sentAt = useMemo(() => file.check.asSent?.at ?? file.layer.rows.map(() => null), [file])
  const names = useMemo(() => file.layer.rows.map((r) => r.name), [file])
  const undrawn = shownView === 'sent' && sentAt.every((p) => p === null)

  const look0 = () => {
    setView(null)
    setFocus(undefined)
  }
  const open = (key: string) => {
    look0()
    setState((s) => ({ ...s, open: key }))
    toTitle()
  }
  // The pressed button goes away with the decision, so the keyboard needs a place to stay.
  const toTitle = (preventScroll = false) =>
    requestAnimationFrame(() => document.getElementById('verdict-title')?.focus({ preventScroll }))
  const decide = (d: Decision | null) => {
    setView('read')
    setFocus(null)
    setState((s) => {
      const { [file.key]: _, ...rest } = s.decisions
      return { ...s, decisions: d ? { ...rest, [file.key]: d } : rest }
    })
    toTitle(true)
  }
  const show = (at: LonLat) => {
    setView('read')
    setFocus((f) => ({ at, nonce: (f?.nonce ?? 0) + 1 }))
    mapBox.current?.scrollIntoView({ block: 'nearest' })
  }
  const setMargin = (text: string) => {
    setMarginText(text)
    const n = Number(text)
    if (text.trim() !== '' && Number.isFinite(n) && n >= 0 && n <= 5000) setState((s) => ({ ...s, margin: n }))
  }
  const marginOk = String(state.margin) === marginText.trim() || Number(marginText) === state.margin && marginText.trim() !== ''
  const next = [...files.slice(files.indexOf(file) + 1), ...files].find((f) => !f.decision && f.far === null && f !== file) ?? null
  const accepted = files.filter((f) => f.decision?.status === 'accepted' && f.far === null)

  return (
    <>
      <a className="skip" href="#verdict-title">
        Skip to the file that is open
      </a>
      <header>
        <div>
          <h1>Map layer intake desk</h1>
          <p>
            For a GIS team in a flood exercise. Offices send lists of sites for the evacuation map, and some use the wrong
            coordinate system, so the dots land in the wrong place. Read the finding on each file, then press the dark
            button below it.
          </p>
        </div>
        <div className="tools">
          <button onClick={() => setAdding(true)}>Check your own file</button>
          <button
            onClick={() => {
              setState((s) => ({ ...START, own: s.own }))
              setMarginText('0')
              look0()
              setMessage('Sample data is back at the start.')
            }}
          >
            Reset sample data
          </button>
        </div>
      </header>
      <main>
        <section className="counts" aria-label="The evacuation list so far" aria-live="polite">
          <p className="tell">
            <b>{inside.length}</b> facilities to tell to leave <small>
              {count(people(inside), 'person', 'people')}
              {silent > 0 && `, and ${count(silent, 'site')} without a number`}
            </small>
          </p>
          <p>
            <b>{close.length}</b> too close to the zone edge to call
          </p>
          <p>
            <b>{held.length}</b> held until someone checks
          </p>
          <p className={left ? 'waiting' : ''}>
            <b>{left}</b> not on the list yet <small>in files not accepted</small>
          </p>
        </section>

        <div className="desk">
          <nav aria-label="Files from the offices">
            <h2>Files sent in</h2>
            <ul>
              {files.map((f) => {
                const b = badge(f)
                return (
                  <li key={f.key}>
                    <button className="file" aria-current={f === file} onClick={() => open(f.key)}>
                      <strong>{f.title}</strong>
                      <span className={`tag ${b.tone}`}>{b.text}</span>
                      <small>{f.decision?.status === 'accepted' ? tally(f) : headline(f).title}</small>
                    </button>
                  </li>
                )
              })}
            </ul>
          </nav>

          <Verdict
            key={file.key + String(state.resent)}
            file={file}
            next={next}
            onDecide={decide}
            onResend={() => {
              look0()
              setState((s) => {
                const { shelters: _, ...rest } = s.decisions
                return { ...s, resent: true, decisions: rest }
              })
              toTitle()
            }}
            onRemove={() => {
              look0()
              setState((s) => {
                const { [file.key]: _, ...rest } = s.decisions
                return { ...s, open: 'care', decisions: rest, own: s.own.filter((o) => o.key !== file.key) }
              })
              toTitle()
            }}
            onOpen={open}
            onShow={show}
          />

          <section className="mapside" ref={mapBox} aria-label="Map">
            <fieldset>
              <legend>Show {file.title.toLowerCase()}</legend>
              <label>
                <input type="radio" name="view" checked={shownView === 'sent'} onChange={() => { setView('sent'); setFocus(null) }} /> as sent
              </label>
              <label>
                <input type="radio" name="view" disabled={!file.check.best} checked={shownView === 'read'} onChange={() => { setView('read'); setFocus(null) }} /> {file.check.best && file.check.best === file.check.asSent ? 'as checked' : 'as corrected'}
              </label>
              {shownFocus && <button onClick={() => { setView(shownView); setFocus(null) }}>Show all points</button>}
            </fieldset>
            <div className="frame">
              <MapView
                study={study}
                known={KNOWN}
                placed={file.placed}
                sent={sentAt}
                names={names}
                area={file.layer.area}
                own={file.own}
                view={shownView}
                focus={shownFocus}
                label={`Map of ${file.title.toLowerCase()} ${shownView === 'sent' ? 'as sent' : 'as corrected'}. The tables on this page hold the same facts.`}
              />
              {undrawn && (
                <p className="overlay">
                  {asSentText(file)}
                  <button onClick={() => { setView('read'); setFocus(null) }} disabled={!file.check.best}>
                    Show as corrected
                  </button>
                </p>
              )}
            </div>
            <ul className="legend">
              <li><i className="pin pin-inside"><span /></i>Tell to leave</li>
              <li><i className="pin pin-outside"><span /></i>Outside</li>
              <li><i className="pin pin-close"><span /></i>Too close</li>
              <li><i className="pin pin-held"><span /></i>Held</li>
              <li><i className="pin pin-sent"><span /></i>As sent</li>
              <li><i className="pin pin-known"><span /></i>Already on the map</li>
              <li><i className="zonekey" />Zone to leave (invented)</li>
            </ul>
            {file.far !== null && (
              <p className="far">The exercise zone is {file.far.toLocaleString('en-US')} km away, so this file stays off the evacuation list. Download its points instead.</p>
            )}
          </section>
        </div>

        <section className="list" aria-labelledby="list-title">
          <div className="listhead">
            <h2 id="list-title">Evacuation list</h2>
            <label>
              Also tell sites within
              <input inputMode="numeric" value={marginText} onChange={(e) => setMargin(e.target.value)} aria-invalid={!marginOk} aria-describedby="margin-help" />
              m of the zone
            </label>
            <button onClick={() => download('evacuation-list.csv', 'text/csv', listCsv(list, state.margin))}>Download list (CSV)</button>
          </div>
          <p id="margin-help" className={marginOk ? 'help' : 'error'} role={marginOk ? undefined : 'alert'}>
            {marginOk
              ? `${count(list.length, 'site')}: ${KNOWN.length} that were on the map before and ${list.length - KNOWN.length} from ${count(accepted.length, 'accepted file')}.`
              : `Enter a number from 0 to 5,000. The list still uses ${state.margin} m.`}
          </p>
          <div className="scroll" tabIndex={0} role="region" aria-label="Table of the evacuation list">
            <table role="table">
              <thead role="rowgroup">
                <tr role="row">
                  <th role="columnheader" scope="col">Facility</th>
                  <th role="columnheader" scope="col">People</th>
                  <th role="columnheader" scope="col">Decision</th>
                  <th role="columnheader" scope="col">Why</th>
                  <th role="columnheader" scope="col">From</th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {list.slice(0, 200).map((r) => (
                  <tr role="row" key={r.source + r.id}>
                    <th role="rowheader" scope="row">{r.name}</th>
                    <td role="cell" className="num">{r.people ?? 'not given'}</td>
                    <td role="cell">
                      <span className={`tag ${r.status}`}>{STATUS[r.status]}</span>
                    </td>
                    <td role="cell">{r.why}</td>
                    <td role="cell">{r.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {list.length > 200 && <p>Showing 200 of {list.length.toLocaleString('en-US')}. The download has all of them.</p>}
        </section>
        <p role="status" className="sr">{message}</p>
      </main>
      <footer>
        The facilities, their numbers and the zone are invented. Roads, river and county outlines are public US Census data.
        Not for use in a real emergency.
      </footer>
      {adding && (
        <OwnFileDialog
          onClose={() => setAdding(false)}
          onAdd={(o) => {
            setAdding(false)
            look0()
            setState((s) => ({ ...s, own: [...s.own.slice(-4), o], open: o.key }))
            toTitle()
          }}
        />
      )}
    </>
  )
}
