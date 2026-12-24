import { day, stamp, span, lane, laneStart, sweep, lines, esc } from './draw.js';

const $ = (id) => document.getElementById(id);
const ask = $('ask'), point = $('point');
const TAGS = {
  ok: ['Known', ''], future_run: ['Had not arrived', 'bad'], future_revision: ['Corrected later', 'bad'],
  stale: ['Newer one ignored', 'warn'], unproven: ['No proof', 'warn'],
};
let state, last, latest = 0;
const seen = new Map(); // what this visitor saw for the same settings before the lake changed

async function call(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  }).catch(() => { throw new Error('The server cannot be reached. Try again in a few seconds.'); });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error((data.errors ?? [`The server answered ${res.status}. Try again.`]).join('\n'));
  return data;
}

function problem(id, error) {
  $(id).hidden = !error;
  $(id).textContent = error?.message ?? '';
}

async function refresh() {
  state = await call('api/state');
  $('now').textContent = stamp(state.now);
  const open = state.deliveries.filter((d) => d.state !== 'loaded').length;
  $('waiting').textContent = open || '';
  $('lake').textContent = `The lake holds ${state.lake.files} Parquet files, ${(state.lake.bytes / 1e6).toFixed(1)} MB, after ${state.lake.commits} Delta commit${state.lake.commits === 1 ? '' : 's'}.`;
  inbox();
  arrivals();
}

// ---- Check a backtest
const field = (form, name) => form.elements[name].value;

async function backtest() {
  const rule = field(ask, 'rule'), own = rule === 'own';
  $('own').hidden = !own;
  document.querySelectorAll('.gen').forEach((e) => { e.hidden = own; });
  $('delay-box').hidden = rule !== 'fixed_delay';
  problem('problem');
  if (own) {
    if (!$('csv').value) fill();
    return checkOwn();
  }
  await show('api/backtest', {
    station: field(ask, 'station'), decisionHour: +field(ask, 'hour'), hoursAhead: +field(ask, 'ahead'), rule,
    delayMinutes: rule === 'fixed_delay' ? +field(ask, 'delay') : undefined, clock: field(ask, 'clock'), variable: field(ask, 'variable'),
  });
}

const checkOwn = () => show('api/check', { csv: $('csv').value, clock: field(ask, 'clock'), variable: field(ask, 'variable') });

async function show(path, body) {
  const turn = ++latest;
  try {
    const report = await call(path, body);
    if (turn !== latest) return;
    problem('problem');
    last = report;
    const key = JSON.stringify([path, body]), commits = state.lake.commits;
    const old = seen.get(key);
    if (old && old.commits !== commits) old.before = { ...old, before: undefined };
    seen.set(key, { ...old, commits, report });
    render(report, old?.before?.report, field(ask, 'variable') === 'temperature_2m' ? '°C' : 'm/s');
  } catch (e) {
    if (turn === latest) { problem('problem', e); $('report').innerHTML = ''; }
  }
}

const err = (v) => (v == null ? 'none' : v.toFixed(2));

function since(before, now) {
  if (!before) return '';
  const same = before.fingerprint === now.fingerprint;
  const changed = now.rows.filter((r, i) => before.rows[i]?.verdict !== r.verdict || before.rows[i]?.value !== r.value).length;
  return `<p class="since"><b>Since files were loaded:</b> what was known is ${same ? 'unchanged' : 'different'}
    (fingerprint ${before.fingerprint}${same ? ' again' : ` is now ${now.fingerprint}`}).
    ${changed ? `But ${changed} of the rows this rule picks changed: the same backtest now gives another answer.` : 'The rows this rule picks are unchanged too.'}
    ${before.errorAsKnown !== now.errorAsKnown && same ? 'The error moved because station readings were corrected.' : ''}</p>`;
}

