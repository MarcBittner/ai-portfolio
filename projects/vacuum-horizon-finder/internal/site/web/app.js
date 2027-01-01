'use strict';

const $ = (id) => document.getElementById(id);
const num = (n) => Number(n).toLocaleString('en-US');
const state = { goal: 'space', gen: 0, busy: false, shown: '', own: false };

// Text reaches the page only as text nodes, so a pasted name cannot become markup.
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === 'on') el.addEventListener('click', v);
    else if (k === 'style') Object.assign(el.style, v);
    else if (v !== undefined && v !== null) el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false).map((k) => (k instanceof Node ? k : String(k))));
  return el;
}

async function call(path, data) {
  let res;
  try {
    res = await fetch(path, data ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) } : {});
  } catch {
    throw new Error('The server did not answer. Check your connection and try again.');
  }
  const out = await res.json().catch(() => null);
  if (!res.ok || !out) throw new Error((out && out.error) || 'The server is waking up. Try again in a few seconds.');
  return out;
}

function say(id, text, kind) {
  $(id).textContent = text;
  $(id).className = kind || '';
}

const mb = (b) => (b / 1048576).toFixed(1) + ' MB';
const span = (s) => (s < 90 ? `${s} s` : s < 5400 ? `${Math.round(s / 60)} min` : s < 172800 ? `${Math.round(s / 3600)} h` : `${Math.round(s / 86400)} days`);
const plural = (n, one, many) => `${num(n)} ${n === 1 ? one : many}`;

function headline(r) {
  const n = r.holders.length;
  if (n && r.holders.every((f) => f.brief)) {
    return [`Nothing needs releasing in ${r.database}.`, `Only transactions younger than 60 s hold the cutoff (${num(n)} of them). Wait a minute and take the snapshot again: if the same ones are still there, they are the cause.`];
  }
  if (r.goal === 'freeze') {
    const older = r.oldest.age > r.frozen_age ? ` Database ${r.oldest.name} sets that limit: its oldest ID is ${num(r.oldest.age)} old.` : '';
    const limit = `Postgres stops taking writes after ${num(r.ids_left)} more.${older}`;
    const level = {
      calm: `The server is far from the limit. ${limit}`,
      forced: `Past ${num(r.freeze_max)}, autovacuum is forced to run on every old table. ${limit}`,
      failsafe: `This is an emergency: VACUUM now skips index cleanup to save time. ${limit}`,
      stopped: 'Postgres refuses every transaction that needs an ID.',
    }[r.level];
    return n
      ? [`The oldest transaction ID in ${r.database} is ${num(r.frozen_age)} old, and no VACUUM can bring it below ${num(r.cutoff_age)}.`, `${plural(n, 'holder keeps', 'holders keep')} it there. Release them from the top. ${level}`]
      : [`Nothing stops VACUUM FREEZE from making the IDs in ${r.database} young again.`, `The oldest is ${num(r.frozen_age)} old. ${level}`];
  }
  if (!r.counted) {
    const t = r.tables && r.tables[0];
    const worst = t ? ` Most dead rows: ${t.name}, with ${num(t.dead)}.` : '';
    return n
      ? [`Dead rows from the last ${num(r.cutoff_age)} transactions cannot be removed in ${r.database}.`, `${plural(n, 'holder keeps', 'holders keep')} them. The oldest decides, so start at the top.${worst}`]
      : [`Nothing in this snapshot holds VACUUM back in ${r.database}.`, `If dead rows stay, look at how often autovacuum runs and how fast it may go.${worst}`];
  }
  const order = n === 1 ? 'One holder is left. Release it, then run VACUUM.' : `${n} holders keep them. The oldest one decides, so release them from the top, then run VACUUM.`;
  if (r.stuck && !r.removable) return [`VACUUM runs on orders and cannot remove ${num(r.stuck)} dead rows.`, order];
  if (r.stuck) return [`VACUUM can now remove ${num(r.removable)} dead rows from orders. ${num(r.stuck)} are still stuck.`, n === 1 ? 'Run VACUUM to see it. Then release the last holder.' : `Run VACUUM to see it. ${n} holders keep the rest. Release them from the top.`];
  if (r.removable) return [`VACUUM can now remove all ${num(r.removable)} dead rows from orders.`, 'Run VACUUM to see it.'];
  return n ? ['No dead row is stuck in orders right now.', 'But the next ones will be: a holder is still open.'] : ['Nothing holds VACUUM back on orders.', 'The incident is repaired, by you or by an earlier visitor. Press Reset sample data to bring it back.'];
}

