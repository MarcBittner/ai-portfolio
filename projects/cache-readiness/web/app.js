'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const AWS = 'https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/';
const link = (url, text) => `<a href="${url}" target="_blank" rel="noopener">${esc(text)}</a>`;
let meta = null, state = {nodes: [], points: [], run: null}, points = [], since = 0, lastRun = {}, seenRun = '';
let liveReport = null, proofKind = 'failover', planName = '';

async function api(path, opt) {
  const res = await fetch(path, opt);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) { const e = new Error(body.error || res.statusText); e.status = res.status; throw e; }
  return body;
}
function toast(text) {
  const t = $('#toast');
  t.textContent = text; t.hidden = false;
  clearTimeout(t.timer); t.timer = setTimeout(() => t.hidden = true, 5000);
}
const mib = b => b >= 1048576 ? (b / 1048576).toFixed(1) + ' MiB' : (b / 1024).toFixed(0) + ' KiB';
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
function reportHTML(rep, side, note, prefix = 'f') {
  const cls = rep.overall === 'Not ready' ? 'fail' : rep.overall === 'Ready with risks' ? 'warn' : rep.overall === 'Ready' ? 'pass' : '';
  const order = {fail: 0, warn: 1, pass: 2, 'not checked': 3};
  const fs = [...rep.findings].sort((a, b) => order[a.verdict] - order[b.verdict]);
  return `<div class="panel verdict ${cls}"><strong>${esc(rep.overall)}</strong>
   <span>${rep.fails} fail, ${rep.warns} warn, ${rep.passes} pass, ${rep.findings.filter(f => f.verdict === 'not checked').length} not checked, at ${rep.peak_multiplier} x traffic</span>
   <span class="note">${esc(rep.inputs.join('; '))}</span>${note || ''}</div>
  ${rep.not_checked.length ? `<div class="panel"><h2>Not checked. This is not a pass.</h2><ul>${rep.not_checked.map(n => `<li>${esc(n)}</li>`).join('')}</ul></div>` : ''}
  <div class="${side ? 'split' : ''}"><div class="panel findings">${fs.map(f => findingHTML(f, prefix)).join('')}</div>${side || ''}</div>`;
}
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
async function review(open) {
  const btn = $('#review');
  btn.disabled = true;
  if (!liveReport) $('#report').innerHTML = '<p class="spin">Reading the cluster: two INFO samples two seconds apart, a key sample, the slow log...</p>';
  else $('#report').style.opacity = .45;
  try {
    const out = await api('/api/review', {method: 'POST', body: JSON.stringify({peak: +$('#peak').value, plan: $('#joinplan').value})});
    liveReport = out;
    const note = `<span class="note">reviewed ${new Date(out.report.reviewed_at).toLocaleTimeString()}${(out.notes || []).map(n => '; ' + esc(n)).join('')}</span>`;
    $('#report').innerHTML = reportHTML(out.report, shardMapHTML(out.snapshot), note);
    if (open) openFinding(open);
    return out;
  } catch (e) {
    $('#report').innerHTML = `<div class="panel">The review could not run: ${esc(e.message)}</div>`;
  } finally { btn.disabled = false; $('#report').style.opacity = 1; }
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
  const table = `<div class="panel"><p>${esc(about.note)}</p><button data-join="${esc(name)}">Compare this file with the running cluster</button></div><div class="panel"><h2>Declared</h2><div class="scroll"><table>
   ${rows('resource', x => `<code>${esc(x.address)}</code>`)}
   ${rows('actions', x => esc((x.actions || ['(state)']).join(', ')))}
   ${rows('replacement forced by', x => esc((x.replace_paths || []).join(', ') || '-'))}
   ${rows('shards x replicas', x => `${x.shards ?? '?'} x ${x.replicas_per_shard ?? '?'}`)}
   ${rows('node type', x => esc(x.node_type || '?'))}
   ${rows('failover, Multi-AZ', x => `${x.automatic_failover_enabled ?? '?'}, ${x.multi_az_enabled ?? '?'}`)}
   ${rows('parameters', x => Object.entries(x.parameters || {}).map(([k, v]) => `<code>${esc(k)}=${esc(v)}</code>`).join('<br>') || '-')}
   ${rows('changes', x => [...(x.changes || []), ...(x.parameter_changes || [])].map(c => `<code>${esc(c.name)}</code>: ${esc(c.from)} to ${esc(c.to)}`).join('<br>') || '-')}
   </table></div><p><a href="/api/plan/${encodeURIComponent(name)}?raw=1">Download this plan JSON</a></p></div>`;
  const rep = out.report;
  rep.not_checked = rep.not_checked.filter(n => !/snapshot|CPU|skew|SK|SL1|FO3|FO4|MEM1|MEM3|MEM4|CPU1/.test(n));
  rep.findings = rep.findings.filter(f => f.verdict !== 'not checked');
  $('#planreport').innerHTML = table + reportHTML(rep, '', '<span class="note">Plan only. Join it to the live cluster from the Review page to compare what is declared with what runs.</span>', 'p');
}

