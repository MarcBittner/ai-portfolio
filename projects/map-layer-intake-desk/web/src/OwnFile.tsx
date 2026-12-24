import { type ClipboardEvent, type FormEvent, useEffect, useRef, useState } from 'react'
import { feature } from 'topojson-client'
import type { GeometryCollection, Topology } from 'topojson-specification'
import states from 'us-atlas/states-10m.json'
import type { Shape } from './geo'
import { MAX_BYTES } from './parse'
import { type OwnFile, ownLayer } from './workspace'

interface County {
  id: string
  name: string
  shape: Shape
}
type Named = GeometryCollection<{ name: string }>

// The NAD27 grid covers the lower 48 states, so the choice of states does too.
const OUTSIDE = ['02', '15', '60', '66', '69', '72', '78']
const stateNames = (states as unknown as Topology<{ states: Named }>).objects.states.geometries
  .map((g) => ({ id: String(g.id), name: (g.properties as { name: string }).name }))
  .filter((s) => !OUTSIDE.includes(s.id))
  .sort((a, b) => a.name.localeCompare(b.name))

const EXAMPLE = {
  title: 'Fire hydrants',
  state: '48',
  county: '48453',
  text: 'id,name,x,y\nH-1,Hydrant at the ferry ramp,3115180.9,10071477.0\nH-2,Hydrant at the depot,3118338.5,10075180.4\nH-3,Hydrant at the mill,3110402.3,10078722.6\n',
}

export function OwnFileDialog({ onAdd, onClose }: { onAdd(o: OwnFile): void; onClose(): void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [counties, setCounties] = useState<County[] | null>(null)
  const [title, setTitle] = useState('')
  const [text, setText] = useState('')
  const [known, setKnown] = useState('')
  const [state, setState] = useState('06')
  const [county, setCounty] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    dialog.current?.showModal()
    import('us-atlas/counties-10m.json')
      .then((m) => {
        const topo = m.default as unknown as Topology<{ counties: Named }>
        setCounties(
          feature(topo, topo.objects.counties)
            .features.map((f) => ({
              id: String(f.id),
              name: f.properties.name,
              shape: (f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : (f.geometry as GeoJSON.MultiPolygon).coordinates) as Shape,
            }))
            .sort((a, b) => a.name.localeCompare(b.name)),
        )
      })
      .catch(() => setError('The county list could not be loaded. Close this window and try again.'))
  }, [])

  const readFile = async (file: File | undefined) => {
    if (!file) return
    if (file.size > MAX_BYTES) return setError('The file is larger than 2 MB.')
    setText(await file.text())
    setTitle((t) => t || file.name.replace(/\.\w+$/, ''))
    setError('')
  }
  // Browsers take most of a minute to insert thousands of pasted lines one by one; setting the text at once does not.
  const paste = (e: ClipboardEvent<HTMLTextAreaElement>) => {
    const pasted = e.clipboardData.getData('text/plain')
    if (pasted.length < 10_000) return
    e.preventDefault()
    const { selectionStart, selectionEnd } = e.currentTarget
    setText(text.slice(0, selectionStart) + pasted + text.slice(selectionEnd))
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const c = counties?.find((x) => x.id === county)
    if (!c) return setError('Choose the county the points should be in.')
    const own = {
      text,
      known,
      county,
      countyName: `${c.name}, ${stateNames.find((s) => s.id === state)!.name}`,
      area: c.shape,
    }
    try {
      ownLayer(own)
    } catch (err) {
      return setError((err as Error).message)
    }
    onAdd({ ...own, key: `own-${Date.now()}`, title: title.trim().slice(0, 60) || 'My file' })
  }

  return (
    <dialog ref={dialog} aria-labelledby="own-title" onClose={onClose}>
      <form onSubmit={submit}>
        <h2 id="own-title">Check your own file</h2>
        <p>CSV, GeoJSON or ArcGIS JSON with points in the lower 48 states. It stays in this browser tab and is not sent anywhere. The desk keeps your last five files.</p>
        <button
          type="button"
          onClick={() => {
            setTitle(EXAMPLE.title)
            setState(EXAMPLE.state)
            setCounty(EXAMPLE.county)
            setText(EXAMPLE.text)
            setError('')
          }}
        >
          Fill in an example from Texas
        </button>
        <label>
          Open a file
          <input type="file" accept=".csv,.txt,.json,.geojson" onChange={(e) => readFile(e.target.files?.[0])} />
        </label>
        <label>
          Or paste its content
          <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} onPaste={paste} spellCheck={false} />
        </label>
        <label>
          Name
          <input value={title} maxLength={60} onChange={(e) => setTitle(e.target.value)} />
        </label>
        <div className="pair">
          <label>
            State
            <select
              value={state}
              onChange={(e) => {
                setState(e.target.value)
                setCounty('')
              }}
            >
              {stateNames.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            County the points should be in
            <select value={county} onChange={(e) => setCounty(e.target.value)} disabled={!counties}>
              <option value="">{counties ? 'Choose a county' : 'Loading counties'}</option>
              {counties
                ?.filter((c) => c.id.startsWith(state))
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </label>
        </div>
        <label>
          Known positions, if you have them (CSV with id, longitude, latitude)
          <textarea rows={3} value={known} onChange={(e) => setKnown(e.target.value)} spellCheck={false} />
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div className="actions">
          <button className="primary" type="submit" disabled={!counties}>
            Check this file
          </button>
          <button type="button" onClick={() => dialog.current?.close()}>
            Cancel
          </button>
        </div>
      </form>
    </dialog>
  )
}
