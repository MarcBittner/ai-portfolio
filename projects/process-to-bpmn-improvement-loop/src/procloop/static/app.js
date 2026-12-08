const $ = (id) => document.getElementById(id);
const sid = "s" + Math.random().toString(36).slice(2, 12);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const post = async (u, b) => {
  const r = await fetch(u, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ sid, ...b }) });
  const d = await r.json();
  if (!r.ok) throw new Error(d.detail || r.status);
  return d;
};
const chip = (src) => {
  if (!src) return "";
  const kind = src.startsWith("template") || src.startsWith("rules") ? "rules" : src.startsWith("fallback") ? "warn" : "model";
  return `<span class="chip ${kind}">${esc(src)}</span>`;
};
document.querySelectorAll("nav button").forEach((b) => b.onclick = () => {
  document.querySelectorAll("nav button,section").forEach((e) => e.classList.remove("on"));
  b.classList.add("on"); $(b.dataset.t).classList.add("on");
});
let current = null;

fetch("/api/scenarios").then((r) => r.json()).then((list) => {
  list.forEach((s, i) => {
    const b = document.createElement("button"); b.className = "alt"; b.textContent = s.title; b.dataset.key = s.key;
    b.onclick = () => { current = s.key; $("text").value = s.text; };
    $("samples").appendChild(b);
    if (i === 0) b.onclick();
  });
});

function renderLint(el, lint) {
  el.innerHTML = lint.map((l) => `<tr><td class="${l.ok ? "ok" : "bad"}">${l.ok ? "pass" : "FAIL"}</td><td>${esc(l.check)} <span class="mut">${esc(l.detail)}</span></td></tr>`).join("");
}

$("gen").onclick = async () => {
  $("gen").disabled = true; $("genstat").textContent = $("usemodel").checked ? "asking the model, can take ~20 s…" : "building…";
  try {
    const d = await post("/api/generate", { scenario: current, text: $("text").value, use_model: $("usemodel").checked });
    $("out").style.display = "block"; $("svg").innerHTML = d.svg; renderLint($("lint"), d.lint);
    $("prov").innerHTML = chip("steps: " + d.labels.parser) + (d.labels.model ? " " + chip(d.labels.model) : "");
    $("dl").href = "/api/bpmn?sid=" + sid; $("genstat").textContent = `${d.counts.tasks} tasks, ${d.counts.gateways} decisions`;
    $("explain").textContent = "model is writing…"; $("exsrc").innerHTML = ""; $("exfacts").textContent = "";
    $("mout").style.display = "none"; $("minestat").textContent = d.has_log ? "" : "Custom text has no production log: the mining step works on the three samples.";
    post("/api/explain", {}).then((e) => { $("explain").textContent = e.text; $("exsrc").innerHTML = chip(e.source); $("exfacts").textContent = "Facts given to the writer: " + e.facts; })
      .catch((e) => { $("explain").textContent = String(e); });
  } catch (e) { $("genstat").textContent = String(e.message || e); }
  $("gen").disabled = false;
};

