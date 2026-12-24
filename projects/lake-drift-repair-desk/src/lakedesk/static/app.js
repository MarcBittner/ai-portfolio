'use strict'
const KEY = 'lake-desk-steps'
const $ = id => document.getElementById(id)
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
const KIND = { silent: 'Wrong', loud: 'Fails', unfinished: 'Repair stopped', unseen: 'Column unseen', late: 'Late', none: 'No drift' }
const STATE = { ok: '', missing: 'gone', clash: '', new: '', blank: 'not yet sent' }
const DOES = { rerun: 'Loads the same source files once more. This job adds files, it does not replace them.', change_table: 'Edits only the Terraform definition.', rewrite: 'Writes the files again in the shape of the table, beside the old ones, and adds a landing rule for later runs.', hold: 'Takes the new runs out of the table until the source is fixed.' }
const many = (n, one, more) => `${n} ${n === 1 ? one : more || one + 's'}`

let steps = [], table = 'hospital_beds', data = null, busy = false
let match = {}, found = null, trial = null, last = null, draft = {}

try { steps = JSON.parse(sessionStorage.getItem(KEY) || '[]') } catch { steps = [] }
const keep = () => { try { sessionStorage.setItem(KEY, JSON.stringify(steps)) } catch { /* a full or blocked store only costs the reload */ } }

async function post(path, body) {
  let r
  try {
    r = await fetch('api/' + path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ table, steps, ...body }), signal: AbortSignal.timeout(60000) })
  } catch { throw new Error('The server did not answer. Your steps are kept. Press the button again.') }
  const out = await r.json().catch(() => null)
  if (!r.ok || !out) throw new Error(out?.error || 'The server could not answer. Your steps are kept. Press the button again.')
  return out
}

async function run(job) {
  if (busy) return
  busy = true
  $('alert').hidden = true
  document.body.setAttribute('aria-busy', 'true')
  document.querySelectorAll('button, select').forEach(b => { b.disabled = true })
  try { await job() } catch (e) { $('alert').textContent = e.message; $('alert').hidden = false }
  busy = false
  document.body.removeAttribute('aria-busy')
  draw()
}

const fresh = () => { match = {}; found = null; trial = null; last = null }
const show = id => setTimeout(() => ($(id) || $('case')).scrollIntoView({ behavior: 'smooth' }))
const target = () => $('match') ? 'match' : $('repair') ? 'repair' : 'case'
const open = name => name === table && data ? show(target()) : run(async () => { const old = table; table = name; try { data = await post('view'); fresh() } catch (e) { table = old; throw e } setTimeout(() => $('case').scrollIntoView({ behavior: 'smooth' })) })

const act = (step, after) => run(async () => {
  const r = await post('act', { step: { table, ...step } })
  steps = r.steps; data = r; keep(); trial = null
  if (after) after(r)
})

function result(r, title, cls) {
  let body
  if (r.error) body = `<p class="big err">The query fails</p><p class="err small">${esc(r.error)}</p>`
  else if (!r.rows.length) body = '<p class="big">No rows</p>'
  else {
    const holes = r.rows.some(x => x.some(v => v === null))
    body = `<p class="big">${many(r.rows.length, 'row')}${holes ? ', with empty values' : ''}</p><div class="scroll"><table><tr>${r.columns.map(c => `<th>${esc(c)}</th>`).join('')}</tr>${r.rows.slice(0, 60).map(x => `<tr>${x.map(v => `<td>${v === null ? '<span class="err">empty</span>' : esc(v)}</td>`).join('')}</tr>`).join('')}</table></div>`
  }
  return `<div class="answer ${cls}"><div class="small muted">${esc(title)}</div>${body}</div>`
}

