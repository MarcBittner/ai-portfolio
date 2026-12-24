const KEY = 'repair-desk'
const OWN = { gain: 1, offset: 0, noise: 0, mix: [34, 30, 8, 28], refit: 0, fades: false }
const FEEDS = ['marrow', 'kettle', 'sable', 'fallow', 'dunn', 'gull']
const START = { view: 'feeds', site: null, floor: 80, home: 2, rounds: {}, tried: {}, shipped: {}, own: OWN, ownMade: false }
const CLASSES = ['cargo', 'tanker', 'fishing', 'no vessel']
const STATE = {
  pass: ['good', 'Passes'], fail: ['bad', 'Fails'], blocked: ['bad', 'Blocked'], unproven: ['wait', 'Not proven'],
  impossible: ['wait', 'Cannot be made'],
}
const NOW = { pass: 'Safe to leave', fail: 'Broken', blocked: 'Broken: loses a class', unproven: 'Not proven' }
const NEXT = { held: 'good', restored: 'good', unclear: 'wait', off: 'bad', rolled_back: 'bad', rolled_back_off: 'bad' }
const NEXT_TITLE = {
  held: 'Next batch: it holds', restored: 'Next batch: back in service', unclear: 'Next batch: not proven yet',
  off: 'Next batch: people keep the feed', rolled_back: 'Next batch: rolled back, the original is in service',
  rolled_back_off: 'Next batch: rolled back, people take over',
}

let state = load()
let tables = { home_csv: '', field_csv: '' }
let turn = 0
let scrollTo = null
const visitor = Math.random().toString(36).slice(2)
const $ = id => document.getElementById(id)
const main = $('main')

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY))
    return usable(saved) ? saved : structuredClone(START)
  } catch { return structuredClone(START) }
}
// A copy kept by an older version of the page, or a damaged one, starts afresh.
function usable(s) {
  const whole = (v, low, high) => Number.isInteger(v) && v >= low && v <= high
  const object = v => v !== null && typeof v === 'object' && !Array.isArray(v)
  return object(s) && whole(s.floor, 50, 99) && whole(s.home, 0, 20) && ['feeds', 'data'].includes(s.view)
    && [null, 'own', ...FEEDS].includes(s.site) && [s.rounds, s.tried, s.shipped, s.own].every(object)
    && Object.values(s.rounds).every(v => whole(v, 1, 4)) && Array.isArray(s.own.mix) && s.own.mix.length === 4
    && [s.own.gain, s.own.offset, s.own.noise, s.own.refit, ...s.own.mix].every(Number.isFinite)
}
function save() { try { localStorage.setItem(KEY, JSON.stringify(state)) } catch { /* private mode: the tab still works */ } }

function h(tag, props, ...children) {
  const e = document.createElement(tag)
  for (const [k, v] of Object.entries(props ?? {})) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v)
    else if (k in e && typeof v !== 'string') e[k] = v
    else if (v != null) e.setAttribute(k === 'cls' ? 'class' : k, v)
  }
  e.append(...children.flat(9).filter(c => c != null && c !== false))
  return e
}
const pct = x => `${(100 * x).toFixed(1)}%`
const button = (text, onclick, cls = '') => h('button', { type: 'button', onclick, cls }, text)

async function call(path, body) {
  const options = body && { method: 'POST', headers: { 'content-type': 'application/json', 'x-visitor-id': visitor }, body: JSON.stringify(body) }
  let r
  try { r = await fetch(`/api/${path}`, options) } catch { throw new Error('The server cannot be reached. Try again in a moment.') }
  const data = await r.json().catch(() => ({}))
  if (r.ok) return data
  const d = data.detail
  throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map(x => `${x.loc?.at(-1)}: ${x.msg}`).join('. ') : `The server answered ${r.status}.`)
}

const limits = () => ({ floor: state.floor / 100, home_loss: state.home / 100 })
const theCase = () => ({ site: state.site, ...limits(), ...(state.site === 'own' ? { own: state.own } : {}) })
const rounds = () => state.rounds[state.site] ?? 1

