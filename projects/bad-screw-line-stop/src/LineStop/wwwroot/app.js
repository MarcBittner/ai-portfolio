'use strict';

const $ = (id) => document.getElementById(id);
const button = $('press');
const radios = [...document.querySelectorAll('input[name=choice]')];
let state = null;
let busy = false;

const selected = () => radios.find((r) => r.checked).value;

// getRandomValues also works over plain http, where randomUUID does not.
const newKey = () => [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join('');

function element(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function row(cells, tag = 'td', chosen = -1) {
  const tr = document.createElement('tr');
  cells.forEach((text, i) => {
    const cell = element(i === 0 ? 'th' : tag, String(text), i === chosen ? 'chosen' : '');
    if (i === 0) cell.scope = 'row';
    tr.append(cell);
  });
  return tr;
}

function renderUnit() {
  const { unit, limits } = state;
  $('serial').textContent = unit.serial;
  $('tightness').textContent = unit.tightness.toFixed(1);
  $('turn').textContent = `${unit.turn}°`;
  $('tightness-word').textContent = unit.tightness < limits.tightMin ? '✕ too low' : '';
  $('turn-word').textContent = unit.turn < limits.turnMin ? '✕ too little' : '';
  $('tightness-must').textContent = `must be ${limits.tightMin} to ${limits.tightMax}`;
  $('turn-must').textContent = `must be ${limits.turnMin}° to ${limits.turnMax}°`;
}

function renderStations() {
  const words = { working: '▶ working', closed: '■ closed', waiting: '❚❚ waiting', 'going on': '▶ going on' };
  $('stations').replaceChildren(...state.stations.map((s) => {
    const ours = s.units.includes(state.unit.serial);
    const li = element('li', undefined, `${s.state === 'going on' ? 'going' : s.state}${ours ? ' ours' : ''}`);
    li.append(element('span', `Station ${s.number}`), element('span', s.name, 'station-name'),
      ...s.units.map((u) => element('span', u, 'chip')), element('span', words[s.state], 'state'));
    return li;
  }));
}

function countTable(id, field) {
  const names = state.choiceNames.map((c) => c.name);
  const chosen = state.choiceNames.findIndex((c) => c.id === state.choice) + 1;
  const table = $(id);
  const head = document.createElement('thead');
  head.append(row(['Cause (units)', ...names], 'th', chosen));
  const body = document.createElement('tbody');
  body.append(...state.causes.map((c) => row([`${c.cause} (${c.units})`, ...c.results.map((r) => r[field])], 'td', chosen)));
  body.append(row(['All', ...state.totals.map((t) => t.tally[field])], 'td', chosen));
  if (field === 'needlessStops')
    body.append(row(['Line stood still, hours', ...state.totals.map((t) => t.tally.hoursStill)], 'td', chosen));
  table.replaceChildren(head, body);
}

function renderResult() {
  renderStations();
  $('headline').textContent = state.headline;
  $('sentence').textContent = state.sentence;
  $('truth').textContent = state.truth;
  const t = state.tally;
  $('units').textContent = t.units;
  $('through').textContent = t.badThrough;
  $('needless').textContent = t.needlessStops;
  $('hours').textContent = `${t.hoursStill} h`;
  countTable('table-through', 'badThrough');
  countTable('table-needless', 'needlessStops');
  const o = state.orders;
  $('orders').textContent = o
    ? `The hold was also tried in ${o.orders} different orders of presses by three stations and a supervisor. Units that passed an open hold: ${o.passedAHold}. Lines written twice: ${o.writtenTwice}. Units stuck although released: ${o.stuckAfterRelease}.`
    : '';
  const head = document.createElement('thead');
  head.append(row(['Station', 'Step', 'Who', 'When (UTC)', 'Part lot', 'Reading', 'Rule', 'Note'], 'th'));
  const body = document.createElement('tbody');
  body.append(...state.record.map((l) => row([l.station, l.step, l.who, l.when, l.partLot, l.reading, l.rule, l.note])));
  $('record').replaceChildren(head, body);
}

/** The one button: what it says and where it stands follow from the record and the chosen way. */
function render() {
  const same = state.phase !== 'ready' && selected() === state.choice;
  const stopped = same && state.phase === 'stopped';
  const block = $('button-block');
  const home = stopped ? $('button-in-result') : $('button-home');
  if (block.parentElement !== home) home.append(block);
  button.textContent = stopped ? 'Release as the supervisor' : 'Record this reading';
  button.classList.toggle('supervisor', stopped);
  button.disabled = busy || (same && !stopped);
  let why = '';
  if (stopped) why = 'You are now the supervisor, another person than the worker who recorded the reading. You fit a new screw and read it again.';
  else if (same) why = 'This reading is recorded. Choose another way to start unit 0412 again, or reset the sample data.';
  else if (state.phase !== 'ready') why = 'Pressing again starts unit 0412 over, with this choice.';
  $('why').textContent = why;
  $('result').hidden = !same;
  if (same) renderResult();
}

async function call(path, body) {
  const response = await fetch(path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.message || 'The server did not answer. Try again.');
  return data;
}

async function act(path, body, focus) {
  if (busy) return;
  busy = true;
  button.disabled = true;
  try {
    state = await call(path, body);
    busy = false;
    renderUnit();
    render();
    if (focus && !$('result').hidden) {
      $('result').focus({ preventScroll: true });
      $('result').scrollIntoView({ behavior: 'smooth' });
    }
  } catch (error) {
    busy = false;
    // The line may have changed elsewhere, for example in a second tab: show it as it is now.
    state = await call('/api/state').catch(() => state);
    if (state) render();
    else button.disabled = false;
    $('why').textContent = error.message;
  }
}

$('press-form').addEventListener('submit', (event) => {
  event.preventDefault();
  if (!state) return act('/api/state');
  if (state.phase === 'stopped' && selected() === state.choice) return act('/api/release', { key: newKey() }, true);
  return act('/api/press', { choice: selected(), key: newKey() }, true);
});

radios.forEach((r) => r.addEventListener('change', () => state && render()));

$('reset').addEventListener('click', async () => {
  radios[0].checked = true;
  $('counted').open = false;
  $('record-fold').open = false;
  endTour();
  await act('/api/reset', {});
  window.scrollTo({ top: 0 });
});

const steps = [
  ['unit', 'The bad reading', 'The tool says two things about this screw: how hard it sits and how far it turned. Both are less than they must be.'],
  ['choices', 'The rule to decide', 'Pick what the worker may do next. The page does not say which is right. Each way costs something.'],
  ['button-block', 'One press', 'Record the reading. The line moves or stops. After a stop the same button releases the unit as the supervisor.'],
  ['result', 'What it costs', 'Below the button you see the line, then the same rule on 240 made-up units. Try another way and compare.'],
];
let step = -1;

function endTour() {
  document.querySelectorAll('.touring').forEach((n) => n.classList.remove('touring'));
  $('tour').hidden = true;
  step = -1;
}

function showStep(n) {
  endTour();
  step = n;
  const [id, title, text] = steps[n];
  const target = $(id).hidden ? $('button-block') : $(id);
  target.classList.add('touring');
  $('tour').hidden = false;
  $('tour-count').textContent = `Step ${n + 1} of ${steps.length}`;
  $('tour-title').textContent = title;
  $('tour-text').textContent = text;
  $('tour-next').hidden = n === steps.length - 1;
  target.scrollIntoView({ block: 'nearest' });
  // The card stands at whichever edge is away from what it explains.
  const box = target.getBoundingClientRect();
  $('tour').classList.toggle('top', box.top + box.height / 2 > window.innerHeight / 2);
  $('tour-title').focus({ preventScroll: true });
}

$('tour-start').addEventListener('click', () => showStep(0));
$('tour-next').addEventListener('click', () => showStep(step + 1));
$('tour-close').addEventListener('click', () => { endTour(); $('tour-start').focus(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && step >= 0) { endTour(); $('tour-start').focus(); } });

act('/api/state');
