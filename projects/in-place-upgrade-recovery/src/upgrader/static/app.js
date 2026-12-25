const $ = (id) => document.getElementById(id)
const n = (x) => x.toLocaleString('en-US')
let env = location.hash === '#east' ? 'east' : 'north'
let busy = false
let message = ''
let drawn = ''
// A redraw between press and release would swallow the click.
let pressed = false
addEventListener('pointerdown', () => { pressed = true })
for (const end of ['pointerup', 'pointercancel', 'contextmenu']) addEventListener(end, () => { pressed = false })

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props)
  node.append(...children.flat().filter((c) => c !== null && c !== undefined))
  return node
}

const PHASE = {
  not_started: () => 'not started',
  stopped: (s) => `stopped at batch ${s.batches_done} of ${s.batches}`,
  running: (s) => `building, batch ${s.batches_done} of ${s.batches}`,
  built: () => 'built, waiting for cut-over',
  live: (s) => `${s.serving} is live`,
}

function headline(s) {
  const failed = s.checks.filter((c) => !c.ok).length
  switch (s.phase) {
    case 'not_started':
      return failed
        ? [`This environment cannot take ${s.to} yet`, `${failed} preflight ${failed === 1 ? 'check fails' : 'checks fail'}. Nothing has been changed, and users read ${s.from}.`]
        : [`Ready to upgrade ${n(s.patients)} patients to ${s.to}`, `Preflight passes. Users go on reading ${s.from} while the new scores are built.`]
    case 'stopped':
      if (s.completed) {
        return [`New patients need more ${s.to} batches`, `The customer added patients after the last batch was built. Users read ${s.from}.`]
      }
      return [`The ${s.to} upgrade stopped after batch ${s.batches_done} of ${s.batches}`,
        `${s.error ? `The worker stopped with an error: ${s.error}.` : `The worker died while re-scoring ${n(s.patients)} patients from their records.`} Users still read ${s.from}.`]
    case 'running':
      return [`Building ${s.to}: batch ${s.batches_done + 1} of ${s.batches}`, `Users still read ${s.from}. The new scores go into their own table.`]
    case 'built':
      return s.finding
        ? [`Cut-over refused: ${n(s.finding.total)} patients have an outdated ${s.to} score`, `Every batch is built, but some records changed after their batch. Users still read ${s.from}.`]
        : [`All ${s.batches} batches are built. Users read ${s.from}`, 'The cut-over compares every score with the records first, and only then switches.']
    default:
      return [`${s.to} is live for ${n(s.patients)} patients`, `The switch was one transaction. The ${s.from} scores are kept for roll-back.`]
  }
}

function label(action, s) {
  if (action.startsWith('fix/')) return 'Run as customer administrator'
  return {
    run: s.phase === 'not_started' ? 'Start upgrade' : 'Resume from checkpoint',
    kill: 'Kill worker',
    'cut-over': `Cut over to ${s.to}`,
    rebuild: `Rebuild ${s.finding ? n(s.finding.total) : 'changed'} patients`,
    'roll-back': `Roll back to ${s.from}`,
    load: 'Land a nightly load',
  }[action]
}

function button(action, s, style = '') {
  return el('button', { className: style, disabled: busy, onclick: () => act(action) }, label(action, s))
}

function strip(s) {
  if (!s.batch_size) return null
  const stale = s.finding ? s.finding.batches : {}
  const cells = Array.from({ length: s.batches }, (_, i) => {
    let kind = i < s.batches_done ? 'done' : ''
    if (stale[i]) kind = 'stale'
    if (i === s.batches_done && s.phase === 'stopped') kind = 'open'
    if (i === s.batches_done && s.phase === 'running') kind = 'building'
    return el('i', { className: kind, title: `Batch ${i + 1}: patients ${n(i * s.batch_size + 1)} to ${n((i + 1) * s.batch_size)}` }, String(stale[i] || (kind === 'done' ? '' : i + 1)))
  })
  const key = [['done', 'Built and saved']]
  if (s.phase === 'stopped') key.push(['open', 'Next batch, nothing of it is saved'])
  if (s.phase === 'running') key.push(['building', 'Being built now'])
  if (s.finding) key.push(['stale', 'Number of patients whose records changed afterwards'])
  return el('section', {}, el('h2', {}, `Batches of ${s.batch_size} patients`),
    el('div', { className: 'strip', role: 'img', ariaLabel: `${s.batches_done} of ${s.batches} batches built` }, cells),
    el('p', { className: 'key' }, key.map(([kind, text]) => {
      const mark = el('b')
      mark.style.background = { done: 'var(--new)', stale: 'var(--warn)', open: '#fff', building: '#d5efec' }[kind]
      if (kind === 'open') mark.style.border = '2px dashed var(--stop)'
      return el('span', {}, mark, text)
    })))
}

const facts = (rows) => el('dl', {}, rows.map(([k, v]) => el('div', {}, el('dt', {}, k), el('dd', {}, v))))

function sides(s) {
  return el('div', { className: 'sides' },
    el('section', { className: s.serving === s.to ? 'new' : '' }, el('h2', {}, 'What users read: ', el('em', {}, s.serving)),
      facts([['Patients in the customer\'s data', n(s.patients)], [`Patients in ${s.report} (score 0.6 or more)`, n(s.report_rows)]])),
    el('section', { className: 'new' }, el('h2', {}, 'Built beside it: ', el('em', {}, s.to)),
      facts([[`Patients with a ${s.to} score`, n(s.built)], ['Scores from an unfinished batch', n(s.rows_past_checkpoint)]])))
}

