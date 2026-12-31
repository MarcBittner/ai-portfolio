const $ = id => document.getElementById(id);
const money = c => (c / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' });
const names = { idempotency: 'Idempotency key', outbox: 'Transactional outbox', dedupe: 'Consumer deduplication', locking: 'Row locks', rls: 'Row-level security' };
const allOn = { idempotency: true, outbox: true, dedupe: true, locking: true, rls: true };
const move = { from: 'A-100', to: 'A-200', cents: 40000 };
let box, state, step = 0, busy = false;

async function call(method, path, { body, key, fault, quiet } = {}) {
  const headers = { 'X-Firm': 'north' };
  if (body) headers['Content-Type'] = 'application/json';
  if (key) headers['Idempotency-Key'] = key;
  if (fault) headers['X-Fault'] = fault;
  const res = await fetch(path.startsWith('/api') ? path : `/api/sandboxes/${box}${path}`, { method, headers, body: body && JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!quiet) {
    const shown = data.detail || (data.transferId ? `transfer ${data.transferId}${data.replayed ? ', replayed from the first request' : ''}` : JSON.stringify(data));
    const li = document.createElement('li');
    li.textContent = `${method} ${path}${key ? '  key=' + key : ''}${body ? '  ' + JSON.stringify(body) : ''}  →  ${res.status}  ${shown}`;
    li.className = res.ok ? '' : 'bad';
    $('log').prepend(li);
  }
  return { status: res.status, ok: res.ok, data };
}

const send = (key, body, fault) => call('POST', '/transfers', { key, body, fault });
const relay = crash => call('POST', `/relay${crash ? '?crash=true' : ''}`);

const steps = [
  { title: 'A client times out and sends again', guard: 'idempotency',
    text: 'The same $400 transfer is sent twice with one Idempotency-Key. The money must move once.',
    run: async () => { const key = 'retry-' + Date.now(); await send(key, move); await send(key, move); },
    verdict: c => c.movedTwice ? [false, `The money moved twice: ${c.movedTwice} extra transfer on the books.`] : [true, 'One transfer. The second request got the first answer back.'] },
  { title: 'The service dies right after the commit', guard: 'outbox',
    text: 'The database commits, then the process stops before answering or telling the statement service. The client retries, then the relay runs.',
    run: async () => { const key = 'crash-' + Date.now(); await send(key, move, 'crash-after-commit'); await send(key, move); await relay(); },
    verdict: c => c.eventsLost ? [false, `${c.eventsLost} event lost: money moved and no statement shows it.`] : [true, 'No event lost: the relay found the row that was committed with the transfer.'] },
  { title: 'The relay dies and delivers again', guard: 'dedupe',
    text: 'The relay publishes, then stops before marking the row as published. The next run publishes it again.',
    run: async () => { await send('relay-' + Date.now(), move); await relay(true); await relay(); },
    before: async g => { if (!g.outbox) await call('PUT', '/guards', { body: { ...g, outbox: true }, quiet: true }); },
    verdict: c => c.eventsDuplicated ? [false, `${c.eventsDuplicated} transfer appears twice on the statement.`] : [true, 'Delivered twice, written on the statement once.'] },
  { title: 'Eight transfers at the same moment', guard: 'locking',
    text: 'Eight requests each take $400 from an account that holds $1,000. Only two can be paid.',
    run: async () => { await call('POST', '/burst', { body: { ...move, count: 8 } }); await relay(); },
    verdict: c => c.accountsOffBooks ? [false, `Balances no longer match the transfers. Money created: ${money(c.moneyDriftCents)}.`] : [true, 'Two paid, six refused, every balance matches its transfers.'] },
  { title: 'A request reaches for another firm', guard: 'rls',
    text: 'Signed in as North, the request asks for account B-900 of another firm, then tries to take money from it.',
    run: async () => {
      const read = await call('GET', '/accounts/B-900');
      const took = await send('other-' + Date.now(), { from: 'B-900', to: 'A-100', cents: 40000 });
      await relay();
      return read.ok || took.ok;
    },
    verdict: (c, leaked) => leaked ? [false, 'Another firm\'s balance was read and its money was moved.'] : [true, 'Both answered "not found". The other firm\'s rows stayed hidden.'] },
];

function el(tag, text, cls) {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function line(left, right, cls) {
  const p = document.createElement('p');
  p.append(el('span', left), el('span', right, cls));
  return p;
}

function draw() {
  const c = state.checks;
  $('guards').replaceChildren(...Object.entries(names).map(([k, n]) => {
    const label = document.createElement('label'), input = document.createElement('input');
    input.type = 'checkbox';
    input.checked = state.guards[k];
    input.onchange = () => act(() => call('PUT', '/guards', { body: { ...state.guards, [k]: input.checked }, quiet: true }));
    label.append(input, n);
    return label;
  }));
  const rows = [['Money created or lost', money(c.moneyDriftCents), c.moneyDriftCents], ['Accounts that do not match their transfers', c.accountsOffBooks],
    ['Requests that moved money twice', c.movedTwice], ['Events lost', c.eventsLost], ['Events on a statement twice', c.eventsDuplicated]];
  $('checks').replaceChildren(...rows.map(([n, v, raw]) => {
    const li = line(n, String(v), (raw ?? v) ? 'bad' : 'good');
    const item = document.createElement('li');
    item.append(...li.childNodes);
    return item;
  }), Object.assign(document.createElement('li'), { textContent: `Events waiting for the relay: ${c.eventsWaiting}` }));
  $('accounts').replaceChildren(...state.accounts.map(a => line(`${a.id} · ${a.label}${a.firm === 'north' ? '' : ' (other firm)'}`, money(a.cents))));
  $('transfers').replaceChildren(...(state.transfers.length ? state.transfers.slice(-12).map(t =>
    line(`#${t.id} ${t.from_id} → ${t.to_id} ${money(t.cents)}`, t.waiting ? 'waiting for relay' : `${t.statement_lines} on statement`,
      t.waiting ? '' : t.statement_lines === 1 ? 'good' : 'bad')) : [el('p', 'No transfers yet. Run a step above.', 'note')]));
}

function showStep() {
  const s = steps[step];
  $('step').textContent = `Guided tour · step ${step + 1} of ${steps.length} · guard: ${names[s.guard]}`;
  $('title').textContent = s.title;
  $('text').textContent = s.text;
  $('verdict').hidden = true;
  $('prev').disabled = step === 0;
  $('next').disabled = step === steps.length - 1;
}

async function refresh() {
  const r = await call('GET', '', { quiet: true });
  if (!r.ok) throw new Error(r.data.detail || r.status);
  state = r.data;
  draw();
}

async function fresh(guards = allOn) {
  const r = await call('POST', '/api/sandboxes', { quiet: true });
  box = r.data.sandbox;
  await call('PUT', '/guards', { body: guards, quiet: true });
  $('log').replaceChildren();
  await refresh();
}

async function act(work) {
  if (busy) return;
  busy = true;
  document.querySelectorAll('button').forEach(b => b.disabled = true);
  try {
    await work();
    await refresh();
  } catch (e) {
    $('verdict').hidden = false;
    $('verdict').className = 'verdict bad';
    $('verdict').textContent = 'The service did not answer. Press Reset data and try again.';
  } finally {
    busy = false;
    document.querySelectorAll('button').forEach(b => b.disabled = false);
    $('prev').disabled = step === 0;
    $('next').disabled = step === steps.length - 1;
  }
}

async function runStep(off) {
  await act(async () => {
    const s = steps[step];
    const guards = off ? { ...allOn, [s.guard]: false } : allOn;
    await fresh(guards);
    if (s.before) await s.before(guards);
    const extra = await s.run();
    await refresh();
    const [ok, text] = s.verdict(state.checks, extra);
    $('verdict').hidden = false;
    $('verdict').className = `verdict ${ok ? 'good' : 'bad'}`;
    $('verdict').textContent = `${off ? names[s.guard] + ' off' : 'All guards on'}: ${text}`;
  });
}

$('run').onclick = () => runStep(false);
$('runOff').onclick = () => runStep(true);
$('prev').onclick = () => { step--; showStep(); };
$('next').onclick = () => { step++; showStep(); };
$('reset').onclick = () => act(async () => { await fresh(); showStep(); });
$('relay').onclick = () => act(() => relay());
$('own').onsubmit = e => {
  e.preventDefault();
  const f = new FormData(e.target);
  act(() => send(f.get('key'), { from: f.get('from'), to: f.get('to'), cents: Math.round(Number(f.get('dollars')) * 100) }));
};
showStep();
act(() => fresh());
