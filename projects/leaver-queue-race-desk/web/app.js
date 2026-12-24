const $ = (id) => document.getElementById(id)
const KEY = 'leaver-queue-v1'
const START = {
  policy: { workers: 24, fair_turns: false, people_first: false, tenant_cap: 0, reserved: 0, guard: false },
  targets: { leaver_minutes: 15, joiner_minutes: 60, job_minutes: 240 },
}
let sample = ''
let state = structuredClone(START)
let today = null
let change = null
let turn = 0

const num = (n) => n.toLocaleString('en-US')
const some = (n, one, many = one + 's') => `${num(n)} ${n === 1 ? one : many}`
const clock = (s) => [s / 3600, (s / 60) % 60, s % 60].map((x) => String(Math.floor(x)).padStart(2, '0')).join(':')
function span(s) {
  if (s < 60) return `${s} s`
  if (s < 3600) return `${Math.floor(s / 60)} min${s % 60 ? ` ${s % 60} s` : ''}`
  return `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`
}

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag)
  for (const [k, v] of Object.entries(props)) {
    if (k === 'style') Object.assign(el.style, v)
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v)
    else if (v != null && v !== false) el.setAttribute(k, v)
  }
  el.append(...kids.flat(9).filter((x) => x != null && x !== false))
  return el
}

class Refused extends Error {}

async function ask(path, policy, from = state) {
  let res
  try {
    res = await fetch('/api/' + path, { method: 'POST', body: JSON.stringify({ log: from.log, policy, targets: from.targets }), signal: AbortSignal.timeout(40_000) })
  } catch {
    throw new Refused('The server did not answer. Check the connection and try again.')
  }
  const data = await res.json().catch(() => null)
  if (!res.ok || !data) {
    const text = data?.error || 'the server could not do that. Try again'
    throw new Refused(text[0].toUpperCase() + text.slice(1) + (/[.!]$/.test(text) ? '' : '.'))
  }
  return data
}

const changed = (p) => p.fair_turns || p.people_first || p.tenant_cap > 0 || p.reserved > 0 || p.guard
const plain = (from = state) => ({ ...START.policy, workers: from.policy.workers })

// Runs one action at a time and leaves the last good screen up when it fails.
async function act(work) {
  const mine = ++turn
  const buttons = [...document.querySelectorAll('button')].filter((b) => !b.closest('.plot') && b.id !== 'reset')
  buttons.forEach((b) => { b.disabled = true })
  $('error').hidden = true
  try {
    await work(() => mine === turn)
  } catch (e) {
    if (mine !== turn) return
    if (!(e instanceof Refused)) console.error(e)
    $('error').textContent = e instanceof Refused ? e.message : 'Something went wrong on this page. Reload it.'
    $('error').hidden = false
    $('error').scrollIntoView({ block: 'center' })
  } finally {
    if (mine === turn) document.querySelectorAll('button').forEach((b) => { b.disabled = false })
  }
}

function replay(next, after) {
  return act(async (current) => {
    const a = await ask('replay', plain(next), next)
    const b = changed(next.policy) ? await ask('replay', next.policy, next) : null
    if (!current()) return
    state = next
    today = a
    change = b
    try { localStorage.setItem(KEY, JSON.stringify(state)) } catch { /* private mode: lasts until reload */ }
    $('view').value = change ? 'change' : 'today'
    $('orders').replaceChildren()
    $('advice').replaceChildren()
    draw()
    after?.()
  })
}

const withPolicy = (part) => ({ ...state, policy: { ...state.policy, ...part } })
const show = (id) => $(id).scrollIntoView({ block: 'start' })

