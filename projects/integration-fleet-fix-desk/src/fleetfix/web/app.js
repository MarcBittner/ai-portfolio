const KEY = 'fleet-fix-log-v1'
const app = document.getElementById('app')
const LAYER = { platform: 'Platform', family: 'Export system', source: 'Source', client: 'Client' }
const num = (n) => n.toLocaleString('en-US')
const some = (n, one, many = one + 's') => `${num(n)} ${n === 1 ? one : many}`

let log = []
try { log = JSON.parse(localStorage.getItem(KEY)) || [] } catch { log = [] }
if (!Array.isArray(log)) log = []
let notice = null
let visit = 0

function save(next) {
  log = next
  try { localStorage.setItem(KEY, JSON.stringify(log)) } catch { /* private mode: the steps last until reload */ }
}

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag)
  for (const [k, v] of Object.entries(props || {})) {
    if (k === 'on') for (const [e, f] of Object.entries(v)) el.addEventListener(e, f)
    else if (v === true) el.setAttribute(k, '')
    else if (v !== false && v != null) el.setAttribute(k, v)
  }
  el.append(...kids.flat(9).filter((x) => x != null && x !== false))
  return el
}

class Refused extends Error {}

async function call(path, body) {
  let res
  try {
    const signal = AbortSignal.timeout(30000)
    res = await fetch('/api/' + path, body === undefined ? { signal } : {
      signal,
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ log, ...body }),
    })
  } catch {
    throw new Refused('The server did not answer. Check the connection and press the button again.')
  }
  const data = await res.json().catch(() => null)
  if (res.ok && data) return data
  if (data?.reset) {
    save([])
    notice = h('div', { class: 'note warn' }, 'Your saved steps no longer fit this version of the demo, so the night starts over.')
    location.hash = '#/'
    show()
  }
  throw new Refused(data?.detail || 'The server could not do that. Press the button again.')
}

function button(label, work, cls = '') {
  const el = h('button', { type: 'button', class: cls, on: { click: async () => {
    if (el.disabled) return
    const problem = el.parentElement.querySelector('.problem')
    problem?.remove()
    el.disabled = true
    el.textContent = 'Working'
    try { await work() } catch (e) {
      if (!(e instanceof Refused)) console.error(e)
      el.after(h('div', { class: 'note bad problem', role: 'alert' }, e instanceof Refused ? e.message : 'Something went wrong on this page. Reload it.'))
    }
    el.disabled = false
    el.textContent = label
  } } }, label)
  return el
}

function table(heads, rows, stack = true) {
  return h('div', { class: 'scroll' }, h('table', { class: stack ? 'stack' : '' },
    h('thead', {}, h('tr', {}, heads.map((x) => h('th', { class: x.n ? 'n' : '' }, x.t ?? x)))),
    h('tbody', {}, rows.map((r) => h('tr', { class: r.best ? 'best' : '' }, r.cells.map((c, i) =>
      h('td', { class: heads[i].n ? 'n' : '', 'data-l': i && (heads[i].t ?? heads[i]) ? (heads[i].t ?? heads[i]) : null }, c)))))))
}

const go = (id) => { location.hash = '#/cause/' + encodeURIComponent(id) }

// ---- last night

