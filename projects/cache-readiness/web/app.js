'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const AWS = 'https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/';
const link = (url, text) => `<a href="${url}" target="_blank" rel="noopener">${esc(text)}</a>`;
let meta = null, state = {nodes: [], points: [], run: null}, points = [], since = 0, lastRun = {}, seenRun = '';
let cleaned = 0;
let liveReport = null, proofKind = 'failover', planName = '';

async function api(path, opt) {
  const res = await fetch(path, opt);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    // A second press of the same button is refused because the first one is still running.
    const own = body.run && body.run.by === state.you;
    const e = new Error(own ? `"${body.run.title}" is already running.` : body.error || res.statusText);
    e.status = res.status; throw e;
  }
  return body;
}
function toast(text) {
  const t = $('#toast');
  t.textContent = text; t.hidden = false;
  clearTimeout(t.timer); t.timer = setTimeout(() => t.hidden = true, 5000);
}
const mib = b => b >= 1048576 ? (b / 1048576).toFixed(1) + ' MiB' : (b / 1024).toFixed(0) + ' KiB';
const count = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
const vclass = v => v === 'fail' ? 'fail' : v === 'warn' ? 'warn' : v === 'pass' ? 'pass' : 'nc';

// ---- report ----
function findingHTML(f, prefix) {
  const src = f.sources.map(s => s.url ? link(s.url, s.text) : esc(s.text)).join('<br>');
  const row = (k, v) => v ? `<dt>${k}</dt><dd>${v}</dd>` : '';
  return `<details class="finding" id="${prefix}-${f.id}">
  <summary><span><span class="pill ${vclass(f.verdict)}">${esc(f.verdict)}</span></span><span class="id">${f.id}</span>
  <span><b>${esc(f.title)}</b><span class="s">${esc(f.summary)}</span></span></summary>
  <div class="body"><dl>
  ${row('Measured', esc(f.measured || ''))}
  ${row('Rule', esc(f.threshold))}
  ${row('Source', src)}
  ${row('Evidence', f.evidence && f.evidence.length ? '<ul>' + f.evidence.map(e => `<li>${esc(e)}</li>`).join('') + '</ul>' : '')}
  ${row('Not checked', (f.not_checked_parts || []).map(esc).join('<br>'))}
  ${row('Fix', f.fix && f.verdict !== 'pass' ? `<pre>${esc(f.fix)}</pre>` : '')}
  ${row('Does not prove', esc(f.does_not_prove))}
  </dl>${f.proof ? `<a class="button" href="#prove/${f.proof}">Prove it on the lab cluster</a>` : ''}</div></details>`;
}
const rank = f => f.verdict === 'fail' ? 0 : f.verdict === 'warn' ? 1 : f.incomplete ? 2 : f.verdict === 'pass' ? 3 : 4;
function verdictHTML(rep, note) {
  const cls = rep.overall === 'Not ready' ? 'fail' : rep.overall === 'Ready with risks' || rep.overall === 'Not proven ready' ? 'warn' : rep.overall === 'Ready' ? 'pass' : '';
  const nc = rep.findings.filter(f => f.verdict === 'not checked').length;
  const facts = [rep.snapshot_age && `snapshot ${rep.snapshot_age} old`, rep.basis && `load figures are ${rep.basis}`].filter(Boolean).join('; ');
  return `<div class="panel verdict ${cls}"><strong>${esc(rep.overall)}</strong>
   <span>${rep.fails} fail, ${rep.warns} warn, ${rep.passes} pass, ${nc} not checked, at ${rep.peak_multiplier} x traffic</span>
   ${facts ? `<span class="note">${esc(facts)}</span>` : ''}<span class="note">${esc(rep.inputs.join('; '))}</span>${note || ''}</div>`;
}
function uncheckedHTML(rep) {
  if (!rep.not_checked.length) return '';
  // A part belongs to a check that did run, so it is not in the verdict's "not checked" count.
  const whole = rep.findings.filter(f => f.verdict === 'not checked').length, parts = rep.not_checked.length - whole;
  const what = [whole && count(whole, 'check'), parts && count(parts, 'part') + ' of checks'].filter(Boolean).join(' and ');
  return `<details class="panel unchecked"${rep.incomplete ? ' open' : ''}><summary><b>${what} not checked. That is not a pass.</b></summary><ul>${rep.not_checked.map(n => `<li>${esc(n)}</li>`).join('')}</ul></details>`;
}
function findingsHTML(rep, side, prefix) {
  const fs = [...rep.findings].sort((a, b) => rank(a) - rank(b));
  return `<div class="${side ? 'split' : ''}"><div class="panel findings">${fs.map(f => findingHTML(f, prefix)).join('')}</div>${side || ''}</div>`;
}
const reportHTML = (rep, side, note, prefix = 'f') => verdictHTML(rep, note) + uncheckedHTML(rep) + findingsHTML(rep, side, prefix);
function shardMapHTML(snap) {
  const total = snap.shards.reduce((a, s) => a + (s.primary ? s.primary.ops_per_sec : 0), 0) || 1;
  const cmds = Object.entries(snap.commands_issued).sort((a, b) => b[1] - a[1]);
  const n = cmds.reduce((a, c) => a + c[1], 0);
  return `<div><div class="panel"><h2>Shards, as this review saw them</h2>${snap.shards.map((s, i) => {
    const p = s.primary;
    if (!p) return `<div class="shard"><b>Shard ${i + 1}</b> has no healthy primary</div>`;
    const used = p.maxmemory ? p.used_memory / p.maxmemory : 0, share = p.ops_per_sec / total;
    return `<div class="shard"><b>Shard ${i + 1}</b> <span class="node">${esc(p.addr.split(':')[1])} primary</span>${s.replicas.map(r => `<span class="node ${r.reachable && r.master_link_up ? '' : 'down'}">${esc(r.addr.split(':')[1])} replica</span>`).join('')}
    <div>memory ${mib(p.used_memory)} of ${mib(p.maxmemory)} (${(used * 100).toFixed(0)}%)</div><div class="meter"><i class="${used > .8 ? 'hot' : ''}" style="width:${Math.min(100, used * 100)}%"></i></div>
    <div>commands ${p.ops_per_sec.toFixed(0)}/s (${(share * 100).toFixed(0)}% of all)</div><div class="meter"><i class="${share * snap.shards.length > 1.5 ? 'hot' : ''}" style="width:${share * 100}%"></i></div>
    <div class="note">${p.keys.toLocaleString('en-US')} keys, policy ${esc(p.maxmemory_policy || '?')}</div></div>`;
  }).join('')}</div>
  <div class="panel"><h2>What the review did to the cluster</h2>
  <p class="note">${n} read commands in ${snap.duration_ms} ms, as the user <code>cachecheck</code>.</p>
  <div class="scroll"><table>${cmds.map(([c, k]) => `<tr><td><code>${esc(c.toUpperCase().replace('|', ' '))}</code></td><td>${k}</td></tr>`).join('')}</table></div>
  <p><a href="/api/report.md?peak=${$('#peak').value}&plan=${$('#joinplan').value}">Download the review as Markdown</a><br><a href="/api/snapshot.json">Download a snapshot</a></p></div></div>`;
}
const ago = ms => ms < 5000 ? 'just now' : ms < 90000 ? `${Math.round(ms / 1000)} s ago` : ms < 5400000 ? `${Math.round(ms / 60000)} min ago` : `${Math.round(ms / 3600000)} h ago`;
function showReview(out, open) {
  liveReport = out;
  const who = out.by === state.you ? 'you' : 'another visitor';
  const note = `<span class="note">${out.age_ms > 5000 ? `latest review, ${ago(out.age_ms)}, run for ${who}` : 'reviewed just now'}</span>${(out.notes || []).map(n => `<span class="note">${esc(n)}</span>`).join('')}`;
  $('#verdict').innerHTML = verdictHTML(out.report, note) + uncheckedHTML(out.report);
  $('#report').innerHTML = findingsHTML(out.report, shardMapHTML(out.snapshot), 'f');
  renderStale();
  if (open) { const d = $('#f-' + open); if (d) { d.open = true; d.scrollIntoView({block: 'center'}); } }
}
function renderStale() {
  const run = state.run, at = liveReport && liveReport.at;
  const stale = !!(at && run && (Date.parse(run.started) > at || run.ended && Date.parse(run.ended) > at));
  $('#stale').hidden = !stale;
  for (const id of ['#verdict', '#report']) $(id).classList.toggle('stale', stale);
}
async function review(open) {
  const btn = $('#review');
  btn.disabled = true;
  if (!liveReport) $('#verdict').innerHTML = '<p class="spin">Reading the cluster: two INFO samples two seconds apart, a key sample, the slow log...</p>';
  else $('#verdict').style.opacity = $('#report').style.opacity = .45;
  try {
    const out = await api('/api/review', {method: 'POST', body: JSON.stringify({peak: +$('#peak').value, plan: $('#joinplan').value})});
    showReview(out, typeof open === 'string' ? open : '');
  } catch (e) {
    toast(e.message);
    if (!liveReport) $('#verdict').innerHTML = '';
  }
  $('#verdict').style.opacity = $('#report').style.opacity = 1;
  btn.disabled = false;
}
// On a phone the verdict is below the fold, so a press would seem to do nothing.
async function reviewAndShow() {
  await review();
  const box = $('#verdict').getBoundingClientRect();
  if (box.top < 0 || box.bottom > innerHeight) $('#verdict').scrollIntoView({block: 'start'});
}
async function loadLatest() {
  $('#verdict').innerHTML = '<p class="spin">Reading the cluster...</p>';
  try {
    const out = await api('/api/review/latest');
    if (!liveReport) showReview(out);
  } catch (e) { if (!liveReport) $('#verdict').innerHTML = `<p class="note">${esc(e.message)}</p>`; }
}

