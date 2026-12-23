'use strict';
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const say = (text) => { $('#msg').textContent = text || ''; $('#msg').hidden = !text; };

async function api(path, body) {
  const res = await fetch(path, body ? { method: 'POST', body: JSON.stringify(body) } : undefined);
  const data = await res.json().catch(() => ({ error: `The app did not answer (${res.status}). Try again.` }));
  if (!res.ok) throw new Error(data.error);
  return data;
}

function act(fn) {
  return async (event) => {
    if (event) event.preventDefault();
    say('');
    try { await fn(event); } catch (e) { say(e.message); }
  };
}

function render(state) {
  $('#site').textContent = state.site;
  $('#planSummary').textContent = state.undecided.length
    ? `${state.undecided.length} folders need your decision before anything moves.`
    : 'Every folder has a decision. Go to Move and verify.';
  $('#planRows').innerHTML = state.plan.map((r) => `
    <div class="card ${r.choices && !r.decision ? 'open' : ''}">
      <h3>${r.kind === 'drive' ? 'Site members become shared drive members' : esc(r.path)}</h3>
      <div class="scroll"><table><thead><tr><th>Group or person</th><th>SharePoint</th><th>Shared Drive</th></tr></thead><tbody>
      ${r.grants.map((g) => `<tr><td>${esc(g.email)}</td><td>${esc(g.from)}</td><td>${esc(g.to)}${g.note ? `<div class="mute">${esc(g.note)}</div>` : ''}</td></tr>`).join('')}
      </tbody></table></div>
      ${r.issues.map((i) => `<p class="issue">${esc(i)}</p>`).join('')}
      ${r.choices ? `<label>Decision for ${esc(r.path)}<select data-id="${esc(r.id)}"><option value="">Choose</option>
        ${Object.entries(r.choices).map(([k, v]) => `<option value="${esc(k)}" ${r.decision === k ? 'selected' : ''}>${esc(v)}</option>`).join('')}
      </select></label>` : ''}
    </div>`).join('');

  const c = state.check;
  $('#progress').textContent = `${state.run.seen} of ${state.run.total} items processed`;
  $('#verifySummary').textContent = state.run.seen
    ? `${c.matched} of ${c.checked} copied files match SharePoint. ${c.findings.length} items to clean up.`
    : 'Nothing moved yet.';
  $('#findings').innerHTML = c.findings.map((f) => `<tr><td>${esc(f.path)}</td><td>${esc(f.what)}</td><td>${f.fix === 'admin' ? '<span class="mute">Admin: create the Google group</span>' : `<button data-fix="${esc(f.id)}">${f.fix === 'recopy' ? 'Recopy' : 'Mark done by hand'}</button>`}</td></tr>`).join('')
    + state.handled.map((h) => `<tr><td>${esc(h.path)}</td><td class="mute">Done by hand, not checked by the script</td><td></td></tr>`).join('')
    || '<tr><td colspan="3" class="mute">Empty</td></tr>';
  $('#log').textContent = state.run.log.join('\n') || 'No run yet.';
}

async function renderForm() {
  const [{ cases, powerFx }, source] = await Promise.all([api('/api/parity'), api('/api/source')]);
  const all = Object.values(source).join('\n');
  const body = (name) => (new RegExp(`^function ${name}\\([\\s\\S]*?^}`, 'm').exec(all) || [''])[0];
  const show = (r) => (r.ok === false ? 'Rejected' : `${r.approver}${r.rush ? ', rush' : ''}`);
  $('#paritySummary').textContent = `${cases.filter((c) => c.same).length} of ${cases.length} recorded cases match.`;
  $('#parity').innerHTML = cases.map((c) => `<tr><td>${esc(c.name)}</td><td>${esc(show(c.expect))}</td><td>${esc(show(c.got))}</td><td class="good">${c.same ? 'Yes' : 'No'}</td></tr>`).join('');
  $('#formulas').innerHTML = powerFx.map((p) => `<div class="card"><h3>${esc(p.control)}</h3><div class="pair">
    <div><div class="mute">Power Fx</div><pre>${esc(p.rule)}</pre></div>
    <div><div class="mute">Apps Script</div><pre>${esc(body(p.fn))}</pre></div></div></div>`).join('');
}

document.querySelectorAll('nav button').forEach((b) => b.addEventListener('click', () => {
  say('');
  document.querySelectorAll('nav button').forEach((x) => x.classList.toggle('on', x === b));
  document.querySelectorAll('main section').forEach((s) => { s.hidden = s.id !== b.dataset.tab; });
}));

$('#reset').addEventListener('click', act(async () => { render(await api('/api/reset', {})); $('#result').innerHTML = ''; }));
$('#run').addEventListener('click', act(async () => render(await api('/api/run', {}))));
$('#planRows').addEventListener('change', act(async (e) => {
  if (e.target.value) render(await api('/api/decide', { id: e.target.dataset.id, choice: e.target.value }));
}));
$('#findings').addEventListener('click', act(async (e) => {
  if (e.target.dataset.fix) render(await api('/api/fix', { id: e.target.dataset.fix }));
}));
$('#request').addEventListener('submit', act(async (e) => {
  const r = await api('/api/request', Object.fromEntries(new FormData(e.target)));
  $('#result').innerHTML = r.ok
    ? `<div class="card"><h3>${esc(r.id)} sent to ${esc(r.approver)}${r.rush ? ' as a rush' : ''}</h3>
       <div class="mute">Row added to the Requests sheet</div><pre>${esc(r.row.join(' | '))}</pre>
       <div class="mute">Email the script sends</div><pre>${esc(`To: ${r.mail.to}\nSubject: ${r.mail.subject}\n\n${r.mail.body}`)}</pre></div>`
    : `<div class="card open">${r.errors.map((x) => `<p class="issue">${esc(x)}</p>`).join('')}</div>`;
}));

act(async () => { render(await api('/api/state')); await renderForm(); })();
