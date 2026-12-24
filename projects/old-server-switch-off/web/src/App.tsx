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
  // The answer stays with the entries it was given for, so a refused entry never stands above an old answer.
  const [answered, setAnswered] = useState<{ on: Case; verdict: Verdict } | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [filesOpen, setFilesOpen] = useState(false)
  const [kept, setKept] = useState(true)
  const turn = useRef(0)
  const answer = useRef<HTMLParagraphElement>(null)

  /** Returns what went wrong, or nothing. */
  const ask = useCallback(async (c: Case): Promise<string> => {
    setState(c)
    const mine = ++turn.current
    if (!isDay(c.start) || !isDay(c.off)) {
      setBusy(false)
      setError('Fill in both days.')
      return 'Fill in both days.'
    }
    setBusy(true)
    try {
      const v = await check(c)
      if (mine !== turn.current) return ''
      setAnswered({ on: c, verdict: v })
      setError('')
      try {
        localStorage.setItem(KEY, JSON.stringify(c))
        setKept(true)
      } catch {
        setKept(false)
      }
      return ''
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message)
      return (e as Error).message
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

  if (!sample || !state || !answered) {
    return (
      <main className="wait">
        <h1>Old server switch-off check</h1>
        {error ? <><p className="error" role="alert">{error}</p>
          <button onClick={() => (sample ? void ask(sample.case) : void load())}>Try again</button></>
          : <p>Reading the exports.</p>}
      </main>
    )
  }

  const { on: shown, verdict } = answered
  const isSample = JSON.stringify([shown.files, shown.old]) === JSON.stringify([sample.case.files, sample.case.old])
  // The second set of sample files was made on a fixed day, so it fits only the sample's own first day.
  const next = nextStep(shown, verdict, isSample && shown.start === sample.case.start ? sample.after.later_on : null)
  const blocking = verdict.items.filter(i => i.blocks)
  const spare = verdict.items.filter(i => i.finding.level === 'weaker' && !i.finding.follows && ['open', 'denied'].includes(i.state))
  const holder = verdict.items.find(i => i.finding.key === verdict.held_by)

  async function go(n: Next) {
    if (!sample) return
    if (n.do === 'mark') await ask({ ...shown, marks: { ...shown.marks, ...Object.fromEntries(n.keys.map(k => [k, n.on])) } })
    if (n.do === 'after') await ask({ ...shown, ...sample.after })
    if (n.do === 'move') await ask({ ...shown, off: n.to })
    if (n.do === 'files') return setFilesOpen(true)
    if (n.do === 'plan') return save()
    answer.current?.focus()
  }

  async function save() {
    try {
      const url = URL.createObjectURL(await plan(shown))
      const a = Object.assign(document.createElement('a'), { href: url, download: `switch-off-${shown.old.name.toLowerCase()}.md` })
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  function mark(item: Item, on: string | null) {
    const { [item.finding.key]: _, ...rest } = shown.marks
    void ask({ ...shown, marks: on ? { ...rest, [item.finding.key]: on } : rest })
  }

  const reset = () => {
    setFilesOpen(false)
    void ask(sample.case)
  }

  return (
    <>
      <header>
        <p><strong>Old server switch-off check</strong> For the engineer who retires a Windows server. It reads exports, finds
          the uses of the old server in them and counts how long each change takes to reach everyone.{isSample && ' The company and the files below are invented.'}</p>
        <div className="tools">
          <button aria-expanded={filesOpen} onClick={() => setFilesOpen(!filesOpen)}>Use your own files</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main>
        {filesOpen && <Files sample={sample} state={state} errors={verdict.errors} close={() => setFilesOpen(false)}
          use={async c => {
            const wrong = await ask(c)
            if (!wrong) answer.current?.focus()
            return wrong
          }} />}
        {error && <p className="error alert" role="alert">{error} The answer below is the last one that was checked.</p>}
        <section className={`verdict ${verdict.answer}`}>
          <div>
            <h1>Can {shown.old.name} be switched off on {long(shown.off)}?</h1>
            <p className="answer" ref={answer} tabIndex={-1} role="status">
              <strong>{{ yes: 'Yes.', no: 'No.', unsure: 'Not known.' }[verdict.answer]}</strong>{' '}
              {verdict.answer === 'no' && `${things(blocking.length, 'thing stops', 'things stop')} on that day${spare.length ? `, and ${spare.length} more ${spare.length === 1 ? 'loses its' : 'lose their'} spare server` : ''}.`}
              {verdict.answer === 'yes' && 'In these files nothing needs it on that day any more. Before you do it, run the checks under "What no export shows".'}
              {verdict.answer === 'unsure' && verdict.gaps.join(' ')}
            </p>
            {verdict.answer === 'no' && verdict.gaps.length > 0 && <p>Also unknown: {verdict.gaps.join(' ')}</p>}
            {verdict.answer !== 'unsure' && <p>{verdict.gaps.length ? 'Earliest day by the files that are here, but a missing one can move it: ' : 'First day that holds: '}<strong>{long(verdict.earliest)}</strong>
              {verdict.items.some(i => i.state === 'open' && i.finding.level === 'stops') && `, if the work is done from ${long(shown.start)} on`}.
              {holder && ` What decides it: ${sample.sources[holder.finding.source]}, ${holder.finding.place}.${holder.finding.wait_why ? ` ${sentence(holder.finding.wait_why)}` : ''}`}</p>}
            {Object.entries(verdict.errors).map(([s, why]) => <p className="error" key={s}>{sample.sources[s]}: {why}</p>)}
            {verdict.warnings.map(w => <p className="error" key={w}>{w}</p>)}
          </div>
          <div className="next">
            <p>{next.why}</p>
            <button className="primary" disabled={busy} onClick={() => void go(next)}>{busy ? 'Checking' : next.label}</button>
            {next.do !== 'plan' && <button className="link" onClick={() => void save()}>Download the change plan</button>}
          </div>
        </section>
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
        {shown.takes_address && <p className="price">What uses the address can stay as it is. The price: everyone is cut off
          during the swap, and nothing can be moved in small steps.</p>}
        <Uses state={shown} verdict={verdict} sources={sample.sources} mark={mark} />
        <section className="blind">
          <h2>What no export shows</h2>
          <p>Run these on {shown.old.name} before the last day, unless a line says otherwise. What turns up here is not counted above.</p>
          <dl>{sample.blind.map(b => <div key={b.what}><dt>{b.what}</dt>
            <dd><code>{b.command.replace('OLDSERVER', shown.old.name).replace('OLDADDRESS', shown.old.ip)}</code></dd></div>)}</dl>
        </section>
      </main>
      <footer>The sample company, its servers and its files are invented. Your files stay in this browser. They are sent to the
        server for each check, without their shared secrets, and are not kept there.</footer>
    </>
  )
}