// ---- proofs ----
const PROOFS = {
  failover: {tab: '1. A primary dies', q: 'A primary dies under load. How long until a replica takes over, what do callers see, and which acknowledged writes are lost?',
    prod: 'Set client timeouts and a per-request budget, and refresh the topology on error. Decide per write whether losing it matters; where it does, use WAIT and treat a short answer as a failure. Plan maintenance as a planned failover.',
    aws: `You cannot kill a node. Run a real failover with <code>aws elasticache test-failover</code> (${link(AWS + 'AutoFailover.html', 'AWS: testing automatic failover')}). <code>CLUSTER FAILOVER</code> and <code>CONFIG</code> are not available (${link(AWS + 'SupportedCommands.html', 'AWS: restricted commands')}). I found no <code>cluster-node-timeout</code> in the ${link(AWS + 'ParameterGroups.Engine.html', 'parameter list')}, so measure detection time rather than compute it.`},
  hotkey: {tab: '2. One hot shard', q: 'One customer makes one shard hot. Does adding a shard fix it?',
    prod: 'Do not put a whole customer under one hash tag. Choose the tag for the unit you must read atomically, usually the device or session. For an existing hot tag, split it into numbered buckets and fan out the rare customer-wide read.',
    aws: `Adding shards is ${link(AWS + 'scaling-redis-cluster-mode-enabled.html', 'online resharding')}. It moves slots, so it cannot divide one slot's traffic. Same here as there.`},
  eviction: {tab: '3. Memory fills', q: 'The same traffic under five set-ups. Which one treats a returning device as new?',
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
  return `<div class="panel"><h2>${esc(t.title)}</h2><div class="scroll"><table><thead><tr>${t.cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead>
  <tbody>${t.rows.map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>`;
}
function proofShell() {
  const p = PROOFS[proofKind];
  $$('#prooftabs button').forEach(b => b.setAttribute('aria-selected', b.dataset.p === proofKind));
  $('#proof').innerHTML = `<div class="panel"><h2>${esc(p.q)}</h2><div class="row"><button class="primary" id="runproof" data-action="${proofKind}">Run this proof</button><span id="proofstatus" class="note"></span></div></div>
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
function liveCharts(el, pts, marks, which) {
  const t0 = pts.length ? pts[pts.length - 1].t : Date.now();
  const xs = pts.map(p => (p.t - t0) / 1000);
  const ports = [...new Set(pts.flatMap(p => Object.keys(p.ops || {})))].sort();
  const base = {xs, xLabel: 'seconds before now', marks: marks.map(m => ({x: (m.t - t0) / 1000, text: m.text}))};
  const all = {
    req: {title: 'Lookups', unit: 'per second', lines: [{name: 'requests', ys: pts.map(p => p.rps)}, {name: 'errors', color: '#a4232b', ys: pts.map(p => p.errors_per_sec)}, {name: 'shed', color: '#b98200', ys: pts.map(p => p.shed_per_sec)}]},
    lat: {title: 'Latency from intended send', unit: 'ms', lines: [{name: 'p50', ys: pts.map(p => p.p50_ms)}, {name: 'p99', ys: pts.map(p => p.p99_ms)}]},
    ops: {title: 'Commands by primary', unit: 'per second', lines: lineSet(pts, 'ops', ports)},
    mem: {title: 'Memory by primary', unit: 'MiB', lines: lineSet(pts, 'mem', ports).map(l => ({...l, ys: l.ys.map(v => v / 1048576)}))},
    store: {title: 'Waiting on the store of record', unit: 'lookups', lines: [{name: 'waiting', ys: pts.map(p => p.store_waiting)}]}
  };
  while (el.children.length < which.length) el.appendChild(Object.assign(document.createElement('div'), {className: 'panel chart'}));
  while (el.children.length > which.length) el.lastChild.remove();
  which.forEach((k, i) => lineChart(el.children[i], {...base, ...all[k]}));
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
  status.textContent = running ? `Running for ${run.by === state.you ? 'you' : run.by}, ${((state.now - Date.parse(run.started)) / 1000).toFixed(0)} s of about ${run.eta_sec} s`
    : `Last run ${new Date(run.started).toLocaleTimeString()} by ${run.by === state.you ? 'you' : run.by}: ${run.state}`;
  $('#timeline').hidden = false;
  $('#proofevents').innerHTML = eventsHTML(run);
  $('#prooftables').innerHTML = (run.summary && run.summary.length ? `<div class="panel"><h2>What this run showed</h2><ul>${run.summary.map(s => `<li>${esc(s)}</li>`).join('')}</ul></div>` : '') + (run.tables || []).map(tableHTML).join('');
  const el = $('#proofcharts');
  if (run.charts && run.charts.length) {
    while (el.children.length < run.charts.length) el.appendChild(Object.assign(document.createElement('div'), {className: 'panel chart'}));
    while (el.children.length > run.charts.length) el.lastChild.remove();
    run.charts.forEach((c, i) => lineChart(el.children[i], {title: c.title, unit: c.unit, xs: c.xs, xLabel: c.x + ' sent', lines: Object.entries(c.lines).map(([name, ys]) => ({name, ys}))}));
  } else if (PROOFCHARTS[proofKind]) {
    const from = Date.parse(run.started) - 3000;
    const pts = running ? points.filter(p => p.t >= from) : (run.points || []);
    if (pts.length > 1) liveCharts(el, pts, marksOf(run), PROOFCHARTS[proofKind]);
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
    $('#sizingout').innerHTML = `<div class="panel verdict"><strong>${r.shards} shard${r.shards > 1 ? 's' : ''}, ${r.nodes} nodes</strong><span>${r.replicas_per_shard} replica(s) each, bound by ${r.bound_by}</span></div>
    <div class="panel"><div class="scroll"><table><thead><tr><th>step</th><th>formula</th><th>value</th></tr></thead><tbody>${r.steps.map(s => `<tr><td>${esc(s.name)}</td><td class="wrap">${esc(s.formula)}</td><td>${esc(s.value)}</td></tr>`).join('')}</tbody></table></div></div>
    <div class="grid2"><div class="panel"><h2>If one zone is lost</h2><ul>${r.zone_loss.map(z => `<li>${esc(z)}</li>`).join('')}</ul></div>
    <div class="panel"><h2>Other node types</h2><div class="scroll"><table><tr><th>node type</th><th>shards</th><th>nodes</th></tr>${r.options.map(o => `<tr><td>${esc(o.node_type)}</td><td>${o.shards}</td><td>${o.nodes}</td></tr>`).join('')}</table></div>
    <p class="note">Memory sizes from ${link(node_source, "AWS's supported node types")}, read 22 December 2026.</p></div></div>`;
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
  if (j) { $('#joinplan').value = j.dataset.join; location.hash = '#review'; review(); }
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
  if (run && ['risky', 'fix', 'reset'].includes(run.kind)) $('#labevents').innerHTML = eventsHTML(run) + (run.state !== 'running' ? (run.summary || []).map(s => `<li class="good"><time></time><span>${esc(s)}</span></li>`).join('') : '');
  if (run && !running && PROOFS[run.kind] && seenRun !== run.id + run.state) { seenRun = run.id + run.state; loadLast(run.kind); }
  renderProof();
}
async function poll() {
  if (!document.hidden) {
    try {
      const s = await api('/api/state?watch=1&since=' + since);
      state = s;
      if (s.points.length) { points = points.concat(s.points).slice(-600); since = points[points.length - 1].t; }
      renderRun(); renderCluster(); tourTick();
    } catch { /* the next poll tries again */ }
  }
  setTimeout(poll, 700);
}

// ---- tour ----
let tourAt = -1, tourWait = null;
const TOUR = [
  {t: 'Review the healthy cluster', x: 'The tool connects as a read-only user and checks what it can. Look at the verdict, and at what it says it could not check.', b: 'Review it', hash: '#review', run: async () => { $('#joinplan').value = ''; await review(); $('#report').scrollIntoView(); }},
  {t: 'Make it risky', x: 'Real commands on the lab: a wrong eviction policy, a large customer under one hash tag, one replica killed.', b: 'Make it risky', hash: '#review', run: async () => { window.scrollTo(0, 0); await act('risky'); await done('risky'); }},
  {t: 'Review again', x: 'The tool was not told what changed. Expect "Not ready": a shard with no replica (FO1), identity keys that can be evicted (MEM3), one shard far above the rest (SK1).', b: 'Review again', hash: '#review', run: async () => { await review('MEM3'); }},
  {t: 'Prove the eviction finding', x: 'The same request stream against five set-ups of real redis-server. Watch returning devices being treated as new.', b: 'Run the proof', hash: '#prove/eviction', run: async () => { await act('eviction'); await done('eviction'); $('#prooftables').scrollIntoView(); }, note: 'This proof restores the lab when it ends, so the risky state is cleared for you.'},
  {t: 'Make it risky again, then fix it', x: 'The fix sets the policy back, splits the big customer across 32 hash tags while serving, and restarts the replica.', b: 'Risky, then Fix it', hash: '#review', run: async () => { window.scrollTo(0, 0); await act('risky'); await done('risky'); await act('fix'); await done('fix'); }},
  {t: 'Review once more', x: 'The same checks, on the repaired cluster. MEM4 may still warn for a minute or two: Prometheus remembers the evictions.', b: 'Review', hash: '#review', run: async () => { await review(); $('#report').scrollIntoView(); }},
  {t: 'A change that would destroy data', x: 'A real plan file that replaces the replication group. The verdict comes from the file alone, with no connection.', b: 'Show the plan', hash: '#terraform', run: async () => { const b = $$('#plantabs button').find(b => /replace/.test(b.dataset.plan)) || $('#plantabs button'); await showPlan(b.dataset.plan); }},
  {t: 'Take it home', x: 'One read-only ACL user, two commands, or files only. That is how your team would run it next week.', b: 'Show me how', hash: '#yours', run: async () => {}}
];
function done(kind) { return new Promise(res => { tourWait = {kind, res, after: state.run ? state.run.id : 0}; }); }
function tourTick() {
  const r = state.run;
  if (tourWait && r && r.kind === tourWait.kind && r.state !== 'running' && r.id >= tourWait.after) { const w = tourWait; tourWait = null; w.res(); }
}
function tourShow(i) {
  tourAt = i;
  const s = TOUR[i];
  $('#tour').hidden = false; document.body.classList.add('touring');
  $('#tourstep').textContent = `Step ${i + 1} of ${TOUR.length}`;
  $('#tourtitle').textContent = s.t; $('#tourtext').textContent = s.x;
  const d = $('#tourdo'); d.textContent = s.b; d.disabled = false; d.dataset.done = '';
  $('#tournext').textContent = i === TOUR.length - 1 ? 'Finish' : 'Skip';
}
function tourEnd() { tourAt = -1; tourWait = null; $('#tour').hidden = true; document.body.classList.remove('touring'); }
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
  await s.run();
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
  if (v === 'terraform' && meta && !planName && meta.plans.length) showPlan((meta.plans.find(p => /replace/.test(p.name)) || meta.plans[0]).name);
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
  $('#review').addEventListener('click', () => review());
  for (const id of ['#peak', '#joinplan']) $(id).addEventListener('change', () => { if (liveReport) review(); });
  window.addEventListener('hashchange', route);
  route();
  poll();
  setInterval(loadAlerts, 5000);
}
init();
