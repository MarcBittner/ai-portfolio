import { useCallback, useEffect, useMemo, useState } from 'react'
import { type Cell, FADE, type Fade, type Finding, gql, OVERVIEW } from './api'
import CycleDetail from './CycleDetail'
import { status } from './logic'
import Plot from './Plot'

export default function App() {
  const [cells, setCells] = useState<Cell[]>([])
  const [findings, setFindings] = useState<Finding[]>([])
  const [chosen, setChosen] = useState<string[]>(['A-01', 'A-03', 'B-02', 'C-02'])
  const [fade, setFade] = useState<Fade[]>([])
  const [open, setOpen] = useState<{ cell: string; cycle: number }>({ cell: 'B-02', cycle: 212 })
  const [error, setError] = useState('')

  const load = useCallback(() => {
    gql<{ cells: Cell[]; findings: Finding[] }>(OVERVIEW)
      .then((d) => { setCells(d.cells); setFindings(d.findings) })
      .catch((e: Error) => setError(e.message))
  }, [])
  useEffect(load, [load])
  useEffect(() => {
    let current = true
    gql<{ fade: Fade[] }>(FADE, { cells: chosen })
      .then((d) => { if (current) setFade(d.fade) })
      .catch((e: Error) => setError(e.message))
    return () => { current = false }
  }, [chosen])

  const toggle = (name: string) =>
    setChosen((now) => (now.includes(name) ? now.filter((n) => n !== name) : [...now, name]))
  const pick = useCallback((cell: string, cycle: number) => setOpen({ cell, cycle }), [])

  const fadeData = useMemo(() => fade.map((f) => ({
    x: f.cycles, y: f.retentionPct, name: f.cell, mode: 'lines' as const, line: { width: 1.4 },
  })), [fade])
  const fadeLayout = useMemo(() => ({
    xaxis: { title: { text: 'Cycle' } },
    yaxis: { title: { text: 'Capacity retention (%)' } },
    hovermode: 'closest' as const,
    shapes: [{ type: 'line' as const, xref: 'paper' as const, x0: 0, x1: 1, y0: 80, y1: 80, line: { dash: 'dot' as const, color: '#b3261e' } }],
  }), [])

  return (
    <main>
      <header>
        <h1>Cell fade explorer</h1>
        <p>Battery cycle test data. Which cells are fading too fast, which cycle shows why, and does the chart still draw the spike? All data is invented.</p>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="card">
        <h2>Cells on test</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Plot</th><th>Cell</th><th>Conditions</th><th>Retention</th><th>Resistance</th><th>Knee at</th><th>80% at</th><th>Status</th><th>Voltage dropouts</th></tr>
            </thead>
            <tbody>
              {cells.map((c) => (
                <tr key={c.name}>
                  <td><input type="checkbox" aria-label={`Plot ${c.name}`} checked={chosen.includes(c.name)} onChange={() => toggle(c.name)} /></td>
                  <td><button type="button" className="link" onClick={() => pick(c.name, c.kneeCycle ?? 500)}>{c.name}</button></td>
                  <td>{c.supplier}, {c.chemistry}, {c.temperatureC} °C, {c.chargeCRate}C</td>
                  <td>{c.retentionPct.toFixed(1)}%</td>
                  <td>+{c.resistanceGrowthPct.toFixed(0)}%</td>
                  <td>{c.kneeCycle ? `cycle ${c.kneeCycle}` : 'none'}</td>
                  <td>{c.endOfLifeCycle ? `~cycle ${c.endOfLifeCycle}` : c.retentionPct <= 80 ? 'passed' : 'not fading'}</td>
                  <td><span className={`tag ${status(c).toLowerCase()}`}>{status(c)}</span></td>
                  <td>{c.dropoutCycles.map((n) => (
                    <button type="button" className="link" key={n} onClick={() => pick(c.name, n)}>cycle {n}</button>
                  ))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="card">
        <h2>Capacity fade</h2>
        <Plot data={fadeData} layout={fadeLayout} label="Capacity retention by cycle" onPick={pick} />
        <p className="hint">Click a point to open that cycle. The dotted line is 80%, a common end-of-life mark.</p>
      </div>
      <CycleDetail key={`${open.cell}-${open.cycle}`} cell={open.cell} cycle={open.cycle} onSaved={load} />
      <div className="card">
        <h2>Saved findings</h2>
        {findings.length === 0 ? <p className="hint">None yet. Visitors share this list.</p> : (
          <ul>{findings.map((f, i) => <li key={i}><b>{f.cell}, cycle {f.cycleNumber}:</b> {f.note}</li>)}</ul>
        )}
      </div>
    </main>
  )
}
