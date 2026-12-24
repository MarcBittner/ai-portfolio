import { useState, type ReactNode } from 'react'
import type { Case, Item, Verdict } from './api'
import { dayNumber, fromNumber, isDay, short, stateWord, things } from './words'

type Way = 'all' | 'name' | 'address' | 'alias'

export function Uses({ state, verdict, sources, mark }: {
  state: Case
  verdict: Verdict
  sources: Record<string, string>
  mark: (item: Item, on: string | null) => void
}) {
  const [way, setWay] = useState<Way>('all')
  const uses = verdict.items.filter(i => i.finding.how !== 'role')
  const count = (w: Way) => uses.filter(i => i.finding.how === w).length
  const shown = way === 'all' ? verdict.items : uses.filter(i => i.finding.how === way)
  const live = shown.filter(i => i.finding.level !== 'cleanup')
  const groups: [string, Item[]][] = [
    [`Stops on ${short(state.off)}`, live.filter(i => i.blocks)],
    ['Moves with another change', live.filter(i => i.finding.follows)],
    ['Works on, but without a spare', live.filter(i => i.finding.level === 'weaker' && !i.finding.follows)],
    ['Ready', live.filter(i => i.finding.level === 'stops' && !i.blocks && !i.finding.follows)],
    ['Left over, to clean up afterwards', shown.filter(i => i.finding.level === 'cleanup')],
  ]
  const from = dayNumber(state.start)
  const to = Math.max(dayNumber(verdict.earliest), dayNumber(state.off), from + 1) + 1
  const names = Object.keys(verdict.aliases).map(a => a.split('.')[0])
  const filters: [Way, string][] = [
    ['all', 'Everything'],
    ['name', `By the name ${state.old.name}`],
    ['address', `Only by ${state.old.ip}`],
    ['alias', names.length ? `By ${names.slice(0, 3).join(', ')}` : 'By another name'],
  ]
  return (
    <section>
      <h2>Searching the files for {state.old.name} finds {count('name')} of {things(uses.length, 'use')}</h2>
      <p>The others lead to it by its address or by another name.</p>
      <div className="filters" role="group" aria-label="Show uses">
        {filters.map(([w, label]) => (
          <button key={w} aria-pressed={way === w} onClick={() => setWay(w)}>{label} <b>{w === 'all' ? verdict.items.length : count(w)}</b></button>
        ))}
      </div>
      <p className="legend" aria-hidden="true"><span><i className="work" /> work by hand</span><span><i className="hold" /> waiting until everyone has it</span>
        <span><i className="hold late" /> waiting past the planned day</span><span><i className="off" /> planned switch-off</span></p>
      {groups.filter(([, items]) => items.length).map(([title, items]) => (
        <Group key={title} title={title} count={items.length} folded={title.startsWith('Left over')}>
          {items.map(i => <Row key={i.finding.key} item={i} state={state} source={sources[i.finding.source]!}
            from={from} to={to} mark={mark} />)}
        </Group>
      ))}
      {!shown.length && <p>Nothing here.</p>}
    </section>
  )
}

function Group({ title, count, folded, children }: { title: string; count: number; folded: boolean; children: ReactNode }) {
  const [open, setOpen] = useState(!folded)
  return (
    <div className="group">
      <h3>{title} <span>{count}</span></h3>
      {folded && <button className="link" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Hide them' : 'Show them'}</button>}
      {open && <ul>{children}</ul>}
    </div>
  )
}

function Row({ item, state, source, from, to, mark }: {
  item: Item
  state: Case
  source: string
  from: number
  to: number
  mark: (item: Item, on: string | null) => void
}) {
  const f = item.finding
  const [on, setOn] = useState(item.changed ?? state.later_on ?? state.start)
  const plain = f.level === 'cleanup'
  const settled = item.state === 'clear' || item.state === 'kept'
  const marked = state.marks[f.key]
  return (
    <li>
      <details>
        <summary>
          <span className="what"><strong>{settled ? f.place : f.breaks}</strong><small>{settled ? source : `${source}: ${f.place}`}</small></span>
          {!plain && <span className="when"><span className={`tag ${item.state}`}>{stateWord(item)}</span>
            {item.new_in_later && <span className="tag denied">New since the first files</span>}
            {!f.follows && item.state !== 'kept' && <small>{item.blocks && item.state === 'open' && item.change_by < state.start
              ? `Had to change by ${short(item.change_by)}` : `${{ open: 'Earliest', denied: 'Earliest' }[item.state as string] ?? 'Ready'} ${short(item.ready)}`}</small>}</span>}
          {!plain && !f.follows && item.state !== 'kept' && <Bar item={item} state={state} from={from} to={to} />}
        </summary>
        <div className="more">
          {!plain && <p>{item.why}</p>}
          {settled && <p>Without the change: {f.breaks}</p>}
          <p><code>{f.value}</code>{f.new && <> becomes <code>{f.new}</code></>}</p>
          {([['Change', f.change], ['Check', f.check], ['Go back', f.undo]] as const).map(([t, text]) => text && (
            <div key={t}><h4>{t}</h4><pre tabIndex={0}>{text}</pre></div>
          ))}
          {!plain && !f.follows && item.state !== 'kept' && (
            <div className="mark">
              <label>Changed on<input type="date" value={on} onChange={e => setOn(e.target.value)} /></label>
              <button disabled={!isDay(on)} onClick={() => mark(item, on)}>Mark as changed</button>
              {marked && <button onClick={() => mark(item, null)}>Take the mark back</button>}
            </div>
          )}
        </div>
      </details>
    </li>
  )
}

/** Work, then the wait, against the planned day. */
function Bar({ item, state, from, to }: { item: Item; state: Case; from: number; to: number }) {
  const width = to - from
  const at = (n: number) => `${Math.min(100, Math.max(0, ((n - from) / width) * 100))}%`
  const wait = Math.ceil(item.finding.wait / 86_400)
  const ready = dayNumber(item.ready)
  const changed = ready - wait
  const begin = item.changed ? changed : Math.max(from, changed - (item.finding.by_hand ? state.hand_days : 0))
  const off = dayNumber(state.off)
  return (
    <span className="track" aria-hidden="true" title={`${short(fromNumber(changed))} to ${short(item.ready)}`}>
      <i className="work" style={{ left: at(begin), width: `calc(${at(changed)} - ${at(begin)})` }} />
      <i className={ready > off ? 'hold late' : 'hold'} style={{ left: at(changed), width: `calc(${at(ready)} - ${at(changed)})` }} />
      <i className="dot" style={{ left: at(ready) }} />
      <i className="off" style={{ left: at(off) }} />
    </span>
  )
}
