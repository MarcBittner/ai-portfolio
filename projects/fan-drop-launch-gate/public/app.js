const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const api = async (path, body) => {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
};
const S = { scenario: null, spike: null, fixes: null, plan: null, state: null };

const badge = (ok, a = "pass", b = "fail") => `<span class="badge ${ok ? "pass" : "fail"}">${ok ? a : b}</span>`;
const source = (s) => s.by === "model"
  ? `<div class="msg ${s.tier === "offline" || s.tier === "fallback" ? "warn" : ""}">Answered by the shared model, tier <b>${esc(s.tier)}</b>${s.label ? `: ${esc(s.label)}` : ""}.</div>`
  : `<div class="msg warn">Answered by code, not a model. ${esc(s.note || "")}</div>`;

function testsTable(rows) {
  return `<div class="tablewrap"><table><tr><th>Test</th><th>Must be</th><th>Result</th><th>Detail</th></tr>${rows.map((t) =>
    `<tr class="${t.ok ? "" : "bad"}"><td>${esc(t.id)} ${esc(t.title)}</td><td>${t.expect}</td><td>${badge(t.ok, "ok", "FAIL")}</td><td>${esc(t.detail)}</td></tr>`).join("")}</table></div>`;
}

function pick(el, items, key, onPick) {
  el.innerHTML = items.map((i) => `<button data-id="${i.id}" class="${S[key] === i.id ? "sel" : ""}">${esc(i.title)}</button>`).join("");
  el.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { S[key] = b.dataset.id; pick(el, items, key, onPick); onPick(); }));
}

async function showTests() {
  const sc = S.state.scenarios.find((s) => s.id === S.scenario);
  $("story").textContent = sc.story;
  const t = await api("/api/rules/test", { scenario: S.scenario });
  S.fixes = null;
  $("proposal").innerHTML = "";
  $("tests").innerHTML = `<div class="msg ${t.failing ? "bad" : "ok"}"><b>${t.failing ? `${t.failing} of 20 tests fail: this PR is blocked.` : "All 20 tests pass."}</b></div>` + testsTable(t.results);
  $("fixSection").hidden = t.failing === 0;
  if (t.failing === 0) S.fixes = [];
  await showGate();
}

async function propose(useModel = true) {
  $("propose").disabled = true; $("proposeCode").disabled = true;
  $("proposal").innerHTML = `<p class="hint">Asking the model (the offline CPU model can take up to a minute)...</p>`;
  try {
    const p = await api("/api/rules/propose", { scenario: S.scenario, useModel });
    S.fixes = p.chosen;
    const flags = [
      p.invented.length ? `<div class="msg bad">Rejected, not in the catalog: <code>${p.invented.map(esc).join(", ")}</code></div>` : "",
      p.trap.length ? `<div class="msg bad">Over-broad fix chosen: <code>${p.trap.map(esc).join(", ")}</code>. Look at the tests that now fail.</div>` : "",
      p.useless.length ? `<div class="msg warn">Applied but not needed: <code>${p.useless.map(esc).join(", ")}</code></div>` : "",
      p.missed.length ? `<div class="msg warn">Still needed, not chosen: <code>${p.missed.map(esc).join(", ")}</code></div>` : "",
    ].join("");
    const nfail = p.after.filter((t) => !t.ok).length;
    $("proposal").innerHTML = source(p.source) +
      `<p>Chosen: ${p.chosen.length ? p.chosen.map((c) => `<code>${esc(c)}</code>`).join(" ") : "<i>nothing valid</i>"}</p>${flags}` +
      `<div class="msg ${p.pass ? "ok" : "bad"}"><b>After the fixes: ${nfail === 0 ? "all 20 tests pass" : `${nfail} of 20 tests still fail`}.</b></div>` +
      testsTable(p.after.filter((t) => !t.ok || p.before.find((b) => b.id === t.id && !b.ok)));
  } catch (e) {
    $("proposal").innerHTML = `<div class="msg bad">${esc(e.message)}</div>`;
  }
  await showGate();
  $("propose").disabled = false; $("proposeCode").disabled = false;
}

