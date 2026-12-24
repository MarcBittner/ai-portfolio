'use strict';
const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? e[k] = v : e.setAttribute(k, v);
  e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== ''));
  return e;
};
const date = (s, year = true) => new Date(s + 'T00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', ...year && { year: 'numeric' } });
const many = (n, one, more = one + 's') => `${n} ${n === 1 ? one : more}`;
const days = (a, b) => (Date.parse(b) - Date.parse(a)) / 864e5;
const RULES = { crl_days: 'Life of a CRL, days', certificate_days: 'Life of a certificate, days', spare_days: 'Days to spare before an end date', ca_setup_days: 'Days to set up a new CA', days: 'Days to look ahead' };
const ACCESS = { staffed: 'Somebody is there', tunnel: 'Through the tunnel only', visit: 'A trip is needed' };
const LANES = { nothing: 'Nothing is done', list: 'Renew by end date', plan: 'Follow the plan' };

let input = null, result = null, lane = 'nothing', open = null, dirty = false, busy = false;

const say = (text, kind = '', where = 'notice') => $(where).replaceChildren(...text ? [el('div', { className: 'msg ' + kind }, text)] : []);
const remember = () => { try { localStorage.setItem('darksite', JSON.stringify(input)); } catch { /* private mode: the page works, it only forgets */ } };