function bar(r) {
  const label = r.n ? `${r.right} of ${r.n} right, between ${pct(r.low)} and ${pct(r.high)}, floor ${state.floor}%` : 'no labels'
  return h('div', { cls: `bar ${STATE[r.status][0]}`, role: 'img', 'aria-label': label, title: label },
    h('i', { style: `left:${100 * r.low}%;width:${100 * (r.high - r.low)}%` }),
    r.n > 0 && h('u', { style: `left:${100 * r.right / r.n}%` }),
    h('s', { style: `left:${state.floor}%` }))
}
function measured(r) {
  return [r.n ? h('span', { cls: 'num' }, `${r.right} of ${r.n} (${pct(r.right / r.n)})`) : 'No labels', bar(r)]
}
function table(head, rows) {
  // On a phone each row becomes a card, and these names stand in for the header line.
  for (const row of rows) [...row.cells].forEach((c, i) => { if (i && head[i]) c.dataset.label = head[i] })
  return h('div', { cls: 'scroll' }, h('table', null,
    h('thead', null, h('tr', null, head.map(t => h('th', { scope: 'col' }, t)))), h('tbody', null, rows)))
}
const cell = (...c) => h('td', null, ...c)

function picture(p) {
  const canvas = h('canvas', { width: 24, height: 24, role: 'img', 'aria-label': `Overhead picture, ${p.truth}` })
  const ctx = canvas.getContext('2d')
  const image = ctx.createImageData(24, 24)
  p.chip.forEach((v, i) => image.data.set([v, v, v, 255], 4 * i))
  ctx.putImageData(image, 0, 0)
  return h('figure', null, canvas, h('strong', null, p.truth),
    p.said && h('div', { cls: p.said === p.truth ? 'good' : 'bad' }, `model: ${p.said}`),
    p.after && h('div', { cls: p.after === p.truth ? 'good' : 'bad' }, `repaired: ${p.after}`))
}

// Every render takes a number. An answer that arrives after the reader has moved on is dropped.
async function show(work) {
  const mine = ++turn
  main.replaceChildren(h('p', { cls: 'soft' }, 'Working. The first visit after a pause trains the model, which takes a few seconds.'))
  try {
    const parts = await work()
    if (mine !== turn) return
    main.replaceChildren(...parts.flat(9).filter(Boolean))
    if (scrollTo) $(scrollTo)?.scrollIntoView({ block: 'start' })
    scrollTo = null
  } catch (e) {
    if (mine === turn) main.replaceChildren(h('section', { cls: 'error', role: 'alert' }, h('p', null, e.message), button('Try again', render)))
  }
}

function render() {
  save()
  $('floor').value = state.floor
  $('home').value = state.home
  const on = state.view === 'data' ? 'nav-data' : state.site === 'own' ? 'nav-own' : 'nav-feeds'
  for (const id of ['nav-feeds', 'nav-own', 'nav-data']) $(id).toggleAttribute('aria-current', false)
  $(on).setAttribute('aria-current', 'page')
  if (state.view === 'data') return dataView()
  if (state.site) return show(siteView)
  return show(boardView)
}
const place = () => state.view === 'data' ? '#data' : `#${state.site ?? 'feeds'}`
function go(changes) {
  scrollTo = null
  Object.assign(state, changes)
  if (location.hash !== place()) history.pushState(null, '', place())
  render()
  window.scrollTo(0, 0)
}
function readPlace() {
  const at = location.hash.slice(1)
  if (at === 'data') Object.assign(state, { view: 'data' })
  else if (at === 'feeds') Object.assign(state, { view: 'feeds', site: null })
  else if (at === 'own' || FEEDS.includes(at)) Object.assign(state, { view: 'feeds', site: at })
  else history.replaceState(null, '', place())
}