function queue() {
  const q = data.queue, wrong = q.filter(t => ['silent', 'loud', 'unfinished'].includes(t.kind)), late = q.filter(t => t.late)
  const missed = wrong.filter(t => !t.late).length
  const head = wrong.length
    ? `${many(wrong.length, 'table')} ${wrong.length === 1 ? 'gives' : 'give'} wrong answers or none. The monitor ${missed === wrong.length ? 'reports ' + (wrong.length === 1 ? 'it' : 'them') + ' as fine' : 'misses ' + missed}${late.length && missed === wrong.length ? ` and raises its alarm for ${late.map(t => t.name).join(', ')} instead` : ''}.`
    : 'No table is broken by drift.' + (late.length ? ` ${late.map(t => t.name).join(', ')} is only late.` : '')
  const w = wrong.find(t => t.name === table) || wrong[0]
  const next = w ? `<p class="next">${w.name === table ? `Start with <code>${esc(w.name)}</code>: press <strong>Go to the repair</strong>.` : `Next: open <code>${esc(w.name)}</code>.`} <span class="muted">This monitor sees only whether the job ended well and how old the data is.</span></p>` : ''
  $('queue').innerHTML = `<h2>${esc(head)}</h2>${next}<div class="queue">
    <div class="head small muted"><span>Table</span><span>What the monitor says</span><span>What readers get</span><span></span></div>
    ${q.map(t => `<div class="${t.name === table ? 'sel' : ''}"><strong><code>${esc(t.name)}</code></strong>
      <span class="${t.late ? '' : 'muted'}"><span class="lbl muted small">Monitor: </span>${esc(t.monitor)}</span>
      <span><span class="tag t-${t.kind}">${t.held && t.kind === 'late' ? 'Held back' : KIND[t.kind]}</span>${esc(t.text)}</span>
      <button class="${t.name === table ? '' : 'quiet'}" data-open="${esc(t.name)}">${t.name === table ? (['late', 'none'].includes(t.kind) ? 'Shown below' : 'Go to the repair') : 'Open'}</button></div>`).join('')}</div>
    <div class="row"><button class="quiet" id="safe">Run the safe repairs</button><span class="small muted">Runs only what passes every check and just adds a column to a table. The rest waits for a person. Clock of this sample: ${esc(data.now)} UTC.</span></div>
    ${last?.safe ? `<p class="note">${esc(last.safe)}</p>` : ''}`
  document.querySelectorAll('[data-open]').forEach(b => { b.onclick = () => open(b.dataset.open) })
  $('safe').onclick = () => run(async () => {
    const r = await post('safe')
    steps = r.steps; data = r; keep(); trial = null
    last = { safe: r.ran.length ? `Repaired without a person: ${r.ran.join(', ')}. The new column is in the table and no file was rewritten.` : 'Nothing here is safe to repair without a person.' }
  })
}

