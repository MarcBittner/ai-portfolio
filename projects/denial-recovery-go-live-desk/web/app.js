const main = document.getElementById("main");
const state = { view: "book", open: null, payOn: "go_lives", rollouts: 0, message: "" };
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const label = { bad: "At risk", warn: "Watch", good: "On track" };

async function api(path, options) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Request failed (" + res.status + ")");
  return body;
}
const post = (path, body) => api(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });

async function bookView() {
  const { accounts, names, match_bar } = await api("/api/book");
  const risk = accounts.filter((a) => a.status === "bad");
  const sold = accounts.reduce((s, a) => s + a.target, 0);
  const got = accounts.reduce((s, a) => s + a.recovered, 0);
  const mine = accounts.filter((a) => a.owner === "you" && a.status !== "good");
  let html = `<div class="cards">
    <div class="card"><div class="muted">Customers at risk</div><div class="big bad">${risk.length} of ${accounts.length}</div></div>
    <div class="card"><div class="muted">Recovery sold in contracts</div><div class="big">${money(sold)}</div></div>
    <div class="card"><div class="muted">Recovered so far</div><div class="big">${money(got)}</div></div>
    <div class="card"><div class="muted">Your own deployments to act on</div><div>${mine.map((a) => `<b>${esc(a.name)}</b>: ${esc(a.why)}`).join("<br>") || "Nothing waiting"}</div></div>
  </div>`;
  if (state.open) html += detail(accounts.find((a) => a.key === state.open), names);
  html += `<div class="card"><h2>Contract to renewal</h2><div class="scroll"><table><thead><tr>
    <th>Customer</th><th>Status</th><th>Owner</th><th>Day</th><th>Stage</th><th>Bought / recovered</th><th>Why</th></tr></thead><tbody>
    ${accounts.map((a) => `<tr><td><a class="name" role="button" tabindex="0" data-open="${a.key}">${esc(a.name)}</a><div class="muted">${esc(a.specialty)}${a.strategic ? " · strategic" : ""}</div></td>
    <td class="tag ${a.status}">${label[a.status]}</td><td>${esc(names[a.owner].split(" ")[0])}</td><td>${a.day}</td><td>${a.stage}</td>
    <td>${money(a.target)} / ${money(a.recovered)}</td><td>${esc(a.why)}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="card"><h2>Playbook bar</h2><p class="muted">Every deployment leaves claim mapping only when this share of remittance claims matches the export.</p>
    <div class="row"><label>Match bar % <input id="bar" type="number" min="50" max="100" step="1" value="${match_bar}"></label><button id="save-bar">Apply to all deployments</button></div></div>`;
  return html;
}

function detail(a, names) {
  return `<div class="card" id="detail"><h2>${esc(a.name)}</h2><p><span class="tag ${a.status}">${label[a.status]}</span> · ${esc(a.why)} · owner ${esc(names[a.owner])}</p>
    <div class="row" style="align-items:flex-start">
    <div style="flex:1 1 280px"><b>Exit criteria</b><ul>${a.criteria.map((c) => `<li class="${c.met ? "good" : "bad"}">${c.met ? "Met" : "Open"}: ${esc(c.text)} <span class="muted">(${c.stage})</span></li>`).join("")}</ul></div>
    <div style="flex:1 1 280px"><b>Request list</b><ul>${a.requests.map((r) => `<li>${esc(r.text)} <span class="muted">(${r.who})</span> ${r.received ? '<span class="good">received</span>' : `<button data-receive="${r.id}">Mark received</button>`}</li>`).join("") || "<li>Nothing outstanding</li>"}</ul></div>
    </div></div>`;
}

async function claimsView() {
  const c = await api("/api/claims");
  return `<div class="card"><h2>Northgate Orthopedics: remittance against claims export</h2>
    <p class="muted">The 835 remittance says which claims were denied. Appeals start only for claims found in the practice management export.</p>
    <div class="row"><label><input type="checkbox" id="zeros" ${c.strip_zeros ? "checked" : ""}> Ignore leading zeros</label>
    <label><input type="checkbox" id="prefix" ${c.drop_prefix ? "checked" : ""}> Ignore practice prefix (NG-)</label>
    <button class="primary" id="run">Run claim match</button></div></div>
    <div class="cards"><div class="card"><div class="muted">Claims matched</div><div class="big ${c.unmatched.length ? "bad" : "good"}">${c.matched} of ${c.total} (${c.rate}%)</div></div>
    <div class="card"><div class="muted">Denied dollars in the file</div><div class="big">${money(c.denied_amount)}</div></div>
    <div class="card"><div class="muted">Denied dollars not yet workable</div><div class="big">${money(c.unmatched.reduce((s, u) => s + u.billed, 0))}</div></div></div>
    <div class="card"><h2>Unmatched claims</h2>${c.unmatched.length ? `<p><button id="ask" ${c.requested ? "disabled" : ""}>Add to client request list</button></p>` : "<p class='good'>Every claim in the remittance is in the export.</p>"}
    ${state.message ? `<p><b>Message to client IT, not sent:</b> ${esc(state.message)}</p>` : ""}
    <div class="scroll"><table><thead><tr><th>Claim</th><th>Billed</th><th>Denial code</th></tr></thead><tbody>
    ${c.unmatched.map((u) => `<tr><td>${esc(u.claim_id)}</td><td>${money(u.billed)}</td><td>${esc(u.reasons.join(", "))}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="card"><h2>What arrived</h2><div class="row" style="align-items:flex-start">
    <div style="flex:1 1 300px;min-width:0"><b>835 remittance</b><pre>${esc(c.remit_sample)}</pre></div>
    <div style="flex:1 1 300px;min-width:0"><b>Claims export</b><pre>${esc(c.export_sample)}</pre></div></div></div>`;
}

async function teamView() {
  const t = await api(`/api/team?pay_on=${state.payOn}&new_rollouts=${state.rollouts}`);
  const cap = t.capacity;
  return `<div class="card"><h2>What the team is paid for</h2>
    <div class="row"><label>Pay on <select id="pay"><option value="go_lives">Go-lives shipped</option><option value="outcomes">Customer outcomes</option></select></label></div>
    <p class="muted">Go-lives counts every account that is live. Outcomes counts accounts on pace or past their contract target, and counts a met target twice. A $20,000 quarterly pool is split by points.</p>
    <div class="scroll"><table><thead><tr><th>Deployment strategist</th><th>Points</th><th>Bonus</th><th>Accounts</th></tr></thead><tbody>
    ${t.scorecard.map((r) => `<tr><td>${esc(r.ads)}</td><td>${r.points}</td><td>${money(r.bonus)}</td><td>${esc(r.accounts.join(", "))}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="card"><h2>Capacity ahead of new products</h2>
    <div class="row"><label>New product rollouts next quarter <input id="rollouts" type="number" min="0" max="100" value="${state.rollouts}"></label><button id="plan">Plan capacity</button></div>
    <p class="big ${cap.hires ? "bad" : "good"}">${cap.hires ? "Hire " + cap.hires + " before these start" : "No hire needed"}</p>
    <p>${cap.needed_hours} customer hours a week needed, ${cap.team_hours} available in the team. Onboarding costs 14 hours, a pilot 8, a converted account 4, a new product rollout 6.</p>
    <div class="scroll"><table><thead><tr><th>Person</th><th>Hours a week today</th></tr></thead><tbody>${cap.people.map((p) => `<tr><td>${esc(p.name)}</td><td>${p.hours}</td></tr>`).join("")}</tbody></table></div></div>`;
}

async function render() {
  const views = { book: bookView, claims: claimsView, team: teamView };
  const html = await views[state.view]();
  main.innerHTML = html;
  const pay = document.getElementById("pay");
  if (pay) pay.value = state.payOn;
  document.querySelectorAll("nav [data-view]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === state.view));
}

async function act(fn) {
  const error = document.getElementById("error");
  error.textContent = "";
  try {
    await fn();
    await render();
  } catch (e) {
    error.textContent = e.message;
  }
}

document.addEventListener("click", (event) => {
  const el = event.target.closest("button, a.name");
  if (!el) return;
  const d = el.dataset;
  if (d.view) act(async () => { state.view = d.view; });
  else if (d.open) act(async () => { state.open = d.open; }).then(() => document.getElementById("detail")?.scrollIntoView());
  else if (d.receive) act(() => post(`/api/accounts/${state.open}/requests/${d.receive}/receive`));
  else if (el.id === "reset") act(async () => { await post("/api/reset"); Object.assign(state, { open: null, payOn: "go_lives", rollouts: 0, message: "" }); });
  else if (el.id === "save-bar") act(() => post("/api/playbook", { match_bar: Number(document.getElementById("bar").value) }));
  else if (el.id === "run") act(() => post("/api/claims/match", { strip_zeros: document.getElementById("zeros").checked, drop_prefix: document.getElementById("prefix").checked }));
  else if (el.id === "ask") act(async () => { state.message = (await post("/api/claims/request-missing")).message; });
  else if (el.id === "plan") act(async () => { state.rollouts = Number(document.getElementById("rollouts").value); });
});
document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("a.name")) e.target.click(); });
document.addEventListener("change", (e) => { if (e.target.id === "pay") act(async () => { state.payOn = e.target.value; }); });
act(async () => {});