async function boardView() {
  const { sites } = await call('board', limits())
  const loud = sites.find(s => s.monitor.alarm === 'loud' && s.now.status === 'pass')
  const quiet = sites.findLast(s => s.monitor.alarm === 'quiet' && ['fail', 'blocked'].includes(s.now.status))
  const wrong = s => Math.round(100 * (1 - s.now.right / s.now.n))
  const title = [
    loud && `${loud.name} has a loud drift alarm and is fine.`,
    quiet && `${quiet.name} has no alarm and gets ${wrong(quiet)}% wrong.`,
  ].filter(Boolean).join(' ') || 'Six feeds, one model: which can still be trusted?'
  return [
    h('h2', null, title),
    h('p', null, 'For the engineer who keeps a model working after release. One model names vessels on six camera feeds. A drift alarm says that something changed, not whether the model is wrong or what to do. This desk tries six repairs on the batch itself and says which one may ship.'),
    h('p', { cls: 'start' }, button('Start with Kettle Narrows', () => go({ site: 'kettle' }), 'main')),
    h('section', null, table(
      ['Feed', 'Drift alarm', 'Model says it is sure', 'Right, checked by hand', 'So the model here is', ''],
      sites.map(s => h('tr', null,
        cell(h('strong', null, s.name), h('small', null, s.camera)),
        cell(h('strong', null, { loud: 'Loud', raised: 'Raised', quiet: 'Quiet' }[s.monitor.alarm]),
          h('small', { cls: 'num' }, s.monitor.alarm === 'quiet' ? `index ${s.monitor.drift}` : `index ${s.monitor.drift}, ${s.monitor.loudest}`)),
        h('td', { cls: 'num' }, pct(s.monitor.confidence)),
        cell(measured(s.now)),
        cell(h('b', { cls: STATE[s.now.status][0] }, NOW[s.now.status]), h('small', null, s.now.why)),
        cell(h('button', { type: 'button', 'aria-label': `Open ${s.name}`, onclick: () => go({ site: s.key }) }, 'Open')))))),
    h('p', { cls: 'soft' }, `From each feed, 120 pictures picked at random were checked by hand. The mark is the share right. The band around it is what the labels can prove. The dashed line is the ${state.floor}% floor. A drift index of 0.25 or more is loud, under 0.1 is quiet.`),
  ]
}

async function siteView() {
  const key = state.site
  const parts = []
  if (key === 'own') {
    parts.push(builder())
    if (!state.ownMade) return parts
  }
  const c = await call('case', theCase())
  const m = c.monitor
  parts.push(
    key !== 'own' && h('p', null, button('Back to all feeds', () => go({ site: null }))),
    h('h2', { id: 'result' }, `${c.name}: ${NOW[c.now.status].toLowerCase()}`),
    h('p', null, `${c.camera}. Drift index: brightness ${m.index.brightness}, contrast ${m.index.contrast}, mix of answers ${m.index.answers}. The model says it is ${pct(m.confidence)} sure. By hand, ${c.now.right} of ${c.now.n} pictures are right.`),
    h('div', { cls: 'two' },
      h('section', null, h('h3', null, 'What the model learned from'), h('div', { cls: 'pics' }, c.pictures.home.map(picture))),
      h('section', null, h('h3', null, 'What this camera sends now'), h('div', { cls: 'pics' }, c.pictures.field.map(picture)),
        h('p', { cls: 'soft' }, 'Six pictures picked at random. The bold word is the truth.'))))
  if (!state.tried[key]) {
    parts.push(h('p', null, button('Try six repairs', () => { state.tried[key] = true; scrollTo = 'decision'; render() }, 'main')),
      h('p', { cls: 'soft' }, 'Each repair is really made and run on this batch. 120 labels score them. Another 40 may teach a new model and are kept out of the score.'))
    return parts
  }
  const t = await call('repairs', { ...theCase(), rounds: rounds() })
  parts.push(decisionBox(t))
  if (state.shipped[key]) {
    const result = await call('ship', { ...theCase(), rounds: rounds(), ...state.shipped[key] })
    parts.push(nextBox(result))
  }
  parts.push(repairTable(t), missBox(t), noteBox())
  return parts
}