async function call(path, body, where = 'notice') {
  if (busy) return null;
  busy = true;
  document.querySelectorAll('button').forEach(b => { b.disabled = true; });
  try {
    const res = await fetch('/api' + path, { method: body ? 'POST' : 'GET', headers: { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(30000) });
    const data = await res.json().catch(() => ({}));
    if (res.ok) return data;
    say(data.error || `The server answered ${res.status}.`, 'err', where);
  } catch {
    say('The server did not answer. What you entered is still here. Press the button again.', 'err', where);
  } finally {
    busy = false;
    document.querySelectorAll('button').forEach(b => { b.disabled = false; });
  }
  return null;
}

async function plan(next, where = 'notice') {
  const r = await call('/plan', next, where);
  if (!r) return false;
  [input, result, dirty] = [next, r, false];
  if (!next.network.gateways.some(g => g.name === open)) open = null;
  say(''); say('', '', 'inputNotice'); $('text').replaceChildren();
  remember();
  draw();
  return true;
}

const STALE = 'You changed the network or the rules. The plan is still from before. Press Plan again.';
const touched = () => { dirty = true; say(STALE, 'stale', 'inputNotice'); };
// An answer about the old input must not be mixed with what was typed since.
const waiting = () => {
  if (dirty) { say(STALE, 'stale'); say(STALE, 'stale', 'inputNotice'); $('again').scrollIntoView({ block: 'center' }); }
  return dirty;
};

function draw() {
  drawVerdict(); drawLanes(); drawChart(); drawOrders(); drawTrips(); drawFindings(); drawInput();
}

const isEdited = () => Object.keys(input.edits).length > 0;
const darkSites = l => Object.entries(l.dark).filter(([, s]) => s.length).map(([site, s]) => ({ site, ...s[0] })).sort((a, b) => a.from < b.from ? -1 : 1);

function drawVerdict() {
  const list = darkSites(result.lanes[lane]), first = list[0], h = $('verdict'), f = result.first;
  h.className = first ? 'no' : 'yes';
  const when = first && (first.from === result.today ? 'is dark today' : `goes dark on ${date(first.from)}`);
  h.textContent = !first ? (lane === 'plan' ? 'No site goes dark.' : `No site goes dark before ${date(result.last)}.`)
    : lane === 'nothing' ? `${first.site} ${when}.`
      : lane === 'list' ? `Renewed by end date, ${many(list.length, 'site')} still ${list.length === 1 ? 'goes' : 'go'} dark.`
        : `${isEdited() ? 'With your changes' : 'Even with the plan'} ${first.site} ${when}.`;
  $('sum').textContent = lane === 'nothing'
    ? first ? `${first.why}. ` + (f.says > first.from ? `Its own certificates run until ${date(f.says)}, and the first end date on a list of gateway certificates is ${date(f.list_day)}. ` : '') + 'Press Follow the plan to see the work it takes.' : 'Every certificate, CA and CRL lasts that long.'
    : lane === 'list' ? (first ? 'The usual way: sort the certificates by end date, renew each one 14 days before, start at the hub. ' + (result.lanes.list.blocked.length ? 'Once a site is dark, the new certificate cannot be sent to it any more.' : 'CRLs are not on that list.') : 'Here the usual list of end dates is enough.')
      : !result.orders.length ? 'There is nothing to do in this time.'
        : first ? `${first.why}. ` + (isEdited() ? 'Press Back to the plan, or choose another day.' : whyDark(first))
          : `${many(result.orders.filter(o => !o.skipped).length, 'work order')} until ${date(result.last)}, ${many(trips(), 'trip')}. Every site is asked to trust a new CA before the hub starts to use it.`.replace(/ Every site.*/, m => result.orders.some(o => o.steps.some(s => s.startsWith('Set up'))) ? m : '');
}
// Why the plan itself cannot keep this site up.
function whyDark({ site, until }) {
  const block = result.lanes.plan.blocked.find(b => b.site === site);
  return block ? `${block.id} cannot be done. ${block.why}` : until ? `The first work there is possible on ${date(result.orders.find(o => o.site === site)?.day || until)}. That is too late.`
    : 'The plan only replaces what runs out. This needs a repair of its own.';
}
const trips = () => result.orders.filter(o => o.access === 'visit' && !o.skipped).length;

function drawLanes() {
  $('lanes').replaceChildren(...Object.entries(LANES).map(([k, name]) => {
    const l = result.lanes[k], n = darkSites(l).length;
    return el('button', { type: 'button', 'aria-pressed': String(lane === k), onclick: () => { lane = k; draw(); } },
      el('b', {}, name), el('span', { className: n ? 'bad' : 'good' }, n ? `${many(n, 'site')} dark, ${many(l.days_dark, 'day')} in all` : 'No site dark'));
  }));
}

function drawChart() {
  const l = result.lanes[lane], total = days(result.today, result.last), at = d => Math.max(0, Math.min(100, days(result.today, d) / total * 100));
  const months = [];
  const m = new Date(result.today + 'T00:00Z');
  for (m.setUTCDate(1), m.setUTCMonth(m.getUTCMonth() + 1); m.toISOString().slice(0, 10) < result.last; m.setUTCMonth(m.getUTCMonth() + 1)) months.push(m.toISOString().slice(0, 10));
  const place = (e, from, to) => { e.style.left = at(from) + '%'; if (to) e.style.width = at(to) - at(from) + '%'; return e; };
  const step = Math.ceil(months.length / 6);
  const row = s => el('div', { className: 'line' },
    el('div', {}, el('b', {}, s.name), el('small', {}, ACCESS[s.access])),
    el('div', { className: 'bar', role: 'img', 'aria-label': `${s.name}: ${l.dark[s.name].map(d => `dark from ${date(d.from)}${d.until ? ' to ' + date(d.until) : ''}`).join(', ') || 'never dark'}` },
      l.dark[s.name].map(d => place(el('i', { title: d.why, className: d.days < 5 ? 'short' : '' }, d.days / total > 0.35 ? `Dark from ${date(d.from, false)}` : ''), d.from, d.until || result.last)),
      l.work.filter(w => w.site === s.name && w.day <= result.last).map(w => place(el('u', { className: w.blocked ? 'x' : '', title: `Work on ${date(w.day)}${w.blocked ? ', cannot be done' : ''}` }), w.day))));
  $('chart').replaceChildren(
    el('div', { className: 'line axis' }, el('div'), el('div', { className: 'bar' }, months.filter((d, i) => i % step === 0 && at(d) < 94).map(d => place(el('span', {}, new Date(d + 'T00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short' })), d)))),
    ...result.sites.map(row),
    el('p', { className: 'key' }, lane === 'nothing' ? 'Green: both tunnels are up. Red: at least one is down.' : 'Green: both tunnels are up. Red: at least one is down. Black line: work at the site. White line: work that cannot be done.'));
  const all = [...Object.entries(l.dark).flatMap(([site, spans]) => spans.map(s => ({ site, ...s }))).sort((a, b) => a.from < b.from ? -1 : 1)
    .map(d => el('li', {}, el('b', {}, d.site), `, ${d.until ? `dark for ${many(d.days, 'day')} from ${date(d.from, false)}` : `dark from ${date(d.from, false)}`}: ${d.why}.`)),
    ...l.blocked.filter(b => lane === 'plan' || l.blocked.findIndex(x => x.site === b.site) === l.blocked.indexOf(b)).map(b => el('li', {}, el('b', {}, `${lane === 'plan' ? b.id : b.site}, work on ${date(b.day, false)}`), ` cannot be done. ${b.why}`))];
  $('reasons').replaceChildren(...all.length ? [el('ul', {}, all)] : []);
}

