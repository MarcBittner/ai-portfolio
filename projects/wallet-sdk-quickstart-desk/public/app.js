const $ = (id) => document.getElementById(id)
const el = (tag, text, cls) => {
  const n = document.createElement(tag)
  if (text !== undefined) n.textContent = text
  if (cls) n.className = cls
  return n
}
const row = (cells, tag = 'td') => {
  const tr = el('tr')
  for (const c of cells) {
    const cell = el(tag)
    cell.append(c instanceof Node ? c : String(c))
    tr.append(cell)
  }
  return tr
}
const api = async (url, method = 'GET') => {
  const r = await fetch(url, { method })
  if (!r.ok) throw new Error(`Request failed (${r.status})`)
  return r.json()
}
const pct = (x) => `${Math.round(x * 100)}%`
let options

function show(tab) {
  for (const b of document.querySelectorAll('nav button')) b.classList.toggle('on', b.dataset.tab === tab)
  for (const s of document.querySelectorAll('main section')) s.hidden = s.id !== tab
  if (tab === 'adoption') adoption()
  if (tab === 'feedback') api('/api/feedback').then(feedback)
}

async function runOne() {
  $('matrix').hidden = true
  $('verdict').textContent = 'Running…'
  $('verdict').className = ''
  const r = await api(`/api/run/${$('chain').value}/${$('draft').value}`, 'POST')
  $('verdict').textContent = r.passed
    ? `Passed: all 6 steps ran in ${r.ms} ms.`
    : `Blocked at step ${r.failedAt + 1}, "${r.steps[r.failedAt].step}". Fix for the text: ${r.fix}`
  $('verdict').className = r.passed ? 'pass' : 'fail'
  $('steps').replaceChildren(...r.steps.map((s, i) => {
    const li = el('li', undefined, s.status.replace(' ', '-'))
    li.append(el('strong', `${i + 1}. ${s.step} `), el('span', s.status, s.status === 'passed' ? 'pass' : s.status === 'failed' ? 'fail' : 'skip'), el('pre', s.code))
    if (s.output) li.append(el('div', s.output, 'out'))
    return li
  }))
}

async function runEvery() {
  $('verdict').textContent = 'Running every quickstart on every chain…'
  $('verdict').className = ''
  const all = await api('/api/run-all', 'POST')
  $('steps').replaceChildren()
  $('matrix').replaceChildren(
    row(['Quickstart text', ...options.chains.map((c) => c.label)], 'th'),
    ...all.map((d) => row([d.label, ...d.results.map((x) => el('span', x.failedAt === null ? 'passes' : `fails at step ${x.failedAt + 1}`, x.failedAt === null ? 'pass' : 'fail'))])),
  )
  $('matrix').hidden = false
  const bad = all.flatMap((d) => d.results).filter((x) => x.failedAt !== null).length
  const total = all.length * options.chains.length
  $('verdict').textContent = `${total - bad} of ${total} runs pass. The corrected text is the one safe to publish.`
}

async function adoption() {
  const f = await api(`/api/adoption?platform=${encodeURIComponent($('platform').value)}`)
  const kpi = (label, value, note) => {
    const d = el('div', label)
    d.append(el('b', value), el('span', note))
    return d
  }
  const change = Math.round((f.activation - f.previousActivation) * 100)
  $('kpis').replaceChildren(
    kpi('Reach a first signature', pct(f.activation), `target ${pct(f.target)}, ${change >= 0 ? '+' : ''}${change} points on the 4 weeks before`),
    kpi('Developers who started', f.started, `${f.activated} finished`),
    kpi('Fix first', f.steps[f.worst].step, `${f.steps[f.worst].lost} developers stop here${f.medianMinutes ? `; median ${f.medianMinutes} min to finish` : ''}`),
  )
  $('funnel').replaceChildren(row(['Step', 'Reached', 'Lost', 'Share of starters'], 'th'), ...f.steps.map((s, i) => {
    const bar = el('div', undefined, 'meter')
    bar.style.width = pct(s.share)
    const cell = el('div')
    cell.style.minWidth = '120px'
    cell.append(bar, el('small', pct(s.share)))
    const tr = row([s.step, s.reached, s.lost, cell])
    if (i === f.worst) tr.className = 'worst'
    return tr
  }))
  $('platforms').replaceChildren(row(['Platform', 'Started', 'First signature', '4 weeks before'], 'th'), ...f.platforms.map((p) => row([p.platform, p.started, pct(p.activation), pct(p.previous)])))
}

const NEXT = ['Send to product', 'Mark fix shipped', 'Mark reporters told']

function feedback(items) {
  $('queue').replaceChildren(row(['Report', 'Where', 'Priority', 'Status'], 'th'), ...items.map((i) => {
    const what = el('div')
    what.style.minWidth = '220px'
    what.append(el('strong', `${i.id} `), i.title, el('div', `${i.source}, ${i.reporters} reporters`, 'skip'))
    if (i.draft) {
      const b = el('button', 'Reproduce')
      b.onclick = () => {
        $('draft').value = i.draft
        show('quickstart')
        runOne()
      }
      what.append(b)
    }
    if (i.reply) what.append(el('div', `Reply draft, not sent: ${i.reply}`, 'reply'))
    const status = el('div', i.stageName)
    if (i.stage < 3) {
      const b = el('button', NEXT[i.stage])
      b.onclick = async () => feedback(await api(`/api/feedback/${i.id}/advance`, 'POST'))
      status.append(el('br'), b)
    }
    return row([what, `${i.platform}: ${i.stepName} (${i.lost} lost)`, i.priority, status])
  }))
}

async function init() {
  options = await api('/api/options')
  const fill = (id, list) => $(id).replaceChildren(...list.map(([value, label]) => new Option(label, value)))
  fill('chain', options.chains.map((c) => [c.id, c.label]))
  fill('draft', options.drafts.map((d) => [d.id, d.label]))
  fill('platform', options.platforms.map((p) => [p, p]))
  $('draft').value = 'placeholder'
  for (const b of document.querySelectorAll('nav button')) b.onclick = () => show(b.dataset.tab)
  $('run').onclick = runOne
  $('runall').onclick = runEvery
  $('platform').onchange = adoption
  $('reset').onclick = async () => feedback(await api('/api/reset', 'POST'))
  await runOne()
}

init().catch((e) => {
  $('verdict').textContent = e.message
})
