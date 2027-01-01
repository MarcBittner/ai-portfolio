const $ = (id) => document.getElementById(id);
const KEY = 'agent-system-api-gate';
const WHEN = {
  BUILD: ['Seen at build', 'the image is not made'],
  BOOT: ['Seen at first boot', 'the phone restarts over and over'],
  CALL: ['Seen at first call', 'the caller gets an error'],
  NEVER: ['Never seen on a bench', 'everything seems to work'],
  NOT_READ: ['Not read', 'left out of the result'],
};

let state = { files: [], before: [], build: 'user', open: 0, cell: 'performTap any' };
let sample = [], base = [], report = null, turn = 0;

function el(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? (e[k] = v) : e.setAttribute(k, v);
  e.append(...children.filter((c) => c !== null && c !== undefined));
  return e;
}

async function call(path, body) {
  let answer;
  try {
    answer = await fetch(path, body && { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(50000) });
  } catch {
    throw new Error('The server did not answer. Your files are still here. Try again.');
  }
  const json = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(json.error || `The server answered ${answer.status}. Try again.`);
  return json;
}

function keep() {
  try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* A full or blocked store only costs the reload. */ }
}
function fail(message) { $('error').textContent = message; $('error').hidden = !message; if (message) $('error').scrollIntoView({ block: 'nearest' }); }

async function check() {
  const mine = ++turn;
  keep();
  $('verdict').setAttribute('aria-busy', 'true');
  try {
    const r = await call('/api/check', { files: state.files, build: state.build });
    if (mine !== turn) return false;
    report = r;
    fail('');
    draw();
    return true;
  } catch (e) {
    if (mine !== turn) return false;
    report = null;
    draw();
    fail(e.message);
    return false;
  } finally {
    if (mine === turn) $('verdict').removeAttribute('aria-busy');
  }
}

function draw() {
  drawFiles();
  for (const r of document.querySelectorAll('[name=build]')) r.checked = r.value === state.build;
  $('result').hidden = $('faults').hidden = !report || !report.methods.length;
  const box = $('verdict');
  if (!report) {
    box.className = 'verdict open';
    $('scope').textContent = 'The last check did not finish.';
    $('verdict-title').textContent = 'No verdict';
    $('headline').textContent = 'Put right what the message below says and check again.';
    $('stages').replaceChildren();
    return;
  }
  const holes = report.cells.some((c) => c.expected !== null && c.expected !== c.reaches) || report.findings.some((f) => f.blocking && !['BUILD', 'BOOT'].includes(f.stage));
  box.className = 'verdict ' + (report.verdict.startsWith('Hold') ? 'hold' : report.verdict.startsWith('Can go in') && !report.findings.length ? 'go' : 'open');
  $('scope').textContent = report.methods.length ? `Service "${report.service || 'not named'}", ${report.methods.length} ${report.methods.length === 1 ? 'method' : 'methods'}, ${state.files.length} files, ${state.build} build` : `${state.files.length} files`;
  $('verdict-title').textContent = report.verdict;
  $('headline').textContent = report.headline;
  $('stages').replaceChildren(...(report.methods.length ? [
    ['Builds', 'Does not build', report.buildOk], ['Boots', 'Does not boot', report.bootOk], ['Access right', 'Access wrong', !holes],
  ].map(([yes, no, ok]) => el('li', { className: ok ? 'ok' : 'no' }, ok ? yes : no)) : []));
  drawMatrix(); drawTrace(); drawFindings();
}

function kind(c) {
  if (c.reaches) return c.expected === false ? ['hole', 'Open'] : ['in', 'Gets in'];
  return c.expected ? ['shut', 'Locked out'] : ['out', 'Kept out'];
}
function stoppedBy(c) {
  const selinux = c.steps.slice(0, -1).some((s) => !s.ok), java = !c.steps.at(-1).ok;
  return selinux && java ? 'by both locks' : selinux ? 'by SELinux only' : 'by Java only';
}

