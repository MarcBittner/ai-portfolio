const SID = Math.random().toString(36).slice(2) + Date.now().toString(36);
const $ = (s, r = document) => r.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (v, d = 1) => (v * 100).toFixed(d) + "%";

async function api(path, method = "GET", body) {
  const r = await fetch(path, {
    method,
    headers: { "x-session-id": SID, "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(path + " " + r.status);
  return r.json();
}

document.querySelectorAll("nav button").forEach((b) =>
  b.addEventListener("click", () => {
    document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
    document.querySelectorAll("main section").forEach((s) => (s.hidden = s.dataset.t !== b.dataset.tab));
    if (b.dataset.tab === "residency") loadResidency();
  })
);

function spark(values, color) {
  const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 600},${60 - ((v - lo) / span) * 54}`).join(" ");
  return `<svg viewBox="0 0 600 64" preserveAspectRatio="none"><polyline fill="none" stroke="${color}" stroke-width="1.5" points="${pts}"/></svg>`;
}

async function loadFleet() {
  const d = await api("/api/fleet");
  $("#tiles").innerHTML = d.regions
    .map(
      (r) => `<div class="tile ${r.status}"><b>${esc(r.region)}</b>${r.sites} sites<br>Good events ${pct(r.good_ratio, 2)}<br>Budget left ${r.budget_remaining_pct}%<br>Burn rate ${r.burn_rate}x</div>`
    )
    .join("");
  $("#faults").innerHTML = d.faults
    .map((f) => `<div><b>${esc(f.title)}</b> ${f.site ? "at " + esc(f.site) : ""}<br>${esc(f.window)}: ${esc(f.effect)}</div>`)
    .join("");
  $("#sites tbody").innerHTML = d.sites
    .map(
      (s) => `<tr data-site="${esc(s.id)}"><td>${esc(s.id)} ${esc(s.name)}</td><td>${esc(s.region)}</td><td>${esc(s.type)}</td><td>${s.streams_up}/${s.streams_total}</td><td>${s.cpu_pct}%</td><td>${s.gpu_pct === null ? "none" : s.gpu_pct + "%"}</td><td>${s.p95_ms} ms</td><td>${pct(s.good_ratio, 2)}</td><td>${pct(s.upload_success, 1)}</td><td>${s.disk_pct}%</td><td>${s.faults.map((f) => `<span class="chip">${esc(f)}</span>`).join(" ")}</td></tr>`
    )
    .join("");
  document.querySelectorAll("tr[data-site]").forEach((tr) => tr.addEventListener("click", () => openSite(tr.dataset.site)));
}

async function openSite(id) {
  const s = await api("/api/fleet/sites/" + id);
  const box = $("#site-detail");
  box.hidden = false;
  box.innerHTML = `<h3>${esc(s.id)} ${esc(s.name)}: 7 days, hourly (synthetic)</h3>
    <div>p95 latency (ms)${spark(s.series.p95_ms, "#4aa3ff")}</div>
    <div>Clip upload success${spark(s.series.upload_ok, "#3fb27f")}</div>
    <div>Camera streams up${spark(s.series.streams_up, "#e0a82e")}</div>
    <div>Edge disk used (%)${spark(s.series.disk_pct, "#e5534b")}</div>`;
}

let rolloutState = null;

async function loadRollout() {
  const d = await api("/api/rollout");
  $("#rel").innerHTML = d.releases.map((r) => `<option value="${esc(r.release)}">${esc(r.release)} (build ${esc(r.build)})</option>`).join("");
}

function renderRings(st, shown) {
  $("#rings").innerHTML = st.rings
    .map(
      (r, i) =>
        `<div class="ring ${i < shown ? "shown " + (r.halt ? "halt" : "pass") : ""}"><b>${esc(r.name)}</b><br>${r.sites.length} sites<br>${i < shown ? `Burn ${r.burn}x ${r.halt ? "HALT" : "pass"}<br>${esc(r.reason)}` : "waiting"}</div>`
    )
    .join("");
}

function renderEvidence(st) {
  const ev = st.evidence;
  const box = $("#evidence");
  if (!ev) { box.hidden = true; return; }
  const traces = ev.traces
    .map((t) => {
      const bars = t.spans.map((s) => `<span title="${esc(s.name)} ${s.ms} ms" style="width:${(s.ms / 2200) * 100}%;background:${s.name === "infer" ? "#e5534b" : "#4aa3ff"}"></span>`).join("");
      return `<div>${esc(t.label)}: ${t.total_ms} ms total (${t.spans.map((s) => esc(s.name) + " " + s.ms).join(", ")})<div class="bars">${bars}</div></div>`;
    })
    .join("");
  box.hidden = false;
  box.innerHTML = `<h3>Evidence</h3>
    <p>Gate decision: burn <b class="bad">${ev.burn}x</b> at ${esc(ev.ring)} (threshold ${ev.threshold}x). Error budget burned in the bake: <b>${ev.budget_burned_pct}%</b>. Affected: ${esc(ev.worst_group)} sites ${ev.affected_sites.map(esc).join(", ")}.</p>
    <p>Rollback: ${st.rollback.reverted_sites.length} sites back to ${esc(st.rollback.to)}; burn after rollback <b class="good">${st.rollback.post_burn}x</b>.</p>
    <h4>Traces (synthetic)</h4>${traces}`;
}

