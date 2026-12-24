const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const STATUS = {
  READY: ['good', 'Ready for a decision'], REVIEW: ['warn', 'An examiner has to look'], MUST_RETURN: ['bad', 'Cannot be approved'],
  SECOND: ['warn', 'Waits for a second examiner'], HELD: ['bad', 'Held for support'], CHECKING: ['', 'Being checked'],
  DECIDING: ['', 'Being finished'], APPROVED: ['good', 'Approved'], RETURNED: ['', 'Returned to the filer'],
};
const RESULT = { PASS: ['good', '✓ Passes'], REVIEW: ['warn', '? Look'], FAIL: ['bad', '✕ Fails'] };
const STEP = {
  ReadDocument: 'Read the document', CheckApplication: 'Check the application', WaitForDecision: 'Open it for a decision',
  IssueAccess: 'Issue the access number', ReturnToFiler: 'Write the return letter',
};
const WHO = { 'examiner-a': 'Examiner A', 'examiner-b': 'Examiner B', support: 'Support', filer: 'Filer', pipeline: 'Pipeline' };
const ACTION = {
  SUBMITTED: 'Application received', REPLACED: 'New document received', CHECKED_AGAIN: 'Checked again', DECIDED: 'Decision',
  APPROVED: 'Access issued', RETURNED: 'Returned to the filer', HELD: 'Held for support', RUN_AGAIN: 'Run again from the failed step',
};

const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
let room = store.get('filer-room');
if (!/^[a-z0-9]{16,40}$/.test(room ?? '')) {
  room = Array.from(crypto.getRandomValues(new Uint8Array(20)), (b) => (b % 36).toString(36)).join('');
  store.set('filer-room', room);
}
let role = 'examiner-a';
let open = null; // the application as it was when this page last read it
let queue = [];
let busy = false;
const tokens = {};

class Refused extends Error { constructor(status, body) { super(body.detail ?? 'The desk did not answer. Reload the page to see what was saved, then try again.'); this.status = status; this.body = body; } }

const LIMIT = 15000; // milliseconds to wait for an answer

async function call(method, path, body, as = role, extra = {}, again = true) {
  let answer;
  try {
    tokens[as] ??= (await (await fetch('/v1/token', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role: as, room }), signal: AbortSignal.timeout(LIMIT) })).json()).access_token;
    answer = await fetch(path, {
      method, headers: { Authorization: `Bearer ${tokens[as]}`, ...(body && { 'Content-Type': 'application/json' }), ...extra }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(LIMIT),
    });
  } catch { throw new Refused(0, {}); }
  if (answer.status === 401 && again) { delete tokens[as]; return call(method, path, body, as, extra, false); }
  const data = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Refused(answer.status, data);
  return data;
}

/** buttons: [label, function] */
function say(kind, text, ...buttons) {
  $('notice').innerHTML = text ? `<div class="${kind}"><p>${esc(text)}</p>${buttons.length ? `<div class="row">${buttons.map(([l], i) => `<button data-say="${i}" class="plain">${esc(l)}</button>`).join('')}</div>` : ''}</div>` : '';
  $('notice').querySelectorAll('[data-say]').forEach((b) => b.addEventListener('click', () => act(buttons[b.dataset.say][1])));
  if (text) { $('notice').focus({ preventScroll: true }); $('notice').scrollIntoView({ block: 'nearest' }); }
}

let waiting = null; // the last change of page or role asked for while something else ran

async function act(run, keep) {
  if (busy) { if (keep) waiting = run; return; }
  busy = true;
  try { await run(); } catch (e) { if (!(e instanceof Refused)) throw e; explain(e, run); } finally { busy = false; }
  if (waiting) { const next = waiting; waiting = null; await act(next); }
}