async function nightScreen() {
  const n = await call('night', {})
  const open = n.causes.filter((c) => !c.asked)
  const top = open[0]
  const done = !open.length
  return [
    notice,
    h('h1', {}, !n.stopped ? 'All integrations from last night are running'
      : done ? `${some(n.stopped, 'integration')} still stopped, waiting for an answer from the source`
      : n.releases.length ? `${num(n.stopped)} of ${num(n.integrations)} integrations are still stopped, for ${some(n.causes.length, 'reason')}`
        : `${num(n.stopped)} of ${num(n.integrations)} integrations stopped last night, for ${some(n.causes.length, 'reason')}`),
    h('p', {}, 'For the data platform engineer on call. When a source changes its file, all its clients can stop at once. Fix it once, in the right layer of configuration. See which clients the edit would harm before you release it. Then load the waiting files.'),
    top ? h('div', { class: 'row' }, button('Start with the largest reason', async () => go(top.id)),
      h('span', { class: 'soft' }, `${top.where}: ${some(top.stopped, 'integration')} stopped${top.of > 1 ? ` out of ${num(top.of)}` : ''}`)) : null,
    n.releases.map(receipt),
    h('section', {}, h('h2', {}, 'Why they stopped'),
      n.causes.length ? table(['Reason', 'Where', { t: 'Stopped', n: 1 }, { t: 'People in the files', n: 1 }, ''], n.causes.map((c) => ({ cells: [
        [h('strong', {}, c.headline), h('div', { class: 'soft small' }, c.asked ? 'Asked the source, waiting for an answer'
          : [c.unreadable && `${num(c.unreadable)} could not be read`, c.held && `${num(c.held)} read, then held by a safety check`].filter(Boolean).join('. '))],
        [c.where, ' ', h('span', { class: 'tag' }, LAYER[c.layer])],
        c.of > 1 ? `${num(c.stopped)} of ${num(c.of)}` : '1',
        num(c.members),
        button(c.asked ? 'See the message' : c.config ? 'Find the fix' : 'Look at the file', async () => go(c.id), 'second'),
      ] }))) : h('p', {}, 'Nothing is stopped.')),
    h('section', {}, h('h2', {}, `The ${n.sources} sources`),
      h('p', { class: 'soft small' }, `Sample night of ${n.night}. ${some(n.clients, 'client')}. One integration is one client with one source. Sources that share an export system share its settings. ${some(n.overrides, 'integration')} ${n.overrides === 1 ? 'has a setting of its own' : 'have settings of their own'}.`),
      table(['Source', 'Export system', { t: 'Stopped', n: 1 }, 'Share'], n.sources_view.map((s) => ({ cells: [
        s.name, s.system, `${num(s.stopped)} of ${num(s.total)}`,
        h('span', { class: 'bar', title: `${Math.round(100 * s.stopped / s.total)}% stopped` }, bar(s.stopped / s.total)),
      ] })))),
  ]
}

function bar(share) {
  const i = h('i')
  i.style.width = `${100 * share}%`
  return i
}

function receipt(r, k) {
  // Asking a source is a step too, so a release's place in the log is not its place in this list.
  const index = log.map((x, i) => x.type === 'release' ? i : -1).filter((i) => i >= 0)[k]
  const again = h('p', { class: 'small' })
  return h('section', {},
    h('h2', {}, `Released: ${r.where}`),
    h('p', {}, `${some(r.recovered, 'integration')} running again.`,
      r.repaired ? ` ${some(r.repaired, 'integration')} had loaded without an error but with values further from those on file. ${r.repaired === 1 ? 'It was' : 'They were'} loaded again.` : '',
      r.pinned ? ` ${some(r.pinned, 'client')} pinned to the old setting.` : '',
      r.cleared ? ` ${some(r.cleared, 'old override')} removed.` : ''),
    h('p', {}, `${some(r.files, 'file')} loaded, oldest first. ${some(r.written, 'coverage row')} changed.`,
      r.kept_newer ? ` ${some(r.kept_newer, 'row')} left alone, because someone had already loaded a newer file by hand.` : ''),
    h('div', { class: 'row' }, button('Load the same files again', async () => {
      const x = await call('replay', { index })
      again.textContent = `${num(x.already)} of ${num(x.files)} files were recognised as already loaded. ${some(x.written, 'row')} changed.`
    }, 'second')), again)
}

// ---- one cause

const VERDICT = {
  broken: ['Would stop', 'bad'], changed: ['Would load other values', 'bad'], hidden: ['Not reached: own override', 'warn'],
  stopped: ['Still stopped', 'warn'], repaired: ['Loaded wrong, corrected', 'good'], recovered: ['Runs again', 'good'], same: ['Same rows', ''],
}
const ACTION = { pin: 'Pinned to the old setting', clear: 'Old override removed' }

