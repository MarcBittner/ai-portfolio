"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x, d = 0) => (x * 100).toFixed(d) + "%";
const S = { tab: "start", st: null, line: null, perf: null, perfRes: {}, models: null, run: null, joints: null, scored: null, live: null, flags: {}, selfcheck: null, poll: null, busy: {} };
const TABS = ["start", "line", "data", "models", "proof"];
const FEATURE_LABEL = {
  amps_mean: "mean current (A)", volts_mean: "mean voltage (V)", volts_step: "arc-voltage jitter (V)", travel_mean: "travel speed (mm/s)",
  wfs_mean: "wire feed (mm/s)", gas_mean: "mean gas flow (L/min)", gas_dip_frac: "arc time under 10 L/min", heat_kj_mm: "heat input (kJ/mm)",
};
const GROUP_LABEL = { gas: "Shielding gas", heat: "Heat input and travel", arc: "Arc stability" };
const STATUS = {
  ok: ["ok", "Healthy"], idle: ["idle", "Idle"], gap: ["warn", "Gap"], stalled: ["warn", "Stalled"], quarantine: ["warn", "Quarantine"],
  schema: ["bad", "Schema break"], drift: ["bad", "Sensor drift"],
};

async function api(path, method = "GET", body) {
  const r = await fetch(path, { method, headers: body ? { "content-type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
}
function toast(msg, ms = 3500) {
  $$(".toast").forEach((t) => t.remove());
  const t = document.createElement("div");
  t.className = "toast"; t.textContent = msg; t.setAttribute("role", "status");
  document.body.append(t); setTimeout(() => t.remove(), ms);
}
async function act(key, fn) {
  if (S.busy[key]) return;
  S.busy[key] = true; draw();
  try { await fn(); } catch (e) { toast("Error: " + e.message, 6000); } finally { S.busy[key] = false; draw(); }
}
const busy = (k, label) => (S.busy[k] ? `<span class="spin"></span>${label}` : label);

function go(tab, sel) {
  S.tab = tab; location.hash = tab; load(tab).then(() => {
    draw();
    if (sel) setTimeout(() => { const el = $(sel); if (el) { el.scrollIntoView({ behavior: "smooth", block: "center" }); el.classList.add("hl"); setTimeout(() => el.classList.remove("hl"), 2600); } }, 60);
  });
}

async function load(tab) {
  S.st = await api("/api/state");
  if (tab === "line" || tab === "start") S.line = await api("/api/line");
  if (tab === "data") S.perf = await api("/api/perf");
  if (tab === "models") { S.models = await api("/api/models"); if (!S.joints) S.joints = await api("/api/joints"); S.live = await api("/api/live/scores"); }
  if (tab === "proof" && !S.selfcheck) runSelfcheck();
  if (S.line && S.line.running) startPoll();
}
function startPoll() {
  if (S.poll) return;
  S.poll = setInterval(async () => {
    try { S.line = await api("/api/line"); } catch (e) { return; }
    if (!S.line.running) { clearInterval(S.poll); S.poll = null; toast("Run finished: " + S.line.stored.toLocaleString() + " samples stored."); }
    if (S.tab === "line" || S.tab === "start") draw();
  }, 600);
}

/* ---------- Start ---------- */
function doneSteps() {
  const l = S.line, m = S.models;
  const faultSeen = l && l.audit.some((a) => a.kind === "fault");
  return [
    l && l.stored > 0,
    faultSeen && l.stored > 0,
    l && l.dead_counts.replayed > 0,
    S.flags.perf,
    m ? m.runs.some((r) => r.status === "champion") : S.flags.promoted,
    S.flags.live,
  ];
}
function viewStart() {
  const h = S.st.history, d = doneSteps();
  const steps = [
    ["Start the line", "Eight simulated welding stations stream samples to the ingest API over HTTP. Watch every device report healthy.", "Run 60 s"],
    ["Break it on purpose", "Switch on the five faults (dropped uplink, retries, a firmware change, a drifting flowmeter, a glitching sensor) and run again.", "Open faults"],
    ["Repair without losing data", "A firmware update changed the units. The contract quarantined those samples. Register the adapter and replay the dead-letter queue.", "Go to dead letters"],
    ["Read the queries", "See the real SQL, then add two indexes and watch EXPLAIN ANALYZE go from a full scan to an index scan.", "Open the data"],
    ["Train, test, gate, promote", "Build a versioned training set, train a model, run behavioural tests, and see why a bad candidate cannot be promoted.", "Open models"],
    ["Catch the drift", "Run the line with the flowmeter drifting on W-07: the monitor flags it, and the model starts calling healthy welds defective because it reads the sensor.", "See live scores"],
  ];
  return `
  <section class="card dark hero">
    <div>
      <h1>From a welding arc to a model you can <em>trust</em></h1>
      <p class="lead">A weld shop's edge devices stream current, voltage, wire feed, travel speed and shielding-gas flow. This is the backend that receives that stream, refuses or repairs bad data, joins it to inspection results, and trains a weld-defect model that has to pass a gate before anyone relies on it.</p>
      <p class="mute">Built for the posting <b>Backend Data + AI Engineer</b> at Jeevy Fabrication: <i>"setting up and monitoring data streams between edge devices and our backend systems, and designing model training and testing workflows to fully leverage these data streams."</i></p>
      <div class="row"><button class="btn" data-a="walk0">Start the guided walk</button><button class="btn line" data-go="proof">See the engineering</button></div>
    </div>
    <div>
      <div class="facts">
        <div class="fact"><b>${h.samples.toLocaleString()}</b><span>weld samples</span></div>
        <div class="fact"><b>${h.joints.toLocaleString()}</b><span>weld joints</span></div>
        <div class="fact"><b>${h.jobs}</b><span>fabrication jobs</span></div>
        <div class="fact"><b>${h.inspected.toLocaleString()}</b><span>inspected (RT/UT)</span></div>
      </div>
      <p class="mute" style="margin-top:.8rem">Real PostgreSQL 17 behind a FastAPI service, NumPy for the model. Nothing here is mocked: the stations post over HTTP to the same ingest route you can call yourself.</p>
    </div>
  </section>
  <section class="card" id="walk">
    <div class="row" style="justify-content:space-between"><h2>Guided walk, about four minutes</h2><span class="chip info">${d.filter(Boolean).length} of 6 done</span></div>
    <ol class="steps">${steps.map((s, i) => `<li class="${d[i] ? "done" : ""}"><div><b>${esc(s[0])}</b><small>${esc(s[1])}</small></div><button class="btn sm ${d[i] ? "line" : ""}" data-step="${i}">${esc(s[2])}</button></li>`).join("")}</ol>
  </section>
  <section class="card">
    <h2>What the posting asks, and where it is in this demo</h2>
    <div class="scroll"><table class="map"><thead><tr><th>The posting</th><th>In this demo</th></tr></thead><tbody>
      <tr><td>Data streams between edge devices and backend systems</td><td>Eight stations send batches with sequence numbers. The ingest route validates a data contract, stores idempotently, keeps out-of-order data and counts duplicates. <a href="#line" data-go="line">The line</a></td></tr>
      <tr><td>Monitoring those streams</td><td>Per-device health from SQL: gaps in the sequence, lag, retries, quarantine, and a gas-flow drift test against each station's own history.</td></tr>
      <tr><td>When the shop floor changes under you</td><td>A firmware update changes a unit. Bad samples go to a dead-letter queue with the reason, and replay after a one-line adapter.</td></tr>
      <tr><td>Backend and SQL depth</td><td>Window functions build the features. EXPLAIN ANALYZE before and after the right indexes, measured live. <a href="#data" data-go="data">The data</a></td></tr>
      <tr><td>Model training and testing workflows</td><td>Reproducible dataset hash, a job-level split with a leakage block, a champion-challenger gate, per-defect and per-station results, behavioural tests. <a href="#models" data-go="models">The models</a></td></tr>
      <tr><td>Deploying software into the built world</td><td>Sensors lie. The demo shows a sensor drifting and what that does to the model, rather than assuming clean data.</td></tr>
    </tbody></table></div>
  </section>`;
}

/* ---------- Line ---------- */
function viewLine() {
  const l = S.line, st = S.st, pg = l.progress;
  const sc = st.scenarios;
  const pr = pg ? Math.round((pg.tick / pg.ticks) * 100) : l.running ? 100 : 0;
  const faultRows = Object.entries(sc).map(([k, v]) => `<div class="toggle"><button class="sw ${l.faults[k] ? "on" : ""}" role="switch" aria-checked="${!!l.faults[k]}" aria-label="${esc(v.title)}" data-fault="${k}"></button><div><b>${esc(v.title)}</b> <span class="mono mute">${v.device}</span><br><small>${esc(v.what)}</small></div></div>`).join("");
  const dev = l.devices.map((d) => {
    const [cls, label] = STATUS[d.status] || ["idle", d.status];
    return `<div class="dev s-${d.status}" data-dev="${d.device}"><header><b>${d.device}</b><span class="chip ${cls}">${label}</span></header><div class="mute" style="font-size:.78rem">${d.process} &middot; ${d.bay}</div><div class="note">${esc(d.note)}</div>
      <div class="kv"><div><b>${d.received.toLocaleString()}</b>stored</div><div><b>${d.missing}</b>missing</div><div><b>${d.late}</b>late</div><div><b>${d.duplicates}</b>dupes</div><div><b>${d.quarantined}</b>quarantined</div><div><b>${d.gas_z === null ? "-" : d.gas_z}</b>gas z</div></div></div>`;
  }).join("");
  const dl = l.dead_letters.map((r) => `<tr><td class="mono">${esc(r.device_id)}</td><td class="mono">${r.seq ?? "-"}</td><td><span class="chip ${r.status === "open" ? "warn" : "ok"}">${r.status}</span></td><td><b class="mono">${esc(r.code)}</b><br><small>${esc(r.reason)}</small></td></tr>`).join("");
  const ad = l.adapters.length > 0;
  const curl = `curl -s -X POST ${location.origin}/api/ingest/${st.sid} \\\n  -H 'content-type: application/json' \\\n  -d '{"device_id":"W-01","schema_version":1,"samples":[{"seq":900001,"ts":"2026-12-19T10:00:00+00:00",\n       "joint_id":"L-W-01-900","pass_no":1,"amps":221.4,"volts":24.1,"wfs":149.0,"travel":5.0,"gas_lpm":16.2}]}'`;
  return `
  <section class="card">
    <div class="row" style="justify-content:space-between"><div><h2>The line</h2><p class="mute" style="margin:0">Eight stations, one sample per second while the arc is on, sent as batches of five line-seconds. Line time runs faster than real time.</p></div>
    <div class="row"><button id="run60" class="btn" data-a="run60" ${l.running ? "disabled" : ""}>${l.running ? '<span class="spin"></span>Running' : "Run 60 line-seconds"}</button><button class="btn line" data-a="run120" ${l.running ? "disabled" : ""}>Run 120</button></div></div>
    ${l.running || pr ? `<div class="bar" style="margin-top:.7rem"><i style="width:${pr}%"></i></div>` : ""}
    <div class="row mute" style="margin-top:.5rem;font-size:.85rem"><span><b>${l.stored.toLocaleString()}</b> samples stored for this visit</span><span>&middot; line clock ${esc(l.sim_now.slice(11, 19))} UTC</span></div>
  </section>
  <div class="devs" id="devs">${dev}</div>
  <div class="grid g2" style="margin-top:1rem">
    <section class="card" id="faults"><h2>Break the line</h2><p class="mute">Switch faults on, then run the line. Each one is something a real shop floor does.</p>${faultRows}</section>
    <section class="card" id="dlq"><div class="row" style="justify-content:space-between"><h2>Dead-letter queue</h2><span class="chip ${l.dead_counts.open ? "warn" : "ok"}">${l.dead_counts.open} open &middot; ${l.dead_counts.replayed} replayed</span></div>
      <p class="mute">Samples the contract refuses are kept with the reason, never dropped and never stored as if they were good.</p>
      <div class="toggle" style="border:0"><button class="sw ${ad ? "on" : ""}" role="switch" aria-checked="${ad}" aria-label="Register the unit adapter" data-adapter="1"></button><div><b>Register adapter <span class="mono">gas_cfh_to_lpm</span></b><br><small>Accept schema v2 and convert cubic feet per hour to litres per minute (x 0.471947).</small></div></div>
      <button class="btn" data-a="replay" ${l.dead_counts.open ? "" : "disabled"}>${busy("replay", "Replay dead letters")}</button>
      ${dl ? `<div class="scroll"><table class="tbl" style="margin-top:.6rem"><thead><tr><th>Device</th><th>Seq</th><th>State</th><th>Why</th></tr></thead><tbody>${dl}</tbody></table></div>` : `<p class="mute" style="margin-top:.6rem">Empty. Switch on "Firmware update on W-06" and run the line.</p>`}
    </section>
  </div>
  <div class="grid g2">
    <section class="card"><h2>What just happened</h2>${l.audit.length ? `<div class="scroll"><table class="tbl"><tbody>${l.audit.map((a) => `<tr><td class="mono mute" style="white-space:nowrap">${esc(a.ts.slice(11, 19))}</td><td><span class="chip info">${esc(a.kind)}</span></td><td style="min-width:11rem">${esc(a.detail)}</td></tr>`).join("")}</tbody></table></div>` : '<p class="mute">Nothing yet. Press "Run 60 line-seconds".</p>'}</section>
    <section class="card"><h2>Call the ingest API yourself</h2><p class="mute">This is the route the stations use. Run it in a terminal; the device appears above. Re-send the same body and the duplicate counter rises while the stored count does not.</p><pre>${esc(curl)}</pre></section>
  </div>`;
}

/* ---------- Data ---------- */
function viewData() {
  const p = S.perf;
  const qs = Object.entries(p.queries);
  const cur = S.perfQ || "trace";
  const q = p.queries[cur];
  const r = S.perfRes[cur];
  const max = r ? Math.max(r.naive.ms, r.tuned.ms) : 1;
  const bar = (ms, cls) => { const w = Math.max(1.5, (Math.log10(ms * 1000 + 1) / Math.log10(max * 1000 + 1)) * 100); return `<div class="b ${cls}"><i style="width:${w}%"></i></div>`; };
  const res = r ? `
    <div class="qbar"><span>Naive table</span><div class="b naive"><i style="width:${Math.max(1.5, (Math.log10(r.naive.ms * 1000 + 1) / Math.log10(max * 1000 + 1)) * 100)}%"></i></div><b class="mono">${r.naive.ms} ms</b></div>
    <div class="qbar"><span>Tuned table</span><div class="b tuned"><i style="width:${Math.max(1.5, (Math.log10(r.tuned.ms * 1000 + 1) / Math.log10(max * 1000 + 1)) * 100)}%"></i></div><b class="mono">${r.tuned.ms} ms</b></div>
    <p><b>${r.naive.ms >= r.tuned.ms ? (r.naive.ms / r.tuned.ms).toFixed(r.naive.ms / r.tuned.ms > 20 ? 0 : 1) + "x faster" : "no gain"}</b> ${q.index ? "with the index" : "(an index cannot help a query that reads every row)"}. Median of 5 EXPLAIN ANALYZE runs, bar widths on a log scale.</p>
    <div class="grid g2"><div><small class="mute">Naive plan</small><pre>${esc(r.naive.nodes.join("\n  > "))}\nbuffers touched: ${r.naive.buffers}   rows: ${r.naive.rows_returned}</pre></div><div><small class="mute">Tuned plan</small><pre>${esc(r.tuned.nodes.join("\n  > "))}\nbuffers touched: ${r.tuned.buffers}   rows: ${r.tuned.rows_returned}</pre></div></div>` : '<p class="mute">Press the button to measure.</p>';
  void bar;
  return `
  <section class="card"><h2>The data: ${p.sizes.rows.toLocaleString()} weld samples in PostgreSQL</h2>
    <p class="mute">History is stored twice, byte for byte: <code>samples</code> carries the indexes a good schema would have, <code>samples_naive</code> starts with none, like a first version. Run each query on both, then add the indexes to the naive table yourself.</p>
    <div class="row"><span class="chip ${p.indexed ? "ok" : "warn"}" id="idxstate">${p.indexed ? "Naive table now has the two indexes" : "Naive table has no indexes"}</span>
      <button class="btn alt sm" data-a="idx-create" ${p.indexed ? "disabled" : ""}>${busy("idx", "Create both indexes")}</button>
      <button class="btn line sm" data-a="idx-drop" ${p.indexed ? "" : "disabled"}>Drop them again</button>
      <small class="mute">heap ${esc(p.sizes.heap)} &middot; indexes on the tuned table ${esc(p.sizes.idx)}</small></div>
  </section>
  <section class="card" id="perf-q">
    <div class="pill-row" role="tablist">${qs.map(([k, v]) => `<button class="btn sm ${k === cur ? "alt" : "line"}" data-q="${k}">${esc(v.title)}</button>`).join("")}</div>
    <p style="margin-top:.7rem">${esc(q.why)}</p>
    <pre>${esc(q.sql.replaceAll("{t}", "samples"))}</pre>
    ${q.index ? `<p class="mute">Index that serves it: <code>${esc(q.index.replace("samples_naive", "samples"))}</code></p>` : ""}
    <button class="btn" data-a="perf-run">${busy("perf", "Run EXPLAIN ANALYZE on both tables")}</button>
    <div style="margin-top:.8rem">${res}</div>
  </section>
  <section class="card"><h2>How the data is shaped</h2>
    <div class="arch">
      <div><b>stations, jobs, joints</b>8 stations across 4 bays, 100 jobs, 1,506 joints with welder, process and pass count</div>
      <div><b>samples</b>One row per second of arc: current, voltage, wire feed, travel speed, gas flow</div>
      <div><b>inspections</b>RT or UT result per joint, 10 to 72 hours after welding. Joints not yet inspected have no row</div>
      <div><b>live_samples</b>What the stations send now, keyed by (session, device, seq) so a replay cannot double-count</div>
      <div><b>dead_letter, datasets, runs</b>Rejected samples with reasons, versioned training sets, and the model registry</div>
    </div>
    <p class="mute">Labels arrive late. A joint welded yesterday has no inspection yet; the dataset build excludes those joints and reports how many, rather than treating "not inspected" as "passed".</p>
  </section>`;
}

/* ---------- Models ---------- */
function metricRow(label, c, k, fmt) { return `<tr><td>${label}</td><td class="num"><b>${fmt(c.candidate)}</b></td><td class="num">${fmt(c.champion)}</td></tr>`; }
function viewModels() {
  const m = S.models, ds = m.datasets[0], r = S.run ? m.runs.find((x) => x.id === S.run) || S.run : m.runs[0];
  const cfg = S.cfg || (S.cfg = { split: "by_job", groups: ["gas", "heat", "arc"], l2: 1 });
  const champ = S.st.champion;
  let out = "";
  if (r) {
    const mm = r.metrics, c = mm.candidate, ch = mm.champion;
    const mt = { candidate: c, champion: ch };
    out = `
    <div class="row" style="justify-content:space-between"><h3>Run ${r.id}: ${r.params.groups.map((g) => GROUP_LABEL[g]).join(" + ")}, split ${r.params.split === "by_job" ? "by job" : "at random"}</h3><span class="chip ${r.gate.passed ? "ok" : "bad"}">${r.status === "champion" ? "Champion" : r.gate.passed ? "Gate passed" : "Gate blocked"}</span></div>
    <div class="grid g2"><div class="scroll"><table class="tbl"><thead><tr><th>Held-out jobs (${c.n_test} joints, ${c.n_pos} defective)</th><th class="num">This run</th><th class="num">${esc(mm.champion_name)}</th></tr></thead><tbody>
      ${metricRow("AUC", mt, "auc", (x) => x.auc.toFixed(3))}
      <tr><td>AUC 95% interval (bootstrap)</td><td class="num">${c.auc_lo.toFixed(2)} to ${c.auc_hi.toFixed(2)}</td><td class="num">${ch.auc_lo.toFixed(2)} to ${ch.auc_hi.toFixed(2)}</td></tr>
      ${metricRow("Recall, flag the riskiest 20%", mt, "recall", (x) => pct(x.recall))}
      ${metricRow("Precision of those flags", mt, "precision", (x) => pct(x.precision))}
      ${["porosity", "lack_of_fusion", "undercut"].map((t) => `<tr><td>${t.replace("_", " ")} caught</td><td class="num">${c.types[t].caught} of ${c.types[t].n}</td><td class="num">${ch.types[t].caught} of ${ch.types[t].n}</td></tr>`).join("")}
      <tr><td>Fit time</td><td class="num">${mm.fit_ms} ms</td><td class="num">-</td></tr></tbody></table></div>
    <div><h3>Gate</h3>${r.gate.checks.map((x) => `<div class="check ${x.passed ? "" : "f"}"><span class="t">${x.passed ? "&#10003;" : "&#10007;"}</span><div>${esc(x.name)}<small>${esc(x.detail)}</small></div></div>`).join("")}
    <h3 style="margin-top:.8rem">Behavioural tests</h3>${r.tests.map((x) => `<div class="check ${x.passed ? "" : "f"}"><span class="t">${x.passed ? "&#10003;" : "&#10007;"}</span><div>${esc(x.name)}<small>${esc(x.detail)}</small></div></div>`).join("")}</div></div>
    <details style="margin-top:.6rem"><summary>Recall by station on the held-out jobs</summary><table class="tbl"><thead><tr><th>Station</th><th class="num">Joints</th><th class="num">Defective</th><th class="num">Caught</th></tr></thead><tbody>${c.slices.map((s) => `<tr><td class="mono">${s.station}</td><td class="num">${s.n}</td><td class="num">${s.positives}</td><td class="num">${s.caught}</td></tr>`).join("")}</tbody></table></details>
    <div class="row" style="margin-top:.7rem"><button class="btn" data-a="promote" data-id="${r.id}" ${r.gate.passed && r.status === "candidate" ? "" : "disabled"}>${r.status === "champion" ? "Already champion" : "Promote to champion"}</button><small class="mute">${r.gate.passed ? "Every gate check passed." : "Promotion is disabled until every gate check passes."}</small></div>`;
  }
  const runs = m.runs.length ? `<div class="scroll"><table class="tbl"><thead><tr><th>Run</th><th>Features</th><th>Split</th><th class="num">AUC</th><th>Gate</th><th>Status</th></tr></thead><tbody>${m.runs.map((x) => `<tr style="cursor:pointer" data-run="${x.id}"><td>${x.id}</td><td>${x.params.groups.join(" + ")}</td><td>${x.params.split === "by_job" ? "by job" : "random"}</td><td class="num">${x.metrics.candidate.auc.toFixed(3)}</td><td><span class="chip ${x.gate.passed ? "ok" : "bad"}">${x.gate.passed ? "passed" : "blocked"}</span></td><td>${x.status}</td></tr>`).join("")}</tbody></table></div>` : "";
  const sj = S.scored;
  const maxc = sj && sj.contributions.length ? Math.max(...sj.contributions.map((c) => Math.abs(c.effect)), 0.001) : 1;
  return `
  <section class="card">
    <div class="row" style="justify-content:space-between"><h2>Dataset</h2><span class="chip info">champion in service: ${esc(champ.name)}</span></div>
    <p class="mute">One row per welded joint. Features are computed in SQL from the raw samples (window functions, filtered aggregates); the label is the inspection result, joined in. The table is hashed so a model can always be traced to the exact data it saw.</p>
    <details><summary>Show the feature query</summary><pre>${esc(m.feature_sql.replace(/%\(dip\)s/g, "10"))}</pre></details>
    <div class="row" style="margin-top:.5rem"><button class="btn" data-a="build">${busy("build", ds ? "Build it again (same hash)" : "Build dataset")}</button>
    ${ds ? `<span class="mono">v${ds.version} &middot; ${ds.hash.slice(0, 12)} &middot; ${ds.n_rows.toLocaleString()} labelled joints &middot; ${ds.n_pos} defective (${pct(ds.n_pos / ds.n_rows, 1)}) &middot; ${ds.n_pending} awaiting inspection, excluded &middot; built in ${ds.built_ms} ms</span>` : '<small class="mute">No dataset yet.</small>'}</div>
  </section>
  <section class="card" id="train-card">
    <h2>Train a candidate and put it through the gate</h2>
    <div class="row"><b>Features</b>${Object.keys(S.st.groups).map((g) => `<label class="opt"><input type="checkbox" data-g="${g}" ${cfg.groups.includes(g) ? "checked" : ""}>${GROUP_LABEL[g]}</label>`).join("")}</div>
    <div class="row" style="margin-top:.5rem"><b>Split</b><select id="split"><option value="by_job" ${cfg.split === "by_job" ? "selected" : ""}>By job (each job wholly in train or test)</option><option value="random_joint" ${cfg.split === "random_joint" ? "selected" : ""}>At random by joint (leaks jobs)</option></select>
      <b>L2</b><input id="l2" type="number" min="0" max="100" step="0.5" value="${cfg.l2}" style="width:5rem">
      <button class="btn" data-a="train">${busy("train", "Train and test")}</button></div>
    <p class="mute">Try the defaults first. Then drop the gas group, or switch to a random split, and watch the gate refuse.</p>
    <div id="run-out" style="margin-top:.6rem">${out}</div>
    ${runs ? `<h3 style="margin-top:1rem">Run history</h3>${runs}` : ""}
  </section>
  <section class="card">
    <h2>Score one weld</h2>
    <p class="mute">Pick a joint from the inspected history. The champion scores it before the inspection result is shown.</p>
    <div class="row"><select id="joint">${(S.joints || []).map((j) => `<option value="${j.joint_id}" ${sj && sj.joint_id === j.joint_id ? "selected" : ""}>${j.joint_id} &middot; ${j.station_id} &middot; ${esc(j.job)}</option>`).join("")}</select><button class="btn" data-a="score">${busy("score", "Score it")}</button></div>
    ${sj ? `<div class="grid g2" style="margin-top:.8rem"><div><p><b style="font-size:1.4rem">${pct(sj.score, 1)}</b> risk score by <span class="mono">${esc(sj.model)}</span><br>${sj.flagged ? '<span class="chip bad">Flagged for re-inspection</span>' : '<span class="chip ok">Not flagged</span>'} <small class="mute">cut-off ${pct(sj.flag_threshold, 1)}, riskier than ${pct(1 - sj.percentile_riskier)} of joints</small></p>
      <p>Inspection result: <b>${sj.inspection === "pass" ? "passed" : sj.inspection.replace("_", " ")}</b> ${sj.inspection === "pass" ? (sj.flagged ? '<small class="mute">(a false alarm)</small>' : "") : sj.flagged ? '<small class="mute">(caught)</small>' : '<small class="mute">(missed)</small>'}</p></div>
      <div><small class="mute">What moved the score (right raises risk)</small>${sj.contributions.map((c) => `<div class="contrib"><span>${esc(FEATURE_LABEL[c.feature] || c.feature)}</span><div class="c"><i style="${c.effect >= 0 ? `left:50%;width:${(Math.abs(c.effect) / maxc) * 50}%;background:var(--ember)` : `right:50%;width:${(Math.abs(c.effect) / maxc) * 50}%;background:var(--ok)`}"></i></div><span class="mono">${c.value.toFixed(2)}</span></div>`).join("")}</div></div>` : ""}
  </section>
  <section class="card" id="live-card">
    <h2>Score the live line</h2>
    <p class="mute">The champion scores the joints the stations have sent this visit and compares the share flagged with each station's history. Run the line with "Flowmeter drifts on W-07" on and look at W-07.</p>
    ${S.live && S.live.length ? `<table class="tbl"><thead><tr><th>Device</th><th class="num">Live joints</th><th class="num">Flagged now</th><th class="num">Flagged in history</th><th class="num">Gas z</th><th></th></tr></thead><tbody>${S.live.map((x) => { const dr = x.gas_z !== null && Math.abs(x.gas_z) >= 6; return `<tr><td class="mono">${x.device}</td><td class="num">${x.joints}</td><td class="num">${pct(x.flagged_share)}</td><td class="num">${pct(x.history_flagged_share)}</td><td class="num">${x.gas_z === null ? "-" : x.gas_z}</td><td>${dr ? (x.flagged_share > x.history_flagged_share ? '<span class="chip bad">model reads the sensor, not the weld</span>' : '<span class="chip warn">drift flagged by the monitor</span>') : ""}</td></tr>`; }).join("")}</tbody></table>` : '<p class="mute">No live joints yet. Run the line first.</p>'}
    <div class="row" style="margin-top:.5rem"><button class="btn line sm" data-go="line">Go to the line</button><button class="btn line sm" data-a="refresh-live">Refresh scores</button></div>
  </section>`;
}

/* ---------- Proof ---------- */
async function runSelfcheck() { S.selfcheck = "running"; draw(); try { S.selfcheck = await api("/api/selfcheck"); } catch (e) { S.selfcheck = []; } draw(); }
function viewProof() {
  const sc = S.selfcheck;
  return `
  <section class="card"><div class="row" style="justify-content:space-between"><h2>Checks running live against this database</h2><button class="btn sm" data-a="selfcheck">Run them again</button></div>
    ${sc === "running" || !sc ? '<p class="mute"><span class="spin" style="border-color:#0003;border-top-color:#333"></span>Running...</p>' : sc.map((c) => `<div class="check ${c.passed ? "" : "f"}"><span class="t">${c.passed ? "&#10003;" : "&#10007;"}</span><div>${esc(c.name)}<small>${esc(c.detail)} <span class="mono">(${c.ms} ms)</span></small></div></div>`).join("")}
    <p class="mute" style="margin-top:.6rem">These run in a scratch session that is deleted afterwards. The full pytest suite (line faults over HTTP, the gate, the leakage block, the model code, query plans) runs on every push.</p></section>
  <section class="card"><h2>Architecture</h2>
    <div class="arch"><div><b>Edge devices</b>8 simulated stations. A separate async client posts batches over HTTP, like a gateway would</div><div><b>Ingest API</b>FastAPI. Contract per schema version, physical-range checks, one idempotent INSERT per batch</div><div><b>PostgreSQL 17</b>History, live samples, dead letters, datasets, runs. Per-visitor rows keyed by session</div><div><b>Feature SQL</b>Window functions and filtered aggregates produce one row per joint</div><div><b>Train, test, gate</b>NumPy logistic regression, bootstrap intervals, behavioural tests, registry</div></div>
  </section>
  <section class="grid g2">
    <div class="card"><h2>Decisions and trade-offs</h2><ul>
      <li><b>Idempotency in the key, not in the client.</b> <code>(session, device, seq)</code> is the primary key and the insert is <code>ON CONFLICT DO NOTHING</code>, so retries, gateway replays and dead-letter replays are safe by construction.</li>
      <li><b>Quarantine, never drop, never guess.</b> A sample outside the contract is stored with its reason. Only a registered adapter can change how it is read.</li>
      <li><b>Split by job.</b> Joints in one job share material, settings and welders. Random splits put the same job on both sides, so the test stops being a test.</li>
      <li><b>A linear model on purpose.</b> With 1,500 labelled joints, a transparent model with bootstrap intervals beats a flexible one nobody can audit. The gate is the product, not the model.</li>
      <li><b>One process, one database.</b> PostgreSQL runs inside the container and is rebuilt on start. A real deployment would put a broker (Kafka or MQTT) in front and partition the samples table by time.</li>
    </ul></div>
    <div class="card"><h2>What this does not claim</h2><ul>
      <li>No real welding data, no real Jeevy data, and no claim about how Jeevy's systems work. Stations, jobs and defects are invented, and the defect rates come from a made-up process model.</li>
      <li>The AUC values describe this synthetic set only.</li>
      <li>Time runs faster than real. Real edge devices need clock sync, buffering on the device and back-pressure, which a simulator only hints at.</li>
      <li>There is no authentication on the ingest route beyond an unguessable per-visit id.</li>
    </ul>
    <p><a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/jeevy-fabrication-demo">Source code and README</a></p></div>
  </section>`;
}

/* ---------- Shell ---------- */
function draw() {
  if (!S.st) return;
  $$("#tabs button").forEach((b) => { b.classList.toggle("on", b.dataset.tab === S.tab); b.setAttribute("aria-selected", b.dataset.tab === S.tab); });
  const keep = window.scrollY;
  const view = { start: viewStart, line: viewLine, data: viewData, models: viewModels, proof: viewProof }[S.tab];
  if ((S.tab === "line" && !S.line) || (S.tab === "data" && !S.perf) || (S.tab === "models" && !S.models)) { $("#main").innerHTML = '<p class="mute">Loading...</p>'; return; }
  const sel = document.activeElement && document.activeElement.id;
  $("#main").innerHTML = view();
  if (sel) { const e = document.getElementById(sel); if (e && e.focus) e.focus(); }
  window.scrollTo(0, keep);
}

document.addEventListener("change", (ev) => {
  const t = ev.target;
  if (!S.cfg) return;
  if (t.dataset && t.dataset.g) S.cfg.groups = $$("[data-g]").filter((x) => x.checked).map((x) => x.dataset.g);
  if (t.id === "split") S.cfg.split = t.value;
  if (t.id === "l2") S.cfg.l2 = parseFloat(t.value) || 0;
});
document.addEventListener("click", (ev) => {
  const t = ev.target.closest("button, [data-go], tr[data-run]");
  if (!t) return;
  if (t.dataset.tab) { go(t.dataset.tab); return; }
  if (t.dataset.go) { ev.preventDefault(); go(t.dataset.go); return; }
  if (t.dataset.run) { S.run = +t.dataset.run; draw(); return; }
  if (t.id === "reset") { act("reset", async () => { await api("/api/reset", "POST"); S.run = S.scored = S.live = S.models = null; S.perfRes = {}; S.flags = {}; await load(S.tab); toast("Demo reset: your line, datasets and models are cleared."); }); return; }
  if (t.dataset.step !== undefined) { stepsRef()[+t.dataset.step](); return; }
  if (t.dataset.fault) { const on = !S.line.faults[t.dataset.fault]; act("f" + t.dataset.fault, async () => { await api("/api/faults", "POST", { name: t.dataset.fault, on }); S.line = await api("/api/line"); }); return; }
  if (t.dataset.adapter) { const on = !S.line.adapters.length; act("ad", async () => { await api("/api/adapters", "POST", { name: "gas_cfh_to_lpm", on }); S.line = await api("/api/line"); }); return; }
  if (t.dataset.q) { S.perfQ = t.dataset.q; draw(); return; }
  const a = t.dataset.a;
  if (!a) return;
  if (a === "walk0") { $("#walk").scrollIntoView({ behavior: "smooth" }); return; }
  if (a === "run60" || a === "run120") act("run", async () => { await api("/api/sim/run", "POST", { seconds: a === "run60" ? 60 : 120 }); S.line = await api("/api/line"); startPoll(); });
  if (a === "replay") act("replay", async () => { const r = await api("/api/deadletter/replay", "POST"); S.line = await api("/api/line"); toast(`Replayed ${r.replayed} samples; ${r.still_rejected} still rejected.`); });
  if (a === "perf-run") act("perf", async () => { S.perfRes[S.perfQ || "trace"] = await api("/api/perf/run", "POST", { query: S.perfQ || "trace" }); S.flags.perf = true; S.perf = await api("/api/perf"); });
  if (a === "idx-create" || a === "idx-drop") act("idx", async () => { const r = await api("/api/perf/indexes", "POST", { action: a === "idx-create" ? "create" : "drop" }); S.perf = await api("/api/perf"); S.perfRes = {}; toast(a === "idx-create" ? `Indexes built in ${r.ms} ms. Run the query again.` : "Indexes dropped."); });
  if (a === "build") act("build", async () => { await api("/api/dataset/build", "POST"); S.models = await api("/api/models"); });
  if (a === "train") act("train", async () => {
    if (!S.models.datasets.length) { await api("/api/dataset/build", "POST"); S.models = await api("/api/models"); }
    const cfg = S.cfg; cfg.groups = $$("[data-g]").filter((x) => x.checked).map((x) => x.dataset.g); cfg.split = $("#split").value; cfg.l2 = parseFloat($("#l2").value) || 0;
    const r = await api("/api/train", "POST", { dataset_id: S.models.datasets[0].id, split: cfg.split, groups: cfg.groups, l2: cfg.l2 });
    S.models = await api("/api/models"); S.run = r.id; toast(r.gate.passed ? "Gate passed: this candidate can be promoted." : "Gate blocked this candidate. Read the failed checks.");
  });
  if (a === "promote") act("promote", async () => { await api("/api/promote/" + t.dataset.id, "POST"); S.flags.promoted = true; S.st = await api("/api/state"); S.models = await api("/api/models"); toast("Promoted. The new champion now scores welds and the live line."); });
  if (a === "score") act("score", async () => { S.scored = await api("/api/score/" + $("#joint").value); });
  if (a === "refresh-live") act("live", async () => { S.live = await api("/api/live/scores"); S.flags.live = true; });
  if (a === "selfcheck") { S.selfcheck = null; runSelfcheck(); }
});
const stepsRef = () => [
  () => go("line", "#run60"), () => go("line", "#faults"), () => go("line", "#dlq"), () => go("data", "#perf-q"), () => go("models", "#train-card"),
  () => { S.flags.live = true; go("models", "#live-card"); },
];
window.addEventListener("hashchange", () => { const t = location.hash.slice(1); if (TABS.includes(t) && t !== S.tab) go(t); });
(async () => {
  const t = location.hash.slice(1);
  if (TABS.includes(t)) S.tab = t;
  try { await load(S.tab); } catch (e) { $("#main").innerHTML = `<div class="err">The demo could not load: ${esc(e.message)}</div>`; return; }
  if (S.tab !== "line") S.line = S.line || (await api("/api/line"));
  draw();
})();
