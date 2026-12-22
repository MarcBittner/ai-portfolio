@verbatim
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prescription hand-off desk</title>
<style>
  :root { --ink:#17212b; --mute:#5b6875; --line:#d9dfe5; --bg:#f4f6f8; --card:#fff; --accent:#0b6e6e; --bad:#a32d2d; --warn:#8a5a00; --good:#1d6b36; }
  * { box-sizing:border-box; }
  body { margin:0; font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif; color:var(--ink); background:var(--bg); }
  main { max-width:1040px; margin:0 auto; padding:16px; }
  h1 { font-size:22px; margin:4px 0; } h2 { font-size:16px; margin:0 0 8px; }
  p { margin:0 0 8px; } .mute { color:var(--mute); }
  section { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:14px; margin-top:14px; }
  .row { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-bottom:8px; }
  button, select { font:inherit; max-width:100%; border-radius:6px; border:1px solid var(--line); background:#fff; color:var(--ink); padding:5px 10px; }
  button { cursor:pointer; } button.go { background:var(--accent); border-color:var(--accent); color:#fff; }
  .scroll { overflow-x:auto; }
  table { border-collapse:collapse; width:100%; font-size:14px; }
  th, td { text-align:left; padding:6px 10px 6px 0; border-bottom:1px solid var(--line); vertical-align:top; white-space:nowrap; }
  td.wrap { white-space:normal; min-width:220px; }
  #rx td:last-child button { margin:0 4px 4px 0; }
  #sql { margin-top:8px; white-space:pre-wrap; }
  th { font-weight:600; color:var(--mute); }
  .tag { display:inline-block; border-radius:99px; padding:0 8px; border:1px solid currentColor; font-size:13px; }
  .sent,.filled,.shipped { color:var(--good); } .retrying { color:var(--warn); } .rejected,.needs_person { color:var(--bad); }
  pre { background:#10202b; color:#e5eef5; padding:10px; border-radius:6px; overflow-x:auto; font-size:12.5px; margin:0; max-height:260px; }
  #notice { position:sticky; top:0; z-index:2; background:#fff7e0; border:1px solid #e8d28a; border-radius:6px; padding:8px 12px; margin-top:10px; }
</style>
</head>
<body>
<main>
  <h1>Prescription hand-off desk</h1>
  <p>A telehealth brand sends a patient case. A clinician approves it. The prescription goes to a pharmacy whose API sometimes drops replies, goes down or sends the same update twice. This desk makes sure the patient gets one order, and shows what failed. All patients, brands and clinicians are invented.</p>
  <p class="mute">Laravel REST API on PostgreSQL. <span id="counts"></span></p>
  <div id="notice" role="status">Start with step 1.</div>

  <section>
    <h2>1. A partner brand sends a case</h2>
    <div class="row">
      <button class="go" id="send">Send new case</button>
      <button id="resend" disabled>Send the same request again</button>
      <button id="reset">Reset sample data</button>
    </div>
    <pre id="api">POST /api/v1/cases
The request and response appear here.</pre>
  </section>

  <section>
    <h2>2. Clinician review queue</h2>
    <div class="row">
      <label for="mode">Pharmacy behaviour</label>
      <select id="mode">
        <option value="ok">Answers normally</option>
        <option value="reply_lost">Takes the order but the reply is lost</option>
        <option value="down">Is down (503)</option>
        <option value="reject">Rejects the prescription</option>
      </select>
      <label for="clinician">Approve as</label>
      <select id="clinician"></select>
    </div>
    <div class="scroll"><table><thead><tr><th>Case</th><th>Brand</th><th>Patient</th><th>State</th><th>Care area</th><th>Medication</th><th></th></tr></thead><tbody id="waiting"></tbody></table></div>
  </section>

  <section>
    <h2>3. Prescriptions sent to the pharmacy</h2>
    <p class="mute">A failed send is retried after 2, 4, 8 and 16 minutes, then handed to a person. A rejection is never retried.</p>
    <div class="scroll"><table><thead><tr><th>Case</th><th>Medication</th><th>Status</th><th>Attempts</th><th>Pharmacy received</th><th>Last update</th><th>Actions</th></tr></thead><tbody id="rx"></tbody></table></div>
  </section>

  <section>
    <h2>4. Errors, grouped by cause</h2>
    <div class="scroll"><table><thead><tr><th>Error</th><th>Times</th><th>Last case</th><th>What to do</th></tr></thead><tbody id="incidents"></tbody></table></div>
  </section>

  <section>
    <h2>5. Is the queue query still fast?</h2>
    <p class="mute">Runs EXPLAIN ANALYZE on the queue query, once as written and once with index scans turned off.</p>
    <div class="row"><button class="go" id="plan">Run the query plan</button></div>
    <div class="scroll"><table><thead><tr><th></th><th>Scan</th><th>Index</th><th>Pages read</th><th>Rows thrown away</th><th>Time</th></tr></thead><tbody id="planrows"></tbody></table></div>
    <pre id="sql" hidden></pre>
  </section>
  <p class="mute">No sign-in in this demo. The pharmacy is a stand-in inside the same app.</p>
</main>
<script>
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const say = text => { $('notice').textContent = text; };
let last = null;

async function call(path, body, headers = {}) {
  const res = await fetch(path, { method: body === undefined ? 'GET' : 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...headers },
    body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json().catch(() => ({ message: 'The server did not answer with JSON.' }));
  return { ok: res.ok, status: res.status, data };
}

const empty = (cols, text) => `<tr><td colspan="${cols}" class="mute wrap">${text}</td></tr>`;

async function refresh() {
  const { data } = await call('/api/v1/desk');
  $('mode').value = data.pharmacy_mode;
  $('counts').textContent = `${data.waiting_total} cases waiting for review.`;
  if (!$('clinician').options.length) {
    $('clinician').innerHTML = data.clinicians.map(c => `<option value="${c.id}">${esc(c.name)} (licensed ${esc(c.states.replaceAll(',', ', '))})</option>`).join('');
  }
  $('waiting').innerHTML = data.waiting.map(c => `<tr><td>${esc(c.external_ref)}</td><td>${esc(c.partner)}</td><td>${esc(c.patient_ref)}</td><td>${esc(c.state)}</td><td>${esc(c.category)}</td><td>${esc(c.medication)}</td>
    <td><button class="go" data-approve="${c.id}" data-ref="${esc(c.external_ref)}">Approve and send</button></td></tr>`).join('') || empty(7, 'Nothing is waiting.');
  $('rx').innerHTML = data.prescriptions.map(r => {
    const open = r.status === 'retrying';
    const update = ['sent', 'filled', 'shipped', 'retrying'].includes(r.status);
    return `<tr><td>${esc(r.external_ref)}</td><td>${esc(r.medication)}</td><td><span class="tag ${r.status}">${esc(r.status.replace('_', ' '))}</span></td><td>${r.attempts}</td>
      <td>${r.times_received ? (r.times_received === 1 ? 'once, 1 order' : r.times_received + ' times, 1 order') : 'not received'}</td>
      <td>${r.last_update ? esc(r.last_update + ': ' + r.last_update_result.replace('_', ' ')) : ''}</td>
      <td class="wrap">${open ? `<button data-retry="${r.id}">Retry now</button> ` : ''}${update ? `<button data-update="filled" data-rx="${r.id}">Pharmacy says filled</button> <button data-update="shipped" data-rx="${r.id}">Pharmacy says shipped</button>` : ''}</td></tr>`;
  }).join('') || empty(7, 'No prescriptions yet. Approve a case in step 2.');
  $('incidents').innerHTML = data.incidents.map(i => `<tr><td>${esc(i.title)}</td><td>${i.occurrences}</td><td>#${i.last_case_id}</td><td class="wrap">${esc(i.playbook)}</td></tr>`).join('') || empty(4, 'No errors yet.');
}

async function submit() {
  const { key, body } = last;
  const res = await call('/api/v1/cases', body, { 'X-Partner-Key': 'demo-skin', 'Idempotency-Key': key });
  $('api').textContent = `POST /api/v1/cases\nX-Partner-Key: demo-skin\nIdempotency-Key: ${key}\n${JSON.stringify(body)}\n\nHTTP ${res.status}\n${JSON.stringify(res.data, null, 2)}`;
  say(res.status === 201 ? `Case ${body.external_ref} was created (201). Now press Send the same request again.`
    : res.data.replayed ? `Same key, same body: the first case came back (200). No second case.` : res.data.message);
  await refresh();
}

$('send').onclick = async () => {
  const n = Date.now().toString().slice(-6);
  last = { key: `ns-${n}`, body: { external_ref: `NS-${n}`, patient_ref: `pt-${n.slice(-4)}`, state: 'CA', category: 'Dermatology', medication: 'Tretinoin 0.025% cream' } };
  $('resend').disabled = false;
  await submit();
};
$('resend').onclick = submit;
$('reset').onclick = async () => {
  say('Rebuilding the sample data. This takes a few seconds.');
  await call('/api/v1/demo/reset', {});
  last = null; $('resend').disabled = true; $('planrows').innerHTML = ''; $('sql').hidden = true;
  await refresh();
  say('Sample data is fresh. Start with step 1.');
};
$('mode').onchange = async () => {
  await call('/api/v1/demo/pharmacy-mode', { mode: $('mode').value });
  say(`Pharmacy behaviour: ${$('mode').selectedOptions[0].text}.`);
};
document.addEventListener('click', async e => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.approve) {
    const res = await call(`/api/v1/cases/${b.dataset.approve}/approve`, { clinician_id: Number($('clinician').value) });
    say(res.ok ? `${b.dataset.ref} approved. Send result: ${res.data.data.status.replace('_', ' ')}. See step 3.` : res.data.message);
  } else if (b.dataset.retry) {
    const res = await call(`/api/v1/prescriptions/${b.dataset.retry}/retry`, {});
    say(res.ok ? `Resent with the same message id. Status: ${res.data.data.status.replace('_', ' ')}.` : res.data.message);
  } else if (b.dataset.update) {
    const res = await call('/api/v1/demo/pharmacy-update', { prescription_id: Number(b.dataset.rx), type: b.dataset.update });
    const words = { applied: 'applied', duplicate_ignored: 'this exact update arrived before, so it was ignored', stale_ignored: 'older than what we have, so it was ignored' };
    say(res.ok ? `Signed update "${b.dataset.update}": ${words[res.data.result]}. Status: ${res.data.status}.` : res.data.message);
  } else return;
  await refresh();
});
$('plan').onclick = async () => {
  const { data } = await call('/api/v1/query-plan');
  const row = (name, p) => `<tr><td>${name}</td><td>${esc(p.scan)}</td><td>${esc(p.index ?? 'none')}</td><td>${p.pages_read}</td><td>${p.rows_thrown_away}</td><td>${p.milliseconds} ms</td></tr>`;
  $('planrows').innerHTML = row('As written', data.with_index) + row('Index scans off', data.index_scans_off);
  $('sql').textContent = `-- ${data.rows_in_table} rows in cases\n${data.sql}`;
  $('sql').hidden = false;
  say(`Query plan done on ${data.rows_in_table} cases. See step 5.`);
};
refresh();
</script>
</body>
</html>
@endverbatim
