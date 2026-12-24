'use strict';
const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? e[k] = v : e.setAttribute(k, v);
  e.append(...kids.filter(k => k !== null && k !== undefined));
  return e;
};
const money = (n, cents = true) => (n < 0 ? '-$' : '$') + Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: cents ? 2 : 0, maximumFractionDigits: 2 });
const time = s => new Date(s).toLocaleString('en-US', { timeZone: 'UTC', weekday: 'short', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });

const VERDICTS = {
  SendAgain: ['Send again', 'go'], LedgerOnly: ['Send again, ledger only', 'go'], Settle: ['Do not send, remove', 'calm'],
  Approve: ['Needs your approval', 'warn'], VoidExtra: ['Void the extra record', 'warn'], Fix: ['Repair first', 'warn'], Hold: ['Hold', 'stop'], Wait: ['Waits', 'calm'],
};
const BLIND = {
  Fine: ['Right', 'go'], Lost: ['Lost', 'stop'], FailedAgain: ['Fails again', 'warn'],
  TwiceAtCarrier: ['Extra carrier record', 'stop'], WrongPremium: ['Wrong premium', 'stop'], OutOfTurn: ['Should have waited', 'stop'],
};
const day = s => new Date(s + 'T00:00Z').toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric' });
const TYPES = { NewBusiness: 'New business', Endorsement: 'Endorsement', Cancellation: 'Cancellation' };

let visitor = null, desk = null, open = null, blind = null, busy = false;
try { visitor = localStorage.getItem('desk'); } catch { /* private mode: the desk lasts as long as the page */ }
if (!/^[0-9a-f-]{36}$/.test(visitor || '')) {
  const b = crypto.getRandomValues(new Uint8Array(16)), h = [...b].map(x => x.toString(16).padStart(2, '0')).join('');
  visitor = `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  try { localStorage.setItem('desk', visitor); } catch { /* see above */ }
}

const say = (text, bad = false, where = 'notice') => $(where).replaceChildren(...text ? [el('div', { className: bad ? 'err' : '' }, text)] : []);

async function call(path, body, where = 'notice') {
  if (busy) return null;
  busy = true;
  document.querySelectorAll('button').forEach(b => { b.disabled = true; });
  try {
    const res = await fetch('/api' + path, {
      method: body === undefined ? 'GET' : 'POST',
      headers: { 'X-Desk': visitor, 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body),
      signal: AbortSignal.timeout(20000),
    });
    const data = await res.json().catch(() => ({ error: `The server answered ${res.status}.` }));
    if (res.ok) { say('', false, 'notice'); say('', false, 'ownNotice'); return data; }
    if (data.desk) { blind = null; draw(data.desk); }
    say(data.error || `The server answered ${res.status}.`, true, where);
  } catch {
    say('The server did not answer. Check the connection and press the button again; a step that already ran is not run twice.', true, where);
  } finally {
    busy = false;
    document.querySelectorAll('button').forEach(b => { b.disabled = false; });
    if (desk) $('run').disabled = desk.runnable === 0;
  }
  return null;
}

/** Every change names the version of the plan on the screen; the server refuses an older one. */
async function change(path, body = {}, where) {
  const data = await call(path, { version: desk.version, ...body }, where);
  if (!data) return;
  blind = null;
  draw(data);
  if (data.notice) { say(data.notice); $('notice').scrollIntoView({ block: 'nearest' }); }
}

function draw(data) {
  desk = data;
  if (!desk.items.some(i => i.id === open)) open = null;
  const n = desk.items.length, person = n - desk.runnable;
  $('headline').textContent = n ? `${n} policy transaction${n > 1 ? 's' : ''} on the dead letter queue. ${n > 1 ? 'Which can' : 'Can it'} go back?` : 'The dead letter queue is empty.';
  $('lead').textContent = n
    ? `For the developer who has to clear the queue after a carrier outage. A failed message may already have reached the carrier, so sending all of them back can issue a policy twice. This desk compares each one with the carrier's records and the premium ledger. ${desk.runnable} can be dealt with now, ${person} need${person === 1 ? 's' : ''} something first. ${desk.unbooked ? `Net premium still to book, as far as it can be worked out: ${money(desk.unbooked)}.` : ''}`
    : 'Every message was sent again or removed, and checked. Reset sample data brings the night back.';
  $('run').textContent = desk.runnable ? `Run the plan (${desk.runnable} step${desk.runnable > 1 ? 's' : ''})` : 'Run the plan';
  $('run').disabled = desk.runnable === 0;
  $('blind').disabled = n === 0;
  $('checks').checked = desk.checksFirst;
  $('journal').replaceChildren(...desk.journal.length ? desk.journal.map(j => el('li', {}, j)) : [el('li', {}, 'Nothing was done yet.')]);
  drawReport();
  drawRows();
}