// The line of transaction IDs, drawn to scale from the oldest suspect to now.
function idLine(r) {
  const dated = [...r.holders, ...r.cleared].filter((f) => f.xid > 0);
  if (!dated.length || !r.holders.length) return null;
  const first = Math.min(...dated.map((f) => f.xid));
  const pad = (r.top - first) * 0.05 || 1;
  const pos = (x) => (100 * (x - first + pad)) / (r.top - first + pad);
  const gap = 2900 / Math.max(260, document.querySelector('main').clientWidth - 110);
  const pins = (list, side, label) => {
    const at = list.map((f, i) => ({ f, text: label(i), x: pos(f.xid) })).filter((p) => p.f.xid > 0).sort((p, q) => p.x - q.x);
    at.forEach((p, i) => { if (i) p.x = Math.max(p.x, at[i - 1].x + gap); });
    for (let i = at.length - 1, limit = 100; i >= 0; i--, limit = at[i + 1].x - gap) at[i].x = Math.max(0, Math.min(at[i].x, limit));
    return at.map((p) => h('span', { class: `pin ${side} mark ${side === 'up' ? 'h' : 'c'}`, style: { left: p.x + '%' }, title: `${p.f.name}, transaction ${num(p.f.xid)}` }, p.text));
  };
  const cut = pos(r.cutoff);
  const words = r.goal === 'space' ? ['may go', r.counted ? `${num(r.stuck)} dead rows kept` : 'dead rows kept'] : ['can be frozen', 'IDs that stay old'];
  return h('div', {},
    h('div', { class: 'line', role: 'img', 'aria-label': `Cutoff at transaction ${r.cutoff}, next transaction ${r.top}` },
      h('div', { class: 'track' }, h('div', { class: 'ok', style: { width: cut + '%' } }, cut > 25 ? words[0] : ''), h('div', { class: 'kept', style: { width: 100 - cut + '%' } }, cut < 60 ? words[1] : '')),
      pins(r.holders.slice(0, 25), 'up', (i) => i + 1),
      pins(r.cleared.slice(0, 25), 'down', letter)),
    h('div', { class: 'ends' }, h('span', {}, `older transactions. Cutoff now: ${num(r.cutoff)}`), h('span', {}, `next: ${num(r.top)}`)));
}

const letter = (i) => String.fromCharCode(65 + (i % 26));

function buttons(f, lab, cleared) {
  if (!lab || !f.action) return null;
  const go = (choice) => () => act('api/release', { id: f.id, choice, goal: state.goal });
  const b = (text, choice) => h('button', { type: 'button', on: go(choice), class: cleared ? 'quiet' : null }, text);
  if (f.action === 'settle') return h('div', { class: 'row' }, b('Commit it', 'commit'), b('Roll it back', 'rollback'));
  const word = { end: 'End session', cancel: 'Cancel query', drop: 'Drop slot' }[f.action];
  return h('div', { class: 'row' }, b(cleared ? { end: 'End it anyway', cancel: 'Cancel it anyway', drop: 'Drop it anyway' }[f.action] : word, ''));
}

function gain(r, f, i) {
  if (r.goal === 'freeze') return [h('div', { class: 'big num' }, num(f.next_age)), h('div', { class: 'small' }, f.tied ? 'no change until the next one is gone too' : 'oldest ID after this step')];
  if (!r.counted) return [h('div', { class: 'big num' }, num(f.next_cutoff - f.xid)), h('div', { class: 'small' }, f.tied ? 'no change until the next one is gone too' : 'transactions the cutoff moves')];
  const share = r.stuck ? Math.round((100 * f.sum) / r.stuck) : 0;
  return [
    h('div', { class: 'big num' }, `${num(f.step)} rows`),
    h('div', { class: 'small' }, f.tied ? 'nothing until the next one is gone too' : `${num(f.sum)} of ${num(r.stuck)} so far, ${share}%`),
    i > 0 && h('div', { class: 'small' }, `On its own: ${num(f.alone)}`),
  ];
}

