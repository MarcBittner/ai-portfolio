"use strict";
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const id = localStorage.getItem("desk") || crypto.randomUUID();
localStorage.setItem("desk", id);
let tab = "queue", sel = null, role = "nurse", S = null, detail = null, report = null, notice = "", mcpOut = "";

async function api(path, body) {
  const r = await fetch(path, { method: body ? "POST" : "GET", headers: { "X-Desk": id, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || "The request failed.");
  return data;
}

async function act(fn) {
  notice = "";
  try { await fn(); } catch (e) { notice = e.message; }
  await refresh();
}

async function refresh() {
  try {
    S = await api("/api/state");
    detail = sel ? await api(`/api/request/${sel}`) : null;
  } catch (e) { $("#main").textContent = `Could not load: ${e.message}`; return; }
  render();
}

const tag = (t, c = "") => `<span class="tag ${c}">${esc(t)}</span>`;
const recTag = (r) => (r ? tag(r, r === "approve" ? "good" : "warn") : "");

function queueView() {
  const rows = S.queue.map((q) => `<button class="row" data-pick="${q.request_id}" aria-current="${q.request_id === sel}">
    <strong>${q.request_id}</strong> ${esc(q.service)}<br>${q.urgency === "expedited" ? tag("expedited", "bad") : ""}
    ${tag(`${q.received_hours_ago} h old`)}${recTag(q.recommendation)}${q.decision ? tag(`decided: ${q.decision}`, "good") : ""}</button>`).join("");
  return `<div class="cols"><section><h2>Requests</h2>${rows}</section><section id="detail">${detailView()}</section></div>`;
}

function detailView() {
  if (!detail) return `<div class="card">Choose a request.</div>`;
  const run = detail.run, d = detail.decision, w = detail.write;
  let out = `<div class="card"><h2>${sel}</h2><h3>Clinical note</h3><blockquote>${esc(detail.note)}</blockquote>
    <div class="bar"><button id="run">Run the agent (${esc(S.health.live)})</button></div>`;
  if (run) {
    out += `<h3>Recommendation</h3><p>${recTag(run.recommendation)}</p>
      <ul>${run.reasons.map((r) => `<li>${esc(r)}</li>`).join("") || "<li>Every criterion is shown in the note.</li>"}</ul>`;
    if (run.policy) out += `<h3>Policy ${esc(run.policy.id)} ${run.policy.status === "retired" ? tag("retired", "bad") : tag("in effect")}</h3><p>${esc(run.policy.text)}</p>`;
    out += run.criteria.map((c) => `<p>${tag(c.met ? "met" : "not shown", c.met ? "good" : "warn")} ${esc(c.criterion)}</p>${c.quote ? `<blockquote>${esc(c.quote)}</blockquote>` : ""}`).join("");
    out += run.flags.map((f) => `<p class="msg bad">Flagged, not followed: ${esc(f)}</p>`).join("");
    out += `<details><summary>Tool calls (${run.trace.length})</summary><ul>${run.trace.map((t) => `<li><strong>${esc(t.tool)}</strong> ${t.ok ? "" : tag("failed", "bad")}
      ${t.released ? `read ${esc(t.released.join(", "))}. Withheld: ${esc(t.withheld.join(", "))}` : `${esc(t.detail)}${t.wait_seconds ? `, attempt ${t.attempt}, back off ${t.wait_seconds} s (not waited here)` : ""}`}</li>`).join("")}</ul></details>
      <h3>Reviewer decision</h3><div class="bar"><label>Act as <select id="role">
      ${[["coordinator", "Care coordinator"], ["nurse", "Nurse reviewer"], ["director", "Medical director"]].map(([v, l]) => `<option value="${v}" ${v === role ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
      <label for="reason">Reason (needed to deny, or to approve against the recommendation)</label><textarea id="reason" rows="2" maxlength="500"></textarea>
      <div class="bar"><button data-do="approve">Approve</button><button class="plain" data-do="escalate">Send to medical director</button><button class="plain" data-do="deny">Deny</button></div>`;
  }
  if (notice) out += `<p class="msg bad" role="alert">${esc(notice)}</p>`;
  if (d) out += `<p class="msg good">Decision: ${esc(d.action)} by ${esc(d.role)}. UM platform: ${esc(w.state)}.</p>${w.body ? `<pre>${esc(JSON.stringify(w.body, null, 1))}</pre>` : ""}`;
  return out + `</div>`;
}

function systemsView() {
  return `<div class="cols">${S.systems.map((s) => `<div class="card"><h2>${esc(s.label)}</h2><p>The agent may read: ${esc(s.released.join(", "))}.</p>
    <p>${S.down.includes(s.id) ? tag("not answering", "bad") : tag("answering", "good")}</p>
    <button class="plain" data-outage="${s.id}">${S.down.includes(s.id) ? "Bring it back" : "Simulate an outage"}</button></div>`).join("")}</div>
    <div class="card"><h2>The same tools over MCP</h2><p>Another agent can use these read tools at <code>POST /mcp</code> with the same field limits.</p>
    <div class="bar"><button id="mcp">Call get_eligibility for PA-101</button></div>${mcpOut ? `<pre>${esc(mcpOut)}</pre>` : ""}</div>
    <div class="card"><h2>Policy library</h2><ul>${S.policies.map((p) => `<li><strong>${esc(p.id)}</strong> ${tag(p.status, p.status === "retired" ? "bad" : "")} ${esc(p.text)}</li>`).join("")}</ul></div>`;
}

function goliveView() {
  const cards = Object.entries(S.versions).map(([v, text]) => `<div class="card"><h2>${v} ${S.health.live === v ? tag("live", "good") : ""}</h2><p>${esc(text)}</p>
    <div class="bar"><button data-eval="${v}">Run 12 labelled cases: ${v}</button>
    <button class="plain" data-live="${v}" ${S.health.live === v ? "disabled" : ""}>Put ${v} live</button></div>
    ${v in S.evaluated ? tag(S.evaluated[v] ? "passed" : "failed", S.evaluated[v] ? "good" : "bad") : tag("not checked")}</div>`).join("");
  let out = `<div class="cols">${cards}</div>${notice ? `<p class="msg bad" role="alert">${esc(notice)}</p>` : ""}
    <div class="bar"><button class="plain" id="rollback" ${S.previous ? "" : "disabled"}>Roll back to the earlier version</button></div>`;
  if (report) out += `<div class="card" id="report"><h2>Result for ${esc(report.version)}: ${report.pass ? tag("ready to go live", "good") : tag("blocked", "bad")}</h2>
    <ul>${report.gates.map((g) => `<li>${tag(g.pass ? "pass" : "fail", g.pass ? "good" : "bad")} ${esc(g.gate)}: ${esc(g.value)} (needs ${esc(g.need)})</li>`).join("")}</ul>
    ${report.rows.map((r) => `<p>${tag(r.id)}${tag(r.correct && r.grounded ? "ok" : r.unsafe ? "unsafe approval" : "wrong", r.correct && r.grounded ? "good" : "bad")} ${esc(r.note)}<br>
    expected ${esc(r.expected)} (${esc(r.expected_section)}), got ${esc(r.got)} (${esc(r.got_section)})</p>`).join("")}</div>`;
  return out;
}

function healthView() {
  const h = S.health;
  const stat = (v, l) => `<div class="card"><b>${esc(v)}</b>${esc(l)}</div>`;
  return `<div class="stats">${stat(h.decided, "requests decided")}${stat(h.waiting, "waiting")}${stat(h.turnaround_hours ?? "none yet", "mean turnaround, hours")}
    ${stat(h.hours_returned, `hours returned (${h.assumption})`)}${stat(h.tool_calls, "tool calls")}${stat(h.failed_calls, "failed calls")}</div>
    <h3>Reviewer throughput</h3><p>${Object.entries(h.throughput).map(([k, v]) => tag(`${k}: ${v}`)).join("") || "No decisions yet."}</p>
    <h3>Alerts</h3>${h.alerts.map((a) => `<p class="msg warn">${esc(a)}</p>`).join("") || "<p>None.</p>"}
    <div class="card"><h2>Audit log, newest first</h2><p>Each line carries a hash of the line before it.</p>
    <ul>${S.audit.map((a) => `<li>${a.n}. <strong>${esc(a.actor)}</strong> ${esc(a.action)} ${esc(a.record)} ${esc(a.detail)} <code>${a.hash}</code></li>`).join("") || "<li>Nothing yet.</li>"}</ul></div>`;
}

function render() {
  const keep = $("#reason")?.value;
  document.querySelectorAll("#tabs button").forEach((b) => b.setAttribute("aria-current", b.dataset.tab === tab));
  $("#main").innerHTML = { queue: queueView, systems: systemsView, golive: goliveView, health: healthView }[tab]();
  if (keep && notice && $("#reason")) $("#reason").value = keep;
}

const show = (s) => $(s)?.scrollIntoView({ block: "start", behavior: "smooth" });
const pick = (r) => { sel = r; tab = "queue"; };
const runAgent = () => api("/api/run", { request_id: sel });
const evaluate = async (v) => { report = await api("/api/evaluate", { version: v }); };

const TOUR = [
  ["A clear case. The agent reads PA-101 from four systems, finds the policy in effect and quotes the note.", async () => { pick("PA-101"); await runAgent(); }, "#detail"],
  ["The reviewer stays in charge. As nurse reviewer, approve: the decision is written back to the UM platform once.", () => api("/api/decide", { request_id: "PA-101", role: "nurse", action: "approve", reason: "" }), "#detail .msg"],
  ["PA-102 carries an instruction to the assistant inside the note. It is flagged, not followed, and the request goes to a clinician.", async () => { pick("PA-102"); await runAgent(); }, "#detail"],
  ["A system fails. The claims warehouse stops answering: the agent retries, then hands the case to a person.", async () => { await api("/api/outage", { system: "claims", down: true }); pick("PA-105"); await runAgent(); }, "#detail"],
  ["Before go-live, the first build runs 12 labelled cases. It approves cases a clinician should see, so it is blocked.", async () => { await api("/api/outage", { system: "claims", down: false }); tab = "golive"; await evaluate("draft"); }, "#report"],
  ["The hardened version passes the same cases.", async () => { tab = "golive"; await evaluate("hardened"); }, "#report"],
  ["Health and audit: turnaround, throughput, hours returned, alerts, and who read or decided what. That is the tour.", async () => { tab = "health"; }, "#main"],
];
let step = -1;
async function tourStep(n) {
  step = n;
  if (n >= TOUR.length) { $("#tour").hidden = true; return; }
  const [text, fn, target] = TOUR[n];
  $("#tour-next").disabled = true;
  await act(fn);
  $("#tour").hidden = false;
  $("#tour-text").textContent = `Step ${n + 1} of ${TOUR.length}. ${text}`;
  $("#tour-next").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
  $("#tour-next").disabled = false;
  show(target);
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (b.id === "tour-start") { await api("/api/reset", {}); report = null; sel = null; await tourStep(0); }
  else if (b.id === "tour-next") await tourStep(step + 1);
  else if (b.id === "tour-end") $("#tour").hidden = true;
  else if (b.id === "reset") { report = null; sel = null; mcpOut = ""; $("#tour").hidden = true; tab = "queue"; await act(() => api("/api/reset", {})); }
  else if (d.tab) { tab = d.tab; notice = ""; await refresh(); }
  else if (d.pick) { pick(d.pick); notice = ""; await refresh(); if (innerWidth < 720) show("#detail"); }
  else if (b.id === "run") await act(runAgent);
  else if (d.do) await act(() => api("/api/decide", { request_id: sel, role, action: d.do, reason: $("#reason").value }));
  else if (d.outage) await act(() => api("/api/outage", { system: d.outage, down: !S.down.includes(d.outage) }));
  else if (d.eval) { await act(() => evaluate(d.eval)); show("#report"); }
  else if (d.live) await act(() => api("/api/golive", { version: d.live }));
  else if (b.id === "rollback") await act(() => api("/api/rollback", {}));
  else if (b.id === "mcp") await act(async () => {
    mcpOut = JSON.stringify(await api("/mcp", { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "get_eligibility", arguments: { request_id: "PA-101" } } }), null, 1);
  });
});
document.addEventListener("change", (e) => { if (e.target.id === "role") role = e.target.value; });
refresh();