// ---- live strip and the clean minute ----
function renderStrip() {
  const p = points[points.length - 1], nodes = state.nodes || [];
  if (!p || !nodes.length) return;
  const primaries = nodes.filter(n => n.role === 'primary' && n.slots).sort((a, b) => a.ranges[0][0] - b.ranges[0][0]);
  const replicas = nodes.filter(n => n.role === 'replica');
  const cell = (k, v, bad, note) => `<div${bad ? ' class="bad"' : ''}><span>${k}</span><b>${v}</b>${note ? `<span>${note}</span>` : ''}</div>`;
  $('#strip').innerHTML = cell('lookups a second', Math.round(p.rps).toLocaleString('en-US')) + cell('Redis p99, ms', p.redis_p99_ms.toFixed(2)) + cell('whole lookup p99, ms', p.p99_ms.toFixed(1), false, '2% wait 20 ms on a stand-in database') +
    primaries.map((n, i) => cell(`shard ${i + 1} memory`, `${(n.used_memory / 1048576).toFixed(1)} of ${(n.maxmemory / 1048576).toFixed(0)} MiB`, !n.alive || n.used_memory > .8 * n.maxmemory)).join('') +
    cell('replicas linked', `${replicas.filter(n => n.alive && n.linked).length} of ${primaries.length}`, replicas.filter(n => n.alive && n.linked).length < primaries.length);
}
let waitClean = false, cleanTimer = 0;
function renderClean() {
  const box = $('#clean'), running = state.run && state.run.state === 'running';
  const warned = liveReport && liveReport.report.findings.some(f => f.id === 'MEM4' && f.verdict === 'warn');
  if ((waitClean || warned) && !running && state.clean_in_ms > 0) {
    waitClean = true;
    box.hidden = false;
    box.textContent = `Waiting until the metrics are clean, ${Math.ceil(state.clean_in_ms / 1000)} s left. The review reads the worst value in its window, so it does not forget the risky state early (one clean minute after an eviction). It then runs by itself.`;
    return;
  }
  box.hidden = true;
  if (waitClean && !running && !cleanTimer) cleanTimer = setTimeout(async () => { waitClean = false; cleanTimer = 0; await review(); }, 1200);
}

