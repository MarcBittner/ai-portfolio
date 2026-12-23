import { useCallback, useEffect, useMemo, useState } from 'react'
import { type Curve, DQDV, gql, type Method, SAVE, type Trace, TRACE } from './api'
import { dipVerdict, type Window, windowFromRelayout } from './logic'
import Plot from './Plot'

export default function CycleDetail({ cell, cycle, onSaved }: { cell: string; cycle: number; onSaved: () => void }) {
  const [method, setMethod] = useState<Method>('MIN_MAX')
  const [zoom, setZoom] = useState<Window>(null)
  const [trace, setTrace] = useState<Trace | null>(null)
  const [curves, setCurves] = useState<Curve[]>([])
  const [note, setNote] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let current = true
    gql<{ trace: Trace }>(TRACE, { cell, cycle, method, ...zoom })
      .then((d) => { if (current) { setTrace(d.trace); setError('') } })
      .catch((e: Error) => { if (current) setError(e.message) })
    return () => { current = false }
  }, [cell, cycle, method, zoom])

  useEffect(() => {
    let current = true
    gql<{ dqDv: Curve[] }>(DQDV, { cell, cycles: cycle === 1 ? [1] : [1, cycle] })
      .then((d) => { if (current) setCurves(d.dqDv) })
      .catch((e: Error) => { if (current) setError(e.message) })
    return () => { current = false }
  }, [cell, cycle])

  const relayout = useCallback((event: Record<string, unknown>) => {
    const next = windowFromRelayout(event)
    if (next !== undefined) setZoom(next)
  }, [])

  const traceData = useMemo(() => trace ? [
    { x: trace.seconds, y: trace.volts, name: 'Voltage (V)', mode: 'lines' as const, line: { width: 1.2, color: '#1d5fd1' } },
    { x: trace.seconds, y: trace.amps, name: 'Current (A)', mode: 'lines' as const, yaxis: 'y2', line: { width: 1, color: '#c9820a' } },
  ] : [], [trace])
  const traceLayout = useMemo(() => ({
    uirevision: `${cell}-${cycle}`,
    xaxis: { title: { text: 'Time (s)' }, anchor: 'y2' as const, ...(zoom ? { range: [zoom.start, zoom.end] } : { autorange: true }) },
    yaxis: { title: { text: 'Voltage (V)' }, domain: [0.36, 1] },
    yaxis2: { title: { text: 'Current (A)' }, domain: [0, 0.28] },
  }), [cell, cycle, zoom])
  const curveData = useMemo(() => curves.map((c) => ({
    x: c.volts, y: c.dqDv, name: `Cycle ${c.cycle}`, mode: 'lines' as const,
  })), [curves])
  const curveLayout = useMemo(() => ({
    xaxis: { title: { text: 'Voltage (V), corrected for resistance' } },
    yaxis: { title: { text: 'dQ/dV (Ah/V)' } },
  }), [])

  const verdict = trace && dipVerdict(trace.dipMv, trace.dipShownMv)

  const save = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await gql(SAVE, { cell, cycle, note })
      setNote('')
      setError('')
      onSaved()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <section aria-label="Cycle detail">
      <div className="card">
        <div className="row">
          <h2>Cell {cell}, cycle {cycle}</h2>
          <label>Downsampling{' '}
            <select value={method} onChange={(e) => setMethod(e.target.value as Method)}>
              <option value="MIN_MAX">Keep peaks (min and max)</option>
              <option value="EVERY_NTH">Every Nth sample</option>
            </select>
          </label>
          <button type="button" onClick={() => setZoom(null)} disabled={!zoom}>Show whole cycle</button>
        </div>
        {trace && verdict && (
          <p className={verdict === 'hidden' ? 'readout warn' : 'readout'} data-testid="readout">
            Drawing {trace.seconds.length.toLocaleString('en-US')} of {trace.samplesInWindow.toLocaleString('en-US')} samples.{' '}
            {verdict === 'none' && 'No sudden voltage dip in this window.'}
            {verdict === 'drawn' && <>Sudden dip of <b>{trace.dipMv.toFixed(0)} mV</b> at {trace.dipAtSeconds.toFixed(1)} s, and this chart draws it.</>}
            {verdict === 'hidden' && <>The data holds a <b>{trace.dipMv.toFixed(0)} mV</b> dip at {trace.dipAtSeconds.toFixed(1)} s. <b>This chart is hiding it</b> ({trace.dipShownMv.toFixed(0)} mV drawn).</>}
            {verdict !== 'none' && (
              <>{' '}<button type="button" onClick={() => setZoom({ start: trace.dipAtSeconds - 20, end: trace.dipAtSeconds + 20 })}>Zoom to the dip</button></>
            )}
          </p>
        )}
        <Plot data={traceData} layout={traceLayout} label="Voltage and current over time" onRelayout={relayout} />
        <p className="hint">Drag across the chart to zoom. The server resends that window at full detail.</p>
      </div>
      <div className="card">
        <h2>Incremental capacity, cycle 1 against cycle {cycle}</h2>
        <Plot data={curveData} layout={curveLayout} label="dQ/dV curves" />
      </div>
      <form className="card row" onSubmit={save}>
        <label className="grow">Finding for {cell}, cycle {cycle}
          <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} placeholder="What did you see?" />
        </label>
        <button type="submit" disabled={!note.trim()}>Save finding</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}