async function change(id, edit) {
  if (waiting()) { drawOrders(); return; }
  const edits = { ...input.edits };
  if (edit) edits[id] = edit; else delete edits[id];
  lane = 'plan';
  if (await plan({ ...input, edits })) $('verdict').scrollIntoView({ block: 'nearest' });
  else drawOrders();
}

// The browser reports each typed digit as a change. What is typed counts when Enter is pressed or the field is left.
function dayField(o) {
  let typing = false, done = false;
  const commit = e => {
    const day = e.target.value;
    if (done || day === o.day) return;
    done = true;
    if (day) change(o.id, day === o.planned ? null : { day }); else drawOrders();
  };
  return {
    onpointerdown: () => { typing = false; },
    onkeydown: e => { if (e.key === 'Enter') commit(e); else typing = true; },
    onchange: e => { if (!typing) commit(e); },
    onblur: commit,
  };
}

function drawOrders() {
  $('back').hidden = !isEdited();
  $('write').hidden = !result.orders.length;
  const rows = result.orders.map(o => el('tr', { className: o.skipped ? 'off' : '' },
    el('td', {}, el('b', { className: 'nw' }, o.id), o.access === 'visit' ? el('small', {}, `Trip, ask for it by ${date(o.ask_by, false)}`) : null),
    el('td', { 'data-l': 'Day' }, el('input', { type: 'date', value: o.day, min: result.today, disabled: o.skipped, 'aria-label': `Day of ${o.id}`, ...dayField(o) }),
      o.day !== o.planned ? el('small', {}, `The plan says ${date(o.planned, false)}`) : null),
    el('td', { 'data-l': 'Latest safe day' }, o.skipped ? 'left out' : o.blocked ? el('span', { className: 'bad' }, 'cannot be done') : o.latest ? el('span', { className: o.day > o.latest ? 'bad' : '' }, date(o.latest)) : el('span', { className: 'soft' }, 'not worked out for more than 40 orders')),
    el('td', {}, el('ul', { className: 'steps' }, o.steps.map(s => el('li', {}, s)))),
    el('td', {}, el('button', { type: 'button', 'aria-label': (o.skipped ? 'Put back ' : 'Leave out ') + o.id, onclick: () => change(o.id, o.skipped ? null : { skip: true }) }, o.skipped ? 'Put back' : 'Leave out'))));
  document.querySelector('#orders tbody').replaceChildren(...rows.length ? rows : [el('tr', {}, el('td', { colSpan: 5 }, 'Nothing has to be done in this time.'))]);
}

