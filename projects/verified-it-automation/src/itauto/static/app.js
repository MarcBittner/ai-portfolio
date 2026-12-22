const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const TONE = { "verified complete": "good", verified: "good", "waiting for approval": "wait", "needs a person": "bad", failed: "bad" };
const tag = (s) => `<span class="tag ${TONE[s] || ""}">${esc(s)}</span>`;
let selected = "", state;

async function call(path, body) {
  $("error").hidden = true;
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json();
  if (!r.ok) {
    $("error").textContent = typeof data.detail === "string" ? data.detail : "That request was not accepted.";
    $("error").hidden = false;
    return null;
  }
  return data;
}

async function act(path, body) {
  const data = await call(path, body);
  if (data && data.id) selected = data.id;
  await load();
}

function runView() {
  const run = state.runs.find((r) => r.id === selected) || state.runs.at(-1);
  if (!run) return `<h2>Run</h2><p class="muted">Press <b>Run</b> on a request to see each change, what the system answered and what it really holds afterwards.</p>`;
  selected = run.id;
  const tabs = state.runs.map((r) => `<button class="${r.id === run.id ? "" : "ghost"}" data-pick="${r.id}">${r.id}</button>`).join("");
  const rows = run.steps.map((s) => `<tr><td>${esc(s.system)}</td><td>${esc(s.label)}</td><td>${
    s.attempts.map((a, i) => `<div>Try ${i + 1}: said <b>${esc(a.reply)}</b>, ${a.ok ? "read back confirms &#10003;" : "<b>read back: not changed</b> &#10007;"}</div>`).join("") || '<span class="muted">not run yet</span>'
  }</td><td>${tag(s.state)}</td></tr>`).join("");
  const held = run.steps.some((s) => s.state === "waiting for approval");
  const failed = run.steps.some((s) => s.state === "failed");
  return `<div class="runs">${tabs}</div>
    <h2>${esc(run.id)}: ${esc(run.title)} ${tag(run.status)}</h2>
    <p class="muted words">From ${esc(run.source)}. ${esc(run.note)} ${run.approved_by ? `Approved by ${esc(run.approved_by)}.` : ""}</p>
    ${held ? `<div class="approve"><span>Privileged change held for approval.</span><select id="approver">${state.approvers.map((a) => `<option>${esc(a)}</option>`).join("")}</select><button data-approve="${run.id}">Approve</button></div>` : ""}
    ${run.handoff ? `<div class="handoff"><b>Handed to a person.</b> ${esc(run.handoff)}${failed ? `<div><button data-resume="${run.id}">Resume</button></div>` : ""}</div>` : ""}
    ${rows ? `<div class="scroll"><table><thead><tr><th>System</th><th>Change</th><th>Reply and read back</th><th>Result</th></tr></thead><tbody>${rows}</tbody></table></div>` : ""}
    <p><a href="/api/runs/${run.id}/evidence" target="_blank">Audit evidence for this run (JSON)</a></p>`;
}

async function load() {
  state = await (await fetch("/api/state")).json();
  const m = state.metrics;
  $("metrics").innerHTML = [
    [`${m.complete}/${m.runs}`, "runs verified complete"], [m.hands_off, "with no human touch"],
    [m.waiting, "waiting for approval"], [m.escalated, "handed to a person"],
    [m.bad_ok_caught, "false OKs caught"], [`${m.minutes_saved} min`, "manual work saved (est. 4 per change)"],
  ].map(([v, l]) => `<div class="metric"><b>${v}</b>${l}</div>`).join("");
  $("inbox").innerHTML = state.inbox.map((i) => {
    const run = state.runs.find((r) => r.id === i.run);
    return `<div class="item"><div>${esc(i.title)}<small>${esc(i.from)} ${run ? tag(run.status) : ""}</small></div>
      <button class="${run ? "ghost" : ""}" ${run ? `data-pick="${run.id}"` : `data-run="${i.id}"`}>${run ? "View" : "Run"}</button></div>`;
  }).join("");
  const who = $("person").value;
  $("person").innerHTML = state.people.map((p) => `<option>${esc(p)}</option>`).join("");
  if (who) $("person").value = who;
  $("faults").innerHTML = Object.entries(state.faults).map(([k, f]) => `<label class="fault"><input type="checkbox" data-fault="${k}" ${f.on ? "checked" : ""}>${esc(f.label)}</label>`).join("");
  $("run").innerHTML = runView();
  $("drift").innerHTML = state.drift.length
    ? `<table><thead><tr><th>Person</th><th>HR says</th><th>Gaps</th><th></th></tr></thead><tbody>${state.drift.map((d) => `<tr><td>${esc(d.person)}</td><td>${esc(d.status)}</td><td>${d.gaps.map(esc).join("<br>")}</td><td><button data-fix="${esc(d.person)}">Fix</button></td></tr>`).join("")}</tbody></table>`
    : `<p>${tag("verified")} Every system matches the HR record.</p>`;
  $("chain").textContent = state.audit_intact ? "hash chain intact" : "hash chain broken";
  $("audit").innerHTML = state.audit.slice().reverse().map((e) => `<div>${esc(e.at.slice(11, 19))} ${esc(e.run)} ${esc(e.event)} <span class="muted" style="display:inline">${e.hash.slice(0, 8)}</span></div>`).join("") || '<span class="muted">Empty</span>';
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.pick) { selected = d.pick; await load(); }
  else if (d.run) { b.disabled = true; b.textContent = "Running"; await act(`/api/inbox/${d.run}/run`); }
  else if (d.fix) await act(`/api/sweep/${encodeURIComponent(d.fix)}/fix`);
  else if (d.approve) await act(`/api/runs/${d.approve}/approve`, { approver: $("approver").value });
  else if (d.resume) await act(`/api/runs/${d.resume}/resume`);
  else if (b.id === "reset") { selected = ""; await act("/api/reset"); }
});
document.addEventListener("change", async (e) => {
  const name = e.target.dataset.fault;
  if (name) await act(`/api/faults/${name}`, { on: e.target.checked });
});
$("ask").addEventListener("submit", async (e) => {
  e.preventDefault();
  if ($("text").value.trim().length < 3) return;
  await act("/api/ask", { person: $("person").value, text: $("text").value.trim() });
  $("text").value = "";
});
load();