function explain(e, run) {
  if (e.status === 409 && e.body.version) return say('bad', e.message, [`Show document version ${e.body.version}`, () => show(open.number)]);
  if (e.status === 409) return say('bad', e.message, ['Show it as it is now', () => show(open.number)]);
  if (e.status === 403) {
    const need = { 'applications:decide': 'examiner-a', 'runs:redrive': 'support', 'audit:verify': 'support', 'applications:submit': 'filer' };
    const next = e.message.includes('second examiner') ? (role === 'examiner-a' ? 'examiner-b' : 'examiner-a') : need[Object.keys(need).find((s) => e.message.includes(`scope ${s}`))];
    const text = e.message.startsWith('This needs') ? `${WHO[role]} may not do this. ${e.message}` : e.message;
    return say('warn', text, [`Go on as ${WHO[next]}`, async () => { setRole(next); await refreshToken(); await run(); }]);
  }
  if (e.status === 404) return say('warn', `${e.message} The demo may have started over.`, ['Show the list', () => show(null)]);
  say('bad', e.message);
}

/** Only an examiner's page holds the decision token. Take it over only if this page still shows the current run. */
async function refreshToken() {
  const now = await call('GET', `/v1/applications/${open.number}`);
  if (now.run === open.run) open.token = now.token;
}

function setRole(next) { role = next; $('role').value = next; }

async function show(number, keep) {
  queue = await call('GET', '/v1/applications');
  const wanted = number ?? queue[0].number;
  open = await call('GET', `/v1/applications/${encodeURIComponent(wanted)}`);
  if (location.hash !== `#${wanted}`) history[number ? 'pushState' : 'replaceState'](null, '', `#${wanted}`);
  drawQueue();
  drawDetail();
  if (!keep) say();
}

function drawQueue() {
  $('queue').innerHTML = queue.map((a) => `<li><a href="#${a.number}" ${a.number === open.number ? 'aria-current="true"' : ''}><b>${esc(a.entity)}</b>
    <span class="soft">${a.number}</span> <span class="mark ${STATUS[a.status][0]}">${STATUS[a.status][1]}</span></a></li>`).join('');
  $('pick').innerHTML = queue.map((a) => `<option value="${a.number}" ${a.number === open.number ? 'selected' : ''}>${esc(a.entity)}: ${STATUS[a.status][1]}</option>`).join('');
}

function summary(d) {
  const passed = d.checks.filter((c) => c.result === 'PASS').length;
  const count = `${passed} of ${d.checks.length} checks pass on document version ${d.version}.`;
  const names = (r) => d.checks.filter((c) => c.result === r).map((c) => c.title).join(', ');
  const last = d.decisions.at(-1);
  switch (d.status) {
    case 'MUST_RETURN': return `${count} Fails: ${names('FAIL')}.`;
    case 'REVIEW': return `${count} Open: ${names('REVIEW')}. Two examiners have to agree.`;
    case 'SECOND': return `${WHO[last.examiner]} approved it: "${last.note}" Another examiner has to agree.`;
    case 'HELD': return `${STEP[d.failure.step]} stopped: ${d.failure.cause}`;
    case 'APPROVED': return `Access number ${d.access_numbers.join(', ')}. Decided on document version ${d.version}.`;
    case 'RETURNED': return `The filer has the letter below and can send a corrected document.`;
    default: return count;
  }
}

function drawDetail() {
  const d = open;
  const [tone, word] = STATUS[d.status];
  $('detail').innerHTML = `
    <div class="band ${tone}"><h2>${esc(d.form.entity)}</h2><p><span class="mark ${tone}">${word}.</span> ${esc(summary(d))}</p>
      <p class="soft">${d.number}, submitted ${d.submitted_on}. Fingerprint of the form and document: <code>${d.evidence.slice(0, 12)}</code></p></div>
    <div class="two"><div>
      ${d.checks.length ? checksPanel(d) : ''}
      ${d.letter ? `<section class="panel"><h2>Letter to the filer</h2><pre>${esc(d.letter)}</pre></section>` : ''}
      ${d.status === 'RETURNED' ? correctPanel(d) : ''}
      ${runPanel(d)}
      ${trailPanel(d)}
    </div><div class="side">${decidePanel(d)}${breakPanel(d)}${documentPanel(d)}</div></div>`;
}