function draw() {
  const s = today.score
  const t = state.targets
  $('headline').textContent = (change ? "Today's queue: " : '') + (s.late_leavers ? `${num(s.late_leavers)} of ${some(s.leavers, 'leaver')} kept access past the ${t.leaver_minutes}-minute target`
    : s.leavers ? `${num(s.leavers)} of ${some(s.leavers, 'leaver')} lost access in time` : 'no leaver in this log')
  const big = today.jobs.reduce((a, b) => (b.accounts > (a?.accounts || 0) ? b : a), null)
  const tenants = new Set([...today.jobs, ...today.people].map((x) => x.tenant)).size
  $('story').textContent = (big ? `At ${clock(big.asked).slice(0, 5)} ${big.tenant} asked for ${num(big.accounts)} accounts to be read again. ${s.late_leavers ? 'Later requests waited behind it. ' : ''}` : '')
    + `${some(tenants, 'tenant shares', 'tenants share')} one queue and ${some(state.policy.workers, 'worker')}, oldest request first.`
    + (s.leavers ? ` The longest a leaver kept access was ${span(s.worst_leaver)}.` : '')
  drawGuide()
  drawCompare()
  drawChart()
  drawUndone()
  const f = $('form')
  for (const [k, v] of Object.entries({ ...state.policy, ...state.targets })) {
    if (typeof v === 'boolean') f[k].checked = v
    else f[k].value = v
  }
  $('events').value = state.log
}

function drawGuide() {
  const p = state.policy
  const a = today.score
  const b = change?.score
  const kids = []
  const button = (text, part) => h('button', { type: 'button', onclick: () => replay(withPolicy(part), () => $('guide').scrollIntoView({ block: 'center' })) }, text)
  if (!b && passes(a)) {
    kids.push(h('h2', {}, "Today's queue meets every target"), h('p', {}, 'There is nothing to fix in this log. Set a shorter target under Settings, or load the sample morning with Reset sample data.'))
  } else if (!b && !a.late_leavers && !a.late_joiners) {
    kids.push(h('h2', {}, a.undone ? `People are on time, but ${some(a.undone, 'change')} did not last` : `${some(a.late_jobs, 'aggregation')} finished late`),
      h('p', {}, 'Let the desk try the combinations of settings and name the smallest one that meets every target.'),
      h('div', { class: 'row' }, h('button', { type: 'button', onclick: advise }, 'Try the combinations')))
  } else if (!b) {
    kids.push(h('h2', {}, 'The obvious fix'), h('p', {}, 'An aggregation is written in pages of 500 accounts. Let leavers and joiners pass the pages that wait, replay the same morning, and see what happens.'),
      h('div', { class: 'row' }, button('Let leavers go first', { people_first: true })))
  } else if (b.undone && !p.guard) {
    kids.push(h('h2', {}, `${b.late_leavers ? `${some(b.late_leavers, 'leaver')} late` : 'No leaver is late'}, but ${some(b.undone, 'change')} did not last`),
      h('p', {}, `The waiting pages hold data that was read before the change. Once they are written, the platform's record is wrong again: it shows ${some(b.undone_leavers, 'leaver')} as active. With today's queue it is ${some(a.undone, 'change')}, ${some(a.undone_leavers, 'leaver')} among them.${b.undone > a.undone ? ' The faster queue makes it worse, because more changes now overtake older data.' : ''}`),
      h('div', { class: 'row' }, button('Guard the writes', { guard: true })))
  } else if (state.policy.guard && state.policy.people_first && passes(b)) {
    kids.push(h('h2', {}, 'Every target is met and no change is written over'),
      h('p', {}, `The guard refused ${some(b.guarded, 'old value')}. The longest aggregation takes ${span(b.worst_job)}, today ${span(a.worst_job)}. Next question: which of the two parts ships first?`),
      h('div', { class: 'row' }, h('button', { type: 'button', onclick: plan }, 'Plan the rollout')))
  } else {
    const missing = [b.late_leavers && some(b.late_leavers, 'late leaver'), b.late_joiners && some(b.late_joiners, 'late joiner'),
      b.undone && `${some(b.undone, 'change')} written over`, b.late_jobs && some(b.late_jobs, 'late aggregation')].filter(Boolean)
    kids.push(h('h2', {}, missing.length ? `Not enough yet: ${missing.join(', ')}` : 'These settings meet every target'),
      h('p', {}, missing.length ? 'Change the settings, or let the desk try the combinations.' : 'Compare them with the smallest change that also does.'),
      h('div', { class: 'row' }, h('button', { type: 'button', onclick: advise }, 'Try the combinations')))
  }
  $('guide').replaceChildren(...kids)
}

const passes = (s) => !(s.late_leavers || s.late_joiners || s.undone || s.late_jobs)

