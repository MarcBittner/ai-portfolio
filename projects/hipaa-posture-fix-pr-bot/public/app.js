const $ = (id) => document.getElementById(id);
const sid = sessionStorage.sid || (sessionStorage.sid = crypto.randomUUID());
let state = null;
let selected = null;
let shownFile = null;

async function call(path, body) {
  const r = await fetch(path, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ sid, ...body }) } : undefined);
  return r.json();
}
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);

function render() {
  $('score').textContent = state.score;
  $('modelnote').textContent = state.model.configured
    ? `Model notes go through the shared gateway. Model calls left this session: ${state.model.callsLeft}.`
    : 'No model configured: PR notes use the template text.';
  $('findings').innerHTML = state.findings
    .map((f) => `<button class="f ${selected === f.id ? 'sel' : ''}" data-id="${f.id}"><span class="sev ${f.severity}">${f.severity}</span><b>${f.rule}</b> ${esc(f.address)}${f.phi ? ' <span class="phi">patient data</span>' : ''}${f.exception ? '<span class="tag">exception</span>' : ''}<br><span class="small">${esc(f.title)}</span></button>`)
    .join('') || '<p class="small">No findings left.</p>';
  document.querySelectorAll('.f').forEach((b) => (b.onclick = () => { selected = b.dataset.id; render(); detail(); }));
  $('gaptable').innerHTML = '<tr><th>Check</th><th>CIS AWS 1.4</th><th>HIPAA 45 CFR</th><th>Open</th><th>On patient data</th><th>Status</th></tr>' + state.gap.rows
    .map((r) => `<tr><td><b>${r.rule}</b> ${esc(r.title)}</td><td>${esc(r.cis || 'no match')}</td><td>${esc(r.hipaa)}</td><td>${r.open}</td><td>${r.phi}</td><td class="${r.status}">${r.status}</td></tr>`)
    .join('');
  $('priorities').innerHTML = state.gap.priorities
    .map((f) => `<li>${f.phi ? '<span class="phi">patient data</span> ' : ''}<b>${f.severity}</b> ${esc(f.title)} <span class="small">${esc(f.address)}${f.exception ? ', needs an owner decision' : ''}</span></li>`)
    .join('') || '<li>None open.</li>';
  const names = Object.keys(state.files);
  shownFile = shownFile && names.includes(shownFile) ? shownFile : names[0];
  $('filelist').innerHTML = names.map((n) => `<button data-n="${n}">${n}</button>`).join('');
  document.querySelectorAll('#filelist button').forEach((b) => (b.onclick = () => { shownFile = b.dataset.n; render(); }));
  $('filebody').textContent = state.files[shownFile];
}

function diffHtml(d) {
  return d.split('\n').map((l) => `<span class="${l[0] === '+' && !l.startsWith('+++') ? 'add' : l[0] === '-' && !l.startsWith('---') ? 'del' : ''}">${esc(l)}</span>`).join('\n');
}

function detail() {
  const f = state.findings.find((x) => x.id === selected);
  if (!f) { $('detail').innerHTML = '<p class="small">Select a finding.</p>'; return; }
  const iam = f.rule === 'IAM-001' && !f.exception;
  $('detail').innerHTML = `<h2>${f.rule} ${esc(f.address)}</h2>
    <p>${esc(f.title)}. <span class="small">${esc(f.file)}:${f.line}. HIPAA ${esc(f.hipaa)}${f.cis ? ', CIS ' + f.cis : ''}, SOC 2 ${f.soc2}</span><br>${esc(f.detail)}</p>
    <div class="row">
      <button class="primary" id="open">${f.exception ? 'Ask the bot' : 'Open fix PR'}</button>
      ${iam ? '<button id="broad">Simulate a bad proposal (s3:*)</button><button id="model">Let the model propose the actions</button>' : ''}
    </div><div id="pr"></div>`;
  const go = (mode) => async () => {
    $('pr').innerHTML = '<p class="small">Working...</p>';
    pr(f, await call('/api/pr', { findingId: f.id, mode }));
  };
  $('open').onclick = go('deterministic');
  if (iam) { $('broad').onclick = go('broad'); $('model').onclick = go('model'); }
}

function noteHtml(n) {
  if (!n) return '';
  const src = n.source === 'model' ? `Reviewer note written by a model (${esc(n.tier)}${n.label ? ': ' + esc(n.label) : ''})` : `Reviewer note from a template (${esc(n.tier)}${n.label ? ': ' + esc(n.label) : ''})${n.rejected ? '; model text rejected: ' + esc(n.rejected) : ''}`;
  return `<div class="label ${n.source === 'model' ? 'model' : ''}"><b>${src}</b><br>${esc(n.text)}</div>`;
}

function pr(f, r) {
  let h = '';
  if (r.proposal) h += `<div class="label"><b>Proposal from ${esc(r.proposal.source)}</b>${r.proposal.tier ? ` (${esc(r.proposal.tier)}${r.proposal.label ? ': ' + esc(r.proposal.label) : ''})` : ''}<br>actions: ${esc(JSON.stringify(r.proposal.actions))}${r.proposal.raw ? `<br><span class="small">raw: ${esc(r.proposal.raw)}</span>` : ''}</div>`;
  if (r.blocked) h += `<div class="label"><b>Blocked.</b> ${esc(r.blocked)}</div>`;
  if (r.refused) h += `<div class="label"><b>No PR opened.</b> ${esc(r.exception)}.<br>Exception request filed: <i>${esc(r.issue.title)}</i></div>${noteHtml(r.note)}`;
  if (r.pr) {
    const p = r.pr;
    h += `<p><b>${esc(p.title)}</b><br><span class="small">branch ${esc(p.branch)}; score ${p.scoreBefore} to ${p.scoreAfter}</span></p><p>${esc(p.summary)}</p>${noteHtml(r.note)}<pre>${diffHtml(p.diff)}</pre>`;
    h += p.checks.map((c) => `<div class="chk ${c.ok ? 'ok' : 'no'}">${esc(c.name)}: <span class="small">${esc(c.detail)}</span></div>`).join('');
    h += p.passed
      ? '<div class="row"><button class="primary" id="ok">Approve and merge</button><button id="no">Close</button></div>'
      : '<div class="label"><b>Gate failed.</b> The PR is not opened for review; a human never sees an unchecked change.</div>';
  }
  $('pr').innerHTML = h;
  if ($('ok')) $('ok').onclick = async () => {
    const d = await call('/api/decide', { findingId: f.id, approve: true });
    if (d.error) { $('pr').innerHTML = `<div class="label">${esc(d.error)}</div>`; return; }
    state = { ...state, ...d }; selected = null; render(); $('detail').innerHTML = `<div class="label"><b>Merged.</b> ${esc(f.id)} is fixed in the repo; the scanner re-ran and the score is ${d.score}.</div>`;
  };
  if ($('no')) $('no').onclick = async () => { await call('/api/decide', { findingId: f.id, approve: false }); $('pr').innerHTML = ''; };
}

async function load() {
  state = await call(`/api/state?sid=${sid}`);
  render();
  const e = await call('/api/eval');
  $('evaltext').textContent = e.text;
}

$('download').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([state.gap.markdown], { type: 'text/markdown' }));
  a.download = 'gap-analysis.md';
  a.click();
  URL.revokeObjectURL(a.href);
};
$('reset').onclick = async () => { state = await call('/api/reset', {}); selected = null; render(); detail(); };
load();
