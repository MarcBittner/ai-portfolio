const session = localStorage.session ||= crypto.getRandomValues(new Uint32Array(4)).join('-');
let data, picked = 'closing-docs', message = '';
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const table = (head, rows) => `<div class="scroll"><table><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</table></div>`;

async function act(action, extra = {}) {
  const res = await fetch('api/act', {method: 'POST', headers: {'X-Session': session}, body: JSON.stringify({pipeline: picked, action, ...extra})});
  if (!res.ok) { $('summary').textContent = 'The server refused the request: ' + await res.text(); return; }
  data = await res.json();
  message = data.pipelines.find(p => p.id === picked).message || '';
  draw();
}

function draw() {
  const ps = data.pipelines;
  const left = ps.filter(p => !p.retired);
  const secrets = left.reduce((n, p) => n + 1 + p.otherSecrets.length, 0);
  $('summary').textContent = `${ps.length - left.length} of ${ps.length} pipelines on short-lived credentials. ${secrets} long-lived secrets still stored in the code host. Sample data is invented.`;
  $('pipes').innerHTML = ps.map(p => `<button class="card pipe" data-id="${p.id}" aria-pressed="${p.id === picked}">
    <h2>${esc(p.name)} <span class="mute">${p.cloud}</span></h2>
    <span class="tag ${p.retired ? 'ok' : ''}">${p.retired ? 'Key deleted' : 'Key is ' + p.cloudKey.ageDays + ' days old'}</span>
    <p class="mute">${esc(p.what)}</p></button>`).join('');
  document.querySelectorAll('.pipe').forEach(b => b.onclick = () => { picked = b.dataset.id; message = ''; draw(); });
  drawDetail(ps.find(p => p.id === picked));
}

function drawDetail(p) {
  const planned = !!p.policy;
  let h = `<section class="card"><h2>1. What is stored today: ${esc(p.name)}</h2>
    <p>The key can do this: <strong class="${p.retired ? 'mute' : 'bad'}">${esc(p.keyCanDo)}</strong></p>
    ${table(['Stored secret', 'What it is', 'Age'], [p.cloudKey, ...p.otherSecrets].map(s => [`<code>${s.name}</code>`, esc(s.what), p.retired ? '<span class="good">removed</span>' : s.ageDays + ' days']))}
    <p><button class="act alt" data-do="oldkey">Try the old key</button></p>
    ${message ? `<p role="status" class="${p.retired ? 'good' : 'bad'}">${esc(message)}</p>` : ''}</section>
  <section class="card"><h2>2. Write the replacement role</h2>
    <div class="row">
      <label>Audit log window <select id="window" ${p.retired ? 'disabled' : ''}>${[7, 30, 90].map(d => `<option value="${d}" ${d === p.window ? 'selected' : ''}>${d} days</option>`).join('')}</select></label>
      <label><input type="checkbox" id="wildcard" ${p.wildcard ? 'checked' : ''} ${p.retired ? 'disabled' : ''}> Trust every repository in the organisation</label>
      <button class="act" data-do="plan" ${p.retired ? 'disabled' : ''}>Write least-privilege role</button>
    </div>`;
  if (planned) {
    h += `<h3>The role gets only this</h3>${table(['Action', 'On'], p.policy.map(s => [s.actions.map(a => `<code>${a}</code>`).join('<br>'), `<code>${esc(s.resource)}</code>`]))}
      <h3>Terraform</h3><pre>${esc(p.terraform)}</pre><h3>Pipeline change (GitHub Actions)</h3><pre>${esc(p.workflow)}</pre>`;
  }
  h += `</section><section class="card"><h2>3. Prove it before the key goes</h2>
    <div class="row"><button class="act" data-do="replay" ${planned ? '' : 'disabled'}>Replay 90 days of calls</button>
    <button class="act" data-do="attack" ${planned ? '' : 'disabled'}>Try to break in</button></div>`;
  if (p.replay) {
    const ok = p.replay.filter(r => r.allowed).length;
    h += `<h3>${ok} of ${p.replay.length} calls still work</h3>` + table(['Call', 'Resource', 'Last used', 'New role'], p.replay.map(r => [`<code>${r.action}</code>`, `<code>${esc(r.resource)}</code>`,
      r.count ? r.lastSeenDaysAgo + ' days ago' : 'moved secret', r.allowed ? '<span class="good">Allowed</span>' : '<strong class="bad">Denied: the job would break</strong>']));
  }
  if (p.attacks) {
    const got = p.attacks.filter(a => a.gotIn).length;
    h += `<h3>${p.attacks.length - got} of ${p.attacks.length} break-in attempts refused</h3>` + table(['Attempt', 'Result', 'Why'], p.attacks.map(a => [`${esc(a.name)}<br><code class="mute">${esc(a.subject)}</code>`,
      a.gotIn ? '<strong class="bad">Got in</strong>' : '<span class="good">Refused</span>', esc(a.reason)]));
  }
  h += `</section><section class="card"><h2>4. Delete the old key</h2>`;
  if (p.retired) h += `<p class="good"><strong>Done.</strong> The key and the stored secrets are gone. The job signs in with its own identity and reads each secret when it needs it.</p>`;
  else h += `${p.blockers.length ? `<ul>${p.blockers.map(b => `<li class="bad">${esc(b)}</li>`).join('')}</ul>` : '<p class="good">Every recorded call still works and every attempt was refused.</p>'}
    <button class="act" data-do="retire" ${p.blockers.length ? 'disabled' : ''}>Delete old key</button>`;
  $('detail').innerHTML = h + '</section>';
  $('detail').querySelectorAll('[data-do]').forEach(b => b.onclick = () => act(b.dataset.do, b.dataset.do === 'plan' ? {window: +$('window').value, wildcard: $('wildcard').checked} : {}));
}

$('reset').onclick = () => { picked = 'closing-docs'; act('reset'); };
act('');