function drawReport() {
  const box = $('report'), run = desk.run;
  box.hidden = !run && !blind;
  box.className = blind || (run && !run.finished) ? 'stop' : '';
  if (blind) {
    const count = r => blind.rows.filter(x => x.result === r).length;
    const lines = [
      [count('Lost'), `lost. Their message IDs were used less than ${desk.duplicateHours} hours ago, so Service Bus drops them and reports nothing. Premium never booked, as far as it can be worked out: ${money(blind.unbooked)}.`],
      [count('TwiceAtCarrier'), `with more than one record at the carrier. Records added by sending back: ${blind.extraCarrierRecords}.`],
      [count('WrongPremium'), `booked wrong: on top of a later change, or a second time. The ledger is off by ${money(blind.misbooked)}.`],
      [count('OutOfTurn'), 'booked although something had to be settled first.'],
      [count('FailedAgain'), 'back on the dead letter queue.'],
    ].filter(l => l[0]);
    box.replaceChildren(el('h2', {}, `Sent back unchanged, ${count('Fine')} of ${blind.rows.length} would end up right.`),
      el('ul', {}, ...lines.map(([c, t]) => el('li', {}, el('b', {}, String(c)), ' ' + t))),
      el('p', { style: 'margin:8px 0 0' }, 'The function really ran, on a copy, with the carrier working. Each message below shows its own result.'));
  } else if (run) {
    box.replaceChildren(el('h2', {}, run.finished ? 'The run is finished' : 'The run stopped itself'), el('p', {}, run.summary),
      el('ol', {}, ...run.steps.map(s => el('li', {}, el('span', { className: 'tag ' + { Done: 'go', Failed: 'stop', NotStarted: 'calm' }[s.result] }, { Done: 'Done', Failed: 'Stopped', NotStarted: 'Not started' }[s.result]), ' ', el('b', {}, s.messageId), ' ', s.text))));
  }
}

function drawRows() {
  document.querySelector('main').classList.toggle('withblind', !!blind);
  const rows = [];
  for (const i of desk.items) {
    const [label, tone] = VERDICTS[i.verdict], b = blind && blind.rows.find(r => r.number === i.id);
    const isOpen = open === i.id;
    const name = i.sequence ? `${i.policy}, transaction ${i.sequence}` : `${i.policy}, number unknown`;
    rows.push(el('tr', { className: isOpen ? 'open' : '' },
      el('td', { className: 'step', 'data-l': 'Step' }, i.step ? String(i.step) : el('span', { className: 'none' }, '–')),
      el('td', { className: 'txn' }, el('button', { type: 'button', 'aria-expanded': String(isOpen), id: 'open-' + i.id, onclick: () => { open = isOpen ? null : i.id; drawRows(); $('open-' + i.id)?.focus(); } }, name),
        el('span', { className: 'sub' }, i.type ? `${TYPES[i.type]}, ${i.type === 'Cancellation' ? 'ends' : money(i.annualPremium, false) + ' a year from'} ${day(i.effective)}` : 'The body cannot be used as it is'),
        el('span', { className: 'sub' }, [i.program, time(i.enqueued)].filter(Boolean).join(', ')), el('span', { className: 'sub' }, `Message ID ${i.messageId}`)),
      el('td', { 'data-l': 'Carrier has' }, i.carrier.length ? el('span', {}, ...i.carrier.map(r => el('span', { className: 'ref' }, r + ' '))) : el('span', { className: 'none' }, 'nothing')),
      el('td', { 'data-l': 'Ledger has' }, i.onLedger ? 'booked' : el('span', { className: 'none' }, 'nothing')),
      el('td', {}, el('span', { className: 'tag ' + tone }, label), el('span', { className: 'why' }, i.why)),
      el('td', { className: 'num', 'data-l': 'Books' }, i.amount === null ? '–' : money(i.amount)),
      el('td', { className: 'blindcol', 'data-l': 'Sent back unchanged' }, ...b ? [el('span', { className: 'tag ' + BLIND[b.result][1] }, BLIND[b.result][0]), el('span', { className: 'why' }, b.text)] : [])));
    if (isOpen) rows.push(el('tr', { className: 'detail' }, el('td', { colSpan: 7 }, detail(i))));
  }
  if (!rows.length) rows.push(el('tr', {}, el('td', { colSpan: 7 }, 'No dead letters.')));
  document.querySelector('#queue tbody').replaceChildren(...rows);
}

