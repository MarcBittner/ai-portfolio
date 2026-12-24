const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const DAYS = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY', 'SATURDAY', 'SUNDAY'];
const ZONES = ['America/Los_Angeles', 'America/Denver', 'America/Phoenix', 'America/Chicago', 'America/New_York', 'America/Toronto', 'America/Halifax'];
const FAULTS = {
  NONE: 'None', LOSE_NEXT_MESSAGE: 'Lose the next message', LOSE_NEXT_ANSWER: 'Lose the next answer',
  OLD_MESSAGE_LATE: 'Deliver an old message late', LOSE_EVERYTHING: 'Lose everything',
};
const SHORT = { CLOCK_CHANGE: 'Clock change', NOT_CONFIRMED: 'Never confirmed', OFFLINE: 'Offline', ROLLED_BACK: 'Rolled back', HALF_APPLIED: 'Half applied', WRONG_ZONE: 'Wrong zone', BOTH_CHANGED: 'Both changed', NONE: '' };
const SAMPLE = {
  device: 'my-device', now: '2027-11-06T13:45:00Z', connected: true,
  state: {
    desired: { revision: 3, wakeTime: '06:30', days: ['MON', 'SAT', 'SUN'], enabled: true, zone: 'America/Los_Angeles' },
    reported: { revision: 3, wakeTime: '06:30', days: ['MON', 'SAT', 'SUN'], enabled: true, utcOffsetMinutes: -420 },
  },
};

let view = null;
let chosen = null;
let shownBoard = '';
let shownFacts = '';
let shownForms = '';

async function call(path, body, type = 'application/json') {
  const options = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': type }, body: type === 'text/plain' ? body : JSON.stringify(body) };
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error('The desk does not answer. It may be starting up. Try again in a few seconds.');
  }
  const text = await response.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* a proxy may answer with a page */ }
  if (!response.ok) throw new Error(data?.error && data.error !== 'Internal Server Error' ? data.error : `The desk could not do that (${response.status}).`);
  return data;
}

function say(text, bad = false) {
  $('message').textContent = text;
  $('message').className = bad ? 'bad' : '';
  $('message').hidden = !text;
}

async function act(button, work) {
  button.disabled = true;
  try {
    const said = await work();
    say(said || '');
  } catch (e) {
    say(e.message, true);
  } finally {
    button.disabled = false;
  }
  await refresh();
}

function strip(row) {
  const start = Date.parse(view.board.now);
  const x = (t) => 6 + ((Date.parse(t) - start) / 86400000) * 288;
  const inside = (t) => t && Date.parse(t) - start <= 86400000;
  const w = inside(row.wanted) ? x(row.wanted) : null;
  const a = inside(row.actual) ? x(row.actual) : null;
  const wrong = row.verdict !== 'RIGHT';
  let s = '<line x1="6" y1="17" x2="294" y2="17" stroke="#c6d0d8" stroke-width="2"/>';
  if (w !== null && a !== null && wrong) s += `<line x1="${w}" y1="17" x2="${a}" y2="17" stroke="#b3341f" stroke-width="5"/>`;
  if (w !== null) s += `<circle cx="${w}" cy="17" r="5.5" fill="#fff" stroke="#17212b" stroke-width="2"/>`;
  if (a !== null) s += `<circle cx="${a}" cy="17" r="${wrong ? 5 : 3}" fill="${wrong ? '#b3341f' : '#1f7148'}"/>`;
  s += '<text x="6" y="33">now</text><text x="294" y="33" text-anchor="end">+24 h</text>';
  const label = `Saved ${row.wantedAt ?? 'no ring'}, device ${row.actualAt ?? 'no ring'}`;
  return `<svg class="strip" viewBox="0 0 300 34" role="img" aria-label="${esc(label)}"><title>${esc(label)}</title>${s}</svg>`;
}

