'use strict'
const $ = id => document.getElementById(id)
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag)
  for (const [k, v] of Object.entries(props)) k in e ? (e[k] = v) : e.setAttribute(k, v)
  e.append(...kids.filter(x => x != null))
  return e
}

const fill = (box, ...kids) => box.replaceChildren(...kids.filter(x => x != null))

const FAULTS = { crash: 'Dies after', replyLost: 'Reply lost', refused: 'Refused', freeze: 'Freezes', oldCache: 'Old cache' }
const HARM = { exposed: 'exposed', outage: 'outage', double: 'double', stranded: 'stranded', stuck: 'stuck' }
const MEANS = {
  exposed: "one customer's data is within reach of another",
  outage: "a customer's server is hit by a command that was not for it, or taken away",
  double: 'one server is booked for two clusters',
  stranded: 'a server is lost to the fleet',
  stuck: 'an order is never finished, or its status is wrong',
}
const GUARDS = {
  claimFirst: ['Claim before touching hardware', 'The Machine object names its new owner before the first command goes out.'],
  versionCheck: ['Send resourceVersion with each write', 'The API server refuses a write that is based on an old read.'],
  fence: ['Fence hardware by leader term', 'Each command carries the lease term. The gateway refuses a term older than the newest it has seen.'],
  liveCheck: ['Read the claim live before a wipe', 'Right before a wipe the claim is read from the API server and not from the informer cache.'],
}
const ABOUT = {
  handover: 'larkspur leaves and hands back four servers. quillfin and tamarind wait for servers.',
  shrink: 'larkspur keeps running with one worker. quillfin waits for the two it gives back.',
  repair: 'm03 is reported for repair. Its replacement must be up before it goes. tamarind orders at the same moment.',
  own: 'The change that your manifests describe.',
}
const START = { claimFirst: true, versionCheck: true, fence: false, liveCheck: false }

let guards = { ...START }
let sample = 'handover'
let ran = ''        // the manifests behind the grid on the page
let asked = null     // the manifests of the latest run asked for; null while a sample is loading
let grid = null      // {writes, cost, cells: Map, report, others: {}}
let story = null     // {cell, run, at}
let job = null       // AbortController of the running exploration
let telling = 0      // number of the latest request for a story

