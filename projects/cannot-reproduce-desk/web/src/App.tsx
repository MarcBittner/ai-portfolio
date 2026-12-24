import { useCallback, useEffect, useRef, useState } from 'react'
import { type Board, judge, type Report, run, start, type Try } from './api'
import { OwnReport } from './OwnReport'
import { Sheet } from './Sheet'
import { tag } from './words'

interface Work {
  open: string
  build: string
  runs: Record<string, Try[]>
}
const FRESH: Work = { open: 'BUG-101', build: '4.2.0', runs: {} }
const STORE = 'cannot-reproduce-desk'
const RELEASE = { yes: 'may go out', no: 'must not go out', unknown: 'is not decided' }

function load(): Work {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE) ?? 'null')
    return saved && typeof saved.runs === 'object' ? { ...FRESH, ...saved } : FRESH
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
  const [own, setOwn] = useState(false)
  // Raised by Reset, so that tries still on their way do not land in the fresh desk.
  const round = useRef(0)

  const refresh = useCallback(async (next: Work) => {
    const mine = round.current
    const b = await judge(next.build, next.runs)
    if (mine !== round.current) return null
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

  const report = reports.find((r) => r.id === work.open) ?? reports[0]
  const unsettled = reports.filter((r) => board.verdicts[r.id].state === 'open')
  const open = (id: string) => {
    setOwn(false)
    setWork((w) => ({ ...w, open: id }))
    requestAnimationFrame(() => document.getElementById('sheet-title')?.focus())
  }
  const add = (w: Work, id: string, more: Try[]): Work => ({ ...w, runs: { ...w.runs, [id]: [...(w.runs[id] ?? []), ...more] } })
  const runOne = (build: string, key: string, count: number) =>
    guard(async () => {
      await refresh(add(work, report.id, await run(report.id, build, key, count)))
    })
  const runAll = () =>
    guard(async () => {
      const mine = round.current
      let w = work
      let b: Board | null = board
      // A report can need several steps: a refused key first, then a valid one, or an older build.
      for (let step = 0; step < 8 && b; step++) {
        const todo = reports.filter((r) => b!.verdicts[r.id].state === 'open')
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
        b = await refresh(w)
      }
    })
  const reset = () => {
    round.current++
    setOwn(false)
    guard(async () => void (await refresh(FRESH)))
  }

  return (
    <>
      <header>
        <div>
          <h1>Cannot reproduce?</h1>
          <p>
            Some bugs show only now and then, above all in AI features. Before you close a report from another test team,
            see if your tries prove anything.
          </p>
        </div>
        <div className="tools">
          <button aria-pressed={own} onClick={() => setOwn(!own)}>
            {own ? 'Back to the reports' : 'Check your own report'}
          </button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <section className={`release ${board.release}`} aria-label="Release">
        <p role="status">
          <strong>
            Build {work.build} {RELEASE[board.release]}.
          </strong>{' '}
          {board.why}
        </p>
        <div className="actions">
          {unsettled.length > 0 && (
            <button disabled={busy} onClick={runAll}>
              Run what is missing for all {unsettled.length}
            </button>
          )}
          {work.build === '4.2.0' ? (
            <button disabled={busy} onClick={() => guard(async () => void (await refresh({ ...work, build: '4.2.1' })))}>
              Load build 4.2.1 with the fixes
            </button>
          ) : (
            <button disabled={busy} onClick={() => guard(async () => void (await refresh({ ...work, build: '4.2.0' })))}>
              Go back to build 4.2.0
            </button>
          )}
        </div>
      </section>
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
                  list[i] = { ...list[i], faults: list[i].faults.length ? [] : [report.fault], overruled: !list[i].overruled }
                  await refresh({ ...work, runs: { ...work.runs, [report.id]: list } })
                })
              }
            />
          </div>
        )}
      </main>
      <footer>
        The game, the reports and the assistant are invented. The assistant is a small service inside this demo with faults
        planted on purpose, and each try is a real request to it.{' '}
        {model
          ? 'Its policy answers are written by a language model when one answers. Each answer says who wrote it.'
          : 'No language model is connected, so fixed rules write its answers. The faults are the same either way.'}
      </footer>
    </>
  )
}
