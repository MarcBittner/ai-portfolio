import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { draft, nice, windowEnd, type Draft } from './api'
import { COLUMN_NAMES, load, missing, read, write } from './directory'
import { COST, gate, plan, quiet, ready, sendToAll, sessions, settle, stepKey, tired, undo, whyHeld, type Person, type Program, type Dept, type Settings, type SignOff, type Step } from './rules'
import { sample } from './sample'

interface Work { programs: Program[]; past: { program: Program; what: string }[]; at: number }
const KEY = 'ambassador-week-2'
const start = (): Work => {
  try {
    const w = JSON.parse(sessionStorage.getItem(KEY) ?? '')
    w.programs.forEach((p: Program) => plan(p))
    return w
  } catch { return { programs: sample(), past: [], at: 0 } }
}
const count = (n: number, one: string, more = one + 's') => `${n.toLocaleString('en-US')} ${n === 1 ? one : more}`
const list = (x: string[]) => (x.length < 2 ? x.join('') : x.slice(0, -1).join(', ') + ' and ' + x.at(-1))

function state(p: Person): string {
  if (p.lost) return `Left the network: ${p.lost}`
  const t = [!p.approved && 'manager approval is missing', !p.coaching && 'no peer coaching yet', !p.trainer && 'no train the trainer yet', quiet(p) && 'no hours for two weeks'].filter(Boolean)
  if (t.length) return 'Not ready: ' + t.join(', ')
  return 'Ready' + (p.from ? `, on loan from ${p.from}` : '') + (tired(p) ? ', above 4 hours for two weeks, so one week stays free' : '')
}

function Num({ value, set, min, max, step = 1, label, wide }: { value: number; set: (n: number) => void; min: number; max: number; step?: number; label: string; wide?: boolean }) {
  const [text, setText] = useState(String(value))
  useEffect(() => setText(String(value)), [value])
  // In whole numbers a comma separates thousands, elsewhere it is a decimal comma.
  const num = (t: string) => (t.trim() === '' ? NaN : Number(step === 1 ? t.replaceAll(',', '') : t.replace(',', '.')))
  const n = num(text), ok = n >= min && n <= max
  return <span><input className={'num' + (wide ? ' wide' : '')} aria-label={label} inputMode="decimal" value={text} aria-invalid={!ok}
    onChange={e => { setText(e.target.value); const v = num(e.target.value); if (v >= min && v <= max) set(Math.round(v / step) * step) }}
    onBlur={() => setText(String(value))} />{!ok && <span className="warn small" role="alert"> {min} to {max.toLocaleString('en-US')}</span>}</span>
}

function Day({ value, set }: { value: string; set: (iso: string) => void }) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  return <input type="date" aria-label="Message goes out on" min="2020-01-01" max="2099-12-31" value={text}
    onChange={e => { setText(e.target.value); if (/^20\d\d-/.test(e.target.value)) set(e.target.value) }} onBlur={() => setText(value)} />
}

