const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const money = (n) => "$" + n.toLocaleString("en-US");
const api = async (url, body) => {
  const r = await fetch(url, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error("request failed");
  return r.json();
};
const state = { pinned: [], added: [] };
let taken = new Set();

function row(i, waiting) {
  return `<tr><td>${i.id}</td><td><b>${esc(i.title)}</b><small>${esc(i.team)} · decides: ${esc(i.decision || "not said")} · due in ${i.due_days} days</small></td>
  <td>${money(i.value_usd)}<small>${i.effort_days} days · score ${i.score}</small></td>
  <td><span class="tag">${i.fix.kind}</span><small>${i.fix.why}</small>${i.fix.guardrail ? `<small class="guard">${i.fix.guardrail}</small>` : ""}</td>
  <td>${waiting ? `<small>${esc(i.why_not)}</small><button data-pin="${i.id}">Pull into sprint</button> <button data-reply="${i.id}">Draft reply</button>`
    : `${i.owner}${i.pinned ? `<small>pulled in by you</small><button data-unpin="${i.id}">Put back</button>` : ""}`}</td></tr>`;
}

let items = [];
async function draw() {
  const p = await api("/api/plan", state);
  items = p.items;
  const now = new Set(items.filter((i) => i.status === "this sprint").map((i) => i.id));
  const out = [...taken].filter((id) => !now.has(id));
  $("#bumped").hidden = !out.length;
  $("#bumped").textContent = out.length ? `To make room, these moved to Not now: ${out.join(", ")}.` : "";
  taken = now;
  $("#team").innerHTML = p.team.map((m) => `<div class="card">${m.name}, ${m.role}<b>${m.used} of ${m.days} days</b><progress max="${m.days}" value="${m.used}"></progress></div>`).join("");
  const head = (last) => `<tr><th>Id</th><th>Request</th><th>At stake</th><th>Right fix</th><th>${last}</th></tr>`;
  $("#taken").innerHTML = head("Owner") + items.filter((i) => i.status === "this sprint").map((i) => row(i, false)).join("");
  $("#waiting").innerHTML = head("Why it waits") + items.filter((i) => i.status === "not now").map((i) => row(i, true)).join("");
}

async function risks() {
  const { accounts } = await api("/api/risks");
  const act = accounts.filter((a) => a.risk === "act now");
  $("#riskhead").textContent = `${act.length} accounts to act on now: ${money(act.reduce((s, a) => s + a.annual_value_usd, 0))} a year`;
  $("#accounts").innerHTML = "<tr><th>Status</th><th>Account</th><th>Yearly value</th><th>Renews in</th><th>Active learners down</th><th>Skill checks passed</th><th>Open tickets</th></tr>" +
    accounts.map((a) => `<tr><td class="tag ${a.risk === "act now" ? "act" : ""}">${a.risk}</td><td>${esc(a.account_name)}<small>${a.account_id} · ${a.segment}</small></td><td>${money(a.annual_value_usd)}</td><td>${a.days_to_renewal} days</td><td>${a.usage_drop_pct}%</td><td>${a.pass_rate_pct}%</td><td>${a.open_tickets}</td></tr>`).join("");
}

async function metric() {
  const d = await api("/api/definitions");
  const card = (label, n) => `<div class="card">${label}<b>${n.toLocaleString("en-US")}</b><small>of ${d.seats.toLocaleString("en-US")} seats</small></div>`;
  $("#counts").innerHTML = card("Sales sheet: logged in within 90 days", d.sales) + card("Success sheet: finished something in 7 days", d.success) + card("Agreed: finished something in 30 days", d.agreed);
  $("#checks").textContent = `${d.checks.passed} of ${d.checks.total} dbt data checks passed on this build.`;
  $("#sql").textContent = d.sql;
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.tab) {
    for (const s of document.querySelectorAll("main section")) s.hidden = s.id !== b.dataset.tab;
    for (const n of document.querySelectorAll("nav button")) n.classList.toggle("on", n === b);
  } else if (b.dataset.pin) { state.pinned.push(b.dataset.pin); $("#reply").hidden = true; draw(); }
  else if (b.dataset.unpin) { state.pinned = state.pinned.filter((id) => id !== b.dataset.unpin); draw(); }
  else if (b.dataset.reply) {
    $("#reply").textContent = items.find((i) => i.id === b.dataset.reply).reply;
    $("#reply").hidden = false;
    $("#reply").scrollIntoView({ block: "nearest" });
  }
});

$("#add").addEventListener("submit", (e) => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  for (const k of ["due_days", "value_usd", "effort_days"]) f[k] = Number(f[k]);
  f.learner_level = !!f.learner_level;
  if (state.added.length < 10) state.added.push(f);
  e.target.closest("details").open = false;
  draw();
});

$("#brief").addEventListener("click", async () => {
  const b = $("#brief");
  b.disabled = true; b.textContent = "Writing...";
  try {
    const n = await api("/api/brief", {});
    $("#notetext").textContent = n.text;
    $("#notesource").textContent = `Written by: ${n.source}. ${n.checked}.`;
    $("#sent").textContent = n.sent_to_model;
    $("#note").hidden = false;
  } finally { b.disabled = false; b.textContent = "Write Monday's leadership note"; }
});

draw(); risks(); metric();
