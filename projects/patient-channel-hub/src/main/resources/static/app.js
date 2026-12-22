const $ = id => document.getElementById(id);
const tokens = {};

async function call(client, path, options = {}) {
  if (!tokens[client] || Date.now() > tokens[client].until) {
    const t = await (await fetch(`demo/token/${client}`, { method: 'POST' })).json();
    tokens[client] = { value: t.access_token, until: Date.now() + 300000 };
  }
  const res = await fetch(path, {
    ...options,
    headers: { Authorization: `Bearer ${tokens[client].value}`, 'Content-Type': 'application/json' },
  });
  // A restarted server has a new signing key, so a cached token stops working.
  if (res.status === 401 && !options.retried) {
    delete tokens[client];
    return call(client, path, { ...options, retried: true });
  }
  const text = await res.text();
  let body = {};
  try { body = text ? JSON.parse(text) : {}; } catch { body = { error: text }; }
  return { ok: res.ok, status: res.status, body };
}

function row(cells) {
  const tr = document.createElement('tr');
  for (const c of cells) {
    const td = document.createElement('td');
    if (c instanceof Node) td.append(c);
    else if (c && c.cls) { td.textContent = c.text; td.className = c.cls; }
    else td.textContent = c ?? '';
    tr.append(td);
  }
  return tr;
}

function fill(id, rows, empty) {
  const body = $(id);
  if (rows.length) return body.replaceChildren(...rows);
  const tr = row([empty]);
  tr.firstChild.colSpan = 4;
  body.replaceChildren(tr);
}

function button(label, onClick) {
  const b = document.createElement('button');
  b.textContent = label;
  b.onclick = onClick;
  return b;
}

const say = text => { $('notice').textContent = text; };
const day = s => s.slice(0, 10);
const system = s => s[0].toUpperCase() + s.slice(1);

async function refresh() {
  const [line, held, audit, state] = await Promise.all([
    call('patient-app', 'api/patients/p-100/timeline'),
    call('care-navigator', 'api/identity/held'),
    call('care-navigator', 'api/audit'),
    fetch('demo/state').then(r => r.json()),
  ]);
  const confirmed = Object.fromEntries(state.outbox.map(w => [w.source + w.appointment, w.state]));
  fill('timeline', line.body.items.map(i => row([
    day(i.when), system(i.source), i.title,
    i.type !== 'Appointment' ? '' : confirmed[i.source + i.id]
      ? { text: confirmed[i.source + i.id] === 'delivered' ? 'confirmed' : 'confirming', cls: confirmed[i.source + i.id] }
      : button('Confirm visit', () => confirmVisit(i)),
  ])), 'Empty until a feed arrives.');
  fill('held', held.body.map(h => row([
    `${system(h.source)} ${h.localPatient}`, `${h.name}, ${h.birthDate}`, h.waiting,
    button('Link to Dana', () => link(h)),
  ])), 'Nothing held.');
  fill('outbox', state.outbox.map(w => row([
    `${system(w.source)} visit ${w.appointment}`, { text: w.state, cls: w.state }, w.attempts,
    state.emrReceived[w.key] || 0,
  ])), 'No write-backs yet.');
  $('emr').textContent = state.offline.length ? 'Hillcrest EMR is offline.' : 'Hillcrest EMR is online.';
  fill('audit', audit.body.slice(0, 8).map(a => row([
    a.at.slice(11, 19), a.actor, a.action, { text: a.result, cls: a.result.split(':')[0] },
  ])), 'No calls yet.');
}

async function deliver(source) {
  const bundle = await (await fetch(`demo/bundle/${source}`)).json();
  const res = await call(`${source}-emr`, `api/feeds/${source}/bundle`, { method: 'POST', body: JSON.stringify(bundle) });
  if (!res.ok) return say(res.body.error);
  const shown = res.body.filter(o => !o.resource.startsWith('Patient/'));
  fill('outcomes', shown.map(o => row([o.resource, { text: o.result, cls: o.result }, o.detail])), 'Nothing.');
  const count = {};
  shown.forEach(o => { count[o.result] = (count[o.result] || 0) + 1; });
  say(`${system(source)} feed: ` + Object.entries(count).map(([k, v]) => `${v} ${k}`).join(', ') + '.');
  await refresh();
}

async function confirmVisit(item) {
  const res = await call('patient-app', `api/patients/p-100/appointments/${item.source}/${item.id}/confirm`, { method: 'POST' });
  say(!res.ok ? res.body.error : res.body.state === 'delivered'
    ? `Visit confirmed and written back to ${system(item.source)}.`
    : `${system(item.source)} is not answering. The confirmation is queued and will be retried.`);
  await refresh();
}

async function link(h) {
  const res = await call('care-navigator', 'api/identity/links', {
    method: 'POST', body: JSON.stringify({ source: h.source, localPatient: h.localPatient, personId: 'p-100' }),
  });
  say(res.ok ? `${h.localPatient} linked. Its records are now on Dana's timeline.` : res.body.error);
  await refresh();
}

async function emr(mode) {
  await fetch(`demo/emr/hillcrest/${mode}`, { method: 'POST' });
  say(mode === 'offline' ? 'Hillcrest EMR is now offline.' : 'Hillcrest EMR is back. Queued write-backs were sent.');
  await refresh();
}

$('lakeside').onclick = () => deliver('lakeside');
$('hillcrest').onclick = () => deliver('hillcrest');
$('offline').onclick = () => emr('offline');
$('online').onclick = () => emr('online');
$('snoop').onclick = async () => {
  const res = await call('patient-app', 'api/patients/p-200/timeline');
  say(`Dana's app asked for Sam's timeline: HTTP ${res.status}. ${res.body.error || ''}`);
  await refresh();
};
$('cross').onclick = async () => {
  const res = await call('lakeside-emr', 'api/feeds/hillcrest/bundle', { method: 'POST', body: '{"resourceType":"Bundle","entry":[]}' });
  say(`Lakeside token on the Hillcrest feed: HTTP ${res.status}. ${res.body.error || ''}`);
  await refresh();
};
$('reset').onclick = async () => {
  await fetch('demo/reset', { method: 'POST' });
  fill('outcomes', [], 'Nothing delivered yet.');
  say('Demo reset. Start with step 1.');
  await refresh();
};

refresh();
setInterval(() => { if (!document.hidden) refresh(); }, 4000);