function finding(s) {
  if (!s.finding) return null
  const f = s.finding
  const why = { changed: 'Records changed', missing: 'New patient, no score', gone: 'Merged into another patient' }
  const parts = [[f.changed, 'have changed records'], [f.gone, 'were merged away'], [f.missing, 'are new']]
    .filter(([count]) => count).map(([count, text]) => `${n(count)} ${text}`)
  return el('section', { className: 'finding' }, el('h2', {}, `${n(f.total)} patients do not match their records`),
    el('p', {}, `${parts.join(', ')}. Largest score changes first:`),
    el('div', { className: 'wide' }, el('table', {},
      el('thead', {}, el('tr', {}, ['Patient', 'What happened', 'Records', `${s.to} score held`, 'Score if rebuilt'].map((h) => el('th', {}, h)))),
      el('tbody', {}, f.sample.map((p) => el('tr', {},
        [p.patient_id, why[p.why], `${p.read ?? 'none'}, now ${p.now ?? 'none'}`, p.score?.toFixed(3) ?? 'none', p.would_be?.toFixed(3) ?? 'removed']
          .map((v) => el('td', {}, String(v)))))))))
}

function checks(s) {
  if (s.phase === 'live' || s.phase === 'running') return null
  return el('section', {}, el('h2', {}, `Preflight for ${s.to}`),
    el('ul', { className: 'checks' }, s.checks.map((c) => el('li', { className: c.ok ? '' : 'bad' },
      el('strong', {}, c.title), el('p', {}, c.detail),
      c.ok || !c.fix ? null : el('div', { className: 'fix' }, el('pre', {}, c.fix), button(`fix/${c.id}`, s))))))
}

function log(s) {
  if (!s.log.length) return null
  const who = { worker: 'Worker', release: 'Release team', customer: 'Customer' }
  return el('section', {}, el('h2', {}, 'What happened here, newest first'), el('div', { className: 'wide' }, el('table', { className: 'log' },
    el('tbody', {}, s.log.map((e) => el('tr', {},
      el('td', {}, new Date(e.at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' })),
      el('td', {}, who[e.who]), el('td', {}, e.what)))))))
}

function next(s) {
  const customer = s.next.owner === 'customer'
  // A fix has its own button right under the statement it runs.
  const main = s.next.action.startsWith('fix/') ? null : button(s.next.action, s, s.next.action === 'kill' ? 'kill' : s.phase === 'live' ? '' : 'main')
  return el('section', { className: `next ${customer ? 'customer' : ''}` },
    el('p', {}, el('span', { className: 'owner' }, `Next move: ${customer ? 'customer\'s administrator' : 'release team'}. `), s.next.text),
    el('div', { className: 'row' }, main, s.next.also.map((a) => button(a, s))))
}

function draw(s, all) {
  // Redrawing on every poll would drop keyboard focus and text selection.
  const key = JSON.stringify([s, all.map((e) => [e.phase, e.batches_done]), busy, message])
  if (key === drawn || pressed) return
  drawn = key
  const focused = document.activeElement?.tagName === 'BUTTON' ? document.activeElement.textContent : null
  $('environments').replaceChildren(...all.map((e) => el('button', { ariaPressed: String(e.id === env), onclick: () => choose(e.id) },
    e.name, el('small', {}, `${n(e.patients)} patients, ${PHASE[e.phase](e)}`))))
  const [title, lead] = headline(s)
  $('main').replaceChildren(...[el('h1', {}, title), el('p', { className: 'lead' }, lead),
    message && !(s.finding && message.startsWith('Cut-over refused')) ? el('p', { id: 'message', role: 'alert' }, message) : null,
    next(s), strip(s), finding(s), s.phase === 'not_started' ? checks(s) : null, sides(s), log(s),
    s.phase === 'not_started' ? null : checks(s)].filter(Boolean))
  if (focused) [...document.querySelectorAll('button')].find((b) => b.textContent === focused)?.focus()
}

let last = null
async function refresh() {
  const wanted = env
  const [s, all] = await Promise.all([`/api/environments/${wanted}`, '/api/environments'].map(async (path) => {
    const r = await fetch(path, { signal: AbortSignal.timeout(30000) })
    if (!r.ok) throw new Error((await r.json()).message)
    return r.json()
  }))
  if (wanted !== env) return
  // What one visitor was told no longer fits once anybody moves the upgrade on.
  if (!busy && last && last[0].phase !== s.phase) message = ''
  last = [s, all]
  draw(s, all)
}

function choose(id) {
  if (id !== env) location.hash = id
}

addEventListener('hashchange', () => {
  env = location.hash === '#east' ? 'east' : 'north'
  message = ''
  refresh().catch(offline)
})

async function post(path) {
  const asked = env
  let answer = ''
  busy = true
  message = ''
  if (last) draw(...last)
  try {
    const r = await fetch(path, { method: 'POST', signal: AbortSignal.timeout(30000) })
    if (!r.ok) answer = (await r.json()).message
  } catch {
    answer = 'The server did not answer. Try again.'
  }
  await refresh().catch(offline)
  busy = false
  if (answer && asked === env) message = answer
  if (last) draw(...last)
}

const act = (action) => post(`/api/environments/${env}/${action}`)
const offline = () => { 
  message = 'The server did not answer. Trying again.'
  if (last) draw(...last)
  else $('main').replaceChildren(el('p', { id: 'message', role: 'alert' }, message))
}

$('reset').onclick = async ({ target }) => {
  target.disabled = true
  target.textContent = 'Resetting…'
  await post('/api/reset')
  target.disabled = false
  target.textContent = 'Reset sample data'
}

async function poll() {
  if (!busy) await refresh().then(() => { if (message.startsWith('The server')) { message = ''; draw(...last) } }).catch(offline)
  setTimeout(poll, last?.[0].phase === 'running' ? 500 : 4000)
}
poll()
