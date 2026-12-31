const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter((k) => k !== null && k !== undefined));
  return e;
};
const n = (x) => x.toLocaleString('en-US');
const secs = (ms) => (ms === null ? 'none' : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`);
let meta;
let last;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

async function act(path, body) {
  $('#error').hidden = true;
  try {
    show(await api(path, body));
    return true;
  } catch (err) {
    $('#error').textContent = `Not done. ${err.message}`;
    $('#error').hidden = false;
    $('#error').scrollIntoView({ block: 'center' });
    return false;
  }
}

const form = $('#rules');
const PRESETS = {
  today: () => meta.today,
  tight: () => ({ device: { on: true, limit: 8, windowSec: 60 }, range: { on: true, limit: 60, windowSec: 60, count: 'all', stops: 'everyone' }, account: { on: true, limit: 30, windowSec: 60 } }),
  better: () => ({ device: { on: true, limit: 30, windowSec: 60 }, range: { on: true, limit: 20, windowSec: 60, count: 'wrong', stops: 'guests' }, account: { on: true, limit: 20, windowSec: 60 } }),
};

function fill(rules) {
  for (const [name, rule] of Object.entries(rules)) {
    for (const [field, value] of Object.entries(rule)) {
      const input = form.elements[`${name}.${field}`];
      if (input.type === 'checkbox') input.checked = value;
      else input.value = value;
    }
  }
}

function rulesFromForm() {
  const rules = {};
  for (const input of form.elements) {
    if (!input.name) continue;
    const [name, field] = input.name.split('.');
    (rules[name] ??= {})[field] = input.type === 'checkbox' ? input.checked : input.type === 'number' ? Number(input.value) : input.value;
  }
  return rules;
}

const failed = (k) => k.blocked + k.noAnswer;

function tile(label, run, before, get, format = n, lowerIsBetter = true, under = '') {
  const v = get(run);
  let cls = '';
  let was = null;
  if (before) {
    const b = get(before);
    if (b !== v) cls = (v < b) === lowerIsBetter ? 'good' : 'bad';
    was = el('small', {}, `run before: ${format(b)}`);
  }
  return el('div', { className: 'tile' }, label, el('b', { className: cls }, format(v)), under ? el('small', {}, under) : null, was);
}

function chart(title, buckets, series) {
  const max = Math.max(1, ...buckets.map((b) => series.reduce((s, [key]) => s + b[key], 0)));
  const bars = el('div', { className: 'chart' }, ...buckets.map((b) => el('div', {}, ...series.map(([key, cls]) => {
    const part = el('span', { className: cls });
    part.style.height = `${(b[key] / max) * 100}%`;
    return part;
  }))));
  bars.setAttribute('role', 'img');
  bars.setAttribute('aria-label', `${title}: ${series.map(([key, , label]) => `${label} ${n(buckets.reduce((s, b) => s + b[key], 0))}`).join(', ')}`);
  return el('div', {}, el('h3', {}, title), bars, el('div', { className: 'legend' }, ...series.map(([, cls, label]) => el('span', {}, el('i', { className: cls }), label)), el('span', {}, `10-second steps, tallest ${n(max)}`)));
}

function showRuns(runs) {
  const box = $('#result');
  if (!runs.length) return box.replaceChildren(el('p', { className: 'empty' }, 'Nothing has run yet.'));
  const run = runs.at(-1);
  const before = runs.length > 1 ? runs.at(-2) : null;
  const t = (label, get, ...rest) => tile(label, run, before, get, ...rest);
  box.replaceChildren(
    el('h3', {}, `Same traffic, your rules: ${n(run.requests)} checks in three minutes, bots from ${n(run.addresses)} addresses`),
    el('div', { className: 'tiles' },
      t('Bot checks blocked', (r) => r.bot.blocked, n, false, `of ${n(run.bot.sent)}`),
      t('Real balances bots read', (r) => r.cardsReadByBots),
      t('Shoppers wrongly blocked', (r) => r.shopper.blocked, n, true, `of ${n(run.shopper.sent)} checks`),
      t('Shoppers left without an answer', (r) => r.shopper.noAnswer, n, true, 'balance system too busy'),
      t('Store app checks failed', (r) => failed(r.store), n, true, `of ${n(run.store.sent)}`),
      t('Typical answer to people', (r) => r.p50Ms, secs),
      t('Slowest 1 in 20 to people', (r) => r.p95Ms, secs)),
    el('p', {}, `Blocked by rule: device ${n(run.bot.byRule.device)}, card range ${n(run.bot.byRule.range)}, account ${n(run.bot.byRule.account)} bot checks. This server spent ${run.rulesMs} ms deciding all ${n(run.requests)}.`),
    chart('Bot checks', run.buckets, [['botBlocked', 'k2', 'blocked'], ['botPassed', 'k1', 'got through']]),
    chart('Real people', run.buckets, [['peopleFailed', 'k4', 'blocked or no answer'], ['peopleAnswered', 'k3', 'answered']]),
  );
}

function showDeletion(d) {
  $('#del-new').hidden = !d;
  const proof = $('#proof');
  if (d?.closed) {
    proof.setAttribute('href', '/api/proof');
    proof.removeAttribute('aria-disabled');
    proof.textContent = 'Download the proof paper';
  } else {
    proof.removeAttribute('href');
    proof.setAttribute('aria-disabled', 'true');
    proof.textContent = 'Proof paper: ready when every system has proved it';
  }
  const go = $('#del-go');
  go.textContent = !d ? 'Start the request' : d.round === 0 ? 'Ask every system' : d.closed ? 'Closed' : 'Try the open systems again';
  go.disabled = Boolean(d?.closed);
  if (!d) return $('#deletion').replaceChildren();
  $('#deletion').replaceChildren(
    el('p', {}, el('b', { className: d.closed ? 'good' : 'warn' }, d.closed ? `${d.id} is closed: every system has proved it.` : `${d.id} is open after ${d.round} ${d.round === 1 ? 'round' : 'rounds'}.`)),
    el('div', { className: 'cards' }, ...d.systems.map((s) => el('div', { className: s.state === 'proved' ? 'ok' : s.state === 'retry' ? 'no' : 'wait' },
      el('b', {}, `${s.label}: ${s.state === 'proved' ? 'proved' : s.state === 'retry' ? 'still open' : 'not asked'}`),
      el('p', {}, s.holds ? `Holds ${s.holds} ${s.holds === 1 ? 'record that identifies' : 'records that identify'} her.` : 'Holds nothing that identifies her.'),
      el('p', {}, s.note),
      s.tries ? el('p', {}, `Removed ${s.removed}, kept without identity ${s.anonymised}, tries ${s.tries}.`) : null,
      s.keeps ? el('p', { className: 'made' }, `Keeps: ${s.keeps}`) : null))),
  );
}

function showContract(c) {
  if (!c) return $('#contract').replaceChildren();
  $('#contract').replaceChildren(
    el('p', {}, el('b', { className: c.ships ? 'good' : 'bad' }, c.ships ? `"${c.label}" can ship: every app version can read it.` : `Held back: "${c.label}" would break an app that is on phones.`)),
    el('div', { className: 'cards' }, ...c.apps.map((a) => el('div', { className: a.breaks.length ? 'no' : 'ok' },
      el('b', {}, a.label),
      el('p', {}, `${a.share} % of its installs (made up)`),
      ...(a.breaks.length ? a.breaks.map((b) => el('p', {}, `Reads ${b.path} as ${b.want}, would get ${b.got} (product ${b.product}).`)) : [el('p', {}, 'Reads every field it needs.')])))),
    el('h3', {}, 'The stand-in answer that was checked'),
    el('pre', { className: 'code' }, JSON.stringify(c.sample, null, 2)),
  );
}

function show(state) {
  last = state;
  showRuns(state.runs);
  showDeletion(state.deletion);
  showContract(state.contract);
  $('#note').textContent = state.note;
}

async function runWith(rules) {
  if (rules) fill(rules);
  $('#run').disabled = true;
  await act('/api/run', { rules: rulesFromForm() });
  $('#run').disabled = false;
}
const askDeletion = async () => {
  if (!last.deletion) await act('/api/deletion', {});
  if (!last.deletion.closed) await act('/api/deletion/round', {});
};
const ship = () => act('/api/contract', { change: $('#change').value, keepOld: $('#keep').checked });

form.addEventListener('submit', (e) => {
  e.preventDefault();
  runWith();
});
for (const b of document.querySelectorAll('[data-preset]')) b.addEventListener('click', () => fill(PRESETS[b.dataset.preset]()));
$('#del-go').addEventListener('click', () => (last.deletion ? act('/api/deletion/round', {}) : act('/api/deletion', {})));
$('#del-new').addEventListener('click', () => act('/api/deletion', {}));
$('#ship').addEventListener('click', ship);
$('#copy').addEventListener('click', async () => {
  await navigator.clipboard.writeText($('#note').textContent);
  $('#copy').textContent = 'Copied';
  setTimeout(() => ($('#copy').textContent = 'Copy the note'), 2000);
});
$('#reset').addEventListener('click', async () => {
  await act('/api/reset', {});
  fill(meta.today);
  $('#change').selectedIndex = 0;
  $('#keep').checked = false;
  go(0);
});

const TOUR = [
  ['#s-burst', 'See the evening as it is: run it with the rules the app has today.', () => runWith(PRESETS.today())],
  ['#s-burst', 'Someone tightens everything in a hurry. Bots drop, and look who else gets blocked.', () => runWith(PRESETS.tight())],
  ['#s-burst', 'Count wrong card numbers per range and stop only guests. Compare with the run before, then change any number yourself.', () => runWith(PRESETS.better())],
  ['#s-delete', 'Ask every system to delete Dana. The payment vendor stays silent and one copy is left behind.', askDeletion],
  ['#s-delete', 'Try again until every system has proved it, then take the proof paper.', async () => {
    if (!last.deletion) await act('/api/deletion', {});
    for (let i = 0; i < 4 && !last.deletion.closed; i++) await act('/api/deletion/round', {});
  }],
  ['#s-ship', 'Ship a new price format. An old app version cannot read it.', () => {
    $('#change').value = 'price-object';
    $('#keep').checked = false;
    return ship();
  }],
  ['#s-ship', 'Keep the old field as well and check again.', () => {
    $('#change').value = 'price-object';
    $('#keep').checked = true;
    return ship();
  }],
  ['#s-note', 'Read what the client gets, written from your run.', () => {}],
];
let step = 0;
function go(to, scroll = true) {
  step = Math.min(TOUR.length - 1, Math.max(0, to));
  const [section, text] = TOUR[step];
  $('#tour-step').textContent = `Tour ${step + 1} of ${TOUR.length}.`;
  $('#tour-text').textContent = text;
  $('#tour-back').disabled = step === 0;
  $('#tour-next').disabled = step === TOUR.length - 1;
  $('#tour-do').hidden = step === TOUR.length - 1;
  for (const s of document.querySelectorAll('section')) s.classList.toggle('lit', `#${s.id}` === section);
  if (scroll) $(section).scrollIntoView({ block: 'start' });
}
$('#tour-next').addEventListener('click', () => go(step + 1));
$('#tour-back').addEventListener('click', () => go(step - 1));
$('#tour-do').addEventListener('click', async () => {
  $('#tour-do').disabled = true;
  await TOUR[step][2]();
  $('#tour-do').disabled = false;
  const target = { '#s-burst': '#result', '#s-delete': '#deletion', '#s-ship': '#contract', '#s-note': '#note' }[TOUR[step][0]];
  $(target).scrollIntoView({ block: 'start' });
});

meta = await api('/api/start');
$('#system').textContent = `The balance system behind the backend (a stand-in) handles ${meta.balanceSystem.slots} checks at once, ${meta.balanceSystem.serviceMs} ms each. A check that would wait over ${meta.balanceSystem.giveUpMs / 1000} seconds gets no answer. Answer times are computed from that queue.`;
$('#change').replaceChildren(...meta.changes.map((c) => el('option', { value: c.id }, c.label)));
fill(meta.today);
show(meta);
go(0, false);