export default function App() {
  const [work, setWork] = useState(start)
  const [open, setOpen] = useState<string | null>(null)
  const [notes, setNotes] = useState<Record<string, Draft | 'busy' | 'failed'>>({})
  const [said, setSaid] = useState('')
  const prog = work.programs[work.at]
  const week = useMemo(() => plan(prog), [prog])
  const all = useMemo(() => sendToAll(prog), [prog])
  useEffect(() => { try { sessionStorage.setItem(KEY, JSON.stringify(work)) } catch { /* only the reload would forget */ } }, [work])

  const saidAt = useRef<HTMLParagraphElement>(null), last = useRef(0)
  useEffect(() => { saidAt.current?.scrollIntoView({ block: 'nearest' }) }, [said])
  /** The second click of a double click would hit the step that moved up. */
  const once = (f: () => void) => { const t = Date.now(); if (t - last.current > 500) { last.current = t; f() } }

  const change = (next: Program, what?: string) => {
    setWork(w => ({ ...w, programs: w.programs.map((p, i) => (i === w.at ? next : p)), past: what ? [...w.past, { program: w.programs[w.at], what }].slice(-30) : w.past }))
    setNotes({})
    if (!what) setSaid('')
  }
  const back = work.past.filter(p => p.program.id === prog.id).at(-1)
  const left = Math.max(0, prog.hours - prog.spent)
  const name = (id: string) => prog.people.find(p => p.id === id)!.name
  const total = prog.depts.reduce((n, d) => n + d.people, 0)

  const text = (s: Step): string => {
    switch (s.kind) {
      case 'call': return `Call ${name(s.person)} (${s.dept}), who has logged no hours for two weeks`
      case 'approval': return `Get the manager's approval for ${name(s.person)} (${s.dept})`
      case 'signOff': return `Get the message for ${s.dept} signed off${prog.depts.find(d => d.name === s.dept)!.signOff === 'changed' ? ' again: its wording was changed after the sign-off' : ''}`
      case 'question': return `Get an answer for ${s.dept}: "${prog.depts.find(d => d.name === s.dept)!.question!.text}"`
      case 'borrow': return `Borrow ${name(s.person)} from ${s.from} for ${s.dept}`
      case 'catchUp': return `Hold one catch-up session for ${list(s.persons.map(name))} (${list(s.depts)})`
    }
  }
  const done = (s: Step, worked: boolean) => {
    const before = week, next = settle(prog, s, worked), after = plan(next)
    const gone = before.added.filter(d => after.held.includes(d)), came = before.held.filter(d => !after.held.includes(d))
    setSaid(worked ? `Done: ${text(s)}.` : `Did not work: ${text(s)}. ` + (gone.length || came.length
      ? `The plan changed: ${[gone.length && `${list(gone)} now ${gone.length > 1 ? 'wait' : 'waits'}`, came.length && `${list(came)} ${came.length > 1 ? 'come' : 'comes'} in instead`].filter(Boolean).join(', ')}.`
      : 'There is another way in, and the plan below uses it.'))
    change(next, text(s))
  }
  const write_ = async (key: string, what: Parameters<typeof draft>[1]) => {
    setNotes(n => ({ ...n, [key]: 'busy' }))
    try { const d = await draft(prog, what); setNotes(n => (n[key] === 'busy' ? { ...n, [key]: d } : n)) } catch { setNotes(n => (n[key] === 'busy' ? { ...n, [key]: 'failed' } : n)) }
  }
  const note = (key: string) => {
    const d = notes[key]
    if (!d) return null
    if (d === 'busy') return <p className="muted small">Writing...</p>
    if (d === 'failed') return <p className="warn small" role="alert">The server did not answer. Press the button again.</p>
    return <div className="note"><p className="small"><strong>{d.note}</strong></p>
      <textarea aria-label="Message" rows={9} defaultValue={d.text} /></div>
  }

  return <>
    <header><div><h1>Ambassador week planner</h1>
      <p>For whoever runs the ambassador network of an AI rollout: who can get the launch message on {nice(prog.send)}, and what to do with your few hours before that.</p></div></header>
    <main>
      <div className="row tabs" role="group" aria-label="Program">{work.programs.map((p, i) =>
        <button key={p.id} className={i === work.at ? '' : 'quiet'} aria-pressed={i === work.at} onClick={() => { setWork(w => ({ ...w, at: i })); setOpen(null); setNotes({}); setSaid('') }}>{p.title}</button>)}</div>

      <section className="lead">
        <h2>{week.now.length ? `${week.now.length} of ${count(prog.depts.length, 'department')} can get the launch message now.` : 'No department can get the launch message yet.'}{' '}
          {week.added.length ? `${week.hours} ${week.hours === 1 ? 'hour' : 'hours'} of your work ${week.hours === 1 ? (week.now.length ? 'brings in' : 'opens it for') : week.now.length ? 'bring in' : 'open it for'} ${week.added.length}${week.now.length ? ' more' : ''}: ${list(week.added)}.` : week.held.length ? `Nothing you can do in ${left} hours brings in another.` : 'Everybody is covered.'}</h2>
        <p>Together that is {week.people.toLocaleString('en-US')} of {total.toLocaleString('en-US')} people{week.added.length > 0 && ', if every step works'}. {all.noSeat + all.unsigned + all.unanswered > 0 && <>If you send it to all today and {+prog.settings.share.toFixed(1)}% come to a session, {list([all.noSeat ? `${count(all.noSeat, 'person finds', 'people find')} no seat` : '',
            all.unsigned ? `${count(all.unsigned, 'message')} ${all.unsigned > 1 ? 'have' : 'has'} no valid sign-off` : '', all.unanswered ? `${count(all.unanswered, 'known question')} ${all.unanswered > 1 ? 'have' : 'has'} no answer` : ''].filter(Boolean))}.</>}</p>
        <div className="row"><label>Message goes out on <Day value={prog.send} set={send => change({ ...prog, send })} /></label>
          <label>My hours until then <Num label="My hours" value={prog.hours} min={0} max={40} step={0.5} set={hours => change({ ...prog, hours })} /></label>
          {prog.spent > 0 && <span className="muted">{prog.spent} used, {left} left</span>}
          {back && <button className="quiet" onClick={() => once(() => { setWork(w => ({ ...w, programs: w.programs.map(p => (p.id === prog.id ? undo(back.program, p) : p)), past: w.past.filter(p => p !== back) })); setNotes({}); setSaid(`Taken back: ${back.what}.`) })}>Undo last step</button>}</div>
        {said && <p className="said" role="status" ref={saidAt}>{said}</p>}
        {week.missed && <p className="said bad" role="alert">{list(week.missed.must)} must go, {week.missed.hours === null ? 'but there is no way in this week, whatever the hours.' : `but that takes ${week.missed.hours} hours and you have ${left}.`} The plan below leaves that wish out.</p>}
      </section>

      <div className="cols">
        <section className="panel"><h2>Your week, in this order</h2>
          <p className="small muted">{week.proven ? 'The most people for your hours.' : 'A good plan for your hours. With this many departments the search stopped before it could prove that it is the best.'} Press <strong>Done</strong> or <strong>Did not work</strong>, and the plan is worked out again.</p>
          {!week.steps.length && <p>{week.held.length ? 'No step fits your hours. Give yourself more, or let these departments wait.' : 'Nothing left to do. Send the message.'}</p>}
          <ol className="steps">{week.steps.map(s => { const k = stepKey(s); return <li key={k}><div className="step"><span>{text(s)}</span><span className="muted nowrap">{s.hours} h</span></div>
            <div className="row"><button onClick={() => once(() => done(s, true))}>Done</button><button className="quiet" onClick={() => once(() => done(s, false))}>Did not work</button><button className="link" disabled={notes[k] === 'busy'} onClick={() => write_(k, s)}>Write the message</button></div>{note(k)}</li> })}</ol></section>
        <section className="panel"><h2>Who waits for a later message</h2>
          {!week.held.length && <p>Nobody, if every step works.</p>}
          {week.held.map(d => { const k = 'held:' + d, dept = prog.depts.find(x => x.name === d)!; return <div key={d} className="held"><strong>{d}</strong><p>{whyHeld(prog, d)}</p>
            <button className="link" disabled={notes[k] === 'busy' || dept.people <= 0} onClick={() => write_(k, { kind: 'held', dept: d, reason: gate(prog, dept).blocks.join('. ') + '.' })}>Write the message</button>{note(k)}</div> })}
          {week.held.length > 0 && <p className="small muted">Under pressure to let one go first? Tick <strong>Must go</strong> in the table and see who drops out.</p>}</section>
      </div>

      <section className="panel"><h2>Departments</h2><p className="small muted">Press a department to see its ambassadors, its sign-off and its open question.</p><div className="scroll"><table className="depts"><thead><tr><th>Department</th><th>People</th><th>Ambassadors</th><th>Really ready</th><th>Sessions their hours allow</th><th>What stands in the way</th><th>{nice(prog.send)}</th><th>Must go</th></tr></thead>
        <tbody>{prog.depts.map(d => { const g = gate(prog, d), v = week.now.includes(d.name) ? 'send' : week.added.includes(d.name) ? 'after' : 'hold'
          return <Fragment key={d.name}><tr><td data-l="Department"><button className="link strong" aria-expanded={open === d.name} onClick={() => setOpen(open === d.name ? null : d.name)}>{d.name}</button></td>
            <td data-l="People"><Num wide label={`People in ${d.name}`} value={d.people} min={0} max={500000} set={people => change({ ...prog, depts: prog.depts.map(x => (x === d ? { ...d, people } : x)) })} /></td>
            <td data-l="Ambassadors"><span className="nowrap">{g.onPaper}<span className="muted">, needs {g.needed}</span></span></td>
            <td data-l="Really ready" className={g.ready < g.needed ? 'warn' : ''}><span className="nowrap">{g.ready}<span className="muted">, needs {g.needed}</span></span></td>
            <td data-l="Sessions" className={g.sessions < g.sessionsNeeded ? 'warn' : ''}><span className="nowrap">{g.sessions}<span className="muted">, needs {g.sessionsNeeded}</span></span></td>
            <td data-l="In the way">{g.blocks.length ? g.blocks.map(b => <div key={b}>{b}</div>) : <span className="muted">nothing</span>}</td>
            <td data-l="Message"><span className={'tag ' + v}>{{ send: 'Send', after: 'Send after your steps', hold: 'Hold' }[v]}</span></td>
            <td data-l="Must go"><input type="checkbox" aria-label={`${d.name} must go`} checked={d.must} onChange={e => change({ ...prog, depts: prog.depts.map(x => (x === d ? { ...d, must: e.target.checked } : x)) })} /></td></tr>
            {open === d.name && <tr><td className="inner" colSpan={8}><People prog={prog} dept={d} change={change} left={p => once(() => { change({ ...prog, people: prog.people.map(x => (x === p ? { ...p, lost: 'marked by you' } : x)) }, `${p.name} left the network`); setSaid(`${p.name} is marked as left, and the plan is worked out again.`) })} /></td></tr>}</Fragment> })}</tbody></table></div></section>

      <Own key={prog.id} prog={prog} change={(p, n) => { change(p, 'loading a directory'); setOpen(null); setSaid(n) }} />

      <section className="panel"><details><summary>The rules behind this</summary>
        <p>A department gets the message when all four are true: the current wording is signed off, no question is open for more than 3 working days, it has enough ready ambassadors, and their hours cover enough sessions in the two weeks until {windowEnd(prog.send)}. Ready means approved by the manager, trained in prompting, peer coaching and train the trainer, and active in the last two weeks.</p>
        <div className="row">{([['ratio', 'Ambassadors per 100 people', 0.1, 10, 0.1], ['share', 'People who come to a session, in %', 1, 100, 1], ['seats', 'Seats in a session', 1, 1000, 1], ['sessionHours', 'Hours a session costs the ambassador', 0.5, 8, 0.5]] as [keyof Settings, string, number, number, number][]).map(([k, l, min, max, step]) =>
          <label key={k}>{l} <Num label={l} value={+prog.settings[k].toFixed(1)} min={min} max={max} step={step} set={v => change({ ...prog, settings: { ...prog.settings, [k]: v } })} /></label>)}</div>
        <p className="small muted">Your time per step: approval {COST.approval} h, call {COST.call} h, sign-off {COST.signOff} h, borrowing {COST.borrow} h, an answer from the technical lead {COST.question} h, one catch-up session for everybody who needs it {COST.catchUp} h. A department lends only what it can spare today, and at most two go to the same department. These are starting values, not measurements.</p></details></section>
      <div className="row"><button className="quiet" onClick={() => { setWork({ programs: sample(), past: [], at: 0 }); setNotes({}); setOpen(null); setSaid('Sample data is back.') }}>Reset sample data</button></div>
      <footer>Invented companies and people. The directory stays in this browser tab. The server gets no names.</footer>
    </main></>
}

