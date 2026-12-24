const $ = (s) => document.querySelector(s);
let state, evals, tab = "queue", badResult;

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const money = (c) => (c === null ? "" : `$${(c / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
const service = (s) => ({ "community-habilitation": "Community habilitation", respite: "Respite", "supported-living": "Supported living" })[s] ?? "none";
const table = (head, rows) => `<div class="scroll"><table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const btn = (label, act, data = {}, cls = "") => `<button class="${cls}" data-act="${act}" ${Object.entries(data).map(([k, v]) => `data-${k}="${esc(v)}"`).join(" ")}>${label}</button>`;
const checksList = (checks) => `<ul>${checks.map((c) => `<li class="${c.ok ? "ok" : "bad"}">${c.ok ? "Passed" : "Refused"}: ${esc(c.name)} <span class="muted">(${esc(c.detail)})</span></li>`).join("")}</ul>`;

async function call(path, body) {
  const res = await fetch(path, { method: body ? "POST" : "GET", headers: { "x-role": $("#role").value, "content-type": "application/json" }, body: body && JSON.stringify(body) });
  const data = await res.json().catch(() => ({ error: "The server did not answer. Try again." }));
  if (!res.ok) throw new Error(data.error);
  return data;
}

function runBlock(v) {
  const r = v.run;
  const who = r.by === "model" ? `Proposed by the model: ${esc(r.label)}` : `Proposed by the rules planner because ${esc(r.label)}`;
  return `<div class="run">
    <div><b>${esc(r.proposal.action.replaceAll("_", " "))}</b>${r.proposal.value ? ` → <code>${esc(r.proposal.value)}</code>` : ""}</div>
    <div>${esc(r.proposal.message)}</div>
    <div class="muted">${who}</div>
    <div class="muted">Agent steps: ${r.steps.map((s) => `<code>${esc(s)}</code>`).join(" → ")}</div>
    ${r.refused ? `<div class="bad">The model first proposed <code>${esc(r.refused.proposal.action)} ${esc(r.refused.proposal.value)}</code>. The gate refused it:</div>${checksList(r.refused.failed)}` : ""}
    ${checksList(r.checks)}
    <div class="actions">${r.passed ? btn(r.proposal.action === "ask_staff" ? "Approve and send question" : "Approve fix", "approve", { visit: v.id }) : ""}${btn("Reject", "reject", { visit: v.id }, "quiet")}</div>
  </div>`;
}

function queue() {
  const held = state.visits.filter((v) => !v.billable);
  const clean = state.visits.filter((v) => v.billable);
  const staff = state.role === "support-staff";
  const tiles = [["Visits this week", state.visits.length], ["Ready to bill", clean.length], ["Held", held.length]];
  if (!staff) tiles.push(["Value held", money(held.reduce((n, v) => n + (v.cents ?? 0), 0))]);
  const cards = held.map((v) => `<article class="card" id="${v.id}">
    <h3>${v.id} · ${esc(v.person)} · ${esc(service(v.service))}</h3>
    <div class="muted">${v.date} · ${v.start ?? "?"} to ${v.end ?? "?"} · ${esc(v.location ?? "no location")} · ${esc(v.staff)}${v.cents === null ? "" : ` · ${money(v.cents)}`}</div>
    ${v.note ? `<div class="muted">Visit note: ${esc(v.note)}</div>` : ""}
    <ul>${v.issues.map((i) => `<li class="bad">${esc(i.text)}</li>`).join("")}</ul>
    ${v.asked ? `<div>Question sent to staff: ${esc(v.asked)}</div>` : ""}
    ${v.run ? runBlock(v) : staff ? "" : btn("Run billing agent", "agent", { visit: v.id })}
  </article>`).join("");
  const batch = state.role !== "billing" ? "" : `<h2>Claim batch</h2><p>${btn("Build claim batch", "batch")} <span class="muted">Only visits with no open problem go in.</span></p>
    ${state.batch.length ? table(["Visit", "Service code", "Units", "Amount"], [...state.batch.map((l) => [l.visitId, l.code, l.units, money(l.cents)]), ["<b>Total</b>", "", state.batch.reduce((n, l) => n + l.units, 0), `<b>${money(state.batch.reduce((n, l) => n + l.cents, 0))}</b>`]]) : ""}`;
  return `<div class="tiles">${tiles.map(([k, v]) => `<div class="tile">${k}<b>${v}</b></div>`).join("")}</div>
    <h2>Held visits</h2>${cards || "<p>Nothing is held.</p>"}${batch}
    <h2>Ready to bill</h2>${table(["Visit", "Person", "Date", "Time", "Service", "Units"], clean.map((v) => [v.id + (v.changed ? " (fixed)" : ""), esc(v.person), v.date, `${v.start} to ${v.end}`, service(v.service), v.units]))}`;
}

function guard() {
  if (!evals) return "Loading…";
  const pass = evals.cases.filter((c) => c.ok).length;
  return `<h2>Try a bad proposal</h2><p class="muted">These are things a careless or manipulated agent might try. The same gate checks the model's real proposals.</p>
    ${evals.bad.map((b) => `<div class="card"><h3>${esc(b.title)}</h3><div class="muted">${b.proposal.visitId}: <code>${b.proposal.action} ${esc(b.proposal.value)}</code></div>${btn("Send to the gate", "bad", { id: b.id })}
      ${badResult?.proposal.visitId === b.proposal.visitId && badResult.id === b.id ? checksList(badResult.checks) : ""}</div>`).join("")}
    <h2>Gate evaluation: ${pass} of ${evals.cases.length} labelled cases decided correctly</h2>
    ${table(["Case", "Should", "Gate did", ""], evals.cases.map((c) => [esc(c.title), c.expect, c.got, c.ok ? '<span class="ok">correct</span>' : '<span class="bad">wrong</span>']))}
    <h2>Tools for other agents (MCP)</h2><p><code>POST /mcp</code> offers <code>list_held_visits</code>, <code>read_records</code> and <code>check_proposal</code>. It has no tool that changes or approves anything.</p>`;
}

function move() {
  return `<h2>Move agencies to the new platform without changing a bill by surprise</h2><p class="muted">Each agency's past 240 visits are billed by the old rules and the new ones. Every difference needs a decision before the agency moves.</p>
  ${state.agencies.map((a) => {
    const r = a.report;
    const rows = Object.entries(r.diffs).map(([key, d]) => {
      const info = state.reasons[key];
      const chosen = a.decisions[key];
      return [`<b>${info.title}</b><div class="muted">${info.old} ${info.next}</div><div class="muted">${d.examples.map(esc).join("<br>")}</div>`, d.visits, money(d.cents),
        chosen ? esc(chosen === "adopt-new" ? "Use the new rule" : "Keep the old rule") : '<span class="bad">undecided</span>',
        a.live ? "" : `<div class="actions">${btn("Use new rule", "decide", { agency: a.id, reason: key, decision: "adopt-new" })}${key === "no-location" ? "" : btn("Keep old rule", "decide", { agency: a.id, reason: key, decision: "keep-old" }, "quiet")}</div>`];
    });
    return `<div class="card" id="${a.id}"><h3>${esc(a.name)} · <span class="${a.live ? "ok" : "muted"}">${a.live ? "on the new platform" : "on the old system"}</span></h3>
      <p>${r.visits} visits. Old bill ${money(r.oldCents)}, new bill ${money(r.newCents)}.</p>
      ${table(["Difference", "Visits", "Amount", "Decision", ""], rows)}
      <p>${a.live ? btn("Roll back", "cutover", { agency: a.id, live: "" }, "quiet") : btn("Approve cutover", "cutover", { agency: a.id, live: "1" })}</p></div>`;
  }).join("")}`;
}

function audit() {
  if (state.role === "support-staff") return "<p>Support staff cannot read the audit log.</p>";
  return `<h2>Audit log</h2><p class="${state.chain ? "ok" : "bad"}">${state.chain ? "Hash chain checks out." : "Hash chain is broken."}</p>
    ${state.audit.length ? table(["#", "Role", "What", "Hash"], state.audit.map((e) => [e.seq, e.who, esc(e.what), `<code>${e.hash}</code>`])) : "<p>Nothing yet. Run the agent on a held visit.</p>"}`;
}

function render() {
  document.querySelectorAll("nav button").forEach((b) => b.setAttribute("aria-current", b.dataset.tab === tab));
  $("#main").innerHTML = { queue, guard, move, audit }[tab]();
}

async function act(el) {
  const d = el.dataset;
  const post = async (path, body) => { state = await call(path, body); };
  if (d.act === "agent") { el.textContent = "Agent working, up to 30 seconds…"; await post("/api/agent", { visitId: d.visit }); }
  else if (d.act === "approve" || d.act === "reject") await post(`/api/${d.act}`, { visitId: d.visit });
  else if (d.act === "batch") await post("/api/batch", {});
  else if (d.act === "decide") await post("/api/decide", { agency: d.agency, reason: d.reason, decision: d.decision });
  else if (d.act === "cutover") await post("/api/cutover", { agency: d.agency, live: !!d.live });
  else if (d.act === "bad") { badResult = { ...(await call("/api/bad", { id: d.id })), id: d.id }; state = await call("/api/state"); }
}

document.addEventListener("click", async (ev) => {
  const el = ev.target.closest("button");
  if (!el) return;
  $("#msg").textContent = "";
  if (el.dataset.tab) { tab = el.dataset.tab; render(); return; }
  if (el.id === "reset") { badResult = undefined; state = await call("/api/reset", {}); render(); return; }
  el.disabled = true;
  try { await act(el); } catch (e) { $("#msg").textContent = e.message; window.scrollTo({ top: 0 }); }
  render();
});
$("#role").addEventListener("change", async () => { $("#msg").textContent = ""; state = await call("/api/state"); render(); });

state = await call("/api/state");
evals = await call("/api/evals");
render();