function until(row) {
  if (!row.deadline) return '-';
  const minutes = Math.round((Date.parse(row.deadline) - Date.parse(view.board.now)) / 60000);
  return minutes >= 2880 ? `${Math.floor(minutes / 1440)} days` : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, '0')}`;
}

function status(row) {
  if (row.delivery === 'QUEUED' || row.delivery === 'SENT') return '<span class="tag warn">Sending…</span>';
  if (row.warned) return '<span class="tag warn">Customer warned</span>';
  if (row.delivery === 'WAITING') return '<span class="tag warn">Waiting for device</span>';
  if (row.delivery === 'CONFIRMED' && row.group === 'FINE') return '<span class="tag good">Confirmed</span>';
  if (row.cause !== 'NONE') return `<span class="tag${row.group === 'FINE' ? '' : ' bad'}">${SHORT[row.cause]}</span>`;
  return '';
}

function rows(list) {
  return `<div class="scroll"><table><thead><tr><th>Due in</th><th>Device</th><th>What it will do</th><th class="when">Next 24 h: saved ○ device ●</th><th>State</th></tr></thead><tbody>${list.map((r) => `
    <tr data-id="${esc(r.id)}" class="${r.id === chosen ? 'chosen' : ''}">
      <td class="strong due">${until(r)}</td>
      <td><button class="link">${esc(r.id)}</button><br><span class="dim">${esc(r.room)}, ${esc(r.zone.split('/')[1].replace('_', ' '))}<br>firmware ${esc(r.firmware)}</span></td>
      <td><span class="strong ${r.verdict === 'RIGHT' ? '' : 'bad'}">${esc(r.outcome)}</span>${r.cause === 'NONE' ? '' : `<br><span class="dim">${esc(r.why)}</span>`}</td>
      <td class="when">${strip(r)}</td>
      <td>${status(r)}</td>
    </tr>`).join('')}</tbody></table></div>`;
}

function showBoard() {
  const key = JSON.stringify([view, chosen]);
  if (key === shownBoard) return;
  shownBoard = key;
  const b = view.board;
  const focused = document.activeElement?.closest?.('tr[data-id]')?.dataset.id;
  const fineOpen = $('list').querySelector('details')?.open;
  const of = (g) => b.rows.filter((r) => r.group === g);
  $('clock').textContent = `${b.clock}. ${{ '2027-03-14T05:00:00Z': 'The clocks go forward tonight at 02:00.', '2027-03-14T19:00:00Z': 'The clocks went forward last night.' }[b.now] ?? ''}`;
  $('headline').innerHTML = b.tonight
    ? `<p><span class="bad">${b.tonight} of ${b.rows.length} wake alarms</span> will go wrong in the next 24 hours</p><small>What the customer saved, compared with what the device itself last reported.</small>`
    : `<p class="good">Every wake alarm in the next 24 hours will ring as saved</p>`;
  $('list').innerHTML = `<div class="fleet">
    ${b.tonight ? `<div class="box"><h2>Wrong in the next 24 hours</h2>${rows(of('TONIGHT'))}</div>` : ''}
    ${b.later ? `<div class="box"><h2>Wrong later this week</h2>${rows(of('LATER'))}</div>` : ''}
    ${b.fine ? `<details class="box" ${fineOpen ? 'open' : ''}><summary>${b.fine} devices will ring as saved</summary>${rows(of('FINE'))}</details>` : ''}</div>`;
  if (focused) $('list').querySelector(`tr[data-id="${CSS.escape(focused)}"] button`)?.focus();
  $('repair-all').textContent = b.tonight + b.later ? `Repair all ${b.tonight + b.later}` : 'Repair all';
  showMorning(view.morning);
}

function showMorning(m) {
  $('morning').hidden = !m;
  if (!m) return;
  const word = { RIGHT: 'As saved', LATE: 'Late', EARLY: 'Early', SILENT: 'Did not ring', UNWANTED: 'Rang unasked' };
  const wrong = m.devices.filter((d) => d.kind !== 'RIGHT' || !d.asPredicted);
  $('morning').innerHTML = `<h2>The night is over: ${m.onTime} of ${m.due} alarms rang on time, ${m.wrong} device${m.wrong === 1 ? '' : 's'} went wrong</h2>
    <p>The desk had predicted ${m.asPredicted} of ${m.devices.length} devices correctly. Ring times come from each device's own alarm loop, which shares no code with the prediction.</p>
    ${wrong.length ? `<div class="scroll"><table><thead><tr><th>Device</th><th>Saved</th><th>Predicted</th><th>Rang</th><th>Result</th></tr></thead><tbody>${wrong.map((d) => `
      <tr><td class="strong">${esc(d.id)}</td><td>${esc(d.saved)}</td><td>${esc(d.predicted)}</td><td>${esc(d.rang)}</td>
      <td class="${d.kind === 'RIGHT' ? '' : 'bad'}">${word[d.kind]}${d.asPredicted ? '' : '. Not as predicted: its buttons were used while the desk could not hear it'}</td></tr>`).join('')}</tbody></table></div>` : ''}`;
}

function showDetail(d) {
  const r = d.row;
  const facts = JSON.stringify([d.row, d.lines, d.message, d.after, d.notes, d.merge, d.trace, d.fault, view.board.now]);
  const forms = JSON.stringify([r.id, view.board.run, d.form]);
  if (!$('facts') || forms !== shownForms) {
    // The forms are rebuilt only when the saved alarm changed, so typing is not lost to the next refresh.
    shownForms = forms;
    shownFacts = '';
    $('detail').innerHTML = `<div id="facts"></div>${formsHtml(d)}`;
  }
  if (facts === shownFacts) return;
  shownFacts = facts;
  const button = {
    SEND: '<button class="main" data-do="repair">Repair this device</button>',
    WARN: `<button class="main" data-do="repair" ${r.warned ? 'disabled' : ''}>${r.warned ? 'Customer warned' : 'Warn the customer'}</button>`,
  }[r.action] ?? '';
  $('facts').innerHTML = `<button class="close" data-do="close" aria-label="Close ${esc(r.id)}">Close</button>
    <h2>${esc(r.id)} <span class="tag ${r.online ? 'good' : 'bad'}">${r.online ? 'online' : 'offline'}</span> ${status(r)}</h2>
    <p class="strong ${r.verdict === 'RIGHT' ? 'good' : 'bad'}">${esc(r.outcome)}</p><p>${esc(r.why)}</p>
    <div class="scroll"><table><thead><tr><th></th><th>Saved in the cloud</th><th>Held by the device</th></tr></thead><tbody>${d.lines.map((l) =>
      `<tr><td class="dim">${esc(l.name)}</td><td>${esc(l.saved)}</td><td class="${l.differs ? 'bad strong' : ''}">${esc(l.held)}</td></tr>`).join('')}</tbody></table></div>
    ${d.merge ? mergeHtml(d.merge) : ''}
    ${d.message ? `<div class="call">${r.warned ? `<p><b>Sent to the phone:</b> ${esc(r.warned)}</p>` : ''}
      ${r.action === 'SEND' ? `<p><b>After the repair:</b> ${esc(d.after)}</p>` : ''}${d.notes.map((n) => `<p>${esc(n)}</p>`).join('')}
      <div class="actions">${button}</div><details><summary class="dim">Message ${r.online ? 'to send' : 'that goes out when it is back'}</summary><pre>${esc(JSON.stringify(d.message, null, 1))}</pre></details></div>` : ''}
    <h3>Connection</h3>
    <div class="row"><button data-do="online" data-online="${!r.online}">${r.online ? 'Take offline' : 'Bring back online'}</button>
      <label>Network fault<br><select data-do="fault">${Object.entries(FAULTS).map(([k, v]) => `<option value="${k}" ${k === d.fault ? 'selected' : ''}>${v}</option>`).join('')}</select></label></div>
    <h3>What happened, newest first</h3>
    <ol class="trace">${d.trace.map((t) => `<li><span class="dim">${esc(t.at)}</span><span class="side ${t.side}">${t.side[0] + t.side.slice(1).toLowerCase()}</span><span>${esc(t.text)}</span></li>`).join('')}</ol>`;
}

function mergeHtml(m) {
  return `<h3>Phone and device disagree</h3><div class="scroll"><table><thead><tr><th></th><th>Before</th><th>Phone</th><th>Device</th><th>Safe merge</th></tr></thead><tbody>${m.fields.map((f) =>
    `<tr><td class="dim">${esc(f.name)}</td><td>${esc(f.base)}</td><td>${esc(f.phone)}</td><td>${esc(f.device)}</td><td class="strong">${esc(f.result)}</td></tr>`).join('')}</tbody></table></div>
    <div class="call">${m.fields.filter((f) => f.phone !== f.device || f.conflict).map((f) => `<p><b>${esc(f.name)}:</b> ${esc(f.reason)}</p>`).join('')}
    <div class="actions"><button class="main" data-do="decide" data-choice="SAFE">Use the safe merge</button><button data-do="decide" data-choice="PHONE">Keep the phone's</button><button data-do="decide" data-choice="DEVICE">Keep the device's</button></div></div>`;
}

function formsHtml(d) {
  const f = d.form;
  const zones = ZONES.includes(f.zone) ? ZONES : [f.zone, ...ZONES];
  return `<h3>Change it on the phone</h3>
    <form data-form="phone"><label>Wake time<br><input type="time" name="wake" required value="${esc(f.wake)}"></label>
      <label>Zone<br><select name="zone">${zones.map((z) => `<option ${z === f.zone ? 'selected' : ''}>${esc(z)}</option>`).join('')}</select></label>
      <fieldset aria-label="Days">${DAYS.map((x) => `<label><input type="checkbox" name="days" value="${x}" ${f.days.includes(x) ? 'checked' : ''}> ${x[0] + x.slice(1, 3).toLowerCase()}</label>`).join('')}</fieldset>
      <label><input type="checkbox" name="on" ${f.on ? 'checked' : ''}> Alarm on</label><button>Save on phone</button></form>
    <h3>Change it with the device's buttons</h3>
    <form data-form="device"><label>Wake time<br><input type="time" name="wake" required value="${esc(f.deviceWake)}"></label>
      <label><input type="checkbox" name="on" ${f.deviceOn ? 'checked' : ''}> Alarm on</label><button>Press on device</button></form>`;
}

let detail = null;
let refreshing = null;
let again = false;
function refresh() {
  if (refreshing) { again = true; return refreshing; }
  refreshing = (async () => {
    do {
      again = false;
      try {
        view = await call('api/board');
        const id = chosen;
        const d = id ? await call(`api/devices/${id}`) : null;
        showBoard();
        if (id === chosen) {
          detail = d;
          document.querySelector('.split').classList.toggle('open', !!d);
          $('detail').hidden = !d;
          if (d) showDetail(d);
        }
      } catch (e) {
        say(e.message, true);
      }
    } while (again);
    refreshing = null;
  })();
  return refreshing;
}

async function choose(id) {
  chosen = id;
  await refresh();
  if (id && matchMedia('(max-width:1050px)').matches) $('detail').scrollIntoView({ block: 'start' });
}

$('list').addEventListener('click', (e) => {
  const tr = e.target.closest('tr[data-id]');
  if (tr) choose(tr.dataset.id);
});

$('detail').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-do]');
  if (!b) return;
  const id = chosen;
  const path = `api/devices/${id}`;
  if (b.dataset.do === 'close') choose(null);
  if (b.dataset.do === 'repair') act(b, async () => { await call(`${path}/repair`, {}); });
  if (b.dataset.do === 'decide') act(b, async () => { await call(`${path}/decide`, { choice: b.dataset.choice }); });
  if (b.dataset.do === 'online') act(b, async () => { await call(`${path}/network`, { online: b.dataset.online === 'true', fault: detail.fault }); });
});

$('detail').addEventListener('change', (e) => {
  if (e.target.dataset.do !== 'fault') return;
  act(e.target, async () => { await call(`api/devices/${chosen}/network`, { online: detail.row.online, fault: e.target.value }); });
});

$('detail').addEventListener('submit', (e) => {
  e.preventDefault();
  const form = new FormData(e.target);
  const button = e.target.querySelector('button');
  const id = chosen;
  const change = { wake: form.get('wake'), on: form.has('on') };
  if (e.target.dataset.form === 'phone') {
    act(button, async () => { await call(`api/devices/${id}/phone-edit`, { ...change, basedOn: detail.form.basedOn, days: form.getAll('days'), zone: form.get('zone') }); });
  } else {
    act(button, async () => { await call(`api/devices/${id}/button-edit`, change); });
  }
});

$('repair-all').addEventListener('click', (e) => act(e.target, async () => {
  const r = await call('api/repair-all', {});
  const parts = [];
  if (r.sent) parts.push(`${r.sent} being repaired, soonest alarm first.`);
  if (r.warned) parts.push(`${r.warned} offline: its customer was warned.`);
  if (r.waiting) parts.push(`${r.waiting} must wait, see the note on the device.`);
  if (r.toDecide) parts.push(`${r.toDecide} needs your decision: phone and device disagree.`);
  return parts.join(' ') || 'Nothing to repair.';
}));
$('night').addEventListener('click', (e) => act(e.target, async () => {
  say('The devices are running through the night…');
  await call('api/night', {});
}));
$('reset').addEventListener('click', (e) => act(e.target, async () => {
  await call('api/reset', {});
  chosen = null;
  return 'The sample evening starts again.';
}));

$('paste').value = JSON.stringify(SAMPLE, null, 2);
$('check-go').addEventListener('click', async (e) => {
  e.target.disabled = true;
  try {
    const list = await call('api/check', $('paste').value, 'text/plain');
    const next = { NOTHING: 'Nothing to do', SEND: 'Send now', WAIT: 'Wait before sending', WARN: 'Warn the customer', DECIDE: 'Decide' };
    $('checked').innerHTML = `<div class="scroll"><table><thead><tr><th>Device</th><th>What it will do</th><th>Why</th><th>What to do</th></tr></thead><tbody>${list.map((c) => `
      <tr><td class="strong">${esc(c.device || '-')}</td><td class="strong ${c.verdict === 'RIGHT' ? 'good' : 'bad'}">${esc(c.outcome)}</td><td>${esc(c.why)}</td>
      <td><b>${next[c.action]}</b>${c.notes.map((n) => `<br>${esc(n)}`).join('')}${c.message ? `<pre>${esc(JSON.stringify(c.message))}</pre>` : ''}</td></tr>`).join('')}</tbody></table></div>`;
  } catch (error) {
    $('checked').innerHTML = `<p class="bad strong">${esc(error.message)}</p>`;
  } finally {
    e.target.disabled = false;
  }
});

async function tick() {
  if (!document.hidden) await refresh();
  const sending = view?.board.rows.some((r) => r.delivery === 'QUEUED' || r.delivery === 'SENT');
  setTimeout(tick, sending ? 350 : 2500);
}
tick();
