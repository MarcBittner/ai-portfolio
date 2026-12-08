const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const post = (path, body) => fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).then((r) => r.json());
const pct = (x) => (x * 100).toFixed(1) + "%";
let state;

function tierTag(tier, label) {
  if (!tier) return '<span class="tag">code only</span>';
  const small = tier === "fallback" || tier === "offline";
  return `<span class="tag ${small ? "warn" : "model"}">model tier: ${esc(tier)}</span>${label ? ` <span class="mut">${esc(label)}</span>` : ""}`;
}
const useModel = () => $("useModel").checked && state.llm;
const down = () => [...document.querySelectorAll("#board input:checked")].map((i) => i.value);

async function init() {
  state = await (await fetch("/api/state")).json();
  if (!state.llm) { $("useModel").checked = false; $("useModel").disabled = true; }
  $("samples").innerHTML = state.samples.map((s) => `<button data-id="${s.id}">${esc(s.title)}</button>`).join("");
  $("samples").onclick = (e) => { const b = e.target.closest("button"); if (b) pick(b.dataset.id); };
  $("board").innerHTML = state.providers.map((p) => `<label class="tag"><input type="checkbox" value="${p.id}"> ${esc(p.label)}</label>`).join(" ");
  $("gq").value = `mutation {\n  submitCall(callId: "demo-graphql", transcript: "I need a ride to Riverside Clinic tomorrow morning at 9am. Pick me up from home.") {\n    status provider\n    extraction { service when place dest }\n    attempts { provider ok }\n  }\n}`;
  pick(state.samples[0].id);
}
function pick(id) {
  const s = state.samples.find((x) => x.id === id);
  $("transcript").value = s.transcript;
  document.querySelectorAll("#samples button").forEach((b) => b.classList.toggle("on", b.dataset.id === id));
}
const NAMES = { service: "Service", when: "When", place: "Address / pickup", dest: "Destination" };

$("run").onclick = async () => {
  $("run").disabled = true; $("run").textContent = "Reading the call...";
  const r = await post("/api/calls", { transcript: $("transcript").value, down: down(), useModel: useModel(), callId: "web-" + Date.now() });
  $("run").disabled = false; $("run").textContent = "Book it";
  $("outsec").hidden = false;
  if (r.error) { $("status").innerHTML = `<div class="flag">${esc(r.error)}</div>`; return; }
  const e = r.extraction;
  $("fields").innerHTML = "<tr><th>Field</th><th>Value</th><th>Found by</th></tr>" +
    Object.keys(NAMES).map((f) => `<tr><td>${NAMES[f]}</td><td>${e[f] ? esc(e[f]) : '<span class="bad">missing</span>'}</td><td>${e[f] ? `<span class="tag ${e.sources[f] === "model" ? "model" : ""}">${e.sources[f]}</span>` : ""}</td></tr>`).join("") +
    `<tr><td>Needs</td><td>${e.needs.length ? esc(e.needs.join(", ")) : '<span class="mut">none stated</span>'}</td><td><span class="tag">rules</span></td></tr>`;
  const m = r.model;
  $("modelnote").innerHTML = !m ? '<p class="mut">The rules found everything, or the model was off, so no model call was made.</p>' :
    `<p>${tierTag(m.tier, m.label)} accepted: ${m.accepted.length ? esc(m.accepted.join(", ")) : "nothing"}.` +
    m.rejected.map((x) => ` <span class="bad">Rejected ${esc(x.field)} "${esc(x.value)}": ${esc(x.why)}.</span>`).join("") + (m.error ? ` <span class="bad">${esc(m.error)}</span>` : "") + "</p>";
  $("questions").innerHTML = r.questions.length ? '<div class="flag"><b>The caller is asked:</b><ul>' + r.questions.map((q) => `<li>${esc(q.text)}</li>`).join("") + "</ul>No provider is booked until these are answered.</div>" : "";
  const d = r.dispatch;
  $("status").innerHTML = r.status === "assigned" ? `<div class="good">Booked with <b>${esc(d.provider)}</b> after ${d.attempts.filter((a) => !a.skipped).length} attempt(s).</div>` :
    r.status === "escalated" ? `<div class="flag"><b>Handed to a person.</b> ${esc(r.escalation || "")}</div>` : '<div class="mut">Waiting for the caller.</div>';
  $("attempts").innerHTML = d ? "<tr><th>Provider</th><th>Result</th></tr>" + d.attempts.map((a) => `<tr><td>${esc(a.provider)}</td><td>${a.skipped ? '<span class="tag warn">skipped, circuit open</span>' : a.ok ? '<span class="ok">accepted</span>' : '<span class="bad">failed</span>'}</td></tr>`).join("") : "";
};