const checksPanel = (d) => `<section class="panel"><h2>What was checked</h2><div class="scroll"><table class="stack">
  <thead><tr><th>Check</th><th>On the form</th><th>In the document</th><th>Result</th></tr></thead><tbody>
  ${d.checks.map((c) => `<tr class="${c.result === 'PASS' ? '' : RESULT[c.result][0]}"><th scope="row" title="${esc(c.rule)}">${esc(c.title)}</th>
    <td data-label="Form">${esc(c.form ?? 'Not asked')}</td>
    <td data-label="Document">${c.document.map((x) => (x.value ? `${esc(x.value)} <span class="soft nowrap">line ${x.line}</span>` : `<span class="soft">${esc(x.label)} missing</span>`)).join('<br>')}</td>
    <td><span class="mark ${RESULT[c.result][0]}">${RESULT[c.result][1]}</span><br><span class="soft">${esc(c.detail)}</span></td></tr>`).join('')}
  </tbody></table></div></section>`;

function decidePanel(d) {
  if (d.status === 'HELD') {
    return `<section class="panel"><h2>Run it again</h2><p>Finished steps are kept. The run goes on from <b>${STEP[d.failure.step]}</b>.</p><button data-do="redrive">Run again from the failed step</button></section>`;
  }
  if (!['READY', 'REVIEW', 'MUST_RETURN', 'SECOND'].includes(d.status)) return '';
  const label = d.status === 'REVIEW' ? 'Why is this fine, or what should the filer change?' : d.status === 'SECOND' ? 'Note (optional for an approval)' : 'Note to the filer (needed to return it when no check fails)';
  return `<section class="panel"><h2>Decide on document version ${d.version}</h2>
    <label>${label}<textarea id="note" rows="2" maxlength="1000"></textarea></label>
    <div class="row"><button data-do="APPROVE">Approve</button><button data-do="RETURN" class="plain">Return to filer</button></div></section>`;
}

const correctPanel = (d) => `<section class="panel"><h2>Send a corrected document</h2>
  <label>As the filer, change what the letter names <textarea id="corrected" class="code" rows="13" maxlength="20000" spellcheck="false">${esc(d.document)}</textarea></label>
  <div class="row"><button data-do="correct">Send corrected document</button></div></section>`;

function breakPanel(d) {
  if (!['READY', 'REVIEW', 'MUST_RETURN', 'SECOND'].includes(d.status)) return '';
  const items = [
    ['replace', 'The filer sends a new document now', 'Your page keeps showing the old one, like any page opened earlier.'],
    ['answer_lost', 'Lose the answer after the access number is saved', d.armed ? 'Set. It happens when you approve.' : 'It happens when you approve.'],
    ['storage_down', 'Take the document storage down', 'The application is read again while storage does not answer.'],
    ['overreach', 'Let the checking step try to delete the document', 'Its policy does not allow that.'],
  ];
  return `<section class="panel"><h2>Break it on purpose</h2><ul class="break">${items.map(([k, l, s]) => `<li><button class="plain" data-break="${k}">${l}</button><span class="soft">${s}</span></li>`).join('')}</ul></section>`;
}

function documentPanel(d) {
  const used = new Set(d.checks.flatMap((c) => c.document.map((x) => x.line)));
  return `<section class="panel"><h2>Document version ${d.version}</h2><pre>${d.document.replace(/\n$/, '').split(/\r\n|\r|\n/).map((l, i) => `<span class="${used.has(i + 1) ? 'used' : ''}"><i>${i + 1}</i>${esc(l)}</span>`).join('')}</pre></section>`;
}

const runPanel = (d) => `<section class="panel"><h2>How it ran</h2><div class="scroll"><table class="stack">
  <thead><tr><th>Step</th><th>Document</th><th>Try</th><th>What happened</th></tr></thead><tbody>
  ${d.attempts.map((a) => `<tr class="${a.error ? 'warn' : ''}"><th scope="row">${STEP[a.step]}</th><td data-label="Document">version ${a.version}</td><td data-label="Try">${a.attempt}</td>
    <td>${a.error ? `<b>${esc(a.error)}</b> ${esc(a.detail)} ${a.wait ? `Next try after ${a.wait} seconds.` : 'No more tries.'}` : a.step === 'IssueAccess' && a.attempt > 1 ? 'Found the number that was already saved and used it.' : 'Done'}</td></tr>`).join('')}
  </tbody></table></div><p class="soft">Tries and waits follow <code>infra/state-machine.asl.json</code>. The waits are written down here, not sat through.</p></section>`;