function drawCompare() {
  const t = state.targets
  const rows = [
    [`Leavers later than ${t.leaver_minutes} min`, (s) => `${num(s.late_leavers)} of ${num(s.leavers)}`, (s) => s.late_leavers],
    ['Longest a leaver kept access', (s) => span(s.worst_leaver)],
    [`Joiners later than ${t.joiner_minutes} min`, (s) => `${num(s.late_joiners)} of ${num(s.joiners)}`, (s) => s.late_joiners],
    ['Changes written over by older data', (s) => num(s.undone), (s) => s.undone],
    [`Aggregations longer than ${t.job_minutes} min`, (s) => num(s.late_jobs), (s) => s.late_jobs],
    ['Longest aggregation, asked to done', (s) => span(s.worst_job)],
    ['Worker time not used', (s) => `${s.idle_percent}%`],
  ]
  const cell = (s, show, bad) => h('td', { class: bad ? (bad(s) ? 'fail' : 'pass') : '' }, show(s))
  $('compare').replaceChildren(
    h('thead', {}, h('tr', {}, h('th', {}, ''), h('th', {}, 'Today'), h('th', {}, 'Your change'))),
    h('tbody', {}, rows.map(([name, f, bad]) => h('tr', {}, h('th', { scope: 'row' }, name), cell(today.score, f, bad), change ? cell(change.score, f, bad) : h('td', { class: 'soft' }, 'none yet')))))
}

const shown = () => ($('view').value === 'change' && change) || today

function drawChart() {
  const o = shown()
  $('view').options[1].disabled = !change
  const end = Math.max(today.end, change?.end || 0)
  const x = (s) => `${(100 * (s - o.start)) / (end - o.start || 1)}%`
  const names = [...new Set([...o.jobs, ...o.people].map((p) => p.tenant))]
  const size = (n) => o.jobs.filter((j) => j.tenant === n).reduce((a, j) => a + j.accounts, 0)
  names.sort((a, b) => size(b) - size(a))
  const ROW = matchMedia('(max-width: 760px)').matches ? 24 : 9 // room for a finger
  const lanes = names.map((name) => {
    const jobs = o.jobs.filter((j) => j.tenant === name)
    const people = o.people.filter((p) => p.tenant === name)
    const plot = h('div', { class: 'plot', style: { height: `${8 + 14 * jobs.length + ROW * people.length}px` } })
    jobs.forEach((j, i) => {
      const top = `${6 + 14 * i}px`
      const title = `${name}: ${num(j.accounts)} accounts, asked ${clock(j.asked)}, started ${clock(j.started)}, done ${clock(j.done)}`
      plot.append(h('span', { class: 'bar queued', title, style: { left: x(j.asked), width: `calc(${x(j.done)} - ${x(j.asked)})`, top } }),
        h('span', { class: 'bar', title, style: { left: x(j.started), width: `calc(${x(j.done)} - ${x(j.started)})`, top } }))
    })
    people.forEach((p, i) => {
      const top = 6 + 14 * jobs.length + ROW * i
      const target = 60 * (p.kind === 'leaver' ? state.targets.leaver_minutes : state.targets.joiner_minutes)
      const late = p.done - p.asked > target
      const text = `${name}, ${p.kind}, account ${num(p.account)}: asked ${clock(p.asked)}, done ${clock(p.done)}, ${span(p.done - p.asked)}${late ? ', late' : ''}.`
        + (p.attempts > 1 ? ` ${p.attempts} attempts.` : '') + (p.undone ? ` Written over at ${clock(p.undone.written)} with data read at ${clock(p.undone.read)}.` : '')
      const tell = () => { $('tip').textContent = text; $('tip').className = 'tip on' }
      plot.append(h('button', { type: 'button', 'aria-label': text, onmouseenter: tell, onfocus: tell, onclick: tell,
        style: { left: x(p.asked), width: `calc(${x(p.done)} - ${x(p.asked)})`, top: `${top}px` } }, h('i', { class: late ? 'late' : 'ok' })))
      if (p.undone) plot.append(h('span', { class: 'mark back', style: { left: x(p.undone.written), top: `${top}px` } }))
    })
    return h('div', { class: 'lane' }, h('b', {}, name), plot)
  })
  const axis = h('div', { class: 'plot' })
  const hours = (end - o.start) / 3600
  const step = hours > 12 ? 7200 * Math.ceil(hours / 12) : hours > 2 ? 3600 : 900
  for (let s = Math.ceil(o.start / step) * step; s <= end; s += step) axis.append(h('span', { style: { left: x(s) } }, clock(s).slice(0, 5)))
  $('chart').replaceChildren(...lanes, h('div', { class: 'lane axis' }, h('b', {}), axis))
  $('chart-title').textContent = `Every request, from asked to done: ${o === today ? "today's queue" : 'your change'}`
  $('tip').className = 'tip'
  $('tip').textContent = 'Point at a line, or tap it, to read one request.'
}