function findings(r, lab) {
  const cap = 25;
  const more = (list) => list.length > cap && h('p', { class: 'small' }, `${num(list.length - cap)} more are not shown.`);
  const head = { space: r.counted ? 'Frees in this order' : 'Gain in this order', freeze: 'Age it allows' }[r.goal];
  const out = [];
  if (r.holders.length) {
    out.push(h('section', {},
      h('h2', {}, 'Release these, from the top'),
      h('div', { class: 'scroll' }, h('table', {},
        h('thead', {}, h('tr', {}, ['', 'Who holds', 'Why', 'What release costs', head, ''].map((t) => h('th', {}, t)))),
        h('tbody', {}, r.holders.slice(0, cap).map((f, i) => h('tr', {},
          h('td', {}, h('span', { class: 'mark h' }, i + 1)),
          h('td', {}, h('b', { class: 'name' }, f.name), h('span', { class: 'small' }, `${f.what}. ${num(f.age)} transactions back`)),
          h('td', { 'data-label': 'Why' }, f.why),
          h('td', { 'data-label': 'What release costs' }, f.cost,
            (f.sql || f.guard) && h('details', {}, h('summary', {}, f.sql ? 'SQL and prevention' : 'Prevention'), f.sql && h('pre', {}, f.sql), f.guard)),
          h('td', { 'data-label': head }, gain(r, f, i)),
          lab && h('td', {}, buttons(f, lab, false))))))),
      more(r.holders)));
  }
  if (r.cleared.length) {
    out.push(h('section', {},
      h('h2', {}, 'Looks guilty, is not'),
      h('p', {}, r.goal === 'space' ? 'Each of these turns up in the usual checks. Ending one moves nothing for this table.' : 'Ending one of these moves nothing for the age of transaction IDs.'),
      h('div', { class: 'scroll' }, h('table', {},
        h('tbody', {}, r.cleared.slice(0, cap).map((f, i) => h('tr', {},
          h('td', {}, h('span', { class: 'mark c' }, letter(i))),
          h('td', {}, h('b', { class: 'name' }, f.name), h('span', { class: 'small' }, f.what, f.open ? `. Open ${span(f.open)}` : '', f.xid ? `. ${num(f.age)} transactions back` : '')),
          h('td', { 'data-label': 'Why not' }, f.why),
          lab && h('td', {}, buttons(f, lab, true))))))),
      more(r.cleared)));
  }
  return out;
}

function vacuumPanel(s) {
  const freeze = state.goal === 'freeze';
  const last = [...s.events].reverse().find((e) => e.run && e.run.goal === state.goal);
  const r = last && last.run;
  const rows = r && [['', 'Predicted', 'Postgres'], ['Cutoff', num(r.predicted_cutoff), num(r.actual_cutoff)],
    freeze ? ['Oldest ID left', num(r.predicted_oldest), num(r.actual_oldest)] : ['Rows removed', num(r.predicted_rows), num(r.actual_rows)]];
  const same = r && r.predicted_cutoff === r.actual_cutoff && (freeze ? r.predicted_oldest === r.actual_oldest : r.predicted_rows === r.actual_rows);
  return h('section', {},
    h('h2', {}, 'Prove it with a real VACUUM'),
    h('div', { class: 'row' },
      h('button', { type: 'button', on: () => act('api/vacuum', { goal: state.goal }) }, freeze ? 'Run VACUUM FREEZE' : 'Run VACUUM'),
      h('button', { type: 'button', class: 'quiet', on: () => act('api/traffic', {}) }, 'Let 2,000 orders change')),
    r && h('p', {}, `Last run at ${new Date(last.at).toLocaleTimeString()}. `, h('b', { class: same ? 'good' : 'bad' }, same ? 'The prediction matches what Postgres printed.' : 'The prediction and Postgres differ.'),
      freeze ? ` Age before ${num(r.age_before)}, after ${num(r.age_after)}.` : ` ${num(r.stuck_rows)} dead rows stayed.`),
    r && h('div', { class: 'compare num' }, rows.flat().map((c, i) => (i < 3 || i % 3 === 0 ? h('b', {}, c) : h('span', {}, c)))),
    r && h('details', {}, h('summary', {}, `What Postgres printed for ${freeze ? 'the shared catalog pg_database' : 'orders'}`), h('pre', {}, r.output)),
    h('p', { class: 'small' }, `The file of orders is ${mb(s.table.bytes)}, with ${mb(s.table.free)} free inside for new rows. VACUUM makes that room. It does not hand the disk back: that takes a rebuild of the table.`));
}

function log(events) {
  const text = (e) => {
    if (!e.run) return e.text;
    return e.run.goal === 'freeze' ? `${e.text}: age ${num(e.run.age_before)} to ${num(e.run.age_after)}.` : `${e.text}: removed ${num(e.run.actual_rows)}, ${num(e.run.stuck_rows)} stayed.`;
  };
  return h('section', {}, h('h2', {}, 'What was done'), h('ol', { class: 'log' }, [...events].reverse().slice(0, 12).map((e) => h('li', { class: e.kind === 'refused' ? 'bad' : null }, `${new Date(e.at).toLocaleTimeString()} `, text(e)))));
}