const SIGNED: Record<SignOff, string> = { yes: 'Signed off', waiting: 'Not signed off', changed: 'Changed after the sign-off', refused: 'Refused' }

function People({ prog, dept, change, left }: { prog: Program; dept: Dept; change: (p: Program) => void; left: (p: Person) => void }) {
  const mine = prog.people.filter(p => p.dept === dept.name), q = dept.question
  const set = (x: Partial<Dept>) => change({ ...prog, depts: prog.depts.map(d => (d === dept ? { ...d, ...x } : d)) })
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => { box.current?.scrollIntoView({ block: 'nearest' }) }, [])
  return <div ref={box}><div className="row">
    <label>Launch message <select value={dept.signOff} onChange={e => set({ signOff: e.target.value as SignOff })}>{(Object.keys(SIGNED) as SignOff[]).map(k => <option key={k} value={k}>{SIGNED[k]}</option>)}</select></label>
    <label className="grow">Question without an answer <input maxLength={300} placeholder="none" value={q?.text ?? ''} onChange={e => set({ question: e.target.value.trim() ? { text: e.target.value, days: q?.days ?? 1 } : null })} /></label>
    {q && <label>Working days open <Num label="Working days open" value={q.days} min={0} max={250} set={days => set({ question: { ...q, days } })} /></label>}</div>
    <h3>Ambassadors in {dept.name}</h3>{!mine.length ? <p>None yet.</p> : <table><thead><tr><th>Name</th><th>Role</th><th>Agreed hours</th><th>Last two weeks</th><th>Sessions</th><th>State</th><th></th></tr></thead>
    <tbody>{mine.map(p => <tr key={p.id} className={p.lost ? 'gone' : ''}><td data-l="Name"><strong>{p.name}</strong></td><td data-l="Role">{p.role}</td><td data-l="Agreed hours">{p.agreed} a week</td><td data-l="Last two weeks">{p.hours[1]} h, {p.hours[0]} h</td><td data-l="Sessions">{ready(p) ? sessions(p, prog.settings) : 0}</td><td data-l="State">{state(p)}</td>
      <td data-l="">{!p.lost && <button className="link" onClick={() => left(p)}>Mark as left</button>}</td></tr>)}</tbody></table>}</div>
}