function render(r, before, unit) {
  const left = r.notScored ? `${r.notScored} not scored: no reading, stuck sensor or no known run` : 'every row is scored';
  $('report').innerHTML = `
    <div class="verdict ${r.level}">
      <div><strong>${esc(r.headline)}</strong>${esc(r.advice)}
        ${r.skipped ? `<br>${r.skipped} days have no stored run for this hour.` : ''}</div>
      <div class="figures">
        <div><b>${err(r.errorAsTested)}</b>${unit} mean error, as tested</div>
        <div><b>${err(r.errorAsKnown)}</b>${unit} mean error with what was known then</div>
        <div>${r.scored} rows scored, ${left}<br>Fingerprint of what was known: <span class="print">${r.fingerprint}</span></div>
      </div>
    </div>
    ${since(before, r)}
    ${r.delays ? `<div class="scroll">${sweep(r.delays, +field(ask, 'delay'))}</div>` : ''}
    ${r.rows.length ? `<div class="scroll"><table class="cards">
      <thead><tr><th>Decision</th><th>Verdict</th><th>For</th><th>Run used</th><th>Run start to arrival (black line: the decision)</th>
        <th class="num">Value used</th><th class="num">Known then</th><th class="num">Observed</th></tr></thead>
      <tbody>${r.rows.map(row).join('')}</tbody></table></div>
    <div class="key"><span><i style="background:var(--blue)"></i>arrived before the decision</span>
      <span><i style="background:var(--bad)"></i>arrived after it</span><span>Press a row for the evidence.</span></div>
    <p class="quiet">Read ${(r.cost.bytes / 1e3).toFixed(0)} KB in ${r.cost.files} files, of ${(r.cost.lakeBytes / 1e6).toFixed(1)} MB in ${r.cost.lakeFiles}.
      <button type="button" id="download">Download corrected rows</button></p>` : ''}`;
}

function row(r, i, rows) {
  const [name, tone] = TAGS[r.verdict];
  return `<tr class="pick" data-row="${i}"><td><button type="button" aria-expanded="false">${day(r.decision)}</button></td><td><span class="tag ${tone}">${name}</span></td>
    <td data-label="For">${day(r.valid)}</td><td data-label="Run used">${day(r.init)}</td><td class="wide">${lane(r, laneStart(rows))}</td>
    <td class="num" data-label="Value used">${r.value.toFixed(2)}</td><td class="num" data-label="Known then">${r.honest ? r.honest.value.toFixed(2) : 'none'}</td>
    <td class="num" data-label="Observed">${r.observed == null ? 'none' : r.sensorStuck ? '<span class="tag warn">stuck at ' + r.observed.toFixed(1) + '</span>' : r.observed.toFixed(1)}</td></tr>`;
}

function evidence(r) {
  const fix = r.honest && r.verdict !== 'ok'
    ? `<p><b>Use instead:</b> run ${day(r.honest.init)}, version ${r.honest.revision}, ${r.honest.value.toFixed(2)}. Known since ${stamp(r.honest.knownAt)}.</p>` : '';
  return `<p><b>${esc(r.why)}</b> Decision at ${stamp(r.decision)}, forecast hour ${r.lead} of the run.</p>${fix}
    <div class="scroll"><table class="cards"><thead><tr><th>Run</th><th>Version</th><th>Released by source</th><th>Reached our store</th><th>At the decision</th><th></th></tr></thead><tbody>
    ${r.candidates.map((c) => {
      const m = Math.round((new Date(c.knownAt) - new Date(r.decision)) / 6e4);
      return `<tr><td>${day(c.init)}</td><td data-label="Version">${c.revision}</td><td data-label="Released by source">${c.publishedAt ? stamp(c.publishedAt) : 'not given'}</td>
        <td data-label="Reached our store">${stamp(c.receivedAt)}</td>
        <td><span class="tag ${c.inTime ? '' : 'bad'}">${c.inTime ? `in for ${span(-m)}` : `came ${span(m)} later`}</span></td>
        <td>${[(c.used || (c.claimed && !r.candidates.some((x) => x.used))) && 'run used', c.honest && 'newest known then'].filter(Boolean).join(', ')}</td></tr>`;
    }).join('')}</tbody></table></div>`;
}

$('report').addEventListener('click', (e) => {
  if (e.target.id === 'download') return download();
  if (e.target.closest('.why')) return;
  const bar = e.target.closest('[data-delay]');
  if (bar) { ask.elements.delay.value = bar.dataset.delay; return backtest(); }
  const tr = e.target.closest('tr.pick');
  if (!tr) return;
  const open = tr.classList.toggle('open');
  tr.querySelector('button').setAttribute('aria-expanded', open);
  if (open) tr.insertAdjacentHTML('afterend', `<tr><td colspan="8" class="proof"><div class="why">${evidence(last.rows[tr.dataset.row])}</div></td></tr>`);
  else tr.nextElementSibling.remove();
});

const csv = (rows, pick) => ['station,decision_time,valid_time,init_time,value',
  ...rows.map((r) => [r.station, r.decision, r.valid, pick(r).init, pick(r).value].join(','))].join('\n');