async function causeScreen(id) {
  const c = await call('cause', { cause: id })
  const back = h('p', {}, h('a', { href: '#/' }, 'Back to last night'))
  const head = [back, h('h1', {}, c.headline),
    h('p', {}, h('strong', {}, c.where), `. ${c.of > 1 ? `${num(c.stopped)} of ${num(c.of)} integrations stopped` : 'One integration stopped'}, ${some(c.members, 'person', 'people')} in the files.`)]
  const seen = h('section', {}, h('h2', {}, c.config ? '1. What the files show' : 'What the file shows'), c.samples.map((s) => h('div', { class: 'sample' },
    h('span', { class: 'tag ' + (s.status === 'held' ? 'warn' : 'bad') }, s.status === 'held' ? 'Held by a check' : 'Could not be read'), ' ', s.who,
    h('div', {}, s.message + '.'), s.raw ? h('pre', {}, `line ${s.line}  ${s.raw}`) : null)))
  if (!c.config) return [...head, seen, askPanel(c)]
  if (c.suggestion.evidence) seen.append(evidence(c.suggestion.evidence))
  seen.append(h('p', {}, c.suggestion.why))

  const where = h('section', {})
  const proof = h('div', {})
  let shown = c
  let pick = c.options.find((o) => o.best) || null
  const edit = h('textarea', { rows: 4, id: 'edit', spellcheck: 'false', maxlength: 4000 })
  edit.value = c.patch || ''
  const compared = h('div', {})
  // Results belong to one text of the edit. A change clears them, also those still on their way.
  let turn = 0
  const stale = () => { turn++; proof.replaceChildren() }
  edit.addEventListener('input', () => {
    stale()
    compared.replaceChildren(h('p', { class: 'soft' }, 'The edit has changed. Press Compare the layers to see what it does.'))
  })

  const compare = async (text) => {
    if (!text.trim()) throw new Refused('The edit is empty. Write at least one setting.')
    stale()
    const mine = turn
    const next = await call('cause', { cause: id, patch: text })
    if (mine !== turn) return
    shown = next
    pick = shown.options.find((o) => o.best) || null
    edit.value = shown.patch
    drawWhere()
  }
  const layerSelect = h('select', { id: 'layer', on: { change: stale } })

  function drawWhere() {
    const choices = c.suggestion.choices
    where.replaceChildren(h('h2', {}, '2. Where to write the fix'),
      ...(choices ? [h('p', {}, 'In the US, cover for a partner is often taxed differently from cover for a spouse. That is why this tool does not guess.'),
        table(['Meaning', { t: 'Had this tier in the last accepted file', n: 1 }, ''], choices.map((x) => ({ cells: [h('code', {}, x.tier), num(x.before),
          button(`Use ${x.tier}`, () => compare(x.patch), 'second')] })))] : []),
      h('label', { for: 'edit' }, 'The edit, in YAML. Change it if you like'), edit,
      h('div', { class: 'row' }, button('Compare the layers', () => compare(edit.value), 'second')),
      compared)
    compared.replaceChildren(...(shown.options.length ? layers() : [h('p', { class: 'soft' }, 'The comparison of the layers appears here once there is an edit.')]))
  }

  function layers() {
    const usable = shown.options.filter((o) => o.layer === 'client' || o.target)
    layerSelect.replaceChildren(...usable.map((o) => h('option', { value: o.layer, selected: o === pick }, `${LAYER[o.layer]}: ${o.name}`)))
    return [
      shown.settings.map((s) => [h('h3', { class: 'small' }, `Where ${s.setting} is set today`), table(['Set in', 'Layer', 'Value'], s.rows.map((r) => ({ cells: [r.name, LAYER[r.layer],
        r.value ? h('code', {}, r.value) : h('span', { class: 'soft' }, r.layer === 'platform' ? 'not set' : 'not set, uses the layer above')] })))]),
      h('p', {}, 'The same edit, tried at each layer on the files of last night. A pin keeps one client on the old setting. A removed override lets the fix through. The advice goes to the layer that gets most running, then corrects most wrong loads, then needs the fewest changes. On a tie, the lower layer.'),
      table(['Write it in', { t: 'Edits', n: 1 }, { t: 'Pins', n: 1 }, { t: 'Overrides removed', n: 1 }, { t: 'All changes', n: 1 }, { t: 'Running again', n: 1 }, { t: 'Wrong loads corrected', n: 1 }],
        shown.options.map((o) => ({ best: o.best, cells: [[h('strong', {}, LAYER[o.layer]), o.layer === 'platform' ? ' defaults ' : ` ${o.name} `, o.best ? h('span', { class: 'tag good' }, 'Advised') : null],
          num(o.edits), num(o.pins), num(o.clears), h('strong', {}, num(o.changes)), `${num(o.recovered)} of ${num(c.stopped)}`, num(o.repaired)] }))),
      pick ? null : h('div', { class: 'note warn' }, 'At no layer does this edit get anything running. Change it and compare again.'),
      h('label', { for: 'layer' }, 'Write the edit in'), h('div', { class: 'row' }, layerSelect,
        button('Prove it on every client that inherits it', () => runProof(false))),
    ].flat(3).filter(Boolean)
  }

  const step = (settle) => {
    const o = shown.options.find((x) => x.layer === layerSelect.value)
    return { type: 'release', cause: id, layer: o.layer, target: o.layer === 'client' ? null : o.target, patch: edit.value, settle }
  }

  async function runProof(settle) {
    const item = step(settle)
    const mine = turn
    const p = await call('prove', { step: item })
    if (mine !== turn) return
    proof.replaceChildren(proofPanel(p, item, () => runProof(true)))
    proof.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  drawWhere()
  return [...head, seen, where, proof]
}

function evidence(e) {
  return h('div', {}, h('h3', { class: 'small' }, e.title), table([e.column, { t: 'Can be read', n: 1 }, { t: 'Agrees with the last accepted file', n: 1 }], e.rows.map((r, i) => ({
    best: !i && r.readable === e.total, cells: [h('code', {}, r.option), `${num(r.readable)} of ${num(e.total)}`, `${num(r.agree)} of ${num(e.known)}`] }))))
}

function proofPanel(p, item, settle) {
  const k = p.counts
  const tile = (n, text, cls) => n ? h('div', { class: cls }, h('b', {}, num(n)), text) : null
  const pinnedBad = k.broken + k.changed
  const rows = p.rows.map((r) => ({ cells: [[r.client, h('div', { class: 'soft small' }, r.source)],
    [h('span', { class: 'tag ' + VERDICT[r.verdict][1] }, VERDICT[r.verdict][0]), r.action ? h('div', { class: 'small' }, ACTION[r.action]) : null],
    [r.example ? h('div', {}, `${r.example.member}, ${r.example.field}: on file ${r.example.on_file ?? 'nothing'}, last night ${r.example.now ?? 'nothing'}, with the edit ${r.example.with_edit ?? 'nothing'}`) : null,
      r.problem ? h('div', { class: 'soft small' }, r.problem + '.') : null]] }))
  const list = h('div', {}, table(['Client', 'Result', 'Example'], rows.slice(0, 15)))
  return h('section', {}, h('h2', {}, '3. Proof on last night\'s files'),
    h('p', {}, `The edit was run on the files of ${some(p.in_scope, 'integration')} and compared with what loaded and with the last accepted rows.`),
    h('div', { class: 'counts' }, tile(k.broken, 'loaded last night and would now stop', 'bad'), tile(k.changed, 'would load different values, no closer to those on file', 'bad'),
      tile(k.hidden, 'stay stopped: an old override hides the edit', 'warn'), tile(k.stopped, 'still stopped', 'warn'),
      tile(k.recovered, 'run again', 'good'), tile(k.repaired, 'loaded without an error last night, but the edit brings their values closer to those on file', 'good'),
      tile(k.same, 'give the same rows as before', 'tag-none'), tile(k.untouched, 'have a value of their own, not touched', 'tag-none')),
    p.differs.length ? h('p', { class: 'small' }, `The files to be loaded hold ${num(p.compared)} rows of known people. Against the last accepted rows they change: `, p.differs.map((d) => `${d.field} in ${num(d.count)}`).join(', '), '. Check that you expect this.') : null,
    p.blind.length ? h('div', { class: 'note warn' }, `Not proved for ${some(p.blind.length, 'client')}: their dates read the same in both formats, so the files cannot show which one they send. Ask before their next file: ${p.blind.map((x) => x.split(' / ')[0]).join(', ')}.`) : null,
    p.pinned || p.cleared ? h('div', { class: 'note good' }, `Exceptions written: ${some(p.pinned, 'client')} pinned, ${some(p.cleared, 'old override')} removed.`) : null,
    p.blockers.length ? h('div', { class: 'note bad' }, h('strong', {}, 'This may not be released'), h('ul', {}, p.blockers.map((b) => h('li', {}, b)))) : null,
    h('div', { class: 'row' },
      p.to_settle && !item.settle ? [button('Write the exceptions', settle), h('span', { class: 'soft' }, settleLabel(pinnedBad, k.hidden))] : null,
      p.may_release ? [button('Release and load the files', () => release(item), p.to_settle && !item.settle ? 'second' : ''), h('span', { class: 'soft' }, `for ${some(k.recovered + k.repaired, 'integration')}`)] : null),
    list, rows.length > 15 ? button(`Show all ${num(rows.length)}`, async () => { list.replaceChildren(table(['Client', 'Result', 'Example'], rows)) }, 'second') : null)
}

const settleLabel = (pins, clears) => [pins && `Pin ${some(pins, 'client')}`, clears && `${pins ? 'remove' : 'Remove'} ${some(clears, 'old override')}`].filter(Boolean).join(', ')

async function release(item) {
  await call('step', { step: item })
  save([...log, item])
  location.hash = '#/'
}

function askPanel(c) {
  return h('section', {}, h('h2', {}, 'No setting can fix this'),
    h('p', {}, 'The file itself is in doubt. Loosening the check would let it in, and people could lose cover. The right step is to ask whoever sent it.'),
    h('pre', { class: 'wrap' }, c.letter),
    c.asked ? h('p', {}, 'Marked as asked. This demo sends no mail.') : h('div', { class: 'row' }, button('Mark as asked', () => release({ type: 'ask', cause: c.id })), h('span', { class: 'soft small' }, 'This demo sends no mail.')))
}

// ---- test a file

async function tryScreen() {
  const sources = await call('sources')
  const pick = h('select', { id: 'source' }, sources.map((s) => h('option', { value: s.id }, s.name)))
  const text = h('textarea', { id: 'file', rows: 12, spellcheck: 'false', wrap: 'off' })
  const patch = h('textarea', { id: 'own', rows: 4, spellcheck: 'false', maxlength: 4000, placeholder: 'date_format: DD/MM/YYYY' })
  const out = h('div', {})
  const sample = () => { text.value = sources.find((s) => s.id === pick.value).sample; out.replaceChildren() }
  pick.addEventListener('change', sample)
  sample()
  return [h('h1', {}, 'Test a file against a source'),
    h('p', {}, 'Paste a file or change the sample. It runs through the same code as the nightly run, with the settings of the source and any setting you add. There is no earlier file to compare with here, so only reading and the trailer are checked.'),
    h('section', {}, h('label', { for: 'source' }, 'Source'), pick,
      h('div', { class: 'two' }, h('div', {}, h('label', { for: 'file' }, 'File'), text), h('div', {}, h('label', { for: 'own' }, 'Settings for this client only (YAML, may be empty)'), patch)),
      h('div', { class: 'row' }, button('Run the file', async () => {
        out.replaceChildren()
        out.replaceChildren(tryResult(await call('try', { source: pick.value, patch: patch.value, text: text.value })))
      }))), out]
}

function tryResult(r) {
  const cols = ['member_id', 'plan', 'tier', 'effective_date', 'end_date', 'premium']
  return h('section', {}, h('h2', {}, r.status === 'ok' ? `${some(r.read, 'member')} read, the file may load` : 'The file may not load'),
    r.problem ? h('div', { class: 'note bad' }, h('p', {}, r.problem.message + '.', r.problem.count > 1 ? ` ${num(r.problem.count)} lines have a problem. This is the first.` : ''), r.problem.raw ? h('pre', {}, `line ${r.problem.line}  ${r.problem.raw}`) : null) : null,
    r.rows.length ? table(cols, r.rows.map((x) => ({ cells: cols.map((c) => c === 'premium' ? (x[c] / 100).toFixed(2) : x[c] ?? '') })), false) : null,
    r.read > r.rows.length ? h('p', { class: 'small soft' }, `The first ${r.rows.length} rows are shown.`) : null,
    h('details', {}, h('summary', {}, 'Settings after all layers'), h('pre', {}, r.config)))
}

// ---- frame

const SCREEN = {
  night: { title: 'Last night' },
  cause: { title: 'Find the fix' },
  try: { title: 'Test a file' },
}

async function show() {
  const mine = ++visit
  const hash = location.hash || '#/'
  document.title = `${SCREEN[hash.startsWith('#/cause/') ? 'cause' : hash === '#/try' ? 'try' : 'night'].title}, Integration fleet fix desk`
  let work
  try { work = hash.startsWith('#/cause/') ? causeScreen(decodeURIComponent(hash.slice(8))) : hash === '#/try' ? tryScreen() : nightScreen() } catch { work = nightScreen() }
  for (const a of document.querySelectorAll('nav a')) a.toggleAttribute('aria-current', a.getAttribute('href') === hash)
  try {
    const kids = await work
    if (mine !== visit) return
    app.replaceChildren(...kids.flat(9).filter(Boolean))
    if (hash === '#/') notice = null
  } catch (e) {
    if (mine !== visit) return
    if (!(e instanceof Refused)) console.error(e)
    app.replaceChildren(h('div', { class: 'note bad', role: 'alert' }, e instanceof Refused ? e.message : 'Something went wrong on this page.'), h('div', { class: 'row' }, button('Try again', show), h('a', { href: '#/' }, 'Back to last night')))
  }
  window.scrollTo(0, 0)
}

// Another tab released something: show the same night here, not an older one.
window.addEventListener('storage', (e) => {
  if (e.key !== KEY && e.key !== null) return
  try { log = JSON.parse(e.newValue) || [] } catch { log = [] }
  show()
})
window.addEventListener('hashchange', show)
document.getElementById('reset').addEventListener('click', () => {
  save([])
  notice = h('div', { class: 'note good' }, 'Sample data reset. The night is as it was at the start.')
  if ((location.hash || '#/') === '#/') show()
  else location.hash = '#/'
})
show()