function decisionBox(t) {
  const d = t.decision
  const cls = { ship: 'good', label: 'wait', pull: 'bad' }[d.action]
  const act = {
    ship: () => button(d.repair === 'leave' ? 'Leave it and read the next batch' : `Ship: ${d.title}`, () => ship(d.repair), 'main'),
    label: () => button(`Read another round (${t.labels.next_round} labels)`, moreLabels, 'main'),
    pull: () => button('Take it off and read the next batch', () => ship(null), 'main'),
  }[d.action]
  return h('section', { cls: `call ${cls}`, id: 'decision' }, h('h2', null, d.title), h('p', null, d.why),
    h('p', { cls: 'soft' }, `Labels: round ${t.rounds} of ${t.max_rounds}, ${t.labels.proof} for proof, ${t.labels.teach} for teaching.`),
    h('div', { cls: 'row' }, act(),
      d.action !== 'label' && t.rounds < t.max_rounds && button(`Read another round (${t.labels.next_round} labels)`, moreLabels),
      t.rounds > 1 && button('Back to round 1', () => { state.rounds[state.site] = 1; delete state.shipped[state.site]; render() })))
}
function moreLabels() { state.rounds[state.site] = Math.min(4, rounds() + 1); delete state.shipped[state.site]; scrollTo = 'decision'; render() }
function ship(repair, reason = '') { state.shipped[state.site] = { repair, reason }; scrollTo = 'next'; render() }

function repairRows(repairs, advised, action) {
  return repairs.map(r => h('tr', { cls: r.repair === advised ? 'advised' : null },
    cell(h('strong', null, r.name), h('small', null, r.what)),
    cell(measured(r)),
    h('td', { cls: 'num nowrap' }, r.status === 'impossible' ? 'not tried' : r.home_loss > 0.0005 ? `loses ${(100 * r.home_loss).toFixed(1)} points` : 'no loss'),
    cell(h('b', { cls: STATE[r.status][0] }, STATE[r.status][1]), h('small', null, r.why, r.still_learning && ' It is still improving with more labels.')),
    cell(h('small', null, r.cost)),
    action && cell(action(r))))
}
function repairTable(t) {
  const action = r => {
    if (r.status === 'impossible') return ''
    if (r.status === 'pass') return h('button', { type: 'button', 'aria-label': `Ship: ${r.name}`, onclick: () => ship(r.repair) }, 'Ship')
    const box = h('div')
    box.append(h('button', { type: 'button', 'aria-label': `Ship anyway: ${r.name}`, onclick: () => {
      const hint = h('small', { cls: 'bad', role: 'alert' })
      const input = h('input', { 'aria-label': 'Reason', placeholder: 'Reason, at least 5 letters', maxLength: 300 })
      const send = () => {
        if (input.value.trim().length >= 5) return ship(r.repair, input.value.trim())
        hint.textContent = 'Write a reason of at least 5 letters.'
        input.focus()
      }
      input.addEventListener('keydown', e => e.key === 'Enter' && send())
      box.replaceChildren(h('div', { cls: 'reason' }, input, button('Confirm', send), hint))
      input.focus()
    } }, 'Ship anyway'))
    return box
  }
  return h('section', null, h('h3', null, 'Six repairs, tried on this batch'),
    h('p', { cls: 'soft' }, 'One model serves every feed, so a repair may not cost it what it knew before. That is measured on 800 home pictures it never saw. The bands allow for six repairs and four rounds of labels: the chance that a version under the floor passes by luck stays at 5% or less for the whole plan of one feed.'),
    table(
    ['Repair', 'Right, on proof labels', 'On home data', 'Gate', 'What it costs', ''], repairRows(t.repairs, t.decision.repair, action)))
}

function nextBox(r) {
  const line = s => h('tr', null, cell(h('strong', null, s.name)), h('td', { cls: 'num nowrap' }, `${s.right} of ${s.n} right`),
    h('td', { cls: 'num nowrap' }, `${pct(s.low)} to ${pct(s.high)}`),
    cell(h('b', { cls: { held: 'good', broken: 'bad', unclear: 'wait' }[s.state] }, { held: 'Above the floor', broken: 'Under the floor', unclear: 'Not proven' }[s.state])))
  const both = r.shipped && r.shipped.repair !== 'leave'
  return h('section', { cls: `call ${NEXT[r.outcome]}`, id: 'next' }, h('h2', null, NEXT_TITLE[r.outcome]),
    h('p', null, `What changed: ${r.what_changed} 120 new pictures were checked by hand.`),
    table(['Version', 'New labels', 'What they prove', 'Result'], [r.shipped && line(r.shipped), (both || !r.shipped) && line({ ...r.original, name: 'Original model, in shadow' })].filter(Boolean)),
    h('p', null, r.text),
    r.override && h('p', { cls: 'soft' }, `Shipped against the gate. Reason given: ${r.reason}`))
}