function download() {
  const rows = last.rows.filter((r) => r.honest);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv(rows, (r) => r.honest)], { type: 'text/csv' }));
  a.download = 'corrected-rows.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

const fill = () => { if (last) $('csv').value = csv(last.rows, (r) => r); };
$('fill').addEventListener('click', fill);
$('check').addEventListener('click', checkOwn);
ask.addEventListener('submit', (e) => e.preventDefault());
ask.addEventListener('change', (e) => {
  if (e.target.id === 'csv') return;
  if (field(ask, 'rule') === 'own' && e.target.name !== 'rule') return checkOwn();
  backtest();
});

// ---- Deliveries
const STATES = { waiting: ['Waiting', 'idle'], loaded: ['Loaded', ''], held: ['Held', 'warn'] };
const notes = {};

function inbox() {
  $('inbox').innerHTML = state.deliveries.map((d) => {
    const mine = notes[d.id];
    if (mine) mine.state ??= d.state;
    // Another visitor may have reset or loaded this file since; then my message is old news.
    if (mine && mine.state !== d.state) delete notes[d.id];
    const [name, tone] = STATES[d.state], note = notes[d.id]?.text ?? d.message;
    return `<div class="item"><div><b>${esc(d.title)}</b> <span class="tag ${tone}">${name}</span>
      <p class="quiet">${esc(d.what)}</p>${note ? `<p class="note">${esc(note)}</p>` : ''}</div>
      <div class="row">${d.state === 'held' ? `<button type="button" class="primary" data-load="${d.id}" data-kelvin="1">Convert to °C and load</button>` : ''}
      <button type="button" data-load="${d.id}" ${d.state === 'waiting' ? 'class="primary"' : ''}>${d.state === 'waiting' ? 'Load' : 'Send again'}</button></div></div>`;
  }).join('');
}

$('inbox').addEventListener('click', async (e) => {
  const b = e.target.closest('[data-load]');
  if (!b) return;
  b.disabled = true;
  const id = b.dataset.load;
  try {
    notes[id] = { text: (await call(`api/deliveries/${id}/load`, { stopBeforeCommit: $('crash').checked, fromKelvin: !!b.dataset.kelvin })).message };
  } catch (x) {
    notes[id] = { text: x.message };
  }
  $('crash').checked = false;
  await refresh().then(() => problem('inbox-problem'), (x) => { problem('inbox-problem', x); b.disabled = false; });
});

function arrivals() {
  const days = new Map();
  for (const a of state.arrivals) {
    const d = a.init.slice(0, 10);
    if (!days.has(d)) days.set(d, []);
    days.get(d).push(a);
  }
  const cell = (a) => {
    if (!a) return '<td></td>';
    const late = Math.round((new Date(a.receivedAt) - new Date(a.dueAt)) / 6e4);
    const text = { on_time: 'on time', missing: 'missing', due: 'due', late: `${span(late)} late` }[a.status];
    const tone = { on_time: '', missing: 'bad', due: 'idle', late: 'warn' }[a.status];
    return `<td>${tone ? `<span class="tag ${tone}">${text}</span>` : text}</td>`;
  };
  const at = (list, h, half) => list.find((a) => a.init.slice(11, 13) === h && a.half === half);
  const cols = ['00', '06', '12', '18'].flatMap((h) => ['0-18 h', '19-48 h'].map((half) => [h, half]));
  $('arrivals').innerHTML = `<table><thead><tr><th>Day</th>${cols.map(([h, half]) => `<th>${h}Z, ${half}</th>`).join('')}</tr></thead><tbody>
    ${[...days].reverse().map(([d, list]) => `<tr><td>${day(d + 'T00:00Z').slice(0, -4)}</td>${cols.map(([h, half]) => cell(at(list, h, half))).join('')}</tr>`).join('')}</tbody></table>`;
}

