const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let cfg = null;
let cur = null;
let timer = null;

const GUIDED = [
  { variant: 'original', fresh: true, label: 'cold run on the original page' },
  { variant: 'original', ensureCache: true, label: 'cached run on the original page' },
  { variant: 'renamed', ensureCache: true, label: 'cached run on the page with renamed labels' },
  { variant: 'menu', ensureCache: true, label: 'cached run on the page with controls in a menu' },
];

async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
  return r.json();
}

document.querySelectorAll('.tab').forEach((b) => (b.onclick = () => {
  document.querySelectorAll('.tab').forEach((x) => x.classList.toggle('on', x === b));
  for (const t of ['run', 'cache', 'eval', 'about']) $('tab-' + t).hidden = t !== b.dataset.tab;
  if (b.dataset.tab === 'cache') loadCache();
  if (b.dataset.tab === 'eval') loadEval();
}));

function render(run) {
  $('runpanel').hidden = false;
  const st = $('status');
  st.textContent = run.status;
  st.className = 'badge ' + run.status;
  st.dataset.run = run.id;
  $('runinfo').textContent = `Page version: ${run.variant}. Plan cache: ${run.cacheState}.${run.note ? ' ' + run.note : ''}`;
  $('plannerlabel').textContent = `Control choice by: ${run.plannerLabel}`;
  const m = run.metrics;
  $('metrics').innerHTML = [`page reads: ${m.perceptions}`, `decisions: ${m.decisions}`, `model calls: ${m.modelCalls}`, `time: ${m.ms ? m.ms + ' ms' : '...'}`].map((t) => `<div>${t}</div>`).join('');
  $('steps').innerHTML = run.steps.map((s) => `<li>${s.shot !== null ? `<img alt="screenshot after step ${s.i + 1}" src="/api/runs/${run.id}/shot/${s.shot}">` : ''}<div><b>${esc(s.what)}</b><span class="src ${s.source}">${s.source}</span><br><span class="${s.ok ? 'okt' : 'fail'}">${s.ok ? 'ok' : 'FAILED'}</span> ${esc(s.note)} <small>${s.ms} ms</small></div></li>`).join('');
  $('repairs').innerHTML = run.repairs.length ? '<h3>Repairs recorded</h3>' + run.repairs.map((r) => `<div class="repair"><b>${r.tier}</b> at step ${r.step + 1}: ${esc(r.was)} &rarr; ${esc(r.now)}</div>`).join('') : '';
  const live = ['queued', 'running', 'paused'].includes(run.status);
  $('pausebtn').disabled = !live || run.status === 'paused';
  $('stepbtn').disabled = run.status !== 'paused';
  $('resumebtn').disabled = run.status !== 'paused';
  $('stopbtn').disabled = !live;
  document.querySelectorAll('.tryit-b, #runbtn').forEach((b) => (b.disabled = live));
}

function poll() {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    cur = await api('/api/runs/' + cur.id);
    render(cur);
    if (['queued', 'running', 'paused'].includes(cur.status)) poll();
  }, 300);
}

async function start(body) {
  cur = await api('/api/run', body);
  if (cur.error) {
    $('runpanel').hidden = false;
    $('status').textContent = 'failed';
    $('status').className = 'badge failed';
    $('runinfo').textContent = cur.error;
    return;
  }
  render(cur);
  poll();
}

async function ctl(act) {
  if (!cur) return;
  cur = await api(`/api/runs/${cur.id}/${act}`, {});
  render(cur);
  poll();
}
$('pausebtn').onclick = () => ctl('pause');
$('stepbtn').onclick = () => ctl('step');
$('resumebtn').onclick = () => ctl('resume');
$('stopbtn').onclick = () => ctl('stop');

function guidedGoal() {
  return cfg.goals[0].text;
}

document.querySelectorAll('.tryit-b').forEach((b) => (b.onclick = () => {
  const g = GUIDED[Number(b.dataset.i)];
  start({ goal: guidedGoal(), variant: g.variant, useCache: true, heal: true, fresh: !!g.fresh, ensureCache: !!g.ensureCache, planner: 'rules', delayMs: 450 });
}));