function missBox(t) {
  if (!t.misses.length) return null
  return h('section', null, h('h3', null, 'Proof pictures the running model gets wrong'),
    t.after_repair && t.after_repair !== 'leave' && h('p', { cls: 'soft' }, 'The last line is the answer after the advised repair.'),
    h('div', { cls: 'pics' }, t.misses.map(m => picture(t.after_repair && t.after_repair !== 'leave' ? m : { ...m, after: null }))))
}

function noteBox() {
  const out = h('div')
  const b = button('Write the note', async () => {
    b.disabled = true
    out.replaceChildren(h('p', { cls: 'soft' }, 'Writing. If the language model is slow, the fixed text comes after about 30 seconds.'))
    try {
      const n = await call('note', { ...theCase(), rounds: rounds() })
      out.replaceChildren(h('p', null, h('strong', null, n.decision)), h('p', null, n.text),
        h('p', { cls: 'soft' }, `${n.source === 'template' ? 'Fixed text' : `Language model (${n.source})`}. ${n.reason}`))
    } catch (e) { out.replaceChildren(h('p', { cls: 'bad', role: 'alert' }, e.message)) }
    b.disabled = false
  })
  return h('section', null, h('h3', null, 'Tell the people who use this feed'), h('p', null, b), out)
}

function builder() {
  const o = structuredClone(state.own)
  const knob = (text, get, set, min, max, step, format) => {
    const out = h('span', { cls: 'num' }, format(get()))
    return h('label', null, `${text}: `, out, h('input', { type: 'range', min: `${min}`, max: `${max}`, step: `${step}`, value: `${get()}`,
      oninput: e => { set(Number(e.target.value)); out.textContent = format(get()) } }))
  }
  const whole = v => `${v}%`
  return h('section', null, h('h2', null, 'Set up a feed and see which repair it needs'),
    h('p', null, 'Change the camera, the traffic or the vessels. 1,500 pictures are drawn your way and the same model reads them. For a start, set the gain to 0.55, or the covered decks to 50%.'),
    h('div', { cls: 'knobs' },
      knob('Camera gain', () => o.gain, v => { o.gain = v }, 0.2, 2.5, 0.05, v => v.toFixed(2)),
      knob('Camera offset', () => o.offset, v => { o.offset = v }, -0.4, 0.4, 0.02, v => v.toFixed(2)),
      knob('Extra noise', () => o.noise, v => { o.noise = v }, 0, 0.2, 0.01, v => v.toFixed(2)),
      knob('Cargo with covered decks, new to the model', () => Math.round(o.refit * 100), v => { o.refit = v / 100 }, 0, 100, 5, whole),
      CLASSES.map((c, i) => knob(`Traffic, parts ${c}`, () => o.mix[i], v => { o.mix[i] = v }, 0, 100, 1, String))),
    h('p', null, h('label', null, h('input', { type: 'checkbox', checked: o.fades, onchange: e => { o.fades = e.target.checked } }), ' The cause goes away before the next batch')),
    h('p', null, button('Make this feed', () => {
      state.own = o
      state.ownMade = true
      for (const k of ['tried', 'shipped', 'rounds']) delete state[k].own
      scrollTo = 'result'
      render()
    }, 'main')))
}