function report(r, lab) {
  const [title, lead] = headline(r);
  return [
    h('h1', {}, title), h('p', { class: 'lead' }, lead),
    r.warnings.map((w) => h('p', { class: 'bad' }, w)),
    h('section', {}, h('h2', {}, 'Transaction IDs, oldest to newest'), idLine(r) || h('p', {}, 'The cutoff is at the newest transaction.'),
      r.holders.length > 0 && h('p', { class: 'small' }, 'VACUUM may clean the green part, not the red. Numbers mark who holds the cutoff. Letters mark who only looks guilty.')),
    findings(r, lab),
  ];
}

function show(s) {
  state.gen = s.gen;
  for (const b of document.querySelectorAll('[data-goal]')) b.setAttribute('aria-pressed', String(b.dataset.goal === state.goal));
  if (s.phase !== 'ready') {
    state.shown = '';
    $('lab').replaceChildren(h('section', {}, h('h1', {}, s.phase === 'starting' ? 'Starting a Postgres primary and its replica' : 'The two Postgres servers are not running'),
      h('p', {}, s.phase === 'starting' ? 'This takes a few seconds. They are built fresh, with the incident in them.' : 'Press Reset sample data to build them again.')));
    return;
  }
  s.report.counted = true;
  // Redraw only on a change, so that an opened detail or a selected text survives the polling.
  const key = JSON.stringify([state.goal, s.gen, s.events.length, s.report.cutoff, s.report.top, s.report.holders.map((f) => f.id), s.report.cleared.map((f) => f.id), s.table]);
  if (key === state.shown) return;
  state.shown = key;
  const [title, lead, ...rest] = report(s.report, true);
  const order = [title, lead, ...rest.flat(9), vacuumPanel(s), log(s.events)];
  $('lab').replaceChildren(...order.filter(Boolean));
  lock();
}

function lock() {
  for (const b of document.querySelectorAll('main button')) if (!b.closest('#own')) b.disabled = state.busy;
}

async function refresh(quiet) {
  const goal = state.goal;
  try {
    const s = await call('api/state?goal=' + goal);
    if (goal === state.goal) show(s);
    return s.phase;
  } catch (e) {
    if (!quiet) say('message', e.message, 'bad');
    return 'error';
  }
}

async function act(path, data) {
  if (state.busy) return;
  state.busy = true;
  lock();
  say('message', path === 'api/reset' ? 'Building both servers again…' : 'Working on the servers…');
  try {
    const out = await call(path, data);
    say('message', out.done, 'good');
  } catch (e) {
    say('message', e.message, 'bad');
  }
  await refresh(true);
  state.busy = false;
  lock();
}

async function loop() {
  let wait = 5000;
  if (!state.busy && !document.hidden) {
    const phase = await refresh(Boolean(state.shown));
    if (phase === 'starting' || phase === 'error') wait = 1000;
    else if ($('message').textContent.startsWith('The server')) say('message', '');
  }
  setTimeout(loop, wait);
}

async function checkOwn() {
  say('own-message', 'Checking…');
  $('check').disabled = true;
  try {
    const r = await call('api/check', { primary: $('primary').value, replica: $('replica').value.trim(), goal: $('goal').value });
    r.counted = false;
    const nodes = report(r, false).flat(9).filter(Boolean);
    const title = nodes.shift();
    $('own-result').replaceChildren(h('h2', { class: 'big' }, title.textContent), ...nodes);
    say('own-message', '');
    state.own = true;
  } catch (e) {
    $('own-result').replaceChildren();
    say('own-message', e.message, 'bad');
    state.own = false;
  }
  $('check').disabled = false;
}

for (const b of document.querySelectorAll('[data-goal]')) {
  b.addEventListener('click', () => {
    if (state.busy) return;
    state.goal = b.dataset.goal;
    say('message', '');
    refresh();
  });
}
$('reset').addEventListener('click', () => act('api/reset', { gen: state.gen }));
$('check').addEventListener('click', checkOwn);
$('goal').addEventListener('change', () => state.own && checkOwn());
$('example').addEventListener('click', async () => {
  try {
    $('primary').value = JSON.stringify(await call('examples/primary.json'));
    $('replica').value = '';
    checkOwn();
  } catch (e) {
    say('own-message', e.message, 'bad');
  }
});
loop();