const cellKey = (write, fault) => write + '|' + fault
const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`

// The old grid fades until the new one starts, so nobody reads it as the answer.
function busy(yes) { document.querySelector('.work').classList.toggle('busy', yes) }

function problem(text) {
  $('problem').hidden = !text
  $('problem').textContent = text || ''
  if (text) $('problem').scrollIntoView({ block: 'nearest' })
}

const inWords = e => e instanceof TypeError ? 'The lab could not be reached. Try again in a minute.' : e.message

function remember() {
  const on = Object.keys(guards).filter(g => guards[g]).join(',')
  history.replaceState(null, '', '#' + new URLSearchParams({ change: sample, on }))
  try { sessionStorage.setItem('manifests', sample === 'own' ? ran : '') } catch { /* private mode */ }
}

function recall() {
  const q = new URLSearchParams(location.hash.slice(1))
  if (!q.has('change')) return null
  const on = (q.get('on') || '').split(',')
  for (const g in guards) guards[g] = on.includes(g)
  let own = null
  try { own = sessionStorage.getItem('manifests') } catch { /* private mode */ }
  const change = q.get('change')
  if (change === 'own' && own) { sample = 'own'; return own }
  if (change !== 'own' && ABOUT[change]) sample = change
  return null
}

async function loadSample(name) {
  const r = await fetch('api/samples/' + name)
  if (!r.ok) throw new Error('The sample could not be loaded. Reload the page.')
  return r.text()
}

async function choose(name, text) {
  job?.abort()
  asked = null
  sample = name
  $('sample').value = name
  $('sample').querySelector('[value=own]').hidden = name !== 'own'
  $('about').textContent = ABOUT[name]
  const mine = job = new AbortController()
  busy(true)
  try {
    if (text == null) text = await loadSample(name)
    if (mine !== job) return
  } catch (e) {
    if (mine === job) failed(inWords(e))
    return
  }
  $('manifests').value = text
  await explore(text)
}

async function explore(text) {
  job?.abort()
  const mine = job = new AbortController()
  asked = text
  problem('')
  closeStory()
  busy(true)
  const queue = setTimeout(() => {
    if (mine !== job) return
    $('verdict').className = 'queue'
    fill($('verdict'), el('h2', { textContent: 'Waiting for the lab…' }),
      el('p', { textContent: 'It works out one grid at a time, and somebody else may be before you.' }))
  }, 3000)
  try {
    const r = await fetch('api/explore', { method: 'POST', signal: mine.signal, body: JSON.stringify({ manifests: text, guards }) })
    clearTimeout(queue)
    if (mine !== job) return
    busy(false)
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'The lab did not answer. Try again in a minute.')
    ran = text
    remember()
    grid = { writes: [], cells: new Map(), report: null, others: {}, guards: { ...guards }, sample }
    drawGuards()
    drawVerdict()
    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader()
    let rest = '', done = false
    for (;;) {
      const { value, done: end } = await reader.read()
      if (mine !== job) return
      if (end) break
      const lines = (rest + value).split('\n')
      rest = lines.pop()
      for (const l of lines) done = take(JSON.parse(l)) || done
      if (!grid.report) drawVerdict()
    }
    if (!done) throw new Error('The connection broke before the lab was done. Run it again.')
  } catch (e) {
    clearTimeout(queue)
    if (e.name === 'AbortError' || mine !== job) return
    failed(inWords(e))
  }
}

function failed(message) {
  busy(false)
  problem(message)
  // The grid on the page stays, so the controls go back to what it shows.
  if (grid?.report) {
    if (sample !== 'own') $('manifests').value = ran
    guards = { ...grid.guards }
    sample = $('sample').value = grid.sample
    $('sample').querySelector('[value=own]').hidden = sample !== 'own'
    $('about').textContent = ABOUT[sample]
    asked = ran
    grid.stopped = true
    drawGuards()
    drawVerdict()
    return
  }
  $('verdict').className = ''
  $('verdict').replaceChildren(el('h2', { textContent: 'No result' }), el('p', { textContent: message }))
}

function take(m) {
  if (m.error) throw new Error(m.error)
  if (m.writes) { grid.writes = m.writes; grid.cost = m.cost; drawGrid() }
  if (m.cell) { grid.cells.set(cellKey(m.cell.write, m.cell.fault), m.cell); drawCell(m.cell) }
  if (m.report) { grid.report = m.report; drawVerdict() }
  if (m.other) { grid.others[m.other.guard] = m.other; drawGuards(); drawVerdict(); drawStops() }
  return m.done
}

function setGuard(name, value) {
  guards[name] = value
  drawGuards()
  if (asked !== null) explore(asked) // else the sample on its way will run with this guard
  else if (!document.querySelector('.busy')) choose(sample)
}

function worth(name) {
  const o = grid?.others[name]
  if (!o && grid?.stopped) return 'Not worked out: the lab stopped before it.'
  if (!o || !grid.report || grid.guards[name] !== guards[name]) return 'Working out what it is worth…'
  const now = grid.report.badRuns
  if (!guards[name]) {
    return o.badRuns === now ? `Turning it on changes nothing here: still ${plural(now, 'bad run')}.`
      : `Turning it on: ${plural(o.badRuns, 'bad run')} instead of ${now}.`
  }
  const reads = (c => c.cacheReads + c.liveReads + c.inspects + c.writes)
  const more = reads(grid.cost) - reads(o.cost)
  const price = more > 0 ? ` Costs ${plural(more, 'more call')} in this change.` : ' Costs no extra calls.'
  if (o.badRuns > now) return `Without it: ${plural(o.badRuns, 'bad run')} instead of ${now}.` + price
  return (now ? `Without it: ${plural(o.badRuns, 'bad run')}. The gaps in other guards hide its worth; close them first.`
    : 'Without it: no difference in this change.') + price
}

function drawGuards() {
  const box = $('guards')
  if (!box.children.length) {
    for (const [name, [title, text]] of Object.entries(GUARDS)) {
      const input = el('input', { type: 'checkbox', id: 'g-' + name })
      input.addEventListener('change', () => setGuard(name, input.checked))
      box.append(el('label', { className: 'guard' }, input, el('b', { textContent: title }),
        el('span', { textContent: text }), el('span', { className: 'worth', id: 'w-' + name })))
    }
  }
  for (const name in GUARDS) {
    $('g-' + name).checked = guards[name]
    $('w-' + name).textContent = worth(name)
  }
}

const ORDER = Object.keys(HARM)
function worstCell() {
  let best = null
  for (const w of grid.writes.keys()) {
    for (const f in FAULTS) {
      const c = grid.cells.get(cellKey(w + 1, f))
      if (c?.harm && (!best || ORDER.indexOf(c.harm.kind) < ORDER.indexOf(best.harm.kind))) best = c
    }
  }
  return best
}

function drawVerdict() {
  const v = $('verdict'), r = grid.report
  if (!r) {
    v.className = ''
    const all = grid.writes.length * Object.keys(FAULTS).length
    fill(v, el('h2', { textContent: 'Breaking the controller…' }),
      el('p', { textContent: all ? `${grid.cells.size} of ${all} places tried.` : 'First the undisturbed run.' }))
    return
  }
  const others = Object.values(grid.others), known = others.length === Object.keys(GUARDS).length
  if (r.badRuns) {
    v.className = 'hold'
    const kinds = ORDER.filter(k => r.kinds[k]).map(k => `${HARM[k]} (${plural(r.kinds[k], 'cell')}): ${MEANS[k]}`)
    const best = others.filter(o => o.on).sort((a, b) => a.badRuns - b.badRuns)[0]
    fill(v, 
      el('h2', { textContent: `Hold this build: ${r.badRuns} of ${r.runs} disturbed runs harm a customer` }),
      el('p', { textContent: kinds.join('. ') + '.' }),
      known && best && best.badRuns < r.badRuns ? el('p', {}, el('b', { textContent: 'Fix first: ' }),
        `${GUARDS[best.guard][0].toLowerCase()}. It brings ${r.badRuns} bad runs down to ${best.badRuns}.`) : null,
      el('div', { className: 'row' }, el('button', { type: 'button', className: 'main', textContent: 'Show the worst run', onclick: () => openStory(worstCell()) })))
    return
  }
  v.className = 'clear'
  const spare = known ? others.filter(o => !o.on && o.badRuns === 0).map(o => GUARDS[o.guard][0].toLowerCase()) : []
  const show = grid.cells.get(cellKey(grid.writes.findIndex(w => w.side === 'metal') + 1 || 1, 'freeze'))
  fill(v, 
    el('h2', { textContent: `Clear for the first site: 0 of ${r.runs} disturbed runs harm a customer` }),
    el('p', { textContent: `One fault in each run, at each of ${r.writes.length} writes. Two faults in one run are not tried.` }),
    spare.length ? el('p', { textContent: `Not needed for this change: ${spare.join('; ')}. Try the other changes before you take it out.` }) : null,
    el('div', { className: 'row' }, el('button', { type: 'button', className: 'main', textContent: 'Show how it recovers', onclick: () => openStory(show) })))
}

function drawGrid() {
  const head = el('tr', {}, el('th', { textContent: '#' }), el('th', { textContent: 'Write' }), ...Object.values(FAULTS).map(t => el('th', { textContent: t })))
  const rows = grid.writes.map((w, i) => el('tr', {},
    el('td', { className: 'n', textContent: i + 1 }),
    el('td', { className: 'w' }, el('span', { className: 'side', textContent: w.side === 'metal' ? 'hardware' : 'API' }), w.text),
    ...Object.keys(FAULTS).map(f => el('td', { id: 'c-' + cellKey(i + 1, f) }, el('span', { className: 'wait', textContent: '…' })))))
  $('grid').replaceChildren(el('thead', {}, head), el('tbody', {}, ...rows))
}

function drawCell(c) {
  const b = el('button', { type: 'button', textContent: c.harm ? HARM[c.harm.kind] : 'ok', className: c.harm ? 'bad' : '', onclick: () => openStory(c) })
  b.setAttribute('aria-label', `Write ${c.write}, ${FAULTS[c.fault]}: ${c.harm ? c.harm.text : 'no harm'}`)
  b.setAttribute('aria-pressed', 'false')
  $('c-' + cellKey(c.write, c.fault)).replaceChildren(b)
}

function pressed(c, on) { $('c-' + cellKey(c.write, c.fault))?.firstChild.setAttribute?.('aria-pressed', on) }

function closeStory() {
  telling++
  if (story) pressed(story.cell, false)
  story = null
  $('story').hidden = true
}

async function openStory(cell) {
  closeStory()
  const mine = telling
  try {
    const r = await fetch('api/replay', { method: 'POST', body: JSON.stringify({ manifests: ran, guards: grid.guards, schedule: cell.schedule }) })
    const run = await r.json()
    if (mine !== telling) return
    if (!r.ok) throw new Error(run.error)
    const hurt = run.steps.findIndex(s => s.harms?.length)
    const woken = run.steps.findIndex(s => s.leader === 1 && s.error)
    story = { cell, run, hurt, at: hurt >= 0 ? hurt : woken >= 0 ? woken : Math.max(0, run.steps.findIndex(s => s.leader !== 0 && !s.side)) }
    pressed(cell, true)
    drawStory()
    $('story').scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  } catch (e) { if (mine === telling) problem(inWords(e)) }
}

function command(cell) {
  const off = Object.keys(GUARDS).filter(g => !grid.guards[g]).join(','), s = cell.schedule
  return ['go run ./cmd/crashlab', grid.sample === 'own' ? '-f change.yaml' : '-scenario ' + grid.sample, off && '-off ' + off,
    `-write ${s.write} -fault ${s.fault}`, s.fault === 'freeze' && '-wake ' + s.wake, s.sameOrder && '-same-order'].filter(Boolean).join(' ')
}

function drawStory() {
  const { cell, run } = story
  const go = d => { story.at = Math.min(run.steps.length - 1, Math.max(0, story.at + d)); drawStep() }
  const many = cell.runs > 1 ? ` ${cell.bad} of the ${cell.runs} runs behind this cell harm a customer${cell.bad ? '; this is the worst.' : '.'}` : ''
  fill($('story'), 
    el('div', { className: 'top' },
      el('h2', { textContent: `Write ${cell.write}, ${FAULTS[cell.fault].toLowerCase()}: ${grid.writes[cell.write - 1].text}` }),
      el('button', { type: 'button', textContent: 'Close', onclick: closeStory })),
    ...(run.harms?.length ? run.harms.map(h => el('p', { className: 'harm', textContent: h.text }))
      : [el('p', { className: 'fine', textContent: 'No harm: every customer ends with what was ordered, or still waits because there are no servers.' })]),
    many ? el('p', { className: 'small', textContent: many.trim() }) : null,
    el('div', { id: 'stops', className: 'row' }),
    el('div', { className: 'row' },
      el('button', { type: 'button', id: 'prev', textContent: 'Step back', onclick: () => go(-1) }),
      el('button', { type: 'button', id: 'next', textContent: 'Step on', onclick: () => go(1) }),
      story.hurt >= 0 ? el('button', { type: 'button', textContent: 'Go to the harm', onclick: () => { story.at = story.hurt; drawStep() } }) : null,
      el('span', { id: 'where', className: 'small' })),
    el('div', { className: 'servers', id: 'servers' }),
    el('div', { className: 'lanes' }, el('span', { textContent: 'First controller' }), el('span', { textContent: 'Its replacement' })),
    el('ol', { className: 'steps', id: 'steps' }, ...run.steps.map((s, i) => el('li', {}, el('button', { type: 'button', onclick: () => { story.at = i; drawStep() } },
      el('span', { className: ['lab', 'old', 'new'][s.leader] }, s.text,
        s.error ? el('span', { className: 'no', textContent: s.error }) : null,
        ...(s.harms || []).map(h => el('span', { className: 'hurt', textContent: h.text }))))))),
    el('p', { className: 'small' }, 'The same run on your own machine' + (grid.sample === 'own' ? ', with your manifests in change.yaml' : '') + ': ', el('code', { className: 'cmd', textContent: command(cell) })))
  $('story').hidden = false
  drawStops()
  drawStep()
}

// drawStops offers the guards that, switched on alone, end this cell without harm.
function drawStops() {
  const box = $('stops')
  if (!story?.cell.harm || !box) return
  const key = grid.writes[story.cell.write - 1].text + '|' + story.cell.fault
  const off = Object.keys(GUARDS).filter(g => !grid.guards[g])
  const stops = off.filter(g => grid.others[g] && !grid.others[g].bad.includes(key))
  const known = off.every(g => grid.others[g])
  box.replaceChildren(...(stops.length ? stops.map(g => el('button', { type: 'button', className: 'main', textContent: 'Turn on: ' + GUARDS[g][0], onclick: () => { setGuard(g, true); $('verdict').scrollIntoView({ block: 'nearest' }) } }))
    : [el('span', { className: 'small', textContent: known ? 'No single guard stops this run.' : grid.stopped ? 'The lab stopped before it found the guard that stops this.' : 'Looking for the guard that stops this…' })]))
}

function drawStep() {
  const { run, at } = story, s = run.steps[at]
  const names = [...new Set(run.steps.flatMap(x => x.servers.flatMap(v => [v.heldBy, v.network, ...(v.disk || [])])).filter(Boolean))].sort()
  $('servers').replaceChildren(...s.servers.map(v => {
    const colour = v.heldBy ? ' c' + names.indexOf(v.heldBy) : ''
    const hit = (s.harms || []).some(h => h.text.includes(v.name)) ? ' hit' : ''
    const line = (k, t) => el('div', {}, k + ' ', el('strong', { textContent: t }))
    return el('div', { className: 'server' + colour + hit }, el('b', { textContent: v.name }), ` rack ${v.rack}${v.faulty ? ', for repair' : ''}`,
      line('held by', v.heldBy ? `${v.heldBy}${v.role === 'control-plane' ? ' (control plane)' : ' (worker)'}` : 'nobody'),
      line('state', v.phase), line('network', v.network || 'isolated'), line('data of', (v.disk || []).join(', ') || 'nobody'))
  }))
  $('where').textContent = `Step ${at + 1} of ${run.steps.length}`
  $('prev').disabled = at === 0
  $('next').disabled = at === run.steps.length - 1
  const list = $('steps')
  ;[...list.children].forEach((li, i) => i === at ? li.firstChild.setAttribute('aria-current', 'step') : li.firstChild.removeAttribute('aria-current'))
  const li = list.children[at]
  list.scrollTop = li.offsetTop - list.clientHeight / 2
}

$('sample').addEventListener('change', e => choose(e.target.value))
$('run').addEventListener('click', () => {
  const text = $('manifests').value
  sample = 'own'
  $('sample').querySelector('[value=own]').hidden = false
  $('sample').value = 'own'
  $('about').textContent = ABOUT.own
  explore(text)
})
$('reset').addEventListener('click', () => {
  guards = { ...START }
  $('editor').open = false
  grid = null
  drawGuards()
  choose('handover')
})
addEventListener('hashchange', () => location.reload())

const own = recall()
drawGuards()
choose(sample, own)