function drawMatrix() {
  const head = el('tr', {}, el('th', { scope: 'col' }, 'Method'), ...report.callers.map((c) => el('th', { scope: 'col' }, c.label, el('small', {}, c.detail))), el('th', { scope: 'col' }, 'Merge?'));
  const rows = report.methods.map((m) => {
    const held = report.holds[m];
    const open = held.length;
    return el('tr', {}, el('th', { scope: 'row' }, m),
      ...report.callers.map((w) => {
        const c = report.cells.find((x) => x.method === m && x.caller === w.id);
        const [cls, text] = kind(c), id = `${m} ${w.id}`;
        return el('td', {}, el('button', { className: cls, ariaPressed: String(state.cell === id), ariaLabel: `${m}, ${w.label}: ${text}`, onclick: () => { state.cell = id; keep(); drawMatrix(); drawTrace(); } },
          text, el('small', {}, c.reaches ? (c.expected === false ? 'should be closed' : 'through every layer') : stoppedBy(c))));
      }),
      el('td', {}, el('span', { className: 'decide ' + (open ? 'no-go' : 'can') }, open ? `Hold: ${open} ${open === 1 ? 'fault' : 'faults'}` : 'Can go in')));
  });
  $('matrix').replaceChildren(el('thead', {}, head), el('tbody', {}, ...rows));
}

function ref(r) {
  const at = state.files.findIndex((f) => f.path === r.path);
  const text = `${r.path.split('/').slice(-2).join('/')}:${r.line}`;
  return at < 0 ? el('span', { className: 'ref' }, text) : el('button', { className: 'ref', title: r.path, onclick: () => openFile(at, r.line) }, text);
}

function drawTrace() {
  const c = report.cells.find((x) => `${x.method} ${x.caller}` === state.cell) || report.cells.find((x) => x.expected !== null && x.expected !== x.reaches) || report.cells[0];
  if (!c) return $('trace').replaceChildren();
  const who = report.callers.find((w) => w.id === c.caller), [cls, text] = kind(c);
  const wish = c.expected === null ? 'There is no contract to judge this against.' : c.expected ? 'The contract gives this caller the method.' : 'The contract does not give this caller the method.';
  const end = { hole: 'The call reaches the work inside system_server.', in: 'The call reaches the work inside system_server.', shut: 'The call never reaches the work.', out: 'The call never reaches the work.' }[cls];
  $('trace').replaceChildren(
    el('h2', {}, `${who.label} calls ${c.method}()`),
    el('p', { className: 'hint' }, who.detail),
    el('ol', { className: 'trace-steps' }, ...c.steps.map((s) => {
      const li = el('li', { className: s.ok ? 'pass' : 'stop' }, el('b', {}, `${s.layer}: ${s.ok ? 'passes' : 'stopped'}`), el('p', {}, s.text), s.ref ? ref(s.ref) : null);
      li.dataset.mark = s.ok ? '→' : '×';
      return li;
    })),
    el('p', { className: 'outcome' }, el('b', { className: 'k ' + cls }, text), ` ${end} ${wish}`),
  );
}

function drawDiff(pre, text) {
  pre.replaceChildren(...text.trimEnd().split('\n').filter((l) => !/^(diff --git|--- )/.test(l)).map((l) => {
    const cls = l.startsWith('+++') || l.startsWith('@@') ? 'at' : l[0] === '+' ? 'add' : l[0] === '-' ? 'del' : '';
    return el('span', { className: cls }, l.startsWith('+++ ') ? l.replace(/^\+\+\+ (b\/)?/, '') : l || ' ');
  }));
}