const fmt = (m) => (m == null ? "" : Math.round(m));
let props = [], decided = {};
function renderProps(narr = {}) {
  $("props").innerHTML = props.length ? props.map((p) => {
    const st = decided[p.id];
    return `<div class="prop ${st === "approve" ? "done" : st ? "rej" : ""}" data-id="${esc(p.id)}"><b>${esc(p.title)}</b><br>
      <span class="small"><b>Evidence:</b> ${esc(p.evidence)}.<br><b>Change:</b> ${esc(p.change)}.<br><span class="mut"><b>Assumption:</b> ${esc(p.assumption)}</span></span>
      <p class="small" id="n-${esc(p.id.replace(":", "_"))}">${narr[p.id] ? esc(narr[p.id].text) + " " + chip(narr[p.id].source) : '<span class="mut">model is writing the rationale…</span>'}</p>
      ${st ? `<span class="chip">${st === "approve" ? "approved" : "rejected"} by you</span>` :
        `<button class="go" data-d="approve">Approve</button> <button class="alt" data-d="reject">Reject</button>`}</div>`;
  }).join("") : '<p class="ok">No change is justified by this log. The control process stays as it is.</p>';
  $("props").querySelectorAll("button[data-d]").forEach((b) => b.onclick = () => decide(b.closest(".prop").dataset.id, b.dataset.d));
}
const kpi = (b, a, g) => {
  $("kpi").innerHTML = `<div><b>${b.mean_cycle_min} → ${a.mean_cycle_min} min</b>mean cycle time (${g.mean_cycle_pct}% better)</div>
    <div><b>${b.p90_cycle_min} → ${a.p90_cycle_min} min</b>slowest 10% (${g.p90_cycle_pct}% better)</div>
    <div><b>${b.within_8h_pct}% → ${a.within_8h_pct}%</b>finished within 8 hours</div>
    <div><b>${b.human_touches} → ${a.human_touches}</b>human steps per case</div>`;
};
let narrCache = {};
async function decide(id, d) {
  const r = await post("/api/decide", { proposal: id, decision: d });
  decided[id] = d; renderProps(narrCache); kpi(r.before, r.after, r.gain);
  $("svg2").innerHTML = r.svg; renderLint($("lint2"), r.lint);
  $("lint2").innerHTML = `<p class="${r.lint.every((l) => l.ok) ? "ok" : "bad"}">${r.lint.filter((l) => l.ok).length}/${r.lint.length} BPMN checks pass after your changes</p>`;
  $("audit").innerHTML = r.audit.map((a) => `<tr><td>${a.t}</td><td>${esc(a.event)} ${esc(a.title || a.source || "")}</td></tr>`).join("");
}
$("mine").onclick = async () => {
  $("mine").disabled = true; $("minestat").textContent = "simulating and mining…";
  try {
    if (!$("svg").innerHTML) await $("gen").onclick();
    const m = await post("/api/mine", {});
    $("mout").style.display = "block"; $("minestat").textContent = `${m.mined.cases} cases, mean cycle ${m.mined.mean_cycle_min} min`;
    $("mtab").innerHTML = "<tr><th>Step</th><th>Kind</th><th>Cases</th><th>Mean wait</th><th>p90 wait</th><th>Share of cycle</th><th>Redo rate</th><th>Approved</th></tr>" +
      Object.entries(m.mined.tasks).map(([n, t]) => `<tr><td>${esc(n)}</td><td>${t.kind}</td><td>${t.n}</td><td>${fmt(t.mean_wait)} min</td><td>${fmt(t.p90_wait)} min</td><td>${Math.round(t.share_of_cycle * 100)}%</td><td>${Math.round(t.rework_rate * 100)}%</td><td>${t.approve_rate == null ? "" : Math.round(t.approve_rate * 100) + "%"}</td></tr>`).join("");
    props = m.proposals; decided = {}; narrCache = {}; renderProps();
    kpi(m.baseline, m.baseline, { mean_cycle_pct: 0, p90_cycle_pct: 0 });
    $("assume").textContent = "Gains are replays of the changed process with the mined timings, on a seed the miner did not see. Assumptions are listed under each proposal.";
    $("audit").innerHTML = ""; $("lint2").innerHTML = "";
    $("svg2").innerHTML = $("svg").innerHTML;
    post("/api/narrate", {}).then((n) => { narrCache = Object.fromEntries(n.items.map((i) => [i.id, i])); renderProps(narrCache); });
  } catch (e) { $("minestat").textContent = String(e.message || e); }
  $("mine").disabled = false;
};

async function runEval(degrade) {
  $("evstat").textContent = "running…";
  const r = await fetch("/api/eval?degrade=" + degrade).then((x) => x.json());
  const m = r.metrics;
  $("evout").innerHTML = `<div class="card"><h2>Gate: <span class="${r.passed ? "ok" : "bad"}">${r.passed ? "PASS" : "FAIL"}</span>${r.degraded ? " (parser deliberately broken)" : ""}</h2>
  <table>${r.checks.map((c) => `<tr><td class="${c.ok ? "ok" : "bad"}">${c.ok ? "pass" : "FAIL"}</td><td>${esc(c.check)}</td></tr>`).join("")}</table>
  <p class="small mut">${esc(r.note)}</p></div>
  <div class="grid"><div class="card"><h2>Step classification, per kind</h2><table><tr><th>Kind</th><th>Labelled</th><th>Precision</th><th>Recall</th></tr>
  ${Object.entries(m.kind_scores).map(([k, v]) => `<tr><td>${k}</td><td>${v.n}</td><td>${v.precision ?? ""}</td><td>${v.recall ?? ""}</td></tr>`).join("")}</table></div>
  <div class="card"><h2>Mining and improvement</h2><table>
  <tr><td>Planted problems found</td><td>${m.planted_found} / ${m.planted_total}</td></tr>
  <tr><td>False proposals on the clean control</td><td>${m.control_false_positives}</td></tr>
  <tr><td>BPMN lint checks passed</td><td>${Math.round(m.lint_pass * 100)}% of ${m.lint_checks}</td></tr>
  ${Object.entries(m.gains).map(([k, g]) => `<tr><td>Mean cycle gain, ${k}</td><td>${g.mean_cycle_pct}%</td></tr>`).join("")}</table></div></div>`;
  $("evstat").textContent = "";
}
$("ev").onclick = () => runEval(false);
$("evbad").onclick = () => runEval(true);