// ---- Read one place
async function read(e) {
  e?.preventDefault();
  const q = new URLSearchParams(['lat', 'lon', 'asOf', 'clock', 'variable'].map((k) => [k, field(point, k).trim()]));
  try {
    if (![q.get('lat'), q.get('lon')].every((v) => v !== '' && Number.isFinite(+v))) throw new Error('Latitude and longitude must be numbers.');
    const s = await call('api/point?' + q);
    problem('point-problem');
    const box = $('series'), unit = q.get('variable') === 'temperature_2m' ? '°C' : 'm/s';
    const runs = [...new Set(s.hours.filter((h) => h.known).map((h) => day(h.known.init) + (h.known.revision > 1 ? ` version ${h.known.revision}` : '')))];
    box.innerHTML = `<p><b>In today's archive, ${s.changed} of ${s.hours.length} hours come from another run or version.</b>
      At ${stamp(s.asOf)} the newest forecast came from ${runs.length ? 'run ' + runs.join(' and ') : 'no run'}. The nearest grid cell, number ${s.cell}, is ${s.distanceKm} km away.</p>
      <div class="scroll"><div id="chart"></div></div>
      <p class="quiet">The known line needed ${(s.cost.bytes / 1e3).toFixed(0)} KB: one tile in ${s.cost.files} of ${s.cost.lakeFiles} files. The lake is ${(s.cost.lakeBytes / 1e6).toFixed(1)} MB.</p>
      <details><summary>Show the numbers</summary><div class="scroll"><table><thead><tr><th>Hour</th><th class="num">Known then</th><th>From run</th><th class="num">Archive today</th><th>From run</th><th class="num">Observed</th></tr></thead><tbody>
      ${s.hours.map((h) => `<tr><td>${day(h.valid)}</td><td class="num">${h.known?.value.toFixed(2) ?? 'none'}</td><td>${h.known ? day(h.known.init) : ''}</td>
        <td class="num">${h.archive?.value.toFixed(2) ?? 'none'}</td><td>${h.archive ? day(h.archive.init) : ''}</td><td class="num">${h.observed?.toFixed(1) ?? 'none'}</td></tr>`).join('')}</tbody></table></div></details>`;
    lines($('chart'), s.hours, unit);
  } catch (x) {
    problem('point-problem', x);
    $('series').innerHTML = '';
  }
}
point.addEventListener('submit', read);
point.elements.station.addEventListener('change', () => { place(); read(); });
const place = () => {
  const s = state.stations.find((x) => x.id === field(point, 'station'));
  point.elements.lat.value = s.lat;
  point.elements.lon.value = s.lon;
};

// ---- Frame
const LOADERS = { backtest, deliveries: refresh, place: read };
// The open screen is in the address, so back and reload return to it.
const screen = () => (LOADERS[location.hash.slice(2)] ? location.hash.slice(2) : 'backtest');
async function open() {
  const name = screen();
  document.querySelectorAll('[data-tab]').forEach((t) => {
    t.setAttribute('aria-selected', t.dataset.tab === name);
    $(t.dataset.tab).hidden = t.dataset.tab !== name;
  });
  try {
    await refresh();
    problem('inbox-problem');
    if (name !== 'deliveries') await LOADERS[name]();
  } catch (e) { problem(PROBLEMS[name], e); }
}
const PROBLEMS = { backtest: 'problem', deliveries: 'inbox-problem', place: 'point-problem' };
document.querySelector('nav').addEventListener('click', (e) => {
  const b = e.target.closest('[data-tab]');
  if (b && b.dataset.tab !== screen()) location.hash = '/' + b.dataset.tab;
});
window.addEventListener('hashchange', open);

$('reset').addEventListener('click', async () => {
  const button = $('reset');
  button.disabled = true;
  try { await call('api/reset', {}); }
  catch (e) { return problem(PROBLEMS[screen()], e); }
  finally { button.disabled = false; }
  seen.clear();
  last = undefined;
  Object.keys(notes).forEach((k) => delete notes[k]);
  ask.reset();
  point.reset();
  $('csv').value = '';
  place();
  await open();
  if (screen() !== 'backtest') await backtest();
});

const options = (select, list) => { select.innerHTML = list.map(([v, t, on]) => `<option value="${v}" ${on ? 'selected' : ''}>${esc(t)}</option>`).join(''); };
async function start() {
  await refresh();
  const stations = state.stations.map((s) => [s.id, s.name]);
  options(ask.elements.station, stations);
  options(point.elements.station, stations);
  options(ask.elements.hour, Array.from({ length: 24 }, (_, h) => [h, `${String(h).padStart(2, '0')}:00 UTC`, h === 9]));
  options(ask.elements.ahead, [1, 3, 6, 9, 12, 18, 24, 30].map((h) => [h, `${h} h`, h === 24]));
  options(ask.elements.delay, Array.from({ length: 25 }, (_, i) => [i * 30, span(i * 30), i === 8]));
  place();
  if (screen() !== 'backtest') await backtest();
  await open();
}
start().catch((e) => problem('problem', e));