function drawFindings() {
  const list = report.findings, silent = list.filter((f) => f.stage === 'NEVER' && f.blocking).length;
  const hides = list.some((f) => f.stage === 'BUILD' || f.stage === 'BOOT') && list.length > 1;
  $('faults-hint').textContent = !list.length ? '' : (hides ? 'On a phone the first one hides the rest. ' : '') +
    (silent ? 'The faults marked "Never seen on a bench" let somebody in or act without asking, and no build, boot or demo fails because of them.' : '');
  if (!list.length) return $('findings').replaceChildren(el('li', {}, el('p', { style: 'grid-column:1/-1;margin:0' }, 'Nothing is left. Change a file below to see what would break.')));
  $('findings').replaceChildren(...list.map((f) => {
    const [when, then] = WHEN[f.stage];
    const fix = el('div', { className: 'fix', hidden: true });
    const button = el('button', { onclick: () => showFix(f, button, fix) }, 'Show a fix');
    return el('li', {},
      el('div', { className: 'when ' + f.stage }, when, el('small', {}, f.stage === 'NEVER' && !f.blocking ? 'one lock is missing' : then)),
      el('div', { className: 'finding-body' }, el('h3', {}, f.title), el('p', {}, f.why), el('p', {}, el('b', {}, 'Do: '), f.action), el('div', { className: 'refs' }, ...f.refs.map(ref))),
      f.stage === 'NOT_READ' ? el('span') : button, fix);
  }));
}

async function showFix(f, button, box) {
  if (!box.hidden) { box.hidden = true; button.textContent = 'Show a fix'; return; }
  const mine = turn;
  button.disabled = true; button.textContent = 'Working…';
  let p;
  try { p = await call('/api/fix', { files: state.files, build: state.build, finding: f.id }); } catch (e) { p = { by: 'none', note: e.message }; }
  button.disabled = false; button.textContent = 'Hide the fix';
  if (mine !== turn) return;
  box.hidden = false;
  const source = el('p', {}, el('b', {}, { model: 'From the model. ', rule: 'From a fixed rule. ', none: 'No fix. ' }[p.by]), p.note);
  if (!p.files) return box.replaceChildren(source);
  const diff = el('pre', { className: 'diff', tabIndex: 0 });
  drawDiff(diff, p.diff);
  box.replaceChildren(source, p.why ? el('p', {}, `The model's reason: ${p.why}`) : null, diff, el('button', { onclick: async () => { state.files = p.files; if (await check()) $('verdict').scrollIntoView({ block: 'nearest' }); } }, 'Apply this fix'));
  box.replaceChildren(...[...box.childNodes].filter((n) => n.nodeType === 1));
}

function drawFiles() {
  state.open = Math.min(state.open, Math.max(0, state.files.length - 1));
  const touched = (f) => state.before.find((b) => b.path === f.path)?.text !== f.text;
  $('file-list').replaceChildren(...state.files.map((f, i) => {
    const at = f.path.lastIndexOf('/');
    return el('li', {}, el('button', { ariaCurrent: String(i === state.open), onclick: () => openFile(i) }, el('span', { className: touched(f) ? 'changed' : '' }, f.path.slice(at + 1)), el('small', {}, f.path.slice(0, at + 1))));
  }));
  $('file-select').replaceChildren(...state.files.map((f, i) => el('option', { value: i, selected: i === state.open }, f.path + (touched(f) ? ' (edited)' : ''))));
  const f = state.files[state.open];
  $('editor-name').textContent = f ? f.path : 'No file yet. Add files or create one.';
  if ($('editor').value !== (f?.text ?? '')) $('editor').value = f?.text ?? '';
  $('editor').disabled = $('remove').disabled = $('check').disabled = !f;
  $('patch-text').hidden = true; $('patch-note').textContent = '';
}

function openFile(i, line) {
  state.open = i; keep(); drawFiles();
  const box = $('editor');
  if (!line) return;
  const lines = box.value.split('\n'), from = lines.slice(0, line - 1).join('\n').length + (line > 1 ? 1 : 0);
  box.focus({ preventScroll: true });
  box.setSelectionRange(from, from + (lines[line - 1] || '').length);
  box.scrollTop = Math.max(0, (line - 6) * parseFloat(getComputedStyle(box).lineHeight));
  box.scrollLeft = 0;
  $('editor-name').textContent = `${state.files[i].path}, line ${line}`;
  box.scrollIntoView({ block: 'center' });
}

