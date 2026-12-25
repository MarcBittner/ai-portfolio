const $ = (id) => document.getElementById(id)

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag)
  for (const [k, v] of Object.entries(props)) {
    if (k === 'on') el.addEventListener(tag === 'select' ? 'change' : 'click', v)
    else if (k === 'style') Object.entries(v).forEach(([p, x]) => el.style.setProperty(p, x))
    else if (v !== false && v != null) el.setAttribute(k, v === true ? '' : v)
  }
  el.append(...kids.flat().filter((k) => k != null && k !== false))
  return el
}

const clock = (iso) => iso.slice(11, 16)
const minutes = (iso) => Date.parse(iso + 'Z') / 60000
const human = (name) => (name.charAt(0).toUpperCase() + name.slice(1)).replaceAll('_', ' ').replace(/ report$/, '')
const count = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`

const WAYS = { nothing: 'If nobody acts', red: 'Red tasks cleared', all: 'Everything rerun', plan: 'The plan' }
const VERDICT = {
  failed: ['Failed', 'bad'], not_run: ['Did not run', 'bad'], short: ['Green, too few rows', 'warn'],
  high: ['Green, too many rows', 'warn'], bad_input: ['Green, built on bad input', 'warn'],
  old_input: ['Green, built on old input', 'warn'], sent: ['Sent on bad input', 'warn'],
  running: ['Still running', ''], skipped: ['Skipped', ''], fine: ['Good', 'ok'],
}
const ACTION = {
  rerun: 'Rerun', clear_then_load: "Remove last night's rows, then load", send: 'Send once', wait: 'Wait',
  leave: 'Leave alone', stop: 'Needs a person',
}
const START = { now: '2026-03-18T06:40', workers: 2, set_aside: false, accept: [], ways: ['nothing'] }

let sample = null
let state = { ...START }
let view = 'sample'
let own = null
let turn = 0

async function ask(path, body) {
  let res
  try {
    res = await fetch(path, body && { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
  } catch {
    throw new Error('The desk did not answer. It may be waking up. Try again in a few seconds.')
  }
  const data = await res.json().catch(() => null)
  if (res.ok && data) return data
  throw Object.assign(new Error(data?.error ?? 'The desk could not answer. Try again in a few seconds.'), { where: data?.where })
}

function complain(e) {
  $('problem').hidden = !e
  $('problem').textContent = e ? e.message : ''
  if (e) $('problem').scrollIntoView({ block: 'nearest' })
}

async function guard(work) {
  const mine = ++turn
  document.querySelectorAll('main button, #reset').forEach((b) => (b.disabled = true))
  try {
    const draw = await work()
    if (mine === turn) { complain(null); draw() }
  } catch (e) {
    if (mine === turn) complain(e)
    return e
  } finally {
    if (mine === turn) document.querySelectorAll('main button, #reset').forEach((b) => (b.disabled = false))
  }
}

function remember() {
  try { localStorage.setItem('night', JSON.stringify(state)) } catch { /* private window: the page still works */ }
}

function refresh(change = {}) {
  const next = { ...state, ...change }
  return guard(async () => {
    sample ??= await ask('api/sample')
    const { now, workers, set_aside, accept } = next
    const [plan, ...runs] = await Promise.all([
      ask('api/plan', { runbook: sample.runbook, run: sample.run, rows: sample.rows, now, workers, accept }),
      ...next.ways.map((strategy) => ask('api/run', { strategy, now, workers, set_aside, accept })),
    ])
    return () => { state = next; remember(); drawSample(plan, runs) }
  })
}

function headline(plan) {
  const red = plan.tasks.filter((t) => ['failed', 'not_run'].includes(t.verdict)).length
  const amber = plan.tasks.filter((t) => ['short', 'high', 'bad_input', 'old_input', 'sent'].includes(t.verdict)).length
  const wrong = plan.reports.filter((r) => r.status !== 'fine')
  const out = wrong.filter((r) => minutes(r.refresh_at) <= minutes(plan.now))
  const next = wrong.find((r) => !out.includes(r))
  return h('div', {},
    h('h2', {}, `It is ${clock(plan.now)}. `, h('span', { class: 'r' }, count(red, 'task is', 'tasks are') + ' red'), ', ',
      h('span', { class: 'a' }, `${amber} more ${amber === 1 ? 'is' : 'are'} green and wrong`), '.'),
    h('p', { class: 'soft' }, wrong.length
      ? `${wrong.length} of ${plan.reports.length} reports depend on them.`
        + (out.length ? ` ${count(out.length, 'has', 'have')} already gone out.` : '')
        + (next ? ` The next one refreshes at ${clock(next.refresh_at)}.` : '')
      : 'No report depends on a task that must be redone.'))
}

function pick(label, value, options, on) {
  return h('label', {}, label, h('select', { on: (e) => on(e.target.value) },
    options.map(([v, text]) => h('option', { value: v, selected: String(v) === String(value) }, text))))
}

function cell(run, r) {
  const way = h('span', { class: 'way' }, WAYS[run.strategy])
  if (r.held) {
    return h('div', { class: 'cell wait' }, way, h('span', { class: 'one' }, 'Held'),
      h('small', {}, 'Its data was not finished, so no wrong number goes out.'),
      r.first_wrong && h('small', { class: 'r' }, 'It already went out wrong once.'))
  }
  const when = clock(r.published)
  return h('div', { class: `cell ${r.right ? 'ok' : 'bad'}` }, way, numbers(r.shown, r.expected),
    h('small', { class: r.right ? 'g' : 'r' }, r.right
      ? (r.on_time ? `Right, at ${when}` : `Right, but late: ${when}`)
      : `Wrong, at ${when}`),
    r.first_wrong && r.right && h('small', { class: 'r' }, 'It went out wrong before that.'))
}

function numbers(shown, expected) {
  const list = Object.entries(shown)
  const mark = (k, v) => (expected && expected[k] !== v ? 'off' : '')
  if (list.length === 1) return h('span', { class: `one ${mark(...list[0])}` }, list[0][1])
  return h('dl', {}, list.flatMap(([k, v]) => [h('dt', {}, k), h('dd', { class: mark(k, v) }, v)]))
}

function reportsCard(plan, runs) {
  const has = (w) => state.ways.includes(w)
  const show = (w) => refresh({ ways: ['nothing', 'red', 'all', 'plan'].filter((x) => x === w || has(x)) })
  const button = (w, text, main) => h('button', { class: main ? 'main' : '', on: () => show(w) }, text)
  const info = Object.fromEntries(plan.reports.map((r) => [r.name, r]))
  const failed = runs.find((r) => r.strategy === 'plan')?.steps.find((s) => s.status === 'failed')
  return h('section', { class: 'card' },
    h('h2', {}, 'What each report will show'),
    h('p', { class: 'soft' }, "Try each way out. Every button runs the night's SQL on a fresh copy of last night's warehouse and compares the reports with the source systems."),
    h('div', { class: 'buttons' }, button('plan', 'Run the plan', true), button('red', 'Clear the red tasks'), button('all', 'Rerun everything')),
    failed && h('p', { class: 'problem' }, h('b', {}, `The plan stopped at ${failed.task}. `), failed.error.replace(/\.?$/, '.'),
      ' Everything built on it was held. The rest went on. ',
      state.set_aside ? '' : 'Fix the open cause below, then run the plan again.'),
    h('div', { class: 'reports', style: { '--n': runs.length + 1 } },
      h('div', { class: 'rep names' }, h('span', {}, 'Report'), h('span', { class: 'cell' }, 'Source systems say'),
        runs.map((r) => h('span', { class: 'cell' }, WAYS[r.strategy]))),
      runs[0].reports.map((r, i) => h('div', { class: 'rep' },
        h('div', {}, h('h3', {}, human(r.name)),
          h('small', { class: 'soft' }, `Refreshes ${clock(r.refresh_at)}. ${info[r.name].owner}, ${info[r.name].readers} readers`)),
        h('div', { class: 'cell' }, h('span', { class: 'way' }, 'Source systems say'), numbers(r.expected),
          Object.keys(r.expected).length === 1 && h('small', { class: 'soft' }, Object.keys(r.expected)[0])),
        runs.map((run) => cell(run, run.reports[i])))),
      h('div', { class: 'rep' }, h('div', {}, h('h3', {}, 'Side effects')), h('div', { class: 'cell' }),
        runs.map((r) => h('div', { class: `cell ${r.doubled_rows || r.files_sent > 1 ? 'bad' : ''}` }, h('span', { class: 'way' }, WAYS[r.strategy]),
          h('small', {}, `${r.doubled_rows.toLocaleString('en-US')} rows loaded twice`),
          h('small', {}, `Booking file sent ${r.files_sent === 1 ? 'once' : r.files_sent === 2 ? 'twice' : r.files_sent + ' times'}`))))))
}

function causeCard() {
  const b = sample.bad_line
  const done = state.set_aside
  return h('section', { class: `card cause ${done ? 'done' : ''}` },
    h('div', {}, h('h2', {}, done ? 'The bad line is set aside' : 'One cause is still open'),
      h('p', {}, h('code', {}, `${b.file}, line ${b.line}`), ` has "${b.text}" where the unit cost should be. It belongs to an order line worth ${b.revenue}.`),
      h('p', { class: 'soft' }, done
        ? 'The other lines load. The margin report counts this one under "Lines without cost" until the distributor sends a price.'
        : 'Until this is settled, the cost load fails at the same line each time, whatever is rerun.')),
    h('button', { class: done ? '' : 'main', on: () => refresh({ set_aside: !done }) }, done ? 'Put the line back' : 'Set the line aside'))
}

function planCard(plan, result) {
  const from = minutes(plan.now)
  const due = plan.reports.filter((r) => r.status !== 'fine' && minutes(r.refresh_at) > from)
  const to = Math.max(from + 10, ...plan.steps.map((s) => minutes(s.end)), ...due.map((r) => minutes(r.refresh_at)))
  const at = (iso) => `${(100 * (minutes(iso) - from)) / (to - from)}%`
  const times = [...new Set(due.map((r) => r.refresh_at))]
  const held = new Set((result?.reports ?? []).filter((r) => r.held).map((r) => r.name))
  const done = Object.fromEntries((result?.steps ?? []).map((s) => [s.task, s]))
  return h('section', { class: 'card' },
    h('h2', {}, 'The plan'),
    h('p', { class: 'soft' }, plan.steps.length
      ? `${count(plan.steps.length, 'task')}, ${plan.workers} at a time. Dashed lines are report refreshes. Open a step for the reason and the commands.`
      : 'Nothing can or needs to be rerun now.'),
    plan.given_up.length > 0 && h('p', { class: 'problem' }, h('b', {}, `${plan.given_up.map(human).join(' and ')} cannot make its refresh. `),
      'Its tasks go last, where that lets a report with more readers arrive on time.'),
    plan.steps.length > 0 && h('div', { class: 'axis' }, h('span', { style: { left: '0', transform: 'none' } }, clock(plan.now)),
      times.map((t) => h('span', { style: { left: at(t) }, class: 'a' }, clock(t)))),
    plan.steps.map((s, i) => {
      const d = done[s.task]
      return h('details', { class: 'step' },
        h('summary', {},
          h('div', { class: 'what' }, `${i + 1}. `, h('b', {}, s.task),
            h('div', { class: 'soft' }, `${clock(s.start)} to ${clock(s.end)}. ${ACTION[s.action]}.`),
            d && h('div', { class: d.status === 'ok' ? 'g' : 'r' }, d.status === 'ok'
              ? `Done. ${d.removed ? `${d.removed.toLocaleString('en-US')} rows removed, ` : ''}${d.rows.toLocaleString('en-US')} rows written.`
              : d.status === 'failed' ? 'Failed again.' : d.error)),
          h('div', { class: 'track' }, times.map((t) => h('i', { class: 'due', style: { left: at(t) } })),
            h('i', { class: `job ${d?.status ?? ''}`, style: { left: at(s.start), width: `${(100 * s.minutes) / (to - from)}%` } }))),
        h('div', { class: 'inside' }, h('p', {}, s.why, s.recovery ? ` Runbook: ${s.recovery}` : ''),
          s.commands && h('pre', {}, s.commands),
          d?.sql && h('div', {}, h('p', { class: 'soft' }, 'SQL that ran here:'), h('pre', {}, d.sql))))
    }),
    plan.blocked.length > 0 && h('div', {}, h('h3', { class: 'r' }, 'Needs a person first'),
      h('ul', { class: 'plain' }, plan.blocked.map((b) => h('li', {}, h('code', {}, b.task), ` ${b.why} Owner: ${b.owner || 'nobody named'}.`)))),
    h('h3', { style: { 'margin-top': '14px' } }, 'What to do with each report'),
    h('ul', { class: 'plain' }, plan.reports.map((r) => h('li', {}, h('b', {}, human(r.name)), ' ',
      ...(held.has(r.name) ? [h('span', { class: 'pill bad' }, 'Hold'), ' The run stopped before its data was ready. Hold the refresh and run the plan again once the cause is fixed.'] : [h('span', { class: `pill ${{ fine: 'ok', on_time: 'ok', late: 'bad', out: 'bad', blocked: 'warn' }[r.status]}` },
        { fine: 'Good', on_time: 'On time', late: 'Hold', out: 'Went out wrong', blocked: 'Hold' }[r.status]), ' ', r.advice])))))
}

function tasksCard(plan, accept, onAccept) {
  const bad = (t) => ['fine', 'skipped'].includes(t.verdict)
  const list = [...plan.tasks].sort((a, b) => bad(a) - bad(b))
  return h('section', { class: 'card tasks' }, h('h2', {}, 'Every task, and whether its result can be used'),
    h('div', { class: 'scroll' }, h('table', {},
      h('thead', {}, h('tr', {}, ['Task', 'Scheduler', 'Verdict', 'Why', 'What to do'].map((x) => h('th', {}, x)))),
      h('tbody', {}, list.map((t) => h('tr', {},
        h('td', { class: 'name' }, t.name), h('td', { class: 'soft' }, t.state === 'none' ? 'no state' : t.state),
        h('td', {}, h('span', { class: `pill ${VERDICT[t.verdict][1]}` }, VERDICT[t.verdict][0])),
        h('td', {}, t.why, t.can_accept && h('div', {}, h('button', {
          on: () => onAccept(accept.includes(t.name) ? accept.filter((x) => x !== t.name) : [...accept, t.name]),
        }, accept.includes(t.name) ? 'Judge this count again' : 'This count is right'))),
        h('td', {}, h('b', {}, ACTION[t.action]), h('div', { class: 'soft' }, t.action_why))))))))
}

function noteCard(plan) {
  const button = h('button', {
    on: async () => {
      try { await navigator.clipboard.writeText(plan.note); button.textContent = 'Copied' } catch {
        getSelection().selectAllChildren(pre); button.textContent = 'Selected, press copy'
      }
      setTimeout(() => (button.textContent = 'Copy the note'), 2500)
    },
  }, 'Copy the note')
  const pre = h('pre', { class: 'note' }, plan.note)
  return h('section', { class: 'card' }, h('div', { class: 'head' }, h('div', {}, h('h2', { style: { 'font-size': '17px' } }, 'Handover note'),
    h('p', { class: 'soft' }, 'For the ticket or the team channel, so the recovery does not live in one head.')), button), pre)
}

function drawSample(plan, runs) {
  const open = new Set([...document.querySelectorAll('details.step[open] b')].map((b) => b.textContent))
  $('view').replaceChildren(
    h('div', { class: 'head' }, headline(plan), h('div', { class: 'controls' },
      pick('Time now', state.now, ['06:40', '07:10', '07:40', '08:10'].map((t) => [`2026-03-18T${t}`, t]), (now) => refresh({ now })),
      pick('Tasks at a time', state.workers, [1, 2, 4].map((n) => [n, n]), (n) => refresh({ workers: Number(n) })))),
    reportsCard(plan, runs), causeCard(), planCard(plan, runs.find((r) => r.strategy === 'plan')),
    tasksCard(plan, state.accept, (accept) => refresh({ accept })), noteCard(plan))
  document.querySelectorAll('details.step').forEach((d) => (d.open = open.has(d.querySelector('b').textContent)))
}

function drawOwn() {
  const field = (key, title, hint) => h('label', { 'data-where': key }, h('b', {}, title), h('span', {}, hint),
    h('textarea', { spellcheck: 'false', id: `own-${key}` }))
  const result = h('div', { id: 'own-result' })
  const now = h('input', { type: 'datetime-local', id: 'own-now' })
  const workers = h('input', { type: 'number', min: 1, max: 16, id: 'own-workers' })
  const plan = async (accept) => {
    Object.assign(own, { accept, now: now.value, workers: Number(workers.value) })
    for (const k of ['runbook', 'run', 'rows']) own[k] = $(`own-${k}`).value
    document.querySelectorAll('.own .wrong').forEach((x) => x.classList.remove('wrong'))
    const e = await guard(async () => {
      const p = await ask('api/plan', own)
      return () => result.replaceChildren(h('div', { class: 'head' }, headline(p)), planCard(p), tasksCard(p, own.accept, plan), noteCard(p))
    })
    if (e) {
      result.replaceChildren()
      document.querySelector(`[data-where="${e.where}"]`)?.classList.add('wrong')
    }
  }
  const fill = () => {
    for (const k of ['runbook', 'run', 'rows']) $(`own-${k}`).value = own[k]
    now.value = own.now
    workers.value = own.workers
  }
  const fromSample = () => ({ runbook: sample.runbook, run: sample.run, rows: sample.rows, now: sample.now, workers: 2, accept: [] })
  own ??= fromSample()
  $('view').replaceChildren(h('section', { class: 'card' }, h('h2', {}, 'Plan your own night'),
    h('p', { class: 'soft' }, "Paste your three texts, or change one word in the sample. This view makes the plan and the note. It does not run your SQL and does not connect to anything."),
    h('div', { class: 'own' },
      field('runbook', 'Runbook (YAML)', 'What each task needs, how it writes, who owns it.'),
      field('run', 'Run (JSON)', "Airflow's answer to GET …/dagRuns/{id}/taskInstances."),
      field('rows', 'Row counts (CSV, optional)', 'task,run_date,rows. Four earlier nights are enough to judge.')),
    h('div', { class: 'controls' }, h('label', {}, 'Time now, in the runbook\'s time zone', now), h('label', {}, 'Tasks at a time', workers)),
    h('div', { class: 'buttons' }, h('button', { class: 'main', on: () => plan([]) }, 'Plan this night'),
      h('button', { on: () => { own = fromSample(); fill(); result.replaceChildren(); complain(null) } }, 'Put the sample back'))), result)
  fill()
}

function show(which) {
  view = which
  complain(null)
  for (const v of ['sample', 'own']) {
    if (v === which) $(`tab-${v}`).setAttribute('aria-current', 'page')
    else $(`tab-${v}`).removeAttribute('aria-current')
  }
  if (which === 'sample') return refresh()
  turn++
  if (sample) return drawOwn()
  return guard(async () => { sample = await ask('api/sample'); return drawOwn })
}

$('tab-sample').addEventListener('click', () => { location.hash = '' })
$('tab-own').addEventListener('click', () => { location.hash = 'own' })
addEventListener('hashchange', () => show(location.hash === '#own' ? 'own' : 'sample'))
$('reset').addEventListener('click', () => {
  state = { ...START }
  own = null
  if (view === 'own') drawOwn()
  else refresh()
})

try {
  const kept = JSON.parse(localStorage.getItem('night'))
  // Only take back what the desk still understands, so an old visit cannot break a new version.
  if (kept && Array.isArray(kept.ways) && Array.isArray(kept.accept) && /^2026-03-18T0[678]:[14]0$/.test(kept.now)) state = { ...START, ...kept }
} catch { /* first visit */ }
show(location.hash === '#own' ? 'own' : 'sample')
