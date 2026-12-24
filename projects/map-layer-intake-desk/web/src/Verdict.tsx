import { useState } from 'react'
import { LIMITS } from './diagnose'
import { download, pointsGeoJson, STATUS } from './export'
import type { LonLat } from './geo'
import { asSentText, count, evidence, headline, metres, note, proof, readingText } from './words'
import type { Decision, Reviewed } from './workspace'

interface Props {
  file: Reviewed
  next: Reviewed | null
  onDecide(d: Decision | null): void
  onResend(): void
  onRemove(): void
  onOpen(key: string): void
  onShow(at: LonLat): void
}

const TONE = { 'as-labelled': 'good', identified: 'warn', mislabelled: 'warn', unsettled: 'warn', shifted: 'bad', scattered: 'bad', nowhere: 'bad' }
const POINT = { ...STATUS, known: 'Known site' }
const SHOWN = 60

export function Verdict({ file: f, next, onDecide, onResend, onRemove, onOpen, onShow }: Props) {
  const [copied, setCopied] = useState('')
  const c = f.check
  const head = headline(f)
  const fresh = f.placed.filter((p) => p.status !== 'known')
  const held = fresh.filter((p) => p.status === 'held')
  const adds = fresh.length - held.length
  const used = f.decision?.confirmed ? c.fits.find((s) => s.reading.key === f.decision!.confirmed)! : c.best
  const nowhere = c.tried.filter((s) => s.inArea === 0 && s !== c.asSent).length
  const rank = { held: 0, close: 1, inside: 2, outside: 3, known: 4 }
  const points = [...f.placed].sort((a, b) => rank[a.status] - rank[b.status])
  const [narrow] = useState(() => window.matchMedia?.('(max-width: 760px)').matches ?? false)
  const save = used && (
    <button
      className={f.far !== null ? 'primary' : ''}
      onClick={() =>
        download(
          `${f.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'points'}.geojson`,
          'application/geo+json',
          pointsGeoJson(f.placed, used, f.decision?.confirmed ? [] : c.fits),
        )
      }
    >
      Download corrected points (GeoJSON)
    </button>
  )
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(note(f))
      setCopied('Note copied.')
    } catch {
      setCopied('This browser did not allow copying. Select the note and copy it by hand.')
    }
  }

  return (
    <section className="verdict" aria-labelledby="verdict-title">
      <h2 id="verdict-title" tabIndex={-1}>
        {f.title}
      </h2>
      <p className="meta">
        {f.sender}. {f.layer.format}, {count(f.layer.rows.length, 'point')}
        {f.layer.skipped.length > 0 && `, ${count(f.layer.skipped.length, 'line')} without a usable point (${f.layer.skipped.slice(0, 3).join('; ')})`}.
      </p>
      <div className={`finding ${c.kind !== 'unsettled' && c.best && c.best === c.asSent ? 'good' : TONE[c.kind]}`}>
        <h3>{head.title}</h3>
        <p>{head.text}</p>
      </div>
      <dl className="stakes">
        <dt>If you load it as sent</dt>
        <dd>{asSentText(f)}</dd>
        {used && (
          <>
            <dt>Why this reading</dt>
            <dd>{proof(used, f)}</dd>
          </>
        )}
      </dl>

      <div className="actions" aria-live="polite">
        {f.decision?.status === 'accepted' && (
          <>
            <p className="done">
              {f.far === null && (
                <>
                  <strong>On the list.</strong> {count(adds, 'new site')} added
                  {held.length > 0 ? `, ${held.length} held.` : '.'}
                </>
              )}
              {f.decision.confirmed && ` Confirmed by you: ${readingText(used!.reading)}.`}
            </p>
            {next && (
              <button className="primary" onClick={() => onOpen(next.key)}>
                Next file: {next.title}
              </button>
            )}
            <button onClick={() => onDecide(null)}>{f.far === null ? 'Take it off the list' : 'Undo'}</button>
            {!next && f.far === null && <p className="done">No other file is waiting. The evacuation list is below.</p>}
          </>
        )}
        {f.decision?.status === 'returned' && (
          <>
            <p className="done">
              <strong>Marked as returned.</strong> None of its points count.
            </p>
            {f.canResend && (
              <button className="primary" onClick={onResend}>
                Load the corrected file
              </button>
            )}
            {next && <button onClick={() => onOpen(next.key)}>Next file: {next.title}</button>}
            <button onClick={() => onDecide(null)}>Undo</button>
          </>
        )}
        {f.far !== null && save}
        {!f.decision && c.best && f.far === null && (
          <button className="primary" onClick={() => onDecide({ status: 'accepted' })}>
            {c.best === c.asSent ? 'Accept' : 'Correct'} and add {count(adds, 'site')}
            {held.length > 0 && `, hold ${held.length}`}
          </button>
        )}
        {f.own && <button onClick={onRemove}>Remove this file</button>}
      </div>

      {c.kind === 'unsettled' && !f.decision?.confirmed && (
        <div className="confirm">
          <p>Has the sender told you which one it is?</p>
          {c.fits.slice(0, 4).map((s) => (
            <button key={s.reading.key} onClick={() => onDecide({ status: 'accepted', confirmed: s.reading.key })}>
              It is {s.reading.name}
            </button>
          ))}
        </div>
      )}

      {(!c.best || c.kind === 'unsettled') && !f.decision?.confirmed && (
        <div className="note">
          <label htmlFor="note">Note to the sender</label>
          <textarea id="note" readOnly rows={9} value={note(f)} />
          <button onClick={copy}>Copy the note</button>
          {!f.decision && (
            <button className={c.best ? '' : 'primary'} onClick={() => onDecide({ status: 'returned' })}>
              Mark as returned to sender
            </button>
          )}
          <span role="status">{copied}</span>
        </div>
      )}

      <details open={points.length <= 12 && !narrow}>
        <summary>Each point in this file</summary>
        {f.placed.length === 0 ? (
          <p>No point is placed, because no reading fits.</p>
        ) : (
          <div className="scroll" tabIndex={0} role="region" aria-label="Each point in this file">
            <table>
              <thead>
                <tr>
                  <th scope="col">Facility</th>
                  <th scope="col">{f.far !== null ? 'Latitude, longitude' : 'Result'}</th>
                </tr>
              </thead>
              <tbody>
                {points.slice(0, SHOWN).map((p, i) => (
                  <tr key={`${p.row.id}-${i}`}>
                    <th scope="row">
                      {p.row.name}
                      {p.at && (
                        <button className="link" onClick={() => onShow(p.at!)} aria-label={`Show ${p.row.name} on the map`}>
                          Show on map
                        </button>
                      )}
                    </th>
                    <td>
                      {f.far !== null && p.metres !== null && p.status !== 'held' ? (
                        `${p.at![1].toFixed(6)}, ${p.at![0].toFixed(6)}`
                      ) : (
                        <>
                          <span className={`tag ${p.status}`}>{POINT[p.status]}</span>
                          <br />
                          {p.why}
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {points.length > SHOWN && <p>Showing {SHOWN} of {points.length.toLocaleString('en-US')}. The download has the rest.</p>}
          </div>
        )}
        {f.far === null && save}
      </details>

      <details>
        <summary>{count(c.tried.length, 'reading')} tried, and how the closest did</summary>
        <p>
          A reading fits when {LIMITS.share * 100}% of the points land in the area and, with {LIMITS.controls} or more
          known sites, both offset and scatter stay within {LIMITS.match} m.
          {nowhere > 0 && ` ${count(nowhere, 'reading')} put no point in the area and ${nowhere === 1 ? 'is' : 'are'} not listed.`}
        </p>
        <div className="scroll" tabIndex={0} role="region" aria-label="Readings tried">
          <table>
            <thead>
              <tr>
                <th scope="col">Reading</th>
                <th scope="col">In the area</th>
                <th scope="col">Offset</th>
                <th scope="col">Scatter</th>
                <th scope="col">Fits</th>
              </tr>
            </thead>
            <tbody>
              {evidence(c).map((s) => (
                <tr key={s.reading.key}>
                  <th scope="row">
                    {readingText(s.reading)}
                    {s === c.asSent && ' (as sent)'}
                  </th>
                  <td>
                    {s.inArea} of {f.layer.rows.length}
                  </td>
                  <td>{s.compared ? metres(s.shift) : 'not known'}</td>
                  <td>{s.compared ? metres(s.scatter) : 'not known'}</td>
                  <td>{s.fits ? 'Yes' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  )
}