// ---- try to fool it ----
function foolHTML(x) {
  const r = x.report, cls = r.overall === 'Not ready' ? 'fail' : r.overall === 'Ready' ? 'pass' : 'warn';
  const why = [...r.findings].sort((a, b) => rank(a) - rank(b)).filter(f => rank(f) < 3).slice(0, 4);
  return `<p>${esc(x.did)}</p><p class="fooled ${cls}">It said: <strong>${esc(r.overall)}</strong></p>
    <div class="findings">${why.map(f => findingHTML(f, 'x-' + x.case)).join('')}</div>`;
}
async function fool(kind) {
  const out = $('#foolresult');
  out.innerHTML = `<p class="spin">${kind === 'freeze' ? 'Stopping a primary and reviewing the cluster around it, about 15 s...' : 'Reviewing...'}</p>`;
  try {
    const x = await api('/api/fool/' + kind, {method: 'POST'});
    if (kind !== 'freeze') { out.innerHTML = foolHTML(x); return; }
    state.run = x.run;
    renderRun();
    await done('freeze', x.run.id);
    const {result} = await api('/api/fool/freeze');
    out.innerHTML = result && result.run === x.run.id ? foolHTML(result) : '<p>The run did not finish. Press it again.</p>';
  } catch (e) { out.innerHTML = ''; toast(e.message); }
}
function openFinding(id) {
  const d = $('#f-' + id);
  if (d) { d.open = true; d.scrollIntoView({block: 'center'}); }
}

