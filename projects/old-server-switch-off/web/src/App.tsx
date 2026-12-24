import { useCallback, useEffect, useRef, useState } from 'react'
import { check, getSample, plan, type Case, type Item, type Sample, type Verdict } from './api'
import { Files } from './Files'
import { Uses } from './Uses'
import { isDay, long, nextStep, sentence, things, type Next } from './words'

const KEY = 'switch-off-v1'

function stored(): Case | null {
  try {
    const c = JSON.parse(localStorage.getItem(KEY) ?? 'null')
    return c?.files && c?.old && c?.marks ? c : null
  } catch {
    return null
  }
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null)
  const [state, setState] = useState<Case | null>(null)
  const [verdict, setVerdict] = useState<Verdict | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [filesOpen, setFilesOpen] = useState(false)
  const [kept, setKept] = useState(true)
  const turn = useRef(0)
  const answer = useRef<HTMLParagraphElement>(null)

  const ask = useCallback(async (c: Case) => {
    setState(c)
    const mine = ++turn.current
    if (!isDay(c.start) || !isDay(c.off)) return setError('Fill in both days.')
    setBusy(true)
    try {
      const v = await check(c)
      if (mine !== turn.current) return
      setVerdict(v)
      setError('')
      try {
        localStorage.setItem(KEY, JSON.stringify(c))
        setKept(true)
      } catch {
        setKept(false)
      }
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message)
    } finally {
      if (mine === turn.current) setBusy(false)
    }
  }, [])

  const load = useCallback(async () => {
    setError('')
    try {
      const s = await getSample()
      setSample(s)
      await ask(stored() ?? s.case)
    } catch (e) {
      setError((e as Error).message)
    }
  }, [ask])
  useEffect(() => void load(), [load])

  if (!sample || !state || !verdict) {
    return (
      <main className="wait">
        <h1>Old server switch-off check</h1>
        {error ? <><p className="error" role="alert">{error}</p>
          <button onClick={() => (sample ? void ask(sample.case) : void load())}>Try again</button></>
          : <p>Reading the exports.</p>}
      </main>
    )
  }

  const isSample = state.files.dhcp === sample.case.files.dhcp && state.old.name === sample.case.old.name
  const next = nextStep(state, verdict, isSample ? sample.after.later_on : null)
  const blocking = verdict.items.filter(i => i.blocks)
  const holder = verdict.items.find(i => i.finding.key === verdict.held_by)

  async function go(n: Next) {
    if (!state || !sample) return
    if (n.do === 'mark') await ask({ ...state, marks: { ...state.marks, ...Object.fromEntries(n.keys.map(k => [k, n.on])) } })
    if (n.do === 'after') await ask({ ...state, ...sample.after })
    if (n.do === 'move') await ask({ ...state, off: n.to })
    if (n.do === 'files') return setFilesOpen(true)
    if (n.do === 'plan') return save()
    answer.current?.focus()
  }

  async function save() {
    if (!state) return
    try {
      const url = URL.createObjectURL(await plan(state))
      const a = Object.assign(document.createElement('a'), { href: url, download: `switch-off-${state.old.name.toLowerCase()}.md` })
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  function mark(item: Item, on: string | null) {
    if (!state) return
    const { [item.finding.key]: _, ...rest } = state.marks
    void ask({ ...state, marks: on ? { ...rest, [item.finding.key]: on } : rest })
  }

  const reset = () => {
    setFilesOpen(false)
    void ask(sample.case)
  }

  return (
    <>
      <header>
        <p><strong>Old server switch-off check</strong> For the engineer who retires a Windows server. It reads exports, finds
          every use of the old server and counts how long each change takes to reach everyone.</p>
        <div className="tools">
          <button aria-expanded={filesOpen} onClick={() => setFilesOpen(!filesOpen)}>Use your own files</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main>
        {filesOpen && <Files sample={sample} state={state} errors={verdict.errors} close={() => setFilesOpen(false)}
          use={c => ask(c).then(() => answer.current?.focus())} />}
        <section className={`verdict ${verdict.answer}`}>
          <div>
            <h1>Can {state.old.name} be switched off on {isDay(state.off) ? long(state.off) : 'that day'}?</h1>
            <p className="answer" ref={answer} tabIndex={-1} role="status">
              <strong>{{ yes: 'Yes.', no: 'No.', unsure: 'Not known.' }[verdict.answer]}</strong>{' '}
              {verdict.answer === 'no' && `${things(blocking.length, 'thing stops', 'things stop')} on that day.`}
              {verdict.answer === 'yes' && 'Nothing in these files needs it any more.'}
              {verdict.answer === 'unsure' && verdict.gaps.join(' ')}
            </p>
            {verdict.answer === 'no' && verdict.gaps.length > 0 && <p>Also unknown: {verdict.gaps.join(' ')}</p>}
            {verdict.answer !== 'unsure' && <p>First day that holds: <strong>{long(verdict.earliest)}</strong>.
              {holder && ` What decides it: ${holder.finding.place}.${holder.finding.wait_why ? ` ${sentence(holder.finding.wait_why)}` : ''}`}</p>}
            {Object.entries(verdict.errors).map(([s, why]) => <p className="error" key={s}>{sample.sources[s]}: {why}</p>)}
            {verdict.warnings.map(w => <p className="error" key={w}>{w}</p>)}
          </div>
          <div className="next">
            <p>{next.why}</p>
            <button className="primary" disabled={busy} onClick={() => void go(next)}>{busy ? 'Checking' : next.label}</button>
            {next.do !== 'plan' && <button className="link" onClick={() => void save()}>Download the change plan</button>}
          </div>
        </section>
        {error && <p className="error" role="alert">{error}</p>}
        {!kept && <p className="error">These files are too large for this browser to keep. They are gone after a reload.</p>}
        <form className="terms" onSubmit={e => e.preventDefault()}>
          <label>Work starts<input type="date" value={state.start} onChange={e => void ask({ ...state, start: e.target.value })} /></label>
          <label>Switch off on<input type="date" value={state.off} onChange={e => void ask({ ...state, off: e.target.value })} /></label>
          <label>Days for changes by hand<input type="number" min={0} max={60} value={state.hand_days}
            onChange={e => void ask({ ...state, hand_days: Math.min(60, Math.max(0, Math.round(Number(e.target.value)) || 0)) })} /></label>
          <fieldset>
            <legend>The new server {state.new.name}</legend>
            <label><input type="radio" name="address" checked={!state.takes_address}
              onChange={() => void ask({ ...state, takes_address: false })} />has its own address, {state.new.ip}</label>
            <label><input type="radio" name="address" checked={state.takes_address}
              onChange={() => void ask({ ...state, takes_address: true })} />takes over {state.old.ip}</label>
          </fieldset>
        </form>
        {state.takes_address && <p className="price">What uses the address can stay as it is. The price: everyone is cut off
          during the swap, and nothing can be moved in small steps.</p>}
        <Uses state={state} verdict={verdict} sources={sample.sources} mark={mark} />
        <section className="blind">
          <h2>What no export shows</h2>
          <p>Run these on {state.old.name} before the last day, unless a line says otherwise. Whatever turns up here is not counted above.</p>
          <dl>{sample.blind.map(b => <div key={b.what}><dt>{b.what}</dt>
            <dd><code>{b.command.replace('OLDSERVER', state.old.name)}</code></dd></div>)}</dl>
        </section>
      </main>
      <footer>The sample company, its servers and its files are invented. Your files stay in this browser. They are sent to the
        server for each check, without their shared secrets, and are not kept there.</footer>
    </>
  )
}