function drawTrips() {
  $('tripsBox').hidden = !result.trips.length;
  document.querySelector('#trips tbody').replaceChildren(...result.trips.map(t => el('tr', {},
    el('td', {}, el('b', {}, t.what)),
    el('td', { className: 'n', 'data-l': 'Trips' }, String(t.trips)),
    el('td', { 'data-l': 'A stolen gateway is refused' }, t.stolen ? `after ${t.stolen} days at the latest` : 'with the next CRL. The site goes dark if it cannot fetch one in time.'),
    el('td', {}, t.use ? el('button', { type: 'button', onclick: () => use(t.use) }, 'Plan with this') : el('span', { className: 'soft' }, 'In use')))));
}

async function use(what) {
  if (waiting()) return;
  const next = structuredClone(input);
  next.edits = {};
  if (what.crl_days) next.settings.crl_days = what.crl_days;
  else next.network.gateways.forEach(g => { if (what.itself.includes(g.name)) g.crl_by = 'itself'; });
  lane = 'plan';
  if (await plan(next)) { say('The plan was made again. Reset sample data takes you back to the start.'); scrollTo({ top: 0 }); }
}

function drawFindings() {
  $('findings').replaceChildren(...result.findings.length ? result.findings.map(f => el('li', {}, el('b', {}, f.gateway), `: ${f.text} `, el('span', { className: 'soft' }, f.do))) : [el('li', {}, 'Nothing found.')]);
}

const gateway = name => input.network.gateways.find(g => g.name === name);

function drawGateways() {
  const rows = [];
  for (const g of result.gateways) {
    const isOpen = open === g.name;
    rows.push(el('tr', {},
      el('td', {}, el('button', { className: 'link', type: 'button', 'aria-expanded': String(isOpen), onclick: () => { if (!waiting()) { open = isOpen ? null : g.name; drawGateways(); } } }, g.name), el('small', {}, `${g.site}, ${g.tunnel} tunnel`)),
      el('td', { 'data-l': 'Certificate says' }, date(g.says)),
      el('td', { 'data-l': 'Works until' }, el('span', { className: g.holds < g.says ? 'bad' : '' }, date(g.holds))),
      el('td', { 'data-l': 'Because of' }, g.why)));
    if (isOpen) rows.push(el('tr', { className: 'detail' }, el('td', { colSpan: 4 }, editor(gateway(g.name)))));
  }
  document.querySelector('#gateways tbody').replaceChildren(...rows);
}

// The fields write into a copy. It becomes the input when the server has accepted it.
let draft = null;
const pick = (options, value, label, set) => {
  const s = el('select', { 'aria-label': label, onchange: e => { set(e.target.value); touched(); } }, Object.entries(options).map(([v, t]) => el('option', { value: v }, t)));
  s.value = value;
  return s;
};

function editor(now) {
  const g = draft.network.gateways.find(x => x.name === now.name);
  const area = (key, label) => el('label', {}, label, el('textarea', { spellcheck: false, value: g[key] ?? '', oninput: e => { g[key] = e.target.value; touched(); } }));
  return el('div', {},
    el('div', { className: 'three' }, area('certificate', 'Certificate (PEM)'), area('trusts', 'CAs it trusts (PEM, one after the other)'), area('crls', 'CRLs loaded now (PEM)')),
    el('div', { className: 'row' },
      pick({ itself: 'Fetches new CRLs itself', hand: 'CRLs are loaded by hand' }, g.crl_by ?? 'itself', 'How CRLs arrive', v => { g.crl_by = v; }),
      pick({ strict: 'Refuses when a CRL is missing or old', off: 'Does not check CRLs' }, g.crl_check ?? 'strict', 'CRL check', v => { g.crl_check = v; }),
      el('button', { className: 'main', type: 'button', onclick: again }, 'Plan again')));
}

