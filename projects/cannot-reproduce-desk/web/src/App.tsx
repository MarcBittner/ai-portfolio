import { useCallback, useEffect, useRef, useState } from 'react'
import { type Board, judge, type Report, run, start, type Try } from './api'
import { OwnReport } from './OwnReport'
import { isFull, Sheet } from './Sheet'
import { overrule, tag } from './words'

interface Work {
  build: string
  runs: Record<string, Try[]>
}
const FRESH: Work = { build: '4.2.0', runs: {} }
const STORE = 'cannot-reproduce-desk'
const RELEASE = { yes: 'may go out', no: 'must not go out', unknown: 'is not decided' }

/** The address names what is open, so that Back and a reload keep the place. */
const OWN = 'own'
const place = () => location.hash.slice(1)

function load(): Work {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE) ?? 'null')
    return saved?.build && saved.runs && typeof saved.runs === 'object' ? { build: saved.build, runs: saved.runs } : FRESH
  } catch {
    return FRESH
  }
}

export function App() {
  const [reports, setReports] = useState<Report[]>([])
  const [model, setModel] = useState(false)
  const [work, setWork] = useState<Work>(load)
  const [board, setBoard] = useState<Board | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [at, setAt] = useState(place)
  // Raised by Reset, so that tries still on their way do not land in the fresh desk.
  const round = useRef(0)

  const refresh = useCallback(async (next: Work, mine = round.current) => {
    const b = await judge(next.build, next.runs)
    if (mine !== round.current) return
    setBoard(b)
    setWork(next)
    try {
      sessionStorage.setItem(STORE, JSON.stringify(next))
    } catch {
      // Without storage the work only does not survive a reload.
    }
    return b
  }, [])

  const guard = async (job: () => Promise<void>) => {
    setBusy(true)
    setError('')
    try {
      await job()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const begin = () =>
    guard(async () => {
      const s = await start()
      setReports(s.reports)
      setModel(s.model)
      try {
        await refresh(work)
      } catch {
        await refresh(FRESH) // stored by an older version of this page
      }
    })
  useEffect(() => void begin(), [])
  useEffect(() => {
    const moved = () => {
      setAt(place())
      requestAnimationFrame(() => document.getElementById(place() === OWN ? 'own-title' : 'sheet-title')?.focus())
    }
    addEventListener('hashchange', moved)
    return () => removeEventListener('hashchange', moved)
  }, [])

  if (!board || !reports.length)
    return (
      <main className="wait">
        {error ? (
          <>
            <p role="alert">{error}</p>
            <button className="primary" onClick={begin}>
              Try again
            </button>
          </>
        ) : (
          <p>Loading the reports</p>
        )}
      </main>
    )

  const report = reports.find((r) => r.id === at) ?? reports[0]
  const own = at === OWN
  const unsettled = reports.filter((r) => board.verdicts[r.id].state === 'open' && !isFull(work.runs[r.id]))
  const open = (id: string) => {
    location.hash = id
  }
  const add = (w: Work, id: string, more: Try[]): Work => ({ ...w, runs: { ...w.runs, [id]: [...(w.runs[id] ?? []), ...more] } })
  const runOne = (build: string, key: string, count: number) =>
    guard(async () => {
      const mine = round.current
      await refresh(add(work, report.id, await run(report.id, build, key, count)), mine)
    })
  const runAll = () =>
    guard(async () => {
      const mine = round.current
      let w = work
      let b: Board | null = board
      // A report can need several steps: a refused key first, then a valid one, or an older build.
      for (let step = 0; step < 8 && b; step++) {
        const todo = reports.filter((r) => b!.verdicts[r.id].state === 'open' && !isFull(w.runs[r.id]))
        if (!todo.length) return
        const got = await Promise.all(
          todo.map((r) => {
            const v = b!.verdicts[r.id]
            return run(r.id, v.try_build, v.try_key, Math.min(v.more, 25))
          }),
        )
        if (mine !== round.current) return
        todo.forEach((r, i) => {
          w = add(w, r.id, got[i])
        })
        b = (await refresh(w, mine)) ?? null
      }
    })
  const reset = () => {
    round.current++
    if (at) location.hash = ''
    guard(async () => void (await refresh(FRESH)))
  }

  return (
    <>
      <header>
        <div>
          <h1>Cannot reproduce?</h1>
          <p>
            For testers who review bug reports from another team. A bug in an AI feature may show only now and then, so a few
            clean tries prove little. Run the tries that are missing, then close the report or confirm it.
          </p>
        </div>
        <div className="tools">
          <button aria-pressed={own} onClick={() => open(own ? '' : OWN)}>
            {own ? 'Back to the reports' : 'Check your own report'}
          </button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>
      {!own && <section className={`release ${board.release}`} aria-label="Release">
        <p role="status">
          <strong>
            Build {work.build} {RELEASE[board.release]}.
          </strong>{' '}
          {board.why}
        </p>
        <div className="actions">
          {unsettled.length > 0 && (
            <button disabled={busy} onClick={runAll}>
              Run all missing tries
            </button>
          )}
          {work.build === '4.2.0' ? (
            <button disabled={busy} onClick={() => guard(async () => void (await refresh({ ...work, build: '4.2.1' })))}>
              Load next build 4.2.1
            </button>
          ) : (
            <button disabled={busy} onClick={() => guard(async () => void (await refresh({ ...work, build: '4.2.0' })))}>
              Go back to build 4.2.0
            </button>
          )}
        </div>
      </section>}
      {error && (
        <p role="alert" className="error bar">
          {error}
        </p>
      )}
      <main>
        {own ? (
          <OwnReport />
        ) : (
          <div className="desk" aria-busy={busy}>
            <nav aria-label="Reports">
              <h2>Six reports from two teams</h2>
              <ul>
                {reports.map((r) => {
                  const t = tag(r, board.verdicts[r.id], work.build)
                  return (
                    <li key={r.id}>
                      <button aria-current={r === report} onClick={() => open(r.id)}>
                        <span className={`tag ${t.tone}`}>{t.text}</span>
                        <strong>{r.title}</strong>
                        <small>
                          {r.id}, sent as {r.severity}, seen {r.seen} of {r.of}
                        </small>
                      </button>
                    </li>
                  )
                })}
              </ul>
            </nav>
            <Sheet
              key={report.id + work.build}
              report={report}
              verdict={board.verdicts[report.id]}
              mine={work.runs[report.id] ?? []}
              build={work.build}
              busy={busy}
              onRun={runOne}
              onOpen={open}
              onOverrule={(i) =>
                guard(async () => {
                  const list = [...work.runs[report.id]]
                  list[i] = { ...list[i], ...overrule(list[i], report.fault) }
                  await refresh({ ...work, runs: { ...work.runs, [report.id]: list } })
                })
              }
            />
          </div>
        )}
      </main>
      <footer>
        The game, the reports and the assistant are invented. The assistant is a small service inside this demo with faults
        planted on purpose, and each try asks it again.{' '}
        {model
          ? 'Its policy answers are written by a language model when one answers. Each answer says who wrote it.'
          : 'No language model is connected, so fixed rules write its answers. The faults are the same either way.'}
      </footer>
    </>
  )
}