const trailPanel = (d) => `<section class="panel"><h2>Audit trail</h2><div class="scroll"><table class="stack">
  <thead><tr><th>Row</th><th>Who</th><th>What</th><th>Fingerprint</th></tr></thead><tbody>
  ${d.trail.map((t) => `<tr><th scope="row"><span class="soft phone-only">Row</span> ${t.seq}</th><td>${WHO[t.actor] ?? esc(t.actor)}</td><td>${ACTION[t.action]}${detailOf(t)}</td><td data-label="Fingerprint" class="nowrap"><code>${(t.detail.evidence ?? '').slice(0, 12)}</code></td></tr>`).join('')}
  </tbody></table></div>
  <div class="row"><button data-do="verify">Verify the whole trail</button><button data-tamper="audit" class="plain">Rewrite an audit row</button><button data-tamper="document" class="plain">Rewrite a decided document</button></div>
  <p class="soft">The two rewrite buttons do what somebody with full rights on the database could do. Rows are numbered over all applications, so numbers are missing here.</p></section>`;

function detailOf(t) {
  const x = t.detail;
  if (t.action === 'DECIDED') return `: <b>${x.choice === 'APPROVE' ? 'approve' : 'return'}</b> document version ${x.version}${x.note ? `, "${esc(x.note)}"` : ''}`;
  if (t.action === 'APPROVED') return `: ${esc(x.access)}`;
  if (t.action === 'HELD') return `: ${STEP[x.step]}, ${esc(x.error)}`;
  return x.version ? `, document version ${x.version}` : '';
}

const path = (tail) => `/v1/applications/${open.number}/${tail}`;

async function decide(choice) {
  const note = $('note')?.value ?? '';
  await call('POST', path('decision'), { token: open.token ?? 'none', choice, note });
  await show(open.number, true);
  if (open.status === 'SECOND') return say('good', 'Your approval is recorded. A second examiner has to agree.', ['Go on as the other examiner', async () => { setRole(role === 'examiner-a' ? 'examiner-b' : 'examiner-a'); await show(open.number); }]);
  if (open.status === 'APPROVED') {
    const tries = open.attempts.filter((a) => a.step === 'IssueAccess').length;
    return say('good', `Approved on document version ${open.version}. ${tries > 1 ? `The step ran ${tries} times and there is ${open.access_numbers.length} access number: ${open.access_numbers[0]}.` : `Access number ${open.access_numbers[0]} is issued.`}`);
  }
  say('good', 'Returned. The letter names what the filer has to change.');
}

const DO = {
  APPROVE: () => decide('APPROVE'),
  RETURN: () => decide('RETURN'),
  redrive: async () => {
    await call('POST', path('redrive'));
    await show(open.number, true);
    say('good', `The run went on from the step that failed. It is now: ${STATUS[open.status][1].toLowerCase()}.`);
  },
  correct: async () => {
    await call('PUT', path('document'), { document: $('corrected').value }, 'filer');
    await show(open.number, true);
    say(open.status === 'READY' ? 'good' : 'warn', `Document version ${open.version} was received and checked. ${STATUS[open.status][1]}.`);
  },
  verify: async () => {
    const r = await call('GET', '/v1/audit/verify');
    if (r.problems.length) say('bad', `The trail does not hold. ${r.problems.map((p) => p.text).join(' ')} Reset sample data puts it back.`);
    else say('good', `${r.rows} rows and ${r.decisions} decision${r.decisions === 1 ? '' : 's'} recomputed. They match what was written down.`);
  },
};

async function breakIt(kind) {
  const { version } = await call('POST', `/v1/demo/applications/${open.number}/break`, { kind });
  if (kind === 'replace') return say('warn', `The filer has just sent document version ${version}. This page still shows version ${open.version}. Now press Approve.`, ['Approve', () => decide('APPROVE')]);
  await show(open.number, true);
  if (kind === 'answer_lost') return say('warn', 'Set. The first answer from the access step will be lost after it saved. Now press Approve.');
  say('bad', `${open.form.entity} is held: ${open.failure.cause}`);
}

