const $ = id => document.getElementById(id);
let selected = 'CRM-1001', current = null, lastWrite = null, names = {};

const esc = v => String(v ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const money = v => '$' + Number(v).toLocaleString('en-US');
const newKey = () => crypto.randomUUID().slice(0, 13);

async function api(method, path, { body, headers = {}, show = true } = {}) {
  const sent = { 'X-User': $('user').value, ...headers };
  if (body) sent['Content-Type'] = 'application/json';
  const res = await fetch('/api/v1' + path, { method, headers: sent, body: body && JSON.stringify(body) });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = { title: text }; }
  if (show) log(method, path, sent, body, res, data);
  return { ok: res.ok, status: res.status, data, etag: res.headers.get('ETag') };
}

function log(method, path, sent, body, res, data) {
  const hint = $('log').querySelector('.hint');
  if (hint) hint.remove();
  const headers = Object.entries(sent).filter(([k]) => k !== 'Content-Type').map(([k, v]) => `${k}: ${v}`);
  const replay = res.headers.get('Idempotent-Replayed') ? ' (replayed, nothing changed)' : '';
  const entry = document.createElement('div');
  entry.className = 'entry' + (res.ok ? '' : ' bad');
  entry.innerHTML = `<code><b>${esc(method)} /api/v1${esc(path)}</b></code><pre>${esc(headers.join('\n'))}${body ? '\n' + esc(JSON.stringify(body)) : ''}</pre>
    <b>${res.status}</b>${replay}<pre>${esc(data ? JSON.stringify(data, null, 1) : '')}</pre>`;
  $('log').prepend(entry);
  while ($('log').children.length > 8) $('log').lastChild.remove();
}

const table = (head, rows) => `<tr>${head.map(h => `<th>${h}</th>`).join('')}</tr>` + rows.join('');

async function loadQueue() {
  const { data } = await api('GET', '/cases', { show: false });
  $('cases').innerHTML = table(['CRM id', 'CaseID', 'Client', 'Stage'], data.map(c =>
    `<tr class="pick ${c.id === selected ? 'on' : ''}" data-id="${c.id}"><td>${c.id}</td><td>${c.legacyCaseId}</td><td>${esc(c.client)}</td><td>${esc(c.stage)}</td></tr>`));
  return data;
}

async function loadCase(show = false) {
  const mode = $('legacyMode').value;
  const { ok, data, etag } = await api('GET', `/cases/${encodeURIComponent(selected)}`, { show, headers: mode ? { 'X-Simulate-Legacy': mode } : {} });
  if (!ok) {
    current = null;
    $('title').textContent = `${selected}: ${data.title}`;
    $('record').innerHTML = $('activities').innerHTML = $('legacy').textContent = '';
    return;
  }
  const c = data.record;
  selected = c.id;
  current = { ...data, etag };
  $('title').textContent = `${c.client} (${c.id})`;
  const fields = [['Legacy CaseID', c.legacyCaseId], ['Program', c.program], ['Balance owed', money(c.balanceOwed)], ['Stage', c.stage],
    ['Assigned to', names[c.assignee] ?? c.assignee], ['Form 2848 signed', c.poaSigned ? 'yes' : 'no'], ['Form 433-A received', c.financialsReceived ? 'yes' : 'no'],
    ['Unfiled returns', c.unfiledReturns], ['Version', etag]];
  $('record').innerHTML = fields.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join('');
  $('activities').innerHTML = data.activities.length
    ? data.activities.map(a => `<li>${esc(a.type)}: ${esc(a.summary)} <span class="hint">(${esc(a.actor)}, ${new Date(a.at).toLocaleTimeString()})</span></li>`).join('')
    : '<li class="hint">No activities yet.</li>';
  const l = data.legacy;
  $('legacy').textContent = `${l.status}\n${l.log.join('\n')}` + (l.data ? `\nLast IRS transcript: ${l.data.lastIrsTranscript}` : '\nCase shown from the CRM record only.');
}