// ---- files ----
$('#upload').addEventListener('submit', async e => {
  e.preventDefault();
  $('#filereport').innerHTML = '<p class="spin">Reviewing...</p>';
  try {
    const out = await api('/api/review/upload', {method: 'POST', body: new FormData(e.target)});
    $('#filereport').innerHTML = reportHTML(out.report, out.snapshot ? shardMapFiles(out.snapshot) : '', '', 'u');
  } catch (err) { $('#filereport').innerHTML = `<div class="panel">${esc(err.message)}</div>`; }
});
function shardMapFiles(snap) {
  return shardMapHTML(snap).replace(/<p><a href="\/api\/report[\s\S]*?<\/p>/, '');
}

// ---- terraform ----
async function showPlan(name) {
  planName = name;
  $$('#plantabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.plan === name));
  const out = await api('/api/plan/' + encodeURIComponent(name));
  const g = out.plan.replication_groups;
  const rows = (k, f) => `<tr><th>${k}</th>${g.map(x => `<td class="wrap">${f(x)}</td>`).join('')}</tr>`;
  const about = meta.plans.find(p => p.name === name);
  const table = `<div class="panel"><p>${esc(about.note)}</p><button data-join="${esc(name)}">Full review with this file joined</button></div><div class="panel"><h2>Declared</h2><div class="scroll"><table>
   ${rows('resource', x => `<code>${esc(x.address)}</code>`)}
   ${rows('actions', x => esc((x.actions || ['(state)']).join(', ')))}
   ${rows('replacement forced by', x => esc((x.replace_paths || []).join(', ') || '-'))}
   ${rows('shards x replicas', x => `${x.shards ?? '?'} x ${x.replicas_per_shard ?? '?'}`)}
   ${rows('node type', x => esc(x.node_type || '?'))}
   ${rows('failover, Multi-AZ', x => `${x.automatic_failover_enabled ?? '?'}, ${x.multi_az_enabled ?? '?'}`)}
   ${rows('parameters', x => Object.entries(x.parameters || {}).map(([k, v]) => `<code>${esc(k)}=${esc(v)}</code>`).join('<br>') || '-')}
   ${rows('changes', x => [...(x.changes || []), ...(x.parameter_changes || [])].map(c => `<code>${esc(c.name)}</code>: ${esc(c.from)} to ${esc(c.to)}`).join('<br>') || '-')}
   </table></div><p><a href="/api/plan/${encodeURIComponent(name)}?raw=1">Download this plan JSON</a></p></div>`;
  $('#planreport').innerHTML = `<h2 class="section">The file alone, with no connection</h2>` + verdictHTML(out.report, '') + table + uncheckedHTML(out.report) + findingsHTML({findings: out.report.findings.filter(f => f.verdict !== 'not checked' || f.incomplete)}, '', 'p');
  await joinPlan(name);
}
async function joinPlan(name) {
  const box = $('#planjoin');
  box.innerHTML = '<p class="spin">Reading the running cluster to compare it with this file...</p>';
  try {
    const out = await api('/api/review', {method: 'POST', body: JSON.stringify({peak: 1.5, plan: name})});
    if (planName !== name) return;
    const by = id => out.report.findings.find(f => f.id === id);
    const joined = ['TF1', 'MEM3', 'TF2', 'MEM1'].map(by).filter(Boolean);
    const lead = joined.find(f => f.verdict === 'fail') || joined.find(f => f.verdict === 'warn') || by('TF2');
    const cls = lead.verdict === 'fail' ? 'fail' : lead.verdict === 'warn' ? 'warn' : '';
    box.innerHTML = `<div class="panel join verdict ${cls}"><span class="note">This file against the running cluster, ${name}</span><strong>${esc(lead.summary)}</strong></div>
      <div class="panel findings">${joined.map(f => findingHTML(f, 'j')).join('')}</div>`;
  } catch (e) { box.innerHTML = `<div class="panel">${esc(e.message)}</div>`; }
}

// ---- proofs ----
const PROOFS = {
  failover: {tab: '1. A primary dies', seen: 'Measured on this lab, 22 December 2026, five runs (ten kills): suspected after 2.4 to 2.9 s, new primary after 3.2 to 4.7 s. With the default client about 2,400 to 2,500 caller errors; without WAIT 227 to 235 acknowledged writes gone, with WAIT 1 none of the confirmed ones. Your run can fall a little outside these.', q: 'A primary dies under load. How long until a replica takes over, what do callers see, and which acknowledged writes are lost?',
    prod: 'Set client timeouts and a per-request budget, and refresh the topology on error. Decide per write whether losing it matters; where it does, use WAIT and treat a short answer as a failure. Plan maintenance as a planned failover.',
    aws: `You cannot kill a node. Run a real failover with <code>aws elasticache test-failover</code> (${link(AWS + 'AutoFailover.html', 'AWS: testing automatic failover')}). <code>CLUSTER FAILOVER</code> and <code>CONFIG</code> are not available (${link(AWS + 'SupportedCommands.html', 'AWS: restricted commands')}). ElastiCache does not list <code>cluster-node-timeout</code> as a ${link(AWS + 'ParameterGroups.Engine.html', 'parameter')}, so measure detection time rather than compute it.`},
  hotkey: {tab: '2. One hot shard', q: 'One customer makes one shard hot. Does adding a shard fix it?',
    prod: 'Do not put a whole customer under one hash tag. Choose the tag for the unit you must read atomically, usually the device or session. For an existing hot tag, split it into numbered buckets and fan out the rare customer-wide read.',
    aws: `Adding shards is ${link(AWS + 'scaling-redis-cluster-mode-enabled.html', 'online resharding')}. It moves slots, so it cannot divide one slot's traffic. Same here as there.`},
  eviction: {tab: '3. Memory fills', q: 'The same traffic under six set-ups, then more identity records than fit. Which one forgets a device, and which one stops taking writes?',
    prod: 'Keep records that must not vanish in their own replication group with noeviction, and alarm on its memory. Give counters, sessions and caches a second group that may evict. Put a TTL on everything that can be rebuilt.',
    aws: `<code>maxmemory-policy</code> is set in a parameter group and defaults to volatile-lru (${link(AWS + 'ParameterGroups.Engine.html', 'AWS: parameters')}). <code>reserved-memory-percent</code> defaults to 25% of the node and AWS says not to reduce it (${link(AWS + 'redis-memory-management.html', 'AWS: reserved memory')}).`},
  scaling: {tab: '4. Add a shard', q: 'Add a shard while serving, then remove it. What happens to latency and errors?',
    prod: 'Reshard before the peak, not during it. Watch p99, engine CPU and replication lag while slots move. Find large keys first: one big key stalls its shard while it is sent.',
    aws: `One call does it: <code>aws elasticache modify-replication-group-shard-configuration</code> (${link(AWS + 'scaling-redis-cluster-mode-enabled.html', 'AWS: scaling cluster mode')}). You do not control the pace slot by slot as this lab does.`},
  coldcache: {tab: '5. Cold cache', q: 'The cache is lost. Does the database behind it survive the traffic?',
    prod: 'Size the store for some miss traffic, not all of it. Join concurrent misses for one key, cap requests in flight to the store, refuse the excess quickly, and warm a new cluster before switching to it.',
    aws: `A node replaced without a replica or snapshot starts empty (${link(AWS + 'AutoFailover.html', 'AWS: what happens without Multi-AZ')}). Protecting the store is application code on any platform.`}
};
function eventsHTML(run) {
  return (run.events || []).map(e => `<li class="${e.kind || ''}"><time>${(e.ms / 1000).toFixed(1)} s</time><span>${esc(e.text)}</span></li>`).join('');
}
function tableHTML(t) {
  if (t.cols.length > 8 && t.rows.length <= 3) t = {title: t.title, cols: ['', ...t.rows.map(r => r[0])], rows: t.cols.slice(1).map((c, i) => [c, ...t.rows.map(r => r[i + 1])])};
  return `<div class="panel"><h2>${esc(t.title)}</h2><div class="scroll"><table><thead><tr>${t.cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead>
  <tbody>${t.rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>`;
}
function proofShell() {
  const p = PROOFS[proofKind];
  $$('#prooftabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.p === proofKind));
  $('#proof').innerHTML = `<div class="panel"><h2>${esc(p.q)}</h2><div class="row"><button class="primary" id="runproof" data-action="${proofKind}">Run this proof</button><span id="proofstatus" class="note"></span></div>${p.seen ? `<p class="note">${p.seen}</p>` : ''}</div>
   <div id="proofsummary"></div>
   <div class="grid2" id="proofcharts"></div>
   <div class="panel" id="timeline" hidden><h2>Timeline, measured</h2><ol class="events" id="proofevents"></ol></div>
   <div id="prooftables"></div>
   <div class="grid2"><div class="panel"><h2>In production</h2><p>${esc(p.prod)}</p></div><div class="panel"><h2>On ElastiCache</h2><p>${p.aws}</p></div></div>`;
  seenRun = '';
  renderProof();
}
function lineSet(pts, key, ports) {
  return ports.map(port => ({name: 'node ' + port, ys: pts.map(p => p[key] && p[key][port] !== undefined ? p[key][port] : NaN)}));
}
function liveCharts(el, pts, marks, which, since) {
  const t0 = since || (pts.length ? pts[pts.length - 1].t : Date.now());
  const xs = pts.map(p => (p.t - t0) / 1000);
  const ports = [...new Set(pts.flatMap(p => Object.keys(p.ops || {})))].sort();
  const base = {xs, gap: 1.5, xLabel: since ? 'seconds since the run started' : 'seconds before now', marks: marks.map(m => ({x: (m.t - t0) / 1000, text: m.text}))};
  const all = {
    req: {title: 'Lookups', unit: 'per second', lines: [{name: 'requests', ys: pts.map(p => p.rps)}, {name: 'errors', color: '#a4232b', ys: pts.map(p => p.errors_per_sec)}, {name: 'shed', color: '#b98200', ys: pts.map(p => p.shed_per_sec)}]},
    lat: {title: 'Latency from intended send', unit: 'ms', lines: [{name: 'p50', ys: pts.map(p => p.p50_ms)}, {name: 'p99', ys: pts.map(p => p.p99_ms)}, {name: 'Redis p99', ys: pts.map(p => p.redis_p99_ms)}]},
    ops: {title: 'Commands by primary', unit: 'per second', lines: lineSet(pts, 'ops', ports)},
    mem: {title: 'Memory by primary', unit: 'MiB', lines: lineSet(pts, 'mem', ports).map(l => ({...l, ys: l.ys.map(v => v / 1048576)}))},
    store: {title: 'Waiting on the store of record', unit: 'lookups', lines: [{name: 'waiting', ys: pts.map(p => p.store_waiting)}]}
  };
  while (el.children.length < which.length) el.appendChild(Object.assign(document.createElement('div'), {className: 'panel chart'}));
  while (el.children.length > which.length) el.lastChild.remove();
  which.forEach((k, i) => {
    lineChart(el.children[i], {...base, ...all[k]});
    if (k === 'lat') el.children[i].insertAdjacentHTML('beforeend', '<p class="note">About 2% of lookups are new devices that wait 20 ms on the stand-in store, so p99 mostly shows that wait. p50 and p99 count from the planned send time, so they also hold up to 1 ms inside the load generator. Redis p99 is the time in Redis calls alone, the part a trace on the Traces page shows as Redis spans.</p>');
  });
}
const PROOFCHARTS = {failover: ['req', 'lat', 'ops', 'mem'], hotkey: ['ops', 'mem', 'req', 'lat'], scaling: ['lat', 'ops', 'req', 'mem'], coldcache: ['req', 'lat', 'store', 'ops']};
function marksOf(run) {
  const t0 = Date.parse(run.started);
  return (run.events || []).filter(e => e.kind === 'act').map(e => ({t: t0 + e.ms, text: e.text}));
}
function renderProof() {
  if (location.hash.split('/')[0] !== '#prove') return;
  const cur = state.run, running = cur && cur.state === 'running' && cur.kind === proofKind;
  const run = running ? cur : lastRun[proofKind] || (cur && cur.kind === proofKind ? cur : null);
  const status = $('#proofstatus');
  if (!status) return;
  if (!run) {
    status.textContent = 'Not run since this server started. It takes about ' + {failover: 50, hotkey: 65, eviction: 20, scaling: 60, coldcache: 50}[proofKind] + ' seconds.';
    if (PROOFCHARTS[proofKind]) liveCharts($('#proofcharts'), points.slice(-120), [], PROOFCHARTS[proofKind]);
    return;
  }
  const who = run.by === state.you ? 'you' : 'another visitor';
  status.textContent = running ? `Running for ${who}, ${((state.now - Date.parse(run.started)) / 1000).toFixed(0)} s of about ${run.eta_sec} s`
    : `Last run, ${ago(state.now - Date.parse(run.started))}, for ${who}: ${run.state}`;
  $('#timeline').hidden = false;
  $('#proofevents').innerHTML = eventsHTML(run);
  $('#proofsummary').innerHTML = run.summary && run.summary.length ? `<div class="panel showed"><h2>What this run showed</h2><ul>${run.summary.map(s => `<li>${esc(s)}</li>`).join('')}</ul></div>` : '';
  $('#prooftables').innerHTML = (run.tables || []).map(tableHTML).join('');
  const el = $('#proofcharts');
  if (run.charts && run.charts.length) {
    while (el.children.length < run.charts.length) el.appendChild(Object.assign(document.createElement('div'), {className: 'panel chart'}));
    while (el.children.length > run.charts.length) el.lastChild.remove();
    run.charts.forEach((c, i) => lineChart(el.children[i], {title: c.title, unit: c.unit, xs: c.xs, xLabel: c.x + ' sent', lines: Object.entries(c.lines).map(([name, ys]) => ({name, ys}))}));
  } else if (PROOFCHARTS[proofKind]) {
    const from = Date.parse(run.started) - 3000;
    const pts = running ? points.filter(p => p.t >= from) : (run.points || []);
    if (pts.length > 1) liveCharts(el, pts, marksOf(run), PROOFCHARTS[proofKind], running ? 0 : Date.parse(run.started));
  } else if (running) el.innerHTML = '';
}
async function loadLast(kind) {
  const out = await api('/api/last/' + kind);
  if (out.run) lastRun[kind] = out.run;
  renderProof();
}

// ---- cluster ----
function renderCluster() {
  if (location.hash !== '#cluster') return;
  $('#loadline').textContent = `Load now ${state.target_rps} lookups a second (${state.full_rps} while someone watches, ${state.idle_rps} otherwise); reached ${points.length ? points[points.length - 1].rps.toFixed(0) : 0} in the last half second. The generator is open loop and has dropped ${state.generator_dropped}. API client: ${state.client_settings}.`;
  const prim = state.nodes.filter(n => n.role === 'primary' && n.slots > 0);
  const colors = Object.fromEntries(prim.map((n, i) => [n.port, COLORS[i % 8]]));
  const segs = prim.flatMap(n => (n.ranges || []).map(r => ({from: r[0], to: r[1], port: n.port}))).sort((a, b) => a.from - b.from);
  $('#slotmap').innerHTML = `<h2>Slot map: 16384 slots</h2><div class="slots">${segs.map(s => `<div style="width:${(s.to - s.from + 1) / 163.84}%;background:${colors[s.port]}" title="slots ${s.from} to ${s.to} on ${s.port}">${s.to - s.from > 1500 ? s.port : ''}</div>`).join('')}</div>
  <div class="note">${prim.map(n => `${n.port}: ${n.slots} slots`).join(' · ')}</div>`;
  liveCharts($('#livecharts'), points.slice(-240), [], ['req', 'lat', 'ops', 'mem']);
  $('#nodes').innerHTML = `<table><thead><tr><th>port</th><th>state</th><th>role</th><th>slots</th><th>commands/s</th><th>memory</th><th>keys</th><th>policy</th></tr></thead><tbody>${state.nodes.map(n => `<tr><td>${n.port}</td>
  <td><span class="pill ${n.alive && !n.fail ? 'pass' : 'fail'}">${n.alive ? (n.fail ? 'failed' : 'up') : 'down'}</span></td><td>${n.role}${n.replica_of ? ' of ' + n.replica_of : ''}</td><td>${n.slots}</td><td>${n.ops_per_sec.toFixed(0)}</td><td>${n.alive ? mib(n.used_memory) + ' / ' + mib(n.maxmemory) : '-'}</td><td>${n.keys}</td><td>${esc(n.policy || '-')}</td></tr>`).join('')}</tbody></table>`;
}
async function loadAlerts() {
  if (location.hash !== '#cluster') return;
  try {
    const out = await api('/api/alerts');
    const rules = out.data.groups.flatMap(g => g.rules);
    $('#alerts').innerHTML = `<table><thead><tr><th>alert</th><th>state</th><th>now</th></tr></thead><tbody>${rules.map(r => `<tr><td>${esc(r.name)}</td><td><span class="pill ${r.state}">${r.state}</span></td><td class="wrap">${(r.alerts || []).map(a => esc(a.annotations.summary)).join('<br>')}</td></tr>`).join('')}</tbody></table>`;
  } catch (e) { $('#alerts').textContent = e.message; }
}

// ---- sizing ----
const SIZEFIELDS = [['peak_rps', 'Requests a second at peak'], ['commands_per_request', 'Commands per request'], ['long_lived_records', 'Long-lived records'], ['bytes_per_record', 'Bytes per record'],
  ['short_lived_keys', 'Short-lived keys held'], ['bytes_per_short_key', 'Bytes per short-lived key'], ['growth_percent_per_month', 'Growth % a month'], ['months', 'Months ahead'],
  ['reserved_memory_percent', 'Reserved memory %'], ['max_fill_percent', 'Fill no further than %'], ['ops_per_second_per_shard', 'Commands/s per shard (measure yours)'], ['replicas_per_shard', 'Replicas per shard'], ['zones', 'Zones']];
async function size() {
  const q = new URLSearchParams(new FormData($('#sizing')));
  try {
    const {result: r, node_source} = await api('/api/sizing?' + q);
    $('#sizingout').innerHTML = `<div class="panel verdict"><strong>${count(r.shards, 'shard')}, ${r.nodes} nodes</strong><span>${count(r.replicas_per_shard, 'replica')} each, bound by ${r.bound_by}</span></div>
    <div class="panel"><div class="scroll"><table><thead><tr><th>step</th><th>value</th><th>formula</th></tr></thead><tbody>${r.steps.map(s => `<tr><td>${esc(s.name)}</td><td>${esc(s.value)}</td><td class="wrap">${esc(s.formula)}</td></tr>`).join('')}</tbody></table></div></div>
    <div class="grid2"><div class="panel"><h2>If one zone is lost</h2><ul>${r.zone_loss.map(z => `<li>${esc(z)}</li>`).join('')}</ul></div>
    <div class="panel"><h2>Other node types</h2><div class="scroll"><table><tr><th>node type</th><th>shards</th><th>nodes</th></tr>${r.options.map(o => `<tr><td>${esc(o.node_type)}</td><td>${o.shards}</td><td>${o.nodes}</td></tr>`).join('')}</table></div>
    <p class="note">Memory sizes from ${link(node_source, "AWS's supported node types")}, read 22 December 2026. Types that would need more than 500 nodes are left out.</p></div></div>`;
  } catch (e) { $('#sizingout').innerHTML = `<div class="panel">${esc(e.message)}</div>`; }
}
function buildSizing() {
  $('#sizing').innerHTML = SIZEFIELDS.map(([k, l]) => `<label>${l}<input name="${k}" type="number" step="any" min="0" value="${meta.sizing[k]}"></label>`).join('') +
    `<label>Node type<select name="node_type">${meta.nodes.map(n => `<option ${n.name === meta.sizing.node_type ? 'selected' : ''}>${n.name}</option>`).join('')}</select></label>`;
  $('#sizing').addEventListener('input', () => { clearTimeout(size.t); size.t = setTimeout(size, 250); });
  $('#sizing').addEventListener('submit', e => e.preventDefault());
}

// ---- traces ----
$('#sendtrace').addEventListener('click', async () => {
  try {
    const t = await api('/api/trace', {method: 'POST'});
    const end = Math.max(...t.spans.map(s => s.start_us + s.duration_us), 1);
    const depth = s => { let d = 0, p = s.parent_id; while (p) { const q = t.spans.find(x => x.span_id === p); if (!q) break; d++; p = q.parent_id; } return d; };
    $('#trace').innerHTML = `<div class="panel waterfall"><p class="note">Trace <code>${t.trace_id}</code>, ${(end / 1000).toFixed(2)} ms</p>${t.spans.map(s => `<div class="span">
    <span class="n" style="padding-left:${depth(s) * 14}px">${esc(s.name)}<br><span class="note">${esc(Object.entries(s.attributes || {}).filter(([k]) => /answered|status|db.system$|db.operation/.test(k)).map(([k, v]) => k + '=' + v).join(' '))}</span></span>
    <span class="track"><i style="left:${s.start_us / end * 100}%;width:${s.duration_us / end * 100}%"></i></span><span>${(s.duration_us / 1000).toFixed(2)} ms</span></div>`).join('')}</div>`;
  } catch (e) { toast(e.message); }
});

// ---- actions, lock, polling ----
async function act(kind) {
  try {
    const out = await api('/api/action/' + kind, {method: 'POST'});
    state.run = out.run;
    renderRun();
    return out.run.id;
  } catch (e) { toast(e.message); return 0; }
}
document.addEventListener('click', e => {
  const a = e.target.closest('[data-action]');
  if (a) act(a.dataset.action);
  const j = e.target.closest('[data-join]');
  if (j) { $('#joinplan').value = j.dataset.join; location.hash = '#review'; reviewAndShow(); }
  const f = e.target.closest('[data-fool]');
  if (f) fool(f.dataset.fool);
  if (e.target.id === 'foolbtn') $('#fool').scrollIntoView({behavior: 'smooth', block: 'start'});
  if (e.target.id === 'reviewagain') reviewAndShow();
  if (e.target.id === 'stoprun') api('/api/stop', {method: 'POST'}).catch(err => toast(err.message));
});
function renderRun() {
  const run = state.run, running = run && run.state === 'running';
  const bar = $('#lockbar');
  bar.hidden = !running && !state.risky;
  if (running) {
    const secs = Math.max(0, (state.now - Date.parse(run.started)) / 1000);
    bar.innerHTML = `<span><b>${esc(run.title)}</b> is running for ${run.by === state.you ? 'you' : esc(run.by)}: ${secs.toFixed(0)} s of about ${run.eta_sec} s.</span>${run.by === state.you && run.kind !== 'reset' ? '<button id="stoprun">Stop and restore</button>' : ''}`;
  } else if (state.risky) bar.innerHTML = '<span>The lab cluster is in its risky state. It repairs itself after 6 minutes.</span><button data-action="fix">Fix it</button>';
  $$('[data-action]').forEach(b => b.disabled = !!running || (b.dataset.action === 'fix' && !state.risky));
  $$('[data-fool]').forEach(b => b.disabled = !!running && b.dataset.fool === 'freeze');
  if (run && ['risky', 'fix', 'reset', 'freeze'].includes(run.kind)) {
    $('#labevents').innerHTML = running || run.by === state.you
      ? eventsHTML(run) + (running ? '' : (run.summary || []).map(s => `<li class="good"><time></time><span>${esc(s)}</span></li>`).join(''))
      : state.now - Date.parse(run.started) > 3600000 ? '' : `<li><time></time><span>Last change, ${ago(state.now - Date.parse(run.started))}, by another visitor: ${esc(run.title)}.</span></li>`;
  }
  renderStale();
  if (run && run.by === state.you && !running && (run.kind === 'fix' || PROOFS[run.kind]) && cleaned !== run.id) { cleaned = run.id; waitClean = run.state === 'done'; }
  if (run && !running && PROOFS[run.kind] && seenRun !== run.id + run.state) { seenRun = run.id + run.state; loadLast(run.kind); }
  renderProof();
}
async function poll() {
  if (!document.hidden) {
    try {
      const s = await api('/api/state?watch=1&since=' + since);
      state = s;
      if (s.points.length) { points = points.concat(s.points).slice(-600); since = points[points.length - 1].t; }
      renderRun(); renderCluster(); renderStrip(); renderClean(); tourTick();
    } catch { /* the next poll tries again */ }
  }
  setTimeout(poll, 700);
}

// ---- tour ----
let tourAt = -1;
const TOUR = [
  {t: 'Review the healthy cluster', x: 'The tool connects as a read-only user and checks what it can. Look at the verdict, and at what it says it could not check.', b: 'Review it', hash: '#review', run: async () => { $('#joinplan').value = ''; await review(); window.scrollTo(0, 0); }},
  {t: 'Make it risky', x: 'Real commands on the lab: a wrong eviction policy, a large customer under one hash tag, one replica killed.', b: 'Make it risky', hash: '#review', run: async () => { window.scrollTo(0, 0); await go('risky'); }},
  {t: 'Review again', x: 'The tool was not told what changed. Expect "Not ready": a shard with no replica (FO1), identity keys that can be evicted (MEM3), one shard far above the rest (SK1).', b: 'Review again', hash: '#review', run: async () => { await review('MEM3'); }},
  {t: 'Prove the eviction finding', x: 'The same request stream against six set-ups of real redis-server. Watch returning devices being treated as new.', b: 'Run the proof', hash: '#prove/eviction', run: async () => { await go('eviction'); $('#proofsummary').scrollIntoView(); }, note: 'This proof restores the lab when it ends, so the risky state is cleared for you.'},
  {t: 'Make it risky again, then fix it', x: 'The fix sets the policy back, splits the big customer across 32 hash tags while serving, and restarts the replica.', b: 'Risky, then Fix it', hash: '#review', run: async () => { window.scrollTo(0, 0); await go('risky'); await go('fix'); }},
  {t: 'Review once more', x: 'The same checks on the repaired cluster. It first waits until the metrics window holds nothing from the risky state (up to a minute if keys were evicted). The rule is not relaxed.', b: 'Wait and review', hash: '#review', run: async () => { window.scrollTo(0, 0); waitClean = false; await clean(); await new Promise(r => setTimeout(r, 1200)); await review(); }},
  {t: 'Try to fool it', x: 'A primary is stopped with SIGSTOP: alive, holding connections, answering nothing. Most health checks of a list of nodes would not notice for a while.', b: 'Freeze a primary', hash: '#review', run: async () => { $('#fool').scrollIntoView(); await fool('freeze'); $('#foolresult').scrollIntoView({block: 'nearest'}); }},
  {t: 'The plan against the live cluster', x: 'A plan that reads like tidying. Joined to the cluster, it would set allkeys-lru while tens of thousands of keys have no TTL. The replace-kms-key tab shows one that destroys the data.', b: 'Compare', hash: '#terraform', run: async () => { await showPlan((meta.plans.find(p => /risky/.test(p.name)) || meta.plans[0]).name); }},
  {t: 'Take it home', x: 'One read-only ACL user, two commands, or files only. That is how your team would run it next week.', b: 'Show me how', hash: '#yours', run: async () => {}}
];
const waiting = [];
function done(kind, id) { return new Promise(res => waiting.push({kind, res, after: id || (state.run ? state.run.id : 0)})); }
async function go(kind) {
  const id = await act(kind);
  if (!id) throw new Error('');
  await done(kind, id);
}
function tourTick() {
  const r = state.run;
  if (!r || r.state === 'running') return;
  for (const w of waiting.filter(w => r.kind === w.kind && r.id >= w.after)) { waiting.splice(waiting.indexOf(w), 1); w.res(); }
}
const clean = () => new Promise(res => { const t = setInterval(() => { if (!state.clean_in_ms) { clearInterval(t); res(); } }, 500); });
function tourShow(i) {
  tourAt = i;
  const s = TOUR[i];
  $('#tour').hidden = false; document.body.classList.add('touring');
  $('#tourstep').textContent = `Step ${i + 1} of ${TOUR.length}`;
  $('#tourtitle').textContent = s.t; $('#tourtext').textContent = s.x;
  const d = $('#tourdo'); d.textContent = s.b; d.disabled = false; d.dataset.done = '';
  $('#tournext').textContent = i === TOUR.length - 1 ? 'Finish' : 'Skip';
}
function tourEnd() { tourAt = -1; $('#tour').hidden = true; document.body.classList.remove('touring'); }
$('#tourbtn').addEventListener('click', () => { location.hash = '#review'; tourShow(0); });
$('#tourclose').addEventListener('click', tourEnd);
$('#tournext').addEventListener('click', () => tourAt >= TOUR.length - 1 ? tourEnd() : tourShow(tourAt + 1));
$('#tourdo').addEventListener('click', async () => {
  const i = tourAt, s = TOUR[i], d = $('#tourdo');
  if (d.dataset.done) return i >= TOUR.length - 1 ? tourEnd() : tourShow(i + 1);
  if (state.run && state.run.state === 'running') return toast(`${state.run.title} is still running. Try this step when it ends.`);
  d.disabled = true; d.textContent = 'Working...';
  location.hash = s.hash;
  await new Promise(r => setTimeout(r, 50));
  try { await s.run(); } catch (e) {
    if (e.message) toast(e.message);
    if (tourAt === i) { d.disabled = false; d.textContent = s.b; }
    return;
  }
  if (tourAt !== i) return;
  d.disabled = false; d.dataset.done = '1';
  d.textContent = i === TOUR.length - 1 ? 'Finish' : 'Next step';
  if (s.note) $('#tourtext').textContent = s.note;
});

// ---- routing ----
function route() {
  const [view, sub] = (location.hash.slice(1) || 'review').split('/');
  const known = ['review', 'files', 'prove', 'cluster', 'terraform', 'sizing', 'traces', 'yours'];
  const v = known.includes(view) ? view : 'review';
  $$('main > section').forEach(s => s.hidden = s.id !== 'v-' + v);
  $$('nav a').forEach(a => a.getAttribute('href') === '#' + (v === 'files' ? 'review' : v) ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
  window.scrollTo(0, 0);
  if (v === 'prove') { proofKind = PROOFS[sub] ? sub : proofKind; proofShell(); loadLast(proofKind); renderRun(); }
  if (v === 'cluster') { renderCluster(); loadAlerts(); }
  if (v === 'sizing') size();
  if (v === 'terraform' && meta && !planName && meta.plans.length) showPlan((meta.plans.find(p => /risky/.test(p.name)) || meta.plans[0]).name);
}
async function init() {
  meta = await api('/api/meta');
  $('#acl').textContent = `ACL SETUSER cachecheck on >'choose-a-password' ${meta.read_only}`;
  $('#prooftabs').innerHTML = Object.entries(PROOFS).map(([k, p]) => `<button role="tab" data-p="${k}">${p.tab}</button>`).join('');
  $('#prooftabs').addEventListener('click', e => { const b = e.target.closest('[data-p]'); if (b) location.hash = '#prove/' + b.dataset.p; });
  $('#plantabs').innerHTML = meta.plans.map(p => `<button role="tab" data-plan="${esc(p.name)}">${esc(p.name)}</button>`).join('');
  $('#plantabs').addEventListener('click', e => { const b = e.target.closest('[data-plan]'); if (b) showPlan(b.dataset.plan); });
  $('#joinplan').insertAdjacentHTML('beforeend', meta.plans.map(p => `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join(''));
  $('#plansource').textContent = meta.plan_source || '';
  if (meta.plans.length) { const p = meta.plans.find(p => /risk/.test(p.name)) || meta.plans[0]; $('#sampleplan').href = `/api/plan/${encodeURIComponent(p.name)}?raw=1`; }
  if (meta.overhead) $('#overhead').textContent = meta.overhead;
  buildSizing();
  $('#review').addEventListener('click', reviewAndShow);
  for (const id of ['#peak', '#joinplan']) $(id).addEventListener('change', () => { if (liveReport) review(); });
  window.addEventListener('hashchange', route);
  route();
  poll();
  loadLatest();
  setInterval(loadAlerts, 5000);
}
init();