function drawInput() {
  draft = structuredClone(input);
  drawGateways();
  document.querySelector('#sites tbody').replaceChildren(...draft.network.sites.map(s => el('tr', {},
    el('td', {}, el('b', {}, s.name), s.name === draft.network.hub ? el('small', {}, 'Hub') : null),
    el('td', {}, pick(ACCESS, s.access, `Access to ${s.name}`, v => { s.access = v; })),
    el('td', { 'data-l': 'Days to arrange a trip' }, el('input', { type: 'number', min: 0, max: 120, value: s.lead_days ?? 0, 'aria-label': `Days to arrange a trip to ${s.name}`, oninput: e => { s.lead_days = Number(e.target.value); touched(); } })))));
  $('rules').replaceChildren(
    el('label', {}, 'Today', el('input', { type: 'date', id: 'today', value: draft.network.today, oninput: e => { draft.network.today = e.target.value; touched(); } })),
    ...Object.entries(RULES).map(([k, name]) => el('label', {}, name, el('input', { type: 'number', id: k, value: draft.settings[k], oninput: e => { draft.settings[k] = Number(e.target.value); touched(); } }))));
}

async function again() {
  const next = structuredClone(draft), had = isEdited();
  next.edits = {};
  if (await plan(next, 'inputNotice')) { say('The plan was made again.' + (had ? ' Your changes to single work orders were dropped.' : '')); scrollTo({ top: 0 }); }
  else $('inputNotice').scrollIntoView({ block: 'center' });
}

function write() {
  if (waiting()) return;
  const text = [`Work orders ${date(result.today)} to ${date(result.last)}`, ...result.orders.filter(o => !o.skipped).map(o => [
    '', `${o.id}  ${date(o.day)}${o.latest ? `  (latest safe day ${date(o.latest)})` : ''}`,
    ...(o.access === 'visit' ? [`  Trip. Ask for it by ${date(o.ask_by)}.`] : []),
    ...(o.blocked ? [`  CANNOT BE DONE: ${o.blocked}`] : []),
    ...o.steps.map((s, i) => `  ${i + 1}. ${s}`)].join('\n')), '',
  ...darkSites(result.lanes.plan).map(d => `WARNING: ${d.site} goes dark on ${date(d.from)}. ${d.why}.`)].join('\n').trim();
  $('text').replaceChildren(el('div', { className: 'msg' }, 'Ready to copy into the change tickets:', el('textarea', { readOnly: true, value: text, 'aria-label': 'Work orders' })));
  $('text').querySelector('textarea').select();
}

$('write').onclick = write;
$('back').onclick = async () => { if (waiting()) return; lane = 'plan'; if (await plan({ ...input, edits: {} })) say('The plan is back as it was made.'); };
$('again').onclick = again;
$('save').onclick = () => {
  const a = el('a', { href: URL.createObjectURL(new Blob([JSON.stringify({ network: draft.network, settings: draft.settings }, null, 2)], { type: 'application/json' })), download: 'network.json' });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  say('Saved as network.json. It is also the format of Open network file.', '', 'inputNotice');
};
$('open').onclick = () => $('file').click();
$('file').onchange = async e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (!f) return;
  let read = null;
  try { read = JSON.parse(await f.text()); } catch { /* answered below */ }
  if (!read?.network) { say('This is not a network file. Press Save network file to see how one looks.', 'err', 'inputNotice'); return; }
  lane = 'nothing';
  if (await plan({ network: read.network, settings: { ...input.settings, ...read.settings }, edits: {} }, 'inputNotice')) { say(`${f.name} was read.`); scrollTo({ top: 0 }); }
};
$('reset').onclick = async () => {
  const s = await call('/sample');
  if (!s) return;
  [lane, open] = ['nothing', null];
  if (await plan(s)) { say('The sample is back as it was.'); scrollTo({ top: 0 }); }
};

(async () => {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem('darksite')); } catch { /* nothing usable was kept */ }
  if (saved?.edits && Object.keys(saved.edits).length) lane = 'plan';
  if (saved?.network && saved.settings && saved.edits && await plan(saved)) return;
  lane = 'nothing';
  const s = await call('/sample');
  if (!s || !await plan(s)) $('verdict').textContent = 'The plan could not be loaded. Reload the page.';
})();