function matching(d) {
  if (!d.missing.length) return ''
  const names = Object.keys(d.extra)
  return `<div class="panel" id="match"><h3><span class="step">1</span>Which new column carries the old one?</h3>
    ${names.length ? `<p class="muted">Names can mislead. The desk compares each hospital or record with its own earlier values.</p>` : ''}
    ${d.missing.map(m => `<div class="row"><label><code>${esc(m)}</code> is now <select data-match="${esc(m)}"><option value="">not matched</option>${names.map(n => `<option ${match[m] === n ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label></div>`).join('')}
    <div class="row"><button id="suggest">Suggest the match</button></div>
    ${found ? `${Object.entries(found.found).map(([old, f]) => f.candidates.map(c => `<div class="bar"><code>${esc(c.column)}</code><meter min="0" max="${c.of || 1}" value="${c.near}"></meter><span class="small">${c.near} of ${c.of} rows close to the earlier ${esc(old)}</span></div>`).join('')).join('')}
      <p class="note"><strong>${found.source === 'model' ? 'Answer of the language model, checked against the values' : 'Answer of the rules, no language model used'}.</strong> ${esc(found.text)} <span class="muted">${esc(found.note)}</span></p>` : ''}</div>`
}

function option(o, best) {
  const files = DOES[o.option] + (o.option === 'rewrite' ? ` Rewrites ${many(o.files_written, 'file')}.` : ' Rewrites no file.')
  let go = ''
  if (o.passed || o.stopgap) {
    go = `<button class="${best ? '' : 'quiet'}" data-run="${o.option}">${o.passed ? 'Run it' : 'Hold them back for now'}</button>${o.option === 'rewrite' && o.files_written > 1 ? `<button class="quiet" data-stop="${o.files_written}">Run it, but crash halfway</button>` : ''}`
  } else if (o.only_set_aside) go = `<button class="${best ? '' : 'quiet'}" data-run="rewrite" data-aside="1">Run it, keep ${many(o.set_aside, 'row')} apart</button>`
  const bad = o.checks.filter(c => !c.ok).length
  return `<div class="option ${best ? 'best' : ''}"><h3>${esc(o.title)}</h3>
    <div><span class="tag ${bad ? 't-loud' : 't-none'}">${bad ? `${bad} of ${o.checks.length} checks fail` : 'Passes every check'}</span></div><span class="small muted">${files}</span>
    <ul>${o.checks.map(c => `<li class="${c.ok ? '' : 'no'}"><b>${esc(c.label)}</b><span>${esc(c.detail)}</span></li>`).join('')}</ul>
    ${o.set_aside_rows.length ? `<details><summary>Rows that do not fit</summary>${o.set_aside_rows.map(r => `<p class="small"><code>${esc(JSON.stringify(r.row))}</code><br>${esc(r.why)}</p>`).join('')}</details>` : ''}
    <div class="row">${go || '<span class="small muted">Cannot be run: it failed its trial.</span>'}</div></div>`
}

function repairs(d) {
  if (d.journal) {
    const f = d.journal.files, done = f.filter(x => x.state === 'done').length
    return `<div class="panel" id="repair"><h3>The repair crashed in the middle of file ${done + 1} of ${f.length}</h3>
      <p>Readers are untouched: they are switched to the new files only when all ${f.length} are written and counted. The half-written file is still there.</p>
      <ul class="files">${f.map(x => `<li><span class="tag ${{ done: 't-none', started: 't-loud', waiting: 't-late' }[x.state]}">${{ done: 'Written', started: 'Half written', waiting: 'Not started' }[x.state]}</span><code>${esc(x.to)}</code>${x.rows != null ? `<span class="muted small">${many(x.rows, 'row')}</span>` : ''}</li>`).join('')}</ul>
      <div class="row"><button id="resume">Resume the repair</button><span class="small muted">Checks the checksum of each written file and keeps it, then writes the rest.</span></div></div>`
  }
  if (!Object.keys(d.drift.runs).length) return ''
  const n = d.missing.length ? 2 : 1
  let out = `<div class="panel" id="repair"><h3><span class="step">${n}</span>Try every repair on a copy</h3><p class="muted">Each one is really carried out on a copy of this table, then checked. Yours is not touched.</p><button id="try">Try every repair</button>`
  if (trial) {
    const a = trial.advice, best = trial.options.find(o => o.option === a.option)
    const list = best ? [best, ...trial.options.filter(o => o !== best)] : trial.options
    out += `<p id="advice" class="note ${a.option && !a.stopgap ? '' : 'bad'}"><strong>${best ? (a.stopgap ? 'For now: ' : 'Take: ') + esc(best.title.toLowerCase()) + '.' : 'Do not repair this yet.'}</strong> ${esc(a.why)}${a.alone ? ' It only adds a column, so it may run without a person.' : ''}</p><div class="options">${list.map(o => option(o, o === best)).join('')}</div>`
  }
  return out + '</div>'
}

const diffText = t => t.split('\n').map(l => /^\+/.test(l) ? `<span class="add">${esc(l)}</span>` : /^-/.test(l) ? `<span class="del">${esc(l)}</span>` : esc(l)).join('\n')

function drawCase() {
  const d = data.detail, g = d.grid, hit = new Set(d.drift.hit)
  const before = last?.before
  $('case').innerHTML = `<div class="panel"><h2><code>${esc(d.name)}</code> ${esc(d.title)}</h2>
    ${last?.text ? `<p class="note">${esc(last.text)}</p>` : ''}
    ${d.queries.map(q => `<h3>${esc(q.title)}</h3><div class="two">${before ? result(before[q.title], 'Before your last step', '') : ''}${result(q.result, 'What readers get now', hit.has(q.title) ? 'bad' : 'good')}${!before && q.last_good ? result(q.last_good, `What they got up to run ${d.good_run}`, '') : ''}</div><details><summary>The query</summary><pre>${esc(q.sql)}</pre></details>`).join('')}
    <h3>What the files hold, run by run</h3><p class="small muted">Each run is named month-day-hour. The newest is on the right.</p><div class="scroll grid"><table><tr><th>Column</th>${g.runs.map(r => `<th>${esc(r.slice(5))}</th>`).join('')}</tr>
    ${g.columns.map(c => `<tr><td><code>${esc(c.name)}</code> <span class="muted">${esc(c.type || 'not in the table')}</span></td>${c.cells.map(x => `<td class="c"><span class="cell c-${x.state}">${esc(STATE[x.state] || x.type)}</span></td>`).join('')}</tr>`).join('')}</table></div>
    ${d.status.kind === 'late' && !d.status.held ? '<p class="note">The files that did arrive are fine. Running the job again would only read them twice. Call the team that sends this data.</p>' : ''}
    ${d.set_aside.length ? `<details open><summary>${many(d.set_aside.length, 'row')} kept apart for a person</summary>${d.set_aside.slice(0, 20).map(r => `<p class="small"><code>${esc(JSON.stringify(r.row))}</code><br>${esc(r.why)}</p>`).join('')}</details>` : ''}
    ${d.can_undo ? '<div class="row"><button class="quiet" id="undo">Undo the repair</button><span class="small muted">The original files were kept.</span></div>' : ''}</div>
    ${d.journal ? '' : matching(d)}${repairs(d)}
    ${d.diff ? `<div class="panel"><h3>The change to review</h3><p class="muted">${d.rule ? 'The landing rule accepts the old and the new name, so the same change can go to GovCloud before the new release does. No rows move between the two.' : 'The same change fits both accounts.'}</p><pre id="diff">${diffText(d.diff)}</pre><button class="quiet" id="copy">Copy the change</button></div>` : ''}`
  const wide = document.querySelector('.grid'); wide.scrollLeft = wide.scrollWidth // the newest runs matter most
  document.querySelectorAll('[data-match]').forEach(s => { s.onchange = () => { if (s.value) match[s.dataset.match] = s.value; else delete match[s.dataset.match]; trial = null; draw() } })
  on('suggest', () => run(async () => { found = await post('suggest'); match = { ...found.mapping }; trial = null }))
  on('try', () => run(async () => { trial = await post('trials', { mapping: match }); show('advice') }))
  on('resume', () => act({ op: 'resume' }, r => { found = null; last = { before: r.before, text: `Repair finished. Kept ${many(r.result.kept, 'file')} already written, wrote ${r.result.written}. Readers were switched in one step.` }; setTimeout(() => $('case').scrollIntoView({ behavior: 'smooth' })) }))
  on('undo', () => act({ op: 'undo' }, r => { last = { before: r.before, text: 'The repair is undone. Readers are back on the original files.' } }))
  on('copy', async () => { try { await navigator.clipboard.writeText(d.diff); $('copy').textContent = 'Copied' } catch { getSelection().selectAllChildren($('diff')) } })
  const go = (opt, extra, text) => act({ op: 'repair', option: opt, mapping: match, ...extra }, r => { found = null; last = r.detail.journal ? null : { before: r.before, text }; setTimeout(() => $(r.detail.journal ? 'repair' : 'case').scrollIntoView({ behavior: 'smooth' })) })
  document.querySelectorAll('[data-run]').forEach(b => { b.onclick = () => go(b.dataset.run, b.dataset.aside ? { allow_set_aside: true } : {}, b.dataset.run === 'hold' ? 'The new runs are held back. Readers get the last right answers, which are older.' : 'Repair done.') })
  document.querySelectorAll('[data-stop]').forEach(b => { b.onclick = () => go('rewrite', { stop_during: Math.floor(+b.dataset.stop / 2) + 1 }) })
}
const on = (id, f) => { if ($(id)) $(id).onclick = f }

const EXAMPLES = {
  hospital_beds: '{"hospital_id":"H01","region":"Coastal","reported_at":"2027-03-02T18:20:00","beds_available":"4","icu_available":1}\n{"hospital_id":"H02","region":"Coastal","reported_at":"2027-03-02T18:21:00","beds_available":"full","icu_available":0}',
  resource_requests: 'request_id,county,item,quantity\n2147480000,Elm,Cots,12\n2147480001,Alder,Generator,2.5',
  shelter_checkins: '{"shelter_id":"S01","county":"Alder","headcount":120}\n{"shelter_id":"S02","county":"Birch","headcount":64}',
  road_closures: 'road_id,county,closed\nR01,Alder,yes\nR02,Birch,no'
}

function own() {
  const d = data.detail
  $('own').innerHTML = `<div class="panel"><h2>Check your own</h2><div class="two">
    <div><h3>Land a batch in <code>${esc(d.name)}</code></h3><p class="small muted">JSON lines or CSV, up to 2,000 records. It becomes one more run. Types come from the values, as a crawler would guess them.</p>
      <textarea id="batch" rows="9" spellcheck="false" aria-label="Batch">${esc(draft['b' + table] ?? '')}</textarea>
      <div class="row"><button id="land">Land this batch</button><button class="quiet" id="example">Fill in a broken example</button></div></div>
    <div><h3>Edit its Terraform</h3><p class="small muted">Change a type, a column or <code>freshness_hours</code>. The files are compared with it again, and the queries run on it.</p>
      <textarea id="tf" rows="9" spellcheck="false" aria-label="Terraform">${esc(draft['t' + table] ?? d.terraform)}</textarea>
      <div class="row"><button id="apply">Compare with this table</button></div></div></div></div>`
  $('batch').oninput = e => { draft['b' + table] = e.target.value }
  $('tf').oninput = e => { draft['t' + table] = e.target.value }
  const landed = text => r => { fresh(); last = { before: r.before, text }; setTimeout(() => $('case').scrollIntoView({ behavior: 'smooth' })) }
  $('example').onclick = () => { $('batch').value = draft['b' + table] = EXAMPLES[table] }
  $('land').onclick = () => act({ op: 'batch', text: $('batch').value }, landed('Your batch landed as the newest run.'))
  $('apply').onclick = () => { const text = $('tf').value; act({ op: 'terraform', text }, r => { delete draft['t' + table]; landed('Your table definition is in place.')(r) }) }
}

function draw() { if (data) { queue(); drawCase(); own() } $('reset').disabled = false }

$('reset').onclick = () => { steps = []; draft = {}; table = 'hospital_beds'; fresh(); keep(); run(async () => { data = await post('view') }) }
run(async () => {
  try { data = await post('view') } catch (e) {
    if (!steps.length) throw e
    steps = []; keep(); data = await post('view')
    throw new Error('Your earlier steps could not be opened again, so this is the sample from the start.')
  }
})
