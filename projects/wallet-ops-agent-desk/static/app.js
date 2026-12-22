const $ = s => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k in n ? (n[k] = v) : n.setAttribute(k, v);
  n.append(...kids.filter(k => k !== null && k !== undefined && k !== false));
  return n;
};
let state, open = "T-101", outage = false, role = "agent_lead", error = "";

async function api(path, body) {
  const res = await fetch(path, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}
async function act(path, body) {
  error = "";
  try { await api(path, body); } catch (e) { error = e.message; }
  await load();
}
async function load() { state = await api("/api/state"); render(); }

const tag = (text, cls = "") => el("span", { className: "tag " + cls }, text);
const table = rows => el("table", {}, ...rows.map(r => el("tr", {}, ...r.map(c => el("td", {}, c)))));
const stateClass = s => s === "sent" ? "good" : s === "escalated" || s === "rejected" ? "bad" : "warn";

function render() {
  const s = state.stats;
  $("#stats").replaceChildren(...[["Tickets worked", s.worked], ["Approved", s.approved], ["Edited before send", s.edited], ["Rejected", s.rejected], ["Escalated", s.escalated]].map(([k, v]) => el("span", {}, k + ": " + v)));
  $("#queue").replaceChildren(...state.tickets.map(t => {
    const run = state.runs[t.id];
    return el("li", {}, el("button", { className: t.id === open ? "on" : "", onclick: () => { open = t.id; error = ""; render(); } }, t.id + " " + t.subject + " ", run && tag(run.state.replace("_", " "), stateClass(run.state))));
  }));
  const t = state.tickets.find(x => x.id === open) || state.tickets[0];
  const run = state.runs[t.id];
  const box = el("input", { type: "checkbox", checked: outage, onchange: e => outage = e.target.checked });
  const work = [el("h2", {}, t.id + " · " + t.subject), el("p", {}, t.body),
    el("p", {}, t.tx_hash ? "Transaction " + t.tx_hash : "No transaction given"),
    el("label", {}, box, " Break the explorer (simulated outage) "),
    el("button", { id: "run", onclick: async e => { e.target.disabled = true; e.target.textContent = "Working…"; await act(`/api/tickets/${t.id}/run`, { outage }); } }, "Run agent"),
    error && el("p", { className: "tag bad", id: "err" }, error)];
  if (run) {
    work.push(el("h3", {}, "1. Triage"), el("p", {}, tag(run.triage.category), tag("risk " + run.triage.risk, run.triage.risk === "high" ? "bad" : ""), tag("confidence " + run.triage.confidence.toFixed(2))),
      el("h3", {}, `2. Runbook context (budget ${run.context_budget} words)`), table((run.context || []).map(h => [h.id, h.title, h.tokens + " words", tag(h.in_context ? "in context" : "left out", h.in_context ? "good" : "")])),
      el("h3", {}, "3. Tool calls"), run.calls.length ? table(run.calls.map(c => [c.tool, tag(c.error ? "failed" : "ok", c.error ? "bad" : "good"), c.attempts + " attempt(s), " + c.ms + " ms", c.error || JSON.stringify(c.result)])) : el("p", {}, "None needed."),
      el("h3", {}, "4. Draft"), el("p", {}, run.draft.finding), el("p", {}, tag("action " + run.draft.action), tag("cites " + (run.draft.citations.join(", ") || "nothing")), tag("written by " + run.draft.writer)),
      el("p", {}, tag(run.state.replace("_", " "), stateClass(run.state)), " " + run.why_review),
      run.failure_layer && el("p", {}, tag("failure source", "bad"), " " + run.failure_layer),
      el("p", {}, el("small", {}, "Checks: " + run.checks.join("; "))));
    const reply = el("textarea", { rows: 4, value: run.draft.reply, readOnly: run.state !== "awaiting_approval" });
    work.push(reply);
    if (run.state === "awaiting_approval") {
      const who = el("select", { id: "role", onchange: e => role = e.target.value }, el("option", { value: "agent_lead" }, "Acting as: support team member"), el("option", { value: "ops_lead" }, "Acting as: operations lead"));
      who.value = role;
      const why = el("input", { id: "why", placeholder: "Reason, if rejecting" });
      const want = el("select", {}, ...["escalate_human", "escalate_security", "send_reply", "deny_credit"].map(a => el("option", { value: a }, "Should have been: " + a)));
      const decide = approve => act(`/api/tickets/${t.id}/decision`, { approve, reviewer: role, reply: reply.value, reason: why.value, want: want.value });
      work.push(who, el("button", { id: "approve", onclick: () => decide(true) }, "Approve and send"), why, want, el("button", { id: "reject", className: "danger", onclick: () => decide(false) }, "Reject"));
    }
  }
  $("#work").replaceChildren(...work.filter(Boolean));
  $("#audit").replaceChildren(state.audit?.length ? table(state.audit.slice(-25).reverse().map(e => [String(e.seq), e.actor, e.ticket, e.what, e.hash])) : el("p", {}, "Nothing yet."));
}

$("#new").onsubmit = async e => {
  e.preventDefault();
  try { const t = await api("/api/tickets", Object.fromEntries(new FormData(e.target))); open = t.id; e.target.reset(); error = ""; } catch (x) { error = x.message; }
  await load();
};
$("#reset").onclick = async () => { open = "T-101"; $("#evalout").replaceChildren(); await act("/api/reset", {}); };
$("#evals").onclick = async () => {
  const r = await api("/api/evals");
  $("#evalout").replaceChildren(el("p", {}, tag("release " + r.release, r.release === "pass" ? "good" : "bad")), table(r.results.map(c => [tag(c.pass ? "pass" : "fail", c.pass ? "good" : "bad"), c.name + (c.from_reviewer ? " (from a rejection)" : ""), "wanted " + c.category + " / " + c.action, "got " + c.got])));
};
load();