function dataView() {
  const mine = ++turn
  const out = h('div')
  const area = (key, title, hint) => {
    const box = h('textarea', { 'aria-label': title, spellcheck: false, oninput: e => { tables[key] = e.target.value } })
    box.value = tables[key]
    const file = h('input', { type: 'file', accept: '.csv,text/csv', 'aria-label': `${title} file`, onchange: async e => {
      const f = e.target.files[0]
      if (!f) return
      if (f.size > 1e6) return out.replaceChildren(h('section', { cls: 'error', role: 'alert' }, 'A file can be at most 1 MB.'))
      box.value = tables[key] = await f.text()
    } })
    return h('div', null, h('h3', null, title), h('p', { cls: 'soft' }, hint), file, box)
  }
  const run = button('Try six repairs on this data', async () => {
    const long = ['home_csv', 'field_csv'].find(k => tables[k].length > 1e6)
    if (long) return out.replaceChildren(h('section', { cls: 'error', role: 'alert' }, `${long === 'home_csv' ? 'Training data' : 'Field data'}: at most 1 MB of text.`))
    run.disabled = true
    out.replaceChildren(h('p', { cls: 'soft' }, 'Working.'))
    try { out.replaceChildren(...tableResult(await call('tables', { ...tables, ...limits() }))) }
    catch (e) { out.replaceChildren(h('section', { cls: 'error', role: 'alert' }, h('p', null, e.message))) }
    run.disabled = false
  }, 'main')
  main.replaceChildren(h('section', null, h('h2', null, 'Run the same check on your own numbers'),
    h('p', null, 'Two CSV tables with the same number columns and one column named label. A model is trained on the first, the home data, and repaired for the second. The server keeps neither.'),
    h('div', { cls: 'two' },
      area('home_csv', 'Training data', 'At least 60 rows. Every row has a label.'),
      area('field_csv', 'Field data', 'At least 20 rows. Leave the label empty where nobody has checked. Pick the rows to label at random, or the result will mislead.')),
    h('p', { cls: 'row' }, run, button('Load the pump sample', async () => {
      try {
        const sample = await call('sample-tables')
        if (mine !== turn) return
        tables = sample
        dataView()
      }
      catch (e) { out.replaceChildren(h('p', { cls: 'bad', role: 'alert' }, e.message)) }
    }))), out)
}
function tableResult(r) {
  const d = r.decision
  return [
    h('section', { cls: `call ${{ ship: 'good', label: 'wait', pull: 'bad' }[d.action]}` }, h('h2', null, d.title), h('p', null, d.why),
      h('p', { cls: 'soft' }, `${r.rows.home} training rows, ${r.rows.field} field rows, ${r.rows.labelled} with a label: ${r.labels.proof} for proof, ${r.labels.teach} for teaching. On training data it never saw, the model is right on ${pct(r.home_right)}. In the field it says it is ${pct(r.confidence)} sure.`),
      r.new_labels.length > 0 && h('p', { cls: 'bad' }, `The model never learned: ${r.new_labels.join(', ')}.`),
      h('p', null, `Largest drift: ${r.drift.map(x => `${x.column} ${x.index} (${x.alarm})`).join(', ')}.`)),
    h('section', null, h('h3', null, 'Six repairs, tried on your data'),
      h('p', { cls: 'soft' }, 'The bands allow for six repairs and one look. If you add labels and try again, a narrow pass counts for less.'),
      table(['Repair', 'Right, on proof labels', 'On training data', 'Gate', 'What it costs'], repairRows(r.repairs.map(x => ['feed', 'both'].includes(x.repair) ? { ...x, what: x.repair === 'feed' ? 'Bring each column back to its training mean and spread. No labels used.' : x.what } : x), d.repair))),
  ]
}

$('nav-feeds').addEventListener('click', () => go({ view: 'feeds', site: null }))
$('nav-own').addEventListener('click', () => go({ view: 'feeds', site: 'own' }))
$('nav-data').addEventListener('click', () => go({ view: 'data' }))
$('reset').addEventListener('click', () => { state = structuredClone(START); tables = { home_csv: '', field_csv: '' }; go({}) })
function limit(id, low, high) {
  $(id).addEventListener('change', e => {
    const v = Math.round(Number(e.target.value))
    state[id] = e.target.value === '' || !Number.isFinite(v) ? START[id] : Math.min(high, Math.max(low, v))
    state.shipped = {}
    render()
  })
}
limit('floor', 50, 99)
limit('home', 0, 20)
window.addEventListener('popstate', () => { scrollTo = null; readPlace(); render() })
readPlace()
render()