function drawUndone() {
  const o = shown()
  const list = o.people.filter((p) => p.undone)
  const which = o === today ? "today's queue" : 'your change'
  const table = (rows) => h('div', { class: 'scroll' }, h('table', { class: 'cards' }, h('thead', {}, h('tr', {}, ['Tenant and account', 'Data read', 'Change made', 'Old data written', 'Record says'].map((x) => h('th', {}, x)))),
    h('tbody', {}, rows.map((p) => h('tr', {}, h('td', {}, `${p.tenant} ${num(p.account)}`), h('td', { 'data-name': 'Data read' }, clock(p.undone.read)),
      h('td', { 'data-name': 'Change made' }, `${clock(p.done)} ${p.kind === 'leaver' ? 'switched off' : 'switched on'}`),
      h('td', { 'data-name': 'Old data written' }, `${clock(p.undone.written)}, page ${num(p.undone.page)} of ${num(p.undone.pages)}`),
      h('td', { class: 'fail', 'data-name': 'Record says' }, p.kind === 'leaver' ? 'active again' : 'not active'))))))
  $('undone').replaceChildren(h('h2', {}, `Changes that did not last: ${which}`),
    list.length ? h('p', {}, "The change was made in the connected system. Then a page with older data put the old value back into the platform's record. The record stays wrong until a later aggregation reads the account again.") : h('p', {}, 'None. No page wrote over a newer change.'),
    list.length ? table(list.slice(0, 6)) : '',
    list.length > 6 ? h('details', {}, h('summary', {}, `The other ${num(list.length - 6)}`), table(list.slice(6))) : '')
}

const VERDICT = { 'go on': ['Go on', 'pass'], stop: ['Stop, worse than today', 'fail'], 'no evidence': ['Go on, but proves nothing', 'wait'], 'not reached': ['Not reached', 'soft'] }

function plan() {
  return act(async (current) => {
    const r = await ask('rollout', plain())
    if (!current()) return
    const order = (title, stages) => {
      const halt = stages.some((s) => s.verdict === 'stop')
      const empty = stages.some((s) => s.verdict === 'no evidence')
      return h('div', {}, h('h3', {}, title), h('div', { class: 'scroll' }, h('table', {},
        h('thead', {}, h('tr', {}, ['Stage', 'Late leavers', 'Written over', 'Races seen', 'Verdict'].map((x) => h('th', {}, x)))),
        h('tbody', {}, stages.map((s) => { const off = s.verdict === 'not reached'; return h('tr', {}, h('td', {}, s.name), h('td', {}, off ? '' : num(s.late_leavers)), h('td', {}, off ? '' : num(s.undone)), h('td', {}, off ? '' : num(s.tested)),
          h('td', { class: VERDICT[s.verdict][1] }, VERDICT[s.verdict][0])) })))),
        h('p', {}, halt ? 'This order stops. The queue change is switched off again.' : 'No stage has more late leavers or more changes written over than today.',
          empty ? ' A stage with 0 races passed only because none of its tenants changed an account while older data was waiting. A quiet tenant is a poor first test.' : ''))
    }
    const s = today.score
    $('orders').replaceChildren(h('p', { class: 'small' }, `Today: ${some(s.late_leavers, 'late leaver')}, ${some(s.undone, 'change')} written over. A race is a change made while older data for the same account was waiting, counted for the tenants in that stage. The rollout covers these two parts only, not other settings below.`),
      h('div', { class: 'orders' }, order('Queue change first', r.queue_first), order('Write guard first', r.guard_first)))
    show('rollout')
  })
}

