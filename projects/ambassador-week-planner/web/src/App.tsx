import { useEffect, useMemo, useState } from 'react'
import { draft, nice, type Draft } from './api'
import { load, read, write } from './directory'
import { COST, gate, plan, quiet, ready, sendToAll, sessions, settle, stepKey, tired, trained, whyHeld, type Person, type Program, type Settings, type Step } from './rules'
import { sample } from './sample'

interface Work { programs: Program[]; past: { programs: Program[]; what: string }[]; at: number }
const KEY = 'ambassador-week-1'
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
  const n = Number(text.replace(',', '.')), ok = text.trim() !== '' && n >= min && n <= max
  return <input className={'num' + (wide ? ' wide' : '')} aria-label={label} inputMode="decimal" value={text} aria-invalid={!ok} title={ok ? undefined : `A number from ${min} to ${max}`}
    onChange={e => { setText(e.target.value); const v = Number(e.target.value.replace(',', '.')); if (e.target.value.trim() !== '' && v >= min && v <= max) set(Math.round(v / step) * step) }}
    onBlur={() => setText(String(value))} />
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

  const change = (next: Program, what?: string) => {
    setWork(w => ({ ...w, programs: w.programs.map((p, i) => (i === w.at ? next : p)), past: what ? [...w.past, { programs: w.programs, what }].slice(-30) : w.past }))
    setNotes({})
    if (!what) setSaid('')
  }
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
      <p>For whoever runs the ambassador network of an AI rollout. Who can get the launch message on {nice(prog.send)}, and what do you do with your few hours before that?</p></div>
      <button className="quiet" onClick={() => { setWork({ programs: sample(), past: [], at: 0 }); setNotes({}); setOpen(null); setSaid('Sample data is back.') }}>Reset sample data</button></header>
    <main>
      <div className="row tabs" role="group" aria-label="Program">{work.programs.map((p, i) =>
        <button key={p.id} className={i === work.at ? '' : 'quiet'} aria-pressed={i === work.at} onClick={() => { setWork(w => ({ ...w, at: i })); setOpen(null); setNotes({}); setSaid('') }}>{p.title}</button>)}</div>

      <section className="lead">
        <h2>{week.now.length ? `${week.now.length} of ${count(prog.depts.length, 'department')} can get the message now.` : 'No department can get the message yet.'}{' '}
          {week.added.length ? `${week.hours} ${week.hours === 1 ? 'hour' : 'hours'} of your work ${week.now.length ? 'bring in' : 'open it for'} ${week.added.length}${week.now.length ? ' more' : ''}: ${list(week.added)}.` : week.held.length ? `Nothing you can do in ${left} hours brings in another.` : 'Everybody is covered.'}</h2>
        <p>That is {week.people.toLocaleString('en-US')} of {total.toLocaleString('en-US')} people. {week.held.length > 0 && <>If you send it to all anyway, {list([`${count(all.noSeat, 'person', 'people')} will look for a session and find no seat`,
            all.unsigned ? `${count(all.unsigned, 'message')} ${all.unsigned > 1 ? 'have' : 'has'} no valid sign-off` : '', all.unanswered ? `${count(all.unanswered, 'known question')} ${all.unanswered > 1 ? 'have' : 'has'} no answer` : ''].filter(Boolean))}.</>}</p>
        <div className="row"><label>My hours for this program until {nice(prog.send, -1)} <Num label="My hours" value={prog.hours} min={0} max={40} step={0.5} set={hours => change({ ...prog, hours })} /></label>
          {prog.spent > 0 && <span className="muted">{prog.spent} used, {left} left</span>}
          {work.past.length > 0 && <button className="quiet" onClick={() => { const last = work.past.at(-1)!; setWork(w => ({ ...w, programs: last.programs, past: w.past.slice(0, -1) })); setNotes({}); setSaid(`Taken back: ${last.what}.`) }}>Undo last step</button>}</div>
        {said && <p className="said" role="status">{said}</p>}
        {week.missed && <p className="said bad" role="alert">{list(week.missed.must)} must go, {week.missed.hours === null ? 'but there is no way in this week, whatever the hours.' : `but that takes ${week.missed.hours} hours and you have ${left}.`} The plan below leaves that wish out.</p>}
      </section>

      <div className="cols">
        <section className="panel"><h2>Your week, in this order</h2>
          <p className="small muted">{week.proven ? 'The most people for your hours.' : 'A good plan for your hours. With this many departments the search stopped before it could prove that it is the best.'} Steps that somebody can refuse come first, so there is time for another way.</p>
          {!week.steps.length && <p>{week.held.length ? 'No step fits your hours. Give yourself more, or let these departments wait.' : 'Nothing left to do. Send the message.'}</p>}
          <ol className="steps">{week.steps.map(s => { const k = stepKey(s); return <li key={k}><div className="step"><span>{text(s)}</span><span className="muted nowrap">{s.hours} h</span></div>
            <div className="row"><button onClick={() => done(s, true)}>Done</button><button className="quiet" onClick={() => done(s, false)}>Did not work</button><button className="link" disabled={notes[k] === 'busy'} onClick={() => write_(k, s)}>Write the message</button></div>{note(k)}</li> })}</ol></section>
        <section className="panel"><h2>Who waits for a later message</h2>
          {!week.held.length && <p>Nobody, if every step works.</p>}
          {week.held.map(d => { const k = 'held:' + d, dept = prog.depts.find(x => x.name === d)!; return <div key={d} className="held"><strong>{d}</strong><p>{whyHeld(prog, d)}</p>
            <button className="link" disabled={notes[k] === 'busy' || dept.people <= 0} onClick={() => write_(k, { kind: 'held', dept: d, reason: gate(prog, dept).blocks.join('. ') + '.' })}>Write the message</button>{note(k)}</div> })}
          <p className="small muted">Under pressure to let one go first? Tick <strong>Must go</strong> in the table and see who drops out.</p></section>
      </div>

      <section className="panel"><h2>Departments</h2><div className="scroll"><table className="depts"><thead><tr><th>Department</th><th>People</th><th>Ambassadors</th><th>Really ready</th><th>Sessions their hours allow</th><th>What stands in the way</th><th>{nice(prog.send)}</th><th>Must go</th></tr></thead>
        <tbody>{prog.depts.map(d => { const g = gate(prog, d), v = week.now.includes(d.name) ? 'send' : week.added.includes(d.name) ? 'after' : 'hold'
          return <tr key={d.name}><td data-l="Department"><button className="link strong" aria-expanded={open === d.name} onClick={() => setOpen(open === d.name ? null : d.name)}>{d.name}</button></td>
            <td data-l="People"><Num wide label={`People in ${d.name}`} value={d.people} min={0} max={500000} set={people => change({ ...prog, depts: prog.depts.map(x => (x === d ? { ...d, people } : x)) })} /></td>
            <td data-l="Ambassadors"><span>{g.onPaper} <span className="muted">of {g.needed}</span></span></td>
            <td data-l="Really ready" className={g.ready < g.needed ? 'warn' : ''}><span>{g.ready} <span className="muted">of {g.needed}</span></span></td>
            <td data-l="Sessions" className={g.sessions < g.sessionsNeeded ? 'warn' : ''}><span>{g.sessions} <span className="muted">of {g.sessionsNeeded}</span></span></td>
            <td data-l="In the way">{g.blocks.length ? g.blocks.map(b => <div key={b}>{b}</div>) : <span className="muted">nothing</span>}</td>
            <td data-l="Message"><span className={'tag ' + v}>{{ send: 'Send', after: 'Send after your steps', hold: 'Hold' }[v]}</span></td>
            <td data-l="Must go"><input type="checkbox" aria-label={`${d.name} must go`} checked={d.must} onChange={e => change({ ...prog, depts: prog.depts.map(x => (x === d ? { ...d, must: e.target.checked } : x)) })} /></td></tr> })}</tbody></table></div>
        {open && prog.depts.some(d => d.name === open) ? <People prog={prog} dept={open} change={change} /> : <p className="small muted">Press a department to see its ambassadors.</p>}</section>

      <Own prog={prog} change={(p, n) => { change(p, 'loading a directory'); setOpen(null); setSaid(n) }} />

      <section className="panel"><details><summary>The rules behind this</summary>
        <p>A department gets the message when all four are true: the current wording is signed off, no question is open for more than 3 working days, it has enough ready ambassadors, and their hours cover enough sessions in the two weeks until {nice(prog.windowEnd)}. Ready means approved by the manager, trained in prompting, peer coaching and train the trainer, and active in the last two weeks.</p>
        <div className="row">{([['ratio', 'Ambassadors per 100 people', 0.1, 10, 0.1], ['share', 'People who come to a session, in %', 1, 100, 1], ['seats', 'Seats in a session', 1, 1000, 1], ['sessionHours', 'Hours a session costs the ambassador', 0.5, 8, 0.5]] as [keyof Settings, string, number, number, number][]).map(([k, l, min, max, step]) =>
          <label key={k}>{l} <Num label={l} value={+prog.settings[k].toFixed(1)} min={min} max={max} step={step} set={v => change({ ...prog, settings: { ...prog.settings, [k]: v } })} /></label>)}</div>
        <p className="small muted">Your time per step: approval {COST.approval} h, call {COST.call} h, sign-off {COST.signOff} h, borrowing {COST.borrow} h, an answer from the technical lead {COST.question} h, one catch-up session for everybody who needs it {COST.catchUp} h. A department lends only what it can spare today, and at most two go to the same department. These are starting values, not measurements.</p></details></section>
      <footer>Invented companies and people. The directory stays in this browser tab. The server gets no names.</footer>
    </main></>
}