$('runbtn').onclick = () => start({ goal: $('goal').value, variant: $('variant').value, useCache: $('usecache').checked, heal: $('heal').checked, planner: $('planner').value, delayMs: 450 });
$('variant').onchange = () => ($('targetlink').href = '/target/?v=' + $('variant').value);
$('goalsel').onchange = () => ($('goal').value = cfg.goals[Number($('goalsel').value)].text);

async function loadCache() {
  const list = await api('/api/cache');
  $('cachelist').innerHTML = list.length
    ? list.map((e) => `<div class="panel"><b>${esc(e.goal)}</b><br><small>recorded on: ${e.recordedOn} &middot; cache hits: ${e.hits} &middot; repairs: ${e.repairs.length}</small><table><tr><th>#</th><th>step</th><th>control</th><th>selector</th></tr>${e.steps.map((s, i) => `<tr><td>${i + 1}</td><td>${esc(s.action.kind)}: ${esc(s.action.intent || s.action.value)}</td><td>${s.locator ? esc(s.locator.role + ' "' + s.locator.name + '"') : 'text check'}</td><td>${s.locator && s.locator.css ? '<code>' + esc(s.locator.css) + '</code>' : '-'}</td></tr>`).join('')}</table>${e.repairs.map((r) => `<div class="repair"><b>${r.tier}</b> on ${r.variant}, step ${r.step + 1}: ${esc(r.was)} &rarr; ${esc(r.now)}</div>`).join('')}</div>`).join('')
    : '<p>The cache is empty. Run a goal first.</p>';
}
$('cachereset').onclick = async () => {
  await api('/api/cache/reset', {});
  loadCache();
};

let evalTimer = null;
function drawEval(s) {
  $('evalbtn').disabled = s.running;
  $('evalstatus').textContent = s.running ? `running ${s.done}/${s.total || '?'}` : s.error ? 'error: ' + s.error : '';
  if (s.report) {
    const S = s.report.summary;
    const cell = (k) => `${S[k].pass}/${S[k].total}`;
    $('evaltable').innerHTML = `<table id="evaltbl"><tr><th>Page version</th><th>Cold plan</th><th>Cache, no healing</th><th>Cache + healing</th></tr>${['original', 'renamed', 'restructured', 'menu', 'all'].map((v) => `<tr><td>${v}</td><td>${cell('cold/' + v)}</td><td>${cell('cache-no-heal/' + v)}</td><td>${cell('cache-heal/' + v)}</td></tr>`).join('')}</table>
<table><tr><th>Arm</th><th>Page reads</th><th>Decisions</th></tr>${['cold', 'cache-no-heal', 'cache-heal'].map((a) => `<tr><td>${a}</td><td>${S[a + '/all'].perceptions}</td><td>${S[a + '/all'].decisions}</td></tr>`).join('')}</table>
<p class="hint">Wrong-expectation controls that failed as they should: ${s.report.controls.filter((c) => c.failedAsExpected).length}/${s.report.controls.length}</p>`;
    $('gate').textContent = 'Regression gate: ' + (s.report.gate.ok ? 'PASS' : 'FAIL: ' + s.report.gate.reasons.join('; '));
  }
}
async function loadEval() {
  const s = await api('/api/eval');
  drawEval(s);
  if (s.running) {
    clearTimeout(evalTimer);
    evalTimer = setTimeout(loadEval, 800);
  }
}
$('evalbtn').onclick = async () => {
  drawEval(await api('/api/eval/run', {}));
  loadEval();
};

(async () => {
  cfg = await api('/api/config');
  $('goaltext').textContent = cfg.goals[0].text;
  $('goalsel').innerHTML = cfg.goals.map((g, i) => `<option value="${i}">${esc(g.title)}</option>`).join('');
  $('goal').value = cfg.goals[0].text;
  $('variant').innerHTML = cfg.variants.map((v) => `<option>${v}</option>`).join('');
  if (cfg.llm) $('planner').innerHTML += '<option value="llm">LLM via the shared gateway (labelled)</option>';
})();