async function startRollout() {
  const btn = $("#b-start");
  btn.disabled = true;
  $("#summary").hidden = true;
  $("#b-summary").disabled = true;
  const st = await api("/api/rollout/start", "POST", { release: $("#rel").value });
  rolloutState = st;
  $("#timeline").innerHTML = "";
  $("#evidence").hidden = true;
  renderRings(st, 0);
  let ringsShown = 0;
  for (const e of st.events) {
    await new Promise((r) => setTimeout(r, 120));
    const li = document.createElement("li");
    li.className = e.kind;
    li.innerHTML = `<span class="t">${esc(e.t)}</span>${esc(e.msg)}`;
    $("#timeline").appendChild(li);
    if (e.kind === "pass" || e.kind === "halt") { ringsShown += 1; renderRings(st, ringsShown); }
  }
  renderEvidence(st);
  $("#b-summary").disabled = st.status !== "halted_rolled_back";
  btn.disabled = false;
}

async function writeSummary() {
  const box = $("#summary");
  box.hidden = false;
  box.textContent = "Writing...";
  $("#b-summary").disabled = true;
  try {
    const s = await api("/api/rollout/summary", "POST");
    box.innerHTML = `<h3>Incident summary</h3><p>${esc(s.text)}</p><p class="note">${esc(s.label)} Decided by: ${esc(s.decided_by)}.</p>`;
  } catch (e) {
    box.textContent = "Summary unavailable. The halt decision does not depend on it.";
  }
  $("#b-summary").disabled = false;
}

async function showFile(kind) {
  const f = await api("/api/files");
  const pre = $("#filebox");
  pre.hidden = false;
  pre.textContent = f[kind];
}

function renderResidency(r) {
  $("#res-tile").className = "tile big " + (r.green ? "green" : "red");
  $("#res-tile").innerHTML = r.green
    ? `<b>EU residency: green</b>All ${r.eu_clips} clips from EU sites are stored in EU-region buckets.`
    : `<b>EU residency: RED</b>${r.violations.length} EU clip(s) stored outside the EU.`;
  $("#buckets tbody").innerHTML = r.clips_by_bucket.map((b) => `<tr><td>${esc(b.bucket)}</td><td>${esc(b.region)}</td><td>${b.clips}</td></tr>`).join("");
  $("#violations").innerHTML = r.violations.map((v) => `<li class="bad">${esc(v.clip)} from ${esc(v.site)} is in ${esc(v.stored_in)}</li>`).join("");
}

async function loadResidency() {
  renderResidency(await api("/api/residency"));
  const c = await api("/api/cost");
  $("#cost").innerHTML = c.regions
    .map((r) => {
      const anomalies = r.days.filter((d) => d.anomaly);
      const note = anomalies.length
        ? `<span class="chip">ANOMALY day ${anomalies.map((d) => d.day).join(", ")}: $${anomalies[0].total} vs median $${r.median_day} (cloudwatch ${anomalies[0].cloudwatch}, transfer ${anomalies[0].transfer}; matches the edge disk fault)</span>`
        : `<span class="good">no anomaly</span>`;
      return `<p><b>${esc(r.region)}</b> ${r.days.map((d) => `<span class="${d.anomaly ? "bad" : ""}" style="white-space:nowrap">Day ${d.day} $${d.total}</span>`).join(" &middot; ")} ${note}</p>`;
    })
    .join("");
}

$("#b-start").addEventListener("click", startRollout);
$("#b-summary").addEventListener("click", writeSummary);
document.querySelectorAll("[data-file]").forEach((b) => b.addEventListener("click", () => showFile(b.dataset.file)));
$("#b-misplace").addEventListener("click", async () => renderResidency(await api("/api/residency/misplace", "POST")));
$("#b-reset").addEventListener("click", async () => { await api("/api/reset", "POST"); renderResidency(await api("/api/residency")); });

(async () => {
  await api("/api/reset", "POST");
  await Promise.all([loadFleet(), loadRollout()]);
})();