function advise() {
  return act(async (current) => {
    const { advice: a, workers_needed: w } = await ask('advice', plain())
    if (!current()) return
    const p = a.policy
    const parts = [p.people_first && 'leavers go first', p.fair_turns && 'tenants take turns', p.tenant_cap && `at most ${p.tenant_cap} workers for one tenant`,
      p.reserved && some(p.reserved, 'reserved worker'), p.guard && 'the write guard'].filter(Boolean)
    const box = h('div', { class: 'guide', style: { padding: '14px 0 0' } })
    if (!a.found) box.append(h('h3', {}, 'No combination meets every target'), h('p', {}, `${num(a.tried)} combinations were replayed. Add workers or move a target.`))
    else if (!a.changes) box.append(h('h3', {}, "Today's queue already meets every target"))
    else box.append(h('h3', {}, `Smallest change: ${parts.join(' and ')}`),
      h('p', {}, `${num(a.passed)} of ${num(a.tried)} combinations meet every target. This one has the fewest changes, then the earliest finish of the slowest aggregation.`),
      h('div', { class: 'row' }, h('button', { type: 'button', class: 'second', onclick: () => replay({ ...state, policy: p }, () => $('guide').scrollIntoView({ block: 'center' })) }, 'Use this change')))
    if (today.score.late_leavers) box.append(h('p', {}, w ? `Without a change to the queue, no leaver is late only from ${num(w)} workers on, tried in steps of 8. Today there are ${num(state.policy.workers)}. More workers alone do not stop old data from being written.`
      : 'Without a change to the queue, some leavers are still late with the largest pool tried, up to 480 workers.'))
    $('advice').replaceChildren(box)
    $('advice').scrollIntoView({ block: 'center' })
  })
}

function readForm() {
  const f = $('form')
  const out = { policy: {}, targets: {}, log: state.log }
  for (const part of ['policy', 'targets']) {
    for (const [k, v] of Object.entries(START[part])) out[part][k] = typeof v === 'boolean' ? f[k].checked : f[k].value === '' ? NaN : Number(f[k].value)
  }
  return out
}

$('form').addEventListener('submit', (e) => {
  e.preventDefault()
  replay(readForm(), () => $('guide').scrollIntoView({ block: 'center' }))
})
$('advise').addEventListener('click', async () => {
  if (!$('form').reportValidity()) return
  const next = readForm()
  await replay(next)
  if ($('error').hidden) advise()
})
$('plan').addEventListener('click', plan)
$('view').addEventListener('change', () => { drawChart(); drawUndone() })
$('replay').addEventListener('click', () => replay({ ...state, log: $('events').value }, () => scrollTo(0, 0)))
$('file').addEventListener('change', async (e) => {
  const f = e.target.files[0]
  e.target.value = ''
  if (!f) return
  if (f.size > 290_000) {
    act(async () => { throw new Refused('The file is too long for this demo. 290,000 characters are the limit.') })
    return
  }
  const text = await f.text()
  replay({ ...state, log: text }, () => scrollTo(0, 0))
})
$('reset').addEventListener('click', () => replay({ ...structuredClone(START), log: sample }, () => scrollTo(0, 0)))

async function begin() {
  try {
    const res = await fetch('/api/sample')
    if (!res.ok) throw new Error('no sample')
    sample = await res.text()
  } catch {
    $('headline').textContent = 'The server did not answer. Reload the page.'
    return
  }
  let kept = null
  try { kept = JSON.parse(localStorage.getItem(KEY)) } catch { /* nothing usable was kept */ }
  const fresh = { ...structuredClone(START), log: sample }
  const same = (a, b) => a && Object.keys(b).every((k) => typeof a[k] === typeof b[k]) && Object.keys(a).length === Object.keys(b).length
  if (kept && typeof kept.log === 'string' && same(kept.policy, START.policy) && same(kept.targets, START.targets)) {
    await replay(kept)
    if (today) return
  }
  await replay(fresh)
}
begin()