function People({ prog, dept, change }: { prog: Program; dept: string; change: (p: Program, what?: string) => void }) {
  const mine = prog.people.filter(p => p.dept === dept)
  return <div className="people"><h3>Ambassadors in {dept}</h3><div className="scroll"><table><thead><tr><th>Name</th><th>Role</th><th>Agreed hours</th><th>Last two weeks</th><th>Sessions</th><th>State</th><th></th></tr></thead>
    <tbody>{mine.map(p => <tr key={p.id} className={p.lost ? 'gone' : ''}><td>{p.name}</td><td>{p.role}</td><td>{p.agreed} a week</td><td>{p.hours[1]} h, {p.hours[0]} h</td><td>{ready(p) ? sessions(p, prog.settings) : trained(p) || !p.lost ? '0' : ''}</td><td>{state(p)}</td>
      <td>{!p.lost && <button className="link" onClick={() => change({ ...prog, people: prog.people.map(x => (x === p ? { ...p, lost: 'marked by you' } : x)) }, `${p.name} left the network`)}>Mark as left</button>}</td></tr>)}</tbody></table></div></div>
}

function Own({ prog, change }: { prog: Program; change: (p: Program, note: string) => void }) {
  const [text, setText] = useState(''), [errors, setErrors] = useState<string[]>([])
  const go = () => {
    const r = read(text)
    setErrors(r.errors)
    if (r.errors.length) return
    const next = load(prog, r.people), size = next.depts.filter(d => !d.people).length
    change(next, `${count(r.people.length, 'ambassador')} in ${count(next.depts.length, 'department')} loaded.${size ? ` Enter how many people work in ${size === 1 ? 'the new department' : `the ${size} new departments`}, in the table below.` : ''}`)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
  return <section className="panel"><h2>Use your own directory</h2>
    <p className="muted">Copy the ambassador directory out of your sheet, with its first line, and paste it here. It does not leave this tab.</p>
    <textarea rows={6} aria-label="Directory" spellCheck={false} value={text} onChange={e => { setText(e.target.value); setErrors([]) }} />
    {errors.length > 0 && <div className="said bad" role="alert"><p>Nothing was loaded.</p><ul>{errors.slice(0, 8).map((e, i) => <li key={i}>{e}</li>)}</ul>{errors.length > 8 && <p>And {errors.length - 8} more.</p>}</div>}
    <div className="row"><button disabled={!text.trim()} onClick={go}>Load this directory</button><button className="quiet" onClick={() => { setText(write(prog.people)); setErrors([]) }}>Fill in the current one to edit</button></div></section>
}