function detail(i) {
  const lines = desk.policies[i.policy] || [];
  const left = el('div', {}, el('h3', {}, `Policy ${i.policy} in the three systems`),
    !lines.length ? el('p', {}, 'Nothing is known of this policy yet. Repair the message to place it.') : el('div', { className: 'scroll' }, el('table', {},
      el('thead', {}, el('tr', {}, ...['No.', 'Change', 'Queue', 'Carrier', 'Ledger'].map((h, n) => el('th', { className: n === 4 ? 'num' : '' }, h)))),
      el('tbody', {}, ...lines.map(l => el('tr', { className: l.sequence === i.sequence ? 'me' : '' },
        el('td', {}, String(l.sequence)), el('td', {}, (TYPES[l.type] || l.type) + (l.annualPremium ? `, ${money(l.annualPremium, false)} a year` : '') + (l.effective ? ` from ${day(l.effective)}` : '')),
        el('td', {}, l.queue || '–'), el('td', {}, l.carrier.join(', ') || '–'), el('td', { className: 'num' }, l.ledger === null ? '–' : money(l.ledger) + (l.late ? ' (late)' : ''))))))));

  const right = el('div');
  if (i.verdict === 'Approve') right.append(el('h3', {}, 'Your decision'), el('p', {}, `Approving adds a step to the plan. That step books ${money(i.amount)} and leaves the later premium as it is. Without approval the message stays here.`),
    el('button', { className: 'main', onclick: () => change(`/messages/${i.id}/approve`, { amount: i.amount }) }, `Approve ${money(i.amount)}`));
  if (i.verdict === 'VoidExtra') right.append(el('h3', {}, 'Your decision'), el('p', {}, 'Agree with the carrier which record stays, then void the other one here.'),
    el('div', { className: 'row' }, ...i.carrier.map(r => el('button', { onclick: () => change(`/messages/${i.id}/void`, { ref: r }) }, `Void ${r}`))));
  if (i.canRepair) {
    const box = el('textarea', { value: i.body, spellcheck: false, 'aria-label': 'Message body' });
    right.append(el('h3', {}, 'Repair the message body'), box,
      el('div', { className: 'row', style: 'margin-top:8px' }, el('button', { className: 'main', onclick: () => change(`/messages/${i.id}/repair`, { body: box.value }, 'fixNotice') }, 'Save and check again')),
      el('div', { id: 'fixNotice', role: 'status' }));
  } else right.append(el('h3', {}, i.repaired ? 'Message body, repaired' : 'Message body'), el('pre', {}, i.body));

  left.append(...[el('h3', {}, 'Why it is here'), el('p', {}, `${i.reason || 'No reason given'}, after ${i.deliveries} deliver${i.deliveries === 1 ? 'y' : 'ies'}. ${i.description || ''}`),
    i.functionLog ? el('p', {}, el('b', {}, 'Function log: '), i.functionLog) : null].filter(Boolean));
  if (i.headers) left.append(el('h3', {}, 'What the desk will send'),
    el('p', {}, `The same body under a new message ID${i.oldIdDropped ? `. The old one was used less than ${desk.duplicateHours} hours ago and would be dropped` : ''}, with these application properties:`),
    el('pre', {}, JSON.stringify(i.headers, null, 2)));
  return el('div', { className: 'panes' }, left, right);
}

$('blind').onclick = async () => {
  const data = await call('/blind-trial', {});
  if (!data) return;
  blind = data.blind;
  draw(data);
  $('report').scrollIntoView({ block: 'nearest' });
};
$('run').onclick = async () => { await change('/run', { carrier: $('carrier').value }); $('report').scrollIntoView({ block: 'nearest' }); };
$('checks').onchange = async e => { await change('/settings', { checksFirst: e.target.checked }); $('checks').checked = desk.checksFirst; };
$('reset').onclick = async () => { const d = await call('/reset', {}); if (d) { blind = null; open = null; $('carrier').value = 'Up'; draw(d); say(d.notice); } };
$('fill').onclick = async () => { const d = await call('/export', undefined, 'ownNotice'); if (d) $('ownText').value = d.text; };
$('load').onclick = async () => {
  if (!$('ownText').value.trim()) return say('Paste the messages first, or press Fill with this desk\'s data to see the format.', true, 'ownNotice');
  const d = await call('/import', $('ownText').value, 'ownNotice');
  if (d) { blind = null; open = null; draw(d); say(d.notice); scrollTo({ top: 0 }); }
};
call('/desk').then(d => {
  if (d) draw(d);
  else { $('headline').textContent = 'The queue could not be loaded.'; $('lead').textContent = 'Reload the page to try again.'; }
});