const num = (n, d = 0) => Number(n).toFixed(d);
function column(title, v, plan) {
  return `<div class="card"><h3>${title} ${badge(v.pass, "pass", "fail")}</h3>
    <p><small>edge cache ${plan.cacheTtlS}s · ${plan.shards} counter shards · queue ${plan.queue ? "on" : "off"}</small></p>
    <p>Origin load: <b>${num(v.originRps)}</b> req/s<br>Pre-save writes: <b>${num(v.presaveRps)}</b>/s vs capacity <b>${num(v.writeCapacityRps)}</b>/s<br>Failed pre-saves: <b>${num(v.failedPct)}%</b> · extra delay <b>${num(v.delayS)} s</b></p>
    ${v.reasons.map((r) => `<div class="msg bad">${esc(r)}</div>`).join("")}</div>`;
}

async function showSpike() {
  const sp = S.state.spikes.find((s) => s.id === S.spike);
  $("spikeStory").textContent = sp.story;
  S.plan = null;
  $("capacity").innerHTML = "";
  await showGate();
}

async function plan(useModel = true) {
  $("plan").disabled = true; $("planCode").disabled = true;
  $("capacity").innerHTML = `<p class="hint">Asking the model...</p>`;
  try {
    const c = await api("/api/capacity", { spike: S.spike, useModel });
    S.plan = c.plan;
    $("capacity").innerHTML = source(c.source) +
      (c.problems.length ? `<div class="msg warn">${c.problems.map(esc).join("<br>")}</div>` : "") +
      `<div class="cols">${column("Naive (no cache, 1 counter)", c.naive, { cacheTtlS: 0, shards: 1, queue: false })}${column("Model's plan", c.verdict, c.plan)}${c.tuned ? column("Code tuner (cheapest passing)", c.tuned.verdict, c.tuned.plan) : `<div class="card"><h3>Code tuner</h3><p>No plan inside the limits exists for this spike.</p></div>`}</div>`;
  } catch (e) {
    $("capacity").innerHTML = `<div class="msg bad">${esc(e.message)}</div>`;
  }
  await showGate();
  $("plan").disabled = false; $("planCode").disabled = false;
}

async function showGate() {
  if (S.fixes === null || S.plan === null) {
    $("verdict").innerHTML = `<p class="hint">Run steps 2 and 3 (step 2 is skipped for a PR with no failing tests). The gate uses the repaired rules and the launch plan above.</p>`;
    return;
  }
  const g = await api("/api/gate", { scenario: S.scenario, spike: S.spike, fixes: S.fixes, plan: S.plan });
  $("verdict").innerHTML = `<div class="gate ${g.go ? "go" : "nogo"}">${g.go ? "GO: safe to launch" : "NO-GO"}</div>` +
    (g.blockers.length ? `<ul>${g.blockers.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>` : `<p>All 20 rule tests pass and the plan holds the spike.</p>`);
}

async function showEval() {
  const e = await api("/api/eval");
  $("evalOut").innerHTML = `<p><b>${e.passed}/${e.total} checks pass</b> (${Object.entries(e.byKind).map(([k, v]) => `${k} ${v}`).join(", ")}). The same table prints from <code>npm run eval</code>.</p>` +
    `<div class="tablewrap"><table><tr><th>Check</th><th>Kind</th><th>Result</th><th>What it proves</th></tr>${e.rows.map((r) => `<tr class="${r.ok ? "" : "bad"}"><td>${esc(r.id)}</td><td>${r.kind}</td><td>${badge(r.ok, "pass", "FAIL")}</td><td>${esc(r.detail)}</td></tr>`).join("")}</table></div>`;
}

document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === b));
  $("gate").hidden = b.dataset.tab !== "gate";
  $("eval").hidden = b.dataset.tab !== "eval";
  if (b.dataset.tab === "eval") showEval();
}));
$("propose").addEventListener("click", () => propose(true));
$("proposeCode").addEventListener("click", () => propose(false));
$("plan").addEventListener("click", () => plan(true));
$("planCode").addEventListener("click", () => plan(false));

(async () => {
  S.state = await api("/api/state");
  S.scenario = S.state.scenarios[0].id;
  S.spike = S.state.spikes[1].id;
  pick($("scenarios"), S.state.scenarios, "scenario", showTests);
  pick($("spikes"), S.state.spikes, "spike", showSpike);
  $("spikeStory").textContent = S.state.spikes[1].story;
  await showTests();
})();
