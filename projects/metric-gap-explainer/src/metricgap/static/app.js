const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pct = (v, d = 1) => `${v.toFixed(d)}%`;
const points = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(2)}`;
const KEY = 'metric-gap-explainer';

let opening = null;
let view = null;
let state = null;
let built = null;
let turn = 0;

async function call(path, body) {
  let answer;
  try {
    answer = await fetch(path, body && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  } catch {
    throw new Error('The desk did not answer. Check your connection and load the page again.');
  }
  const data = await answer.json().catch(() => null);
  if (!answer.ok || !data) throw new Error(typeof data?.detail === 'string' ? data.detail : 'The desk could not do that. Try again in a moment.');
  return data;
}

const fresh = () => ({ answers: { ...opening.answers }, notices: [], left: 'scorecard', right: 'engagement' });

function keep() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private windows may refuse; the page works without */ }
}

function kept() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    return s && typeof s.answers === 'object' && Array.isArray(s.notices) ? s : null;
  } catch { return null; }
}

/** Sends the visitor's answers and draws the reply, unless a newer click has overtaken it. */
async function refresh() {
  const mine = ++turn;
  document.body.classList.add('busy');
  try {
    const next = await call('/api/desk', state);
    if (mine !== turn) return;
    view = next;
    keep();
    draw();
  } catch (e) {
    if (mine === turn) $('bridge').innerHTML = `<p class="box bad" role="alert">${esc(e.message)}</p>`;
  } finally {
    if (mine === turn) document.body.classList.remove('busy');
  }
}

function draw() {
  drawReports();
  drawPickers();
  $('bridge').innerHTML = bridge(view.bridge);
  drawQuestions();
  drawGoLive();
  drawProject();
}

function drawReports() {
  const d = view.definition;
  const numbers = view.reports.map((r) => pct(r.value));
  $('reports').innerHTML = `<h2 class="big">${d ? `${esc(view.metric)} in ${esc(view.month)} is ${pct(d.value)}`
    : `${esc(view.metric)} in ${esc(view.month)}: ${numbers.slice(0, -1).join(', ')} or ${numbers.at(-1)}?`}</h2>
    <p>${d ? `By the definition you settled. The reports still say ${numbers.join(', ')}.`
      : 'Four reports, one metric, four numbers, and health plans read one of them.'} It means ${esc(view.meaning)}.</p>
    <div class="scroll"><table class="stack"><thead><tr><th>Report</th><th>Who reads it</th><th class="n">Says</th><th>${d ? 'Against the definition' : 'Counting'}</th><th></th></tr></thead><tbody>
    ${view.reports.map((r) => `<tr><td><b>${esc(r.name)}</b></td><td data-l="Read by">${esc(r.readers)}</td><td class="n" data-l="Says"><b>${pct(r.value)}</b></td>
      <td>${r.repeats ? `<span class="tag bad">Counts ${r.repeats} rows twice</span>` : d ? '' : '<span class="tag">Each row once</span>'}
      ${d ? `${r.differs} ${r.differs === 1 ? 'difference' : 'differences'}` : ''}</td>
      <td>${d || r.id !== 'scorecard' ? `<button class="quiet small" data-explain="${r.id}">${d ? 'Explain the gap' : 'Compare with scorecard'}</button>` : ''}</td></tr>`).join('')}
    </tbody></table></div>`;
}

function drawPickers() {
  const options = [...view.reports.map((r) => [r.id, r.name]), ...(view.definition ? [['definition', 'Settled definition']] : [])];
  for (const side of ['left', 'right']) {
    $(side).innerHTML = options.map(([id, name]) => `<option value="${id}" ${state[side] === id ? 'selected' : ''}>${esc(name)}</option>`).join('');
  }
}

/** A horizontal waterfall from zero: two grey totals, and between them what each difference is worth. */
function bridge(b) {
  const most = Math.max(b.start, b.end, ...b.steps.reduce((all, s) => [...all, all.at(-1) + s.points], [b.start])) * 1.04 || 1;
  const at = (v) => `${Math.max(0, (v / most) * 100)}%`;
  const total = (name, v) => `<div class="step total"><div><b>${esc(name)}</b></div>
    <div class="track"><i style="left:0;width:${at(v)}" class="sum" title="${esc(name)}: ${pct(v, 2)}"></i></div><div class="n"><b>${pct(v, 2)}</b></div></div>`;
  let here = b.start;
  const steps = b.steps.map((s) => {
    const from = here;
    here += s.points;
    const words = s.ask ? `<b>${esc(s.ask)}</b><br>${esc(s.from ?? 'A rule of its own, see the SQL')} → ${esc(s.to ?? 'a rule of its own, see the SQL')}` : '<b>A difference nobody has named yet</b>';
    const twice = s.repeats ? `<br><span class="tag bad">${esc(s.repeats.side === 'left' ? b.left : b.right)} counts ${s.repeats.rows} rows twice</span>` : '';
    return `<div class="step"><div>${words}${twice}
      <details ${s.from && s.to ? '' : 'open'}><summary>SQL on both sides</summary><code>${s.from_sql.map(esc).join('<br>')}</code><span class="to">becomes</span><code>${s.to_sql.map(esc).join('<br>')}</code></details></div>
      <div class="track"><i style="left:${at(Math.min(from, here))};width:${at(Math.abs(s.points))}" class="${s.points < 0 ? 'down' : 'up'}" title="${points(s.points)} points"></i></div>
      <div class="n">${points(s.points)}</div></div>`;
  }).join('');
  return `<div class="bridge" role="group" aria-label="From ${esc(b.left)} to ${esc(b.right)}">${total(b.left, b.start)}${steps || '<p class="hint">The two ask for the same thing. Nothing to explain.</p>'}${total(b.right, b.end)}</div>
    ${b.steps.length > 1 ? `<p class="hint">Each mixture of the two queries was run on the data. A share is the average over all orders of switching, so it does not depend on what is looked at first. The shares add up to the gap.</p>` : ''}`;
}

function drawQuestions() {
  const sorted = [...view.questions].sort((a, b) => a.settled_before - b.settled_before);
  $('questions').innerHTML = sorted.map((q) => `<fieldset class="${q.answer ? '' : 'open'}"><legend><b>${esc(q.ask)}</b> ${q.answer ? '' : '<span class="tag wait">Open</span>'}${q.settled_before ? '<span class="tag">Settled earlier</span>' : ''}</legend>
    <p class="hint">${esc(q.why)}</p>
    ${q.options.map((o, _, all) => `<label class="option"><input type="radio" name="${esc(q.key)}" value="${esc(o.answer)}" ${q.answer === o.answer ? 'checked' : ''}>
      <span><b>${esc(o.label)}</b> <span class="value">${pct(o.value)}</span><br><small>Used by: ${o.reports.map(esc).join(', ')}</small>
      ${o.repeats && all.some((x) => !x.repeats) ? `<br><span class="tag bad">Counts ${o.repeats} rows twice</span>` : ''}</span></label>`).join('')}</fieldset>`).join('');
}

function drawGoLive() {
  const d = view.definition;
  const ready = view.gates.every((g) => g.ok);
  $('golive').innerHTML = `<h2>Can the definition go live?</h2>
    <ul class="gates">${view.gates.map((g) => `<li class="${g.ok ? 'ok' : g.text.startsWith('Waits') ? 'waits' : 'no'}"><span aria-hidden="true">${g.ok ? '✓' : g.text.startsWith('Waits') ? '·' : '✗'}</span><div><b>${esc(g.name)}</b><br>${esc(g.text)}</div></li>`).join('')}</ul>
    ${d ? `<h3>What each health plan will see</h3>
    <p class="hint">Before is the scorecard they get today. A plan needs a notice when its number moves by 1 point or more, or falls below the use its contract guarantees.</p>
    <div class="scroll"><table class="stack"><thead><tr><th>Health plan</th><th class="n">Before</th><th class="n">After</th><th class="n">Guaranteed</th><th>Notice</th></tr></thead><tbody>
    ${view.impact.map((p) => `<tr><td><b>${esc(p.name)}</b>${p.falls_below ? '<br><span class="tag bad">Falls below its guarantee</span>' : ''}</td>
      <td class="n" data-l="Before">${pct(p.before)}</td><td class="n" data-l="After">${pct(p.after)}</td><td class="n" data-l="Guaranteed">${pct(p.guaranteed, 0)}</td>
      <td>${p.notice ? `<label class="tick"><input type="checkbox" data-notice="${p.plan}" ${state.notices.includes(p.plan) ? 'checked' : ''}> Notice is ready</label>
        <details><summary>Read the draft</summary><pre>${esc(p.text)}</pre></details>` : 'No notice needed'}</td></tr>`).join('')}</tbody></table></div>
    <details><summary>The definition as SQL</summary><pre>${esc(d.sql)}</pre></details>` : ''}
    <button id="build" ${ready ? '' : 'class="quiet"'}>Build the dbt project</button><div id="build-note" role="status"></div>`;
}

function drawProject() {
  $('project').hidden = !built;
  if (!built) return;
  const file = built.files.find((f) => f.path === built.open) ?? built.files[0];
  $('project').innerHTML = `<h2>The dbt project</h2>
    <p>${built.tests.filter((t) => t.ok).length} of ${built.tests.length} tests pass on the data here: ${built.tests.map((t) => `<span class="tag ${t.ok ? 'good' : 'bad'}">${esc(t.name)}</span>`).join(' ')}</p>
    <p class="hint">The desk ran the tests as SQL in DuckDB. Download the project to run it with dbt on your own tables.</p>
    <div class="row"><button id="download">Download the project</button></div>
    <div class="files"><nav aria-label="Files">${built.files.map((f) => `<button class="file" data-file="${esc(f.path)}" aria-pressed="${f === file}">${esc(f.path)}</button>`).join('')}</nav><pre tabindex="0">${esc(file.text)}</pre></div>`;
}

const pack = () => ({ answers: state.answers, notices: state.notices });

async function build() {
  const note = $('build-note');
  try {
    built = { ...(await call('/api/project', pack())), open: null };
    drawProject();
    $('project').scrollIntoView({ behavior: 'smooth' });
  } catch (e) {
    note.innerHTML = `<p class="box bad"><b>Not yet.</b> ${esc(e.message)}</p>`;
  }
}

async function download() {
  const answer = await fetch('/api/project/download', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(pack()) });
  if (!answer.ok) return;
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await answer.blob());
  link.download = 'benefit_use_dbt.zip';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

async function check() {
  const out = $('check-result');
  if (!view.definition) {
    const open = view.questions.filter((q) => !q.answer).length;
    out.innerHTML = `<p class="box bad">There is no definition to check against yet. ${open} ${open === 1 ? 'question is' : 'questions are'} open above.</p>`;
    return;
  }
  out.innerHTML = '<p class="hint">Running the report.</p>';
  try {
    const r = await call('/api/check', { sql: $('sql').value, answers: state.answers });
    const n = r.bridge.steps.length;
    out.innerHTML = (r.same ? '<p class="box good"><b>Same metric.</b> This report asks for what the definition says.</p>'
      : `<p class="box bad"><b>This report redefines the metric in ${n} ${n === 1 ? 'place' : 'places'}.</b> It says ${pct(r.bridge.end)}, the definition says ${pct(r.bridge.start)}.
        ${r.repeats ? `It also counts ${r.repeats} rows twice. ` : ''}Point it at gold_benefit_use_plan instead.</p>`) + bridge(r.bridge);
  } catch (e) {
    out.innerHTML = `<p class="box bad">${esc(e.message)}</p>`;
  }
}

document.addEventListener('click', (event) => {
  const b = event.target.closest('button');
  if (!b || !view) return;
  if (b.id === 'reset') {
    state = fresh();
    built = null;
    $('sql').value = opening.check_sample;
    $('check-result').innerHTML = '';
    refresh();
  } else if (b.dataset.explain) {
    if (view.definition) Object.assign(state, { left: b.dataset.explain, right: 'definition' });
    else Object.assign(state, { left: 'scorecard', right: b.dataset.explain });
    refresh().then(() => $('bridge').scrollIntoView({ behavior: 'smooth', block: 'nearest' }));
  } else if (b.id === 'build') build();
  else if (b.id === 'download') download();
  else if (b.dataset.file) { built.open = b.dataset.file; drawProject(); }
});

document.addEventListener('change', (event) => {
  const t = event.target;
  if (t.type === 'radio') {
    state.answers[t.name] = t.value;
    state.notices = [];
    built = null;
    $('check-result').innerHTML = '';
    refresh();
  } else if (t.dataset.notice) {
    state.notices = t.checked ? [...state.notices, t.dataset.notice] : state.notices.filter((p) => p !== t.dataset.notice);
    built = null;
    refresh();
  } else if (t.id === 'left' || t.id === 'right') {
    state[t.id] = t.value;
    refresh();
  }
});

$('check-form').addEventListener('submit', (event) => { event.preventDefault(); if (view) check(); });

try {
  opening = await call('/api/desk');
  $('sql').value = opening.check_sample;
  $('tables').textContent = opening.tables.map((t) => `silver.${t}`).join(', ');
  state = kept() ?? fresh();
  view = opening;
  await refresh();
  if (view === opening) { state = fresh(); await refresh(); }
} catch (e) {
  $('reports').innerHTML = `<h2>The reports did not load</h2><p>${esc(e.message)}</p>`;
}