$("sim").onclick = async () => {
  $("sim").disabled = true;
  const r = await post("/api/reliability", { useModel: useModel() });
  $("sim").disabled = false;
  const row = (n, p) => `<tr><td>${n}</td><td>${p.assigned}/${p.total}</td><td><b>${pct(p.reliability)}</b></td><td>${p.escalated}</td><td>${p.p95AssignMin} min</td><td>${pct(p.worstWindow.reliability)}</td></tr>`;
  const n = r.note;
  $("simout").innerHTML = `<table><tr><th>Policy</th><th>Booked</th><th>Reliability</th><th>To a person</th><th>p95 time to book</th><th>Worst hour</th></tr>${row("One attempt, one provider", r.single)}${row("Retry + failover + breaker", r.failover)}</table>` +
    `<div class="${r.meets ? "good" : "flag"}">Goal ${pct(r.slo)}: ${r.meets ? "met" : "not met"} with failover.</div>` +
    `<p><b>Facts (written by code):</b> ${esc(n.facts || n.text)}</p>` +
    (n.source === "model" ? `<p><b>Model's phrasing:</b> ${esc(n.text)}</p><p>${tierTag(n.tier, n.label)} <span class="mut">Its numbers were checked against the computed ones; its wording was not, so read the facts above first.</span></p>` :
      `<p><span class="tag">no model text shown</span>${n.rejected ? ` <span class="bad">Model text rejected: it used numbers the code did not compute (${esc(n.rejected.join(", "))}).</span>` : ""}${n.note ? ` <span class="mut">${esc(n.note)}</span>` : ""}</p>`);
};

$("gqrun").onclick = async () => { $("gqout").textContent = JSON.stringify(await post("/graphql", { query: $("gq").value, useModel: false }), null, 2); };

document.querySelectorAll(".tab").forEach((t) => (t.onclick = async () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  for (const id of ["flow", "api", "eval"]) $(id).hidden = id !== t.dataset.tab;
  if (t.dataset.tab === "eval") {
    const r = await (await fetch("/api/eval")).json();
    const rows = (xs) => xs.map((x) => `<tr><td>${esc(x.label)}</td><td>${x.correct}/${x.total}</td><td>${pct(x.rate)}</td></tr>`).join("");
    $("evalout").innerHTML = `<table><tr><th>Extraction field (rules only)</th><th>Correct</th><th>Rate</th></tr>${rows(r.fields)}</table><table><tr><th>Safety check</th><th>Correct</th><th>Rate</th></tr>${rows(r.safety)}</table>` +
      `<p>Simulated day: one provider ${pct(r.reliability.single)}, failover ${pct(r.reliability.failover)}, goal ${pct(r.reliability.slo)}.</p>` +
      r.gates.map((g) => `<div class="${g.pass ? "good" : "flag"}">${g.pass ? "PASS" : "FAIL"}: ${esc(g.name)}</div>`).join("") + `<p class="mut">The model path is not scored here: the eval runs offline so it reproduces to the digit.</p>`;
  }
}));
init();