document.addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.do) act(DO[b.dataset.do]);
  if (b.dataset.break) act(() => breakIt(b.dataset.break));
  if (b.dataset.tamper) act(async () => { const r = await call('POST', '/v1/demo/tamper', { what: b.dataset.tamper }); say('warn', `${r.done} Now press Verify the whole trail.`); });
});
async function reset() { await call('POST', '/v1/demo/reset'); setRole('examiner-a'); await show(null, true); }
$('reset').addEventListener('click', () => act(async () => { await reset(); say('good', 'The sample applications are back as they were.'); }));
$('start').addEventListener('click', () => act(async () => { await show('FA-1001');
  if (open.status === 'APPROVED') return say('warn', 'Harbor Point is already approved, so a new document is not taken.', ['Reset sample data and try it', async () => { await reset(); await breakIt('replace'); }]);
  await breakIt('replace');
}));
$('role').addEventListener('change', () => act(async () => { role = $('role').value; await show(open?.number ?? null); }, true));
$('pick').addEventListener('change', (e) => { location.hash = e.target.value; });
addEventListener('hashchange', () => { const n = location.hash.slice(1); if (n && n !== open?.number) act(() => show(n), true); });
addEventListener('popstate', () => { const n = location.hash.slice(1); if (n && n !== open?.number) act(() => show(n), true); });

let sendKey = crypto.randomUUID?.() ?? `${Date.now()}-key`;
$('own').addEventListener('input', () => { sendKey = crypto.randomUUID?.() ?? `${Date.now()}-key`; });
$('own').addEventListener('submit', (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  act(async () => {
    // The same key goes with the same text, so a second press or a lost answer cannot make a second application.
    const { number } = await call('POST', '/v1/applications', { form: { entity: f.get('entity'), signer: f.get('signer'), tax_number: f.get('tax_number') }, document: f.get('document') }, 'filer', { 'Idempotency-Key': sendKey });
    await show(number, true);
    say(open.status === 'READY' ? 'good' : 'warn', `${number} was received and checked. ${STATUS[open.status][1]}.`);
    scrollTo(0, 0);
  });
});

/** The same wording as the samples in samples.py, signed nine days ago. */
function sampleStatement(entity, signer, tax) {
  const day = (n) => new Date(Date.now() + n * 864e5).toLocaleDateString('en-US', { timeZone: 'UTC', year: 'numeric', month: 'long', day: 'numeric' });
  return `AUTHENTICATION STATEMENT

I, ${signer}, am Managing Member of ${entity}.
I ask for filing access for the applicant and take responsibility for its use.
Tax number on file: ${tax}

Signed: ${signer}
Date signed: ${day(-9)}

NOTARY
Subscribed and sworn before me on ${day(-9)}.
Notary public, commission expires: ${day(700)}
`;
}

async function start() {
  try {
    await show(location.hash.slice(1) || null);
  } catch (e) {
    if (!(e instanceof Refused) || e.status !== 404) throw e;
    await show(null);
  }
  const form = $('own');
  form.entity.value = 'Fern Hollow Advisers LLC';
  form.signer.value = 'Noor Aziz';
  form.tax_number.value = '73-6120945';
  form.elements.document.value = sampleStatement('Fern Hollow Advisers LLC', 'Noor Aziz', '73-6120945');
  const { policies } = await call('GET', '/v1/pipeline');
  $('policies').innerHTML = `<thead><tr><th>Step</th><th>Allowed</th></tr></thead><tbody>${policies.map((p) => `<tr><th scope="row">${esc(p.function)}</th><td>${p.allow.map((a) => `<code>${esc(a.action)}</code> on ${esc(a.on)}`).join('<br>')}</td></tr>`).join('')}</tbody>`;
}
act(start).then(() => { if (!open) $('detail').innerHTML = '<p>The applications did not load. Reload the page in a moment.</p>'; });