function load(files, before) {
  state.files = files.map((f) => ({ ...f })); state.before = before.map((f) => ({ ...f })); state.open = 0;
}

$('editor').oninput = () => { const f = state.files[state.open]; if (f) { f.text = $('editor').value; $('saved').textContent = 'Not checked yet'; keep(); } };
$('check').onclick = async () => { const ok = await check(); $('saved').textContent = ok ? `Checked: ${report.verdict}` : ''; if (ok) $('verdict').scrollIntoView({ block: 'nearest' }); };
$('file-select').onchange = (e) => openFile(Number(e.target.value));
for (const r of document.querySelectorAll('[name=build]')) r.onchange = () => { state.build = r.value; check(); };
$('reset').onclick = () => { load(sample, sample); state.build = 'user'; state.cell = 'performTap any'; $('saved').textContent = ''; $('new-file').hidden = true; check(); };
$('empty').onclick = () => { load([], []); $('new-file').hidden = false; $('saved').textContent = ''; check(); };
$('remove').onclick = () => { state.files.splice(state.open, 1); check(); };
$('paste').onclick = () => { $('new-file').hidden = !$('new-file').hidden; if (!$('new-file').hidden) $('new-path').focus(); };
$('new-file').onsubmit = (e) => {
  e.preventDefault();
  const path = $('new-path').value.trim();
  if (!path) return fail('Give the new file a path, for example system/sepolicy/private/my_service.te');
  if (state.files.some((f) => f.path === path)) return fail(`${path} is already there.`);
  fail(''); state.files.push({ path, text: '' }); $('new-path').value = ''; $('new-file').hidden = true; keep(); openFile(state.files.length - 1); $('editor').focus();
};
$('add').onclick = () => $('picker').click();
$('add-folder').onclick = () => $('folder-picker').click();
const READS = /(\.(te|aidl|java|bp|mk|prop|xml|contract)|contract\.txt|service_contexts|seapp_contexts)$/;
$('picker').onchange = $('folder-picker').onchange = async (e) => {
  const all = [...e.target.files]; e.target.value = '';
  const picked = all.filter((f) => READS.test(f.name));
  if (!picked.length) { if (all.length) fail('None of these files is a kind this page reads. See "What you can load" below.'); return; }
  if (picked.reduce((n, f) => n + f.size, 0) > 380000) return fail('These files are more than 380 kB together. Load only what the change touches.');
  for (const p of picked) {
    const text = await p.text();
    const path = p.webkitRelativePath || p.name;
    const same = state.files.filter((f) => f.path === path || f.path.endsWith('/' + path));
    if (same.length === 1) same[0].text = text; else if (!same.length) state.files.push({ path, text }); else return fail(`${path} could replace ${same.length} files here. Open the right one and paste the text.`);
  }
  check();
};
async function patch() {
  try {
    const { patch } = await call('/api/patch', { files: state.files, before: state.before });
    $('patch-note').textContent = patch ? '' : 'Nothing has changed yet.';
    return patch;
  } catch (e) { $('patch-note').textContent = e.message; return ''; }
}
$('patch').onclick = async () => { const text = await patch(); $('patch-text').hidden = !text; if (text) drawDiff($('patch-text'), text); };
$('download').onclick = async () => {
  const text = await patch();
  if (!text) return;
  const a = el('a', { href: URL.createObjectURL(new Blob([text], { type: 'text/plain' })), download: 'agent-service-fixes.patch' });
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  $('patch-note').textContent = 'Saved. Use git apply at the root of the source tree.';
};

(async () => {
  try {
    const s = await call('/api/sample');
    sample = s.files; base = s.base;
    $('base').replaceChildren(...base.map((f) => el('details', {}, el('summary', {}, f.path), el('pre', {}, f.text))));
    let old = null;
    try { old = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* Nothing usable was kept. */ }
    if (old && Array.isArray(old.files) && Array.isArray(old.before)) state = { ...state, ...old }; else load(sample, sample);
    await check();
  } catch (e) { report = null; fail(e.message); }
})();