async function loadLists() {
  const notes = await api('GET', '/notifications', { show: false });
  $('notifications').innerHTML = table(['#', 'Case', 'To', 'Status', 'Attempts', 'Last error', ''], notes.data.map(n =>
    `<tr><td>${n.id}</td><td>${n.caseId}</td><td>${n.recipient}</td><td>${n.status}</td><td>${n.attempts}</td><td>${esc(n.lastError)}</td>
     <td>${n.status === 'dead' ? `<button data-redeliver="${n.id}">Redeliver</button>` : ''}</td></tr>`));
  const audit = await api('GET', '/audit', { show: false });
  $('audit').innerHTML = audit.ok
    ? table(['Time', 'Who', 'Action', 'Case', 'Outcome', 'Detail'], audit.data.map(a =>
      `<tr><td>${new Date(a.at).toLocaleTimeString()}</td><td>${a.actor}</td><td>${a.action}</td><td>${esc(a.caseId)}</td><td>${a.outcome}</td><td>${esc(a.detail)}</td></tr>`))
    : `<tr><td class="hint">${esc(audit.data.title)}</td></tr>`;
}

async function refresh() {
  await loadQueue();
  await loadCase();
  await loadLists();
}

const casePath = () => `/cases/${encodeURIComponent(selected)}`;

async function write(method, path, options) {
  lastWrite = { method, path, options };
  await api(method, path, options);
  await refresh();
}

const patch = (body, etag = current?.etag) => write('PATCH', casePath(), { body, headers: { 'If-Match': etag ?? '"v1"' } });

$('advance').onclick = () => patch({ stage: current?.nextStage ?? 'Resolved' });
$('stale').onclick = () => patch({ unfiledReturns: 0 }, `"v${(current?.record.version ?? 1) - 1}"`);
$('poa').onclick = () => patch({ poaSigned: true });
$('fin').onclick = () => patch({ financialsReceived: true });
$('add').onclick = () => write('POST', casePath() + '/activities', { body: { type: 'note', summary: $('note').value }, headers: { 'Idempotency-Key': newKey() } });
$('resend').onclick = async () => {
  if (!lastWrite) return;
  await api(lastWrite.method, lastWrite.path, lastWrite.options);
  await refresh();
};
$('call').onclick = async () => {
  if (!current) return;
  const event = { body: { callId: 'call-' + newKey(), legacyCaseId: current.record.legacyCaseId, durationSeconds: 240 } };
  await api('POST', '/telephony/call-events', event);
  await write('POST', '/telephony/call-events', event);
};
$('assign').onclick = () => {
  const mode = $('notify').value;
  return write('PUT', casePath() + '/assignment', {
    body: { assignee: $('assignee').value },
    headers: { 'If-Match': current?.etag ?? '"v1"', ...(mode && { 'X-Simulate-Notify': mode }) },
  });
};
$('reload').onclick = () => loadCase(true);
$('find').onsubmit = async e => {
  e.preventDefault();
  const key = $('key').value.trim();
  if (!key) return;
  selected = key;
  await loadCase(true);
  await loadQueue();
};
$('cases').onclick = async e => {
  const row = e.target.closest('tr[data-id]');
  if (!row) return;
  selected = row.dataset.id;
  await loadQueue();
  await loadCase(true);
};
$('notifications').onclick = async e => {
  const id = e.target.dataset.redeliver;
  if (id) await write('POST', `/notifications/${id}/redeliver`, {});
};
// The data is shared, so the selected case may belong to someone else by now.
async function start() {
  const mine = await loadQueue();
  if (mine.length && !mine.some(c => c.id === selected)) selected = mine[0].id;
  await refresh();
}
$('user').onchange = start;
$('reset').onclick = async () => {
  await api('POST', '/demo/reset', { show: false });
  selected = 'CRM-1001';
  lastWrite = null;
  $('log').innerHTML = '<p class="hint">Sample data reset.</p>';
  await refresh();
};

(async () => {
  const users = await (await fetch('/api/v1/users', { headers: { 'X-User': 'rivera' } })).json();
  names = Object.fromEntries(users.map(u => [u.id, u.name]));
  $('user').innerHTML = users.map(u => `<option value="${u.id}">${esc(u.name)} (${u.role})</option>`).join('');
  await start();
  setInterval(loadLists, 2000);
})();