function Own({ prog, change }: { prog: Program; change: (p: Program, note: string) => void }) {
  const [text, setText] = useState(''), [errors, setErrors] = useState<string[]>([])
  const go = () => {
    const r = read(text)
    setErrors(r.errors)
    if (r.errors.length) return
    const next = load(prog, r.people, r.empty), out = missing(prog, r), size = next.depts.filter(d => !d.people).length
    change(next, `${count(r.people.length, 'ambassador')} in ${count(next.depts.length, 'department')} loaded.${size ? ` Enter how many people work in ${size === 1 ? 'the new department' : `the ${size} new departments`}, in the table below, and press ${size === 1 ? 'it' : 'each'} to set the sign-off.` : ''}${out.length ? ` Taken out, because the directory does not name them: ${list(out)}.` : ''}`)
  }
  return <section className="panel"><h2>Use your own directory</h2>
    <p className="muted">Copy the ambassador directory out of your sheet, with its first line, and paste it here. It does not leave this tab.</p>
    <p className="small muted">Columns: {COLUMN_NAMES.join(', ')}. For a department without ambassadors, add a line with only its name in the Department column.</p>
    <textarea rows={6} aria-label="Directory" spellCheck={false} value={text} onChange={e => { setText(e.target.value); setErrors([]) }} />
    {errors.length > 0 && <div className="said bad" role="alert"><p>Nothing was loaded.</p><ul>{errors.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}</ul>{errors.length > 8 && <p>And {errors.length - 8} more.</p>}</div>}
    <div className="row"><button disabled={!text.trim()} onClick={go}>Load this directory</button><button className="quiet" onClick={() => { setText(write(prog.people, prog.depts)); setErrors([]) }}>Fill in the current one to edit</button></div></section>
}
