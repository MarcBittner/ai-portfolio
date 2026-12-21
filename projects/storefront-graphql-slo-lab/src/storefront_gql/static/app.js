const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const TABS = ["1 Returns desk", "2 List builder", "3 Pro dashboard", "4 Reliability", "5 Rollouts"];
let tab = 0, user = "u-ana", last = {};

async function gql(query, u = user) {
  const r = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json", "x-user": u }, body: JSON.stringify({ query }) });
  return r.json();
}
async function post(path, body = {}) {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  return r.json();
}
const show = (q, res) => `<pre>${esc(q)}</pre><pre>${esc(JSON.stringify({ data: res.data, errors: res.errors, extensions: res.extensions }, null, 1))}</pre>`;
const badges = (res) => (res.extensions?.degraded || []).map((d) => `<span class="pill warn">degraded: ${esc(d)}</span>`).join(" ") + (res.errors || []).map((e) => `<div class="msg e">${esc(e.code)}: ${esc(e.message)}</div>`).join("");

function nav() {
  $("#nav").innerHTML = TABS.map((t, i) => `<button class="${i === tab ? "on" : ""}" data-t="${i}">${t}</button>`).join("");
  $("#nav").onclick = (e) => { if (e.target.dataset.t) { tab = +e.target.dataset.t; render(); } };
}

async function returns(sel) {
  const order = sel || last.order || "ord-1001";
  last.order = order;
  const q = `query { returnsDesk(orderId: "${order}") { status placedDaysAgo lines { id name quantity unitPrice returnable returnNote inStock } } }`;
  const res = await gql(q);
  const d = res.data?.returnsDesk;
  const rows = d ? d.lines.map((l) => `<tr><td>${esc(l.name)}</td><td>${l.quantity}</td><td>$${l.unitPrice}</td><td>${l.returnable === null ? '<span class="pill warn">unknown</span>' : `<span class="pill ${l.returnable ? "ok" : "bad"}">${esc(l.returnNote)}</span>`}</td><td>${l.inStock ?? "?"}</td><td><button class="act alt" data-ret="${l.id}">Return</button> <button class="act alt" data-mod="${l.id}" data-q="${l.quantity}">Qty +1</button></td></tr>`).join("") : "";
  $("#view").innerHTML = `<div class="card"><p class="step">Self-service returns and order changes. One query fans out to the orders, catalog, returns-policy and inventory services. Try order ord-1001 (delivered, returnable), ord-1002 (outside the window), ord-1003 (still processing: change quantity). Then open tab 4, break the stock or returns-policy service, and come back.</p>
  <div class="row"><select id="ord">${["ord-1001", "ord-1002", "ord-1003"].map((o) => `<option ${o === order ? "selected" : ""}>${o}</option>`).join("")}</select> ${badges(res)}</div>
  ${d ? `<table><tr><th>Item</th><th>Qty</th><th>Price</th><th>Return</th><th>In stock</th><th></th></tr>${rows}</table>` : ""}
  <div id="act"></div>${show(q, res)}</div>`;
  $("#ord").onchange = (e) => returns(e.target.value);
  $("#view").onclick = async (e) => {
    const b = e.target;
    if (b.dataset.ret) { const m = `mutation { startReturn(orderId: "${order}", lineId: "${b.dataset.ret}", reason: "changed my mind") { ticketId status } }`; const r = await gql(m); $("#act").innerHTML = badges(r) + (r.data ? `<div class="msg">Return ${esc(r.data.startReturn.ticketId)}: ${esc(r.data.startReturn.status)}</div>` : "") + show(m, r); }
    if (b.dataset.mod) { const m = `mutation { modifyOrder(orderId: "${order}", lineId: "${b.dataset.mod}", quantity: ${+b.dataset.q + 1}) { quantity inStock } }`; const r = await gql(m); $("#act").innerHTML = badges(r) + show(m, r); }
  };
}

async function lists() {
  const sample = last.prompt || "I want to build a deck and stain it this weekend";
  const q = `query { lists(userId: "${user}") { id name total items { name quantity unitPrice } } }`;
  const res = await gql(q);
  const ls = (res.data?.lists || []).map((l) => `<tr><td>${esc(l.name)}</td><td>${l.items.length} items</td><td>$${l.total}</td></tr>`).join("");
  $("#view").innerHTML = `<div class="card"><p class="step">Generative-AI list builder. Describe a project; the model proposes a starter list and every SKU is validated against the catalog. The label says whether the model or the keyword fallback answered, and whether this customer is inside the phased rollout (tab 5). Customers: <select id="usr">${["u-ana", "u-ben", "u-cy", "u-dee"].map((u) => `<option ${u === user ? "selected" : ""}>${u}</option>`).join("")}</select></p>
  <textarea id="prompt" rows="2">${esc(sample)}</textarea><div class="row"><button class="act" id="go">Build my list</button></div><div id="out"></div>
  <h4>Saved lists for ${esc(user)}</h4><table>${ls}</table>${show(q, res)}</div>`;
  $("#usr").onchange = (e) => { user = e.target.value; lists(); };
  $("#go").onclick = async () => {
    last.prompt = $("#prompt").value;
    $("#go").disabled = true; $("#out").innerHTML = "<p>Building (a small model on CPU can take 15 to 30 seconds)...</p>";
    const m = `mutation($p: String!) { buildList(userId: "${user}", prompt: $p) { name source total items { name quantity unitPrice } } }`;
    const r = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json", "x-user": user }, body: JSON.stringify({ query: m, variables: { p: last.prompt } }) }).then((x) => x.json());
    const b = r.data?.buildList;
    $("#out").innerHTML = badges(r) + (b ? `<div class="msg"><b>Source:</b> ${esc(b.source)}</div><table>${b.items.map((i) => `<tr><td>${esc(i.name)}</td><td>${i.quantity}</td><td>$${i.unitPrice}</td></tr>`).join("")}<tr><th>Total</th><th></th><th>$${b.total}</th></tr></table>` : "");
    const res2 = await gql(q); last.afterBuild = true;
    $("#go").disabled = false;
    document.querySelector("#view h4 + table").innerHTML = (res2.data?.lists || []).map((l) => `<tr><td>${esc(l.name)}</td><td>${l.items.length} items</td><td>$${l.total}</td></tr>`).join("");
  };
}

async function pro() {
  const q = `query { proDashboard(accountId: "pro-77") { company tier creditLimit creditAvailable openQuotes recentOrders { id total } } }`;
  const res = await gql(q, "pro-77");
  const p = res.data?.proDashboard;
  $("#view").innerHTML = `<div class="card"><p class="step">Pro account dashboard. Data comes from the pro-accounts service; if it is down the dashboard is null and the request is counted against the error budget. The v2 panels (credit, quotes, recent orders) sit behind a feature flag: turn <b>pro_dashboard_v2</b> off in tab 5 and reload.</p>${badges(res)}
  ${p ? `<div class="grid"><div class="kpi"><b>${esc(p.company)}</b><span>${esc(p.tier)}</span></div><div class="kpi"><b>${p.creditAvailable == null ? "v1: hidden" : "$" + p.creditAvailable}</b><span>credit available</span></div><div class="kpi"><b>${p.openQuotes ?? "v1: hidden"}</b><span>open quotes</span></div></div>${p.recentOrders ? `<table><tr><th>Order</th><th>Total</th></tr>${p.recentOrders.map((o) => `<tr><td>${esc(o.id)}</td><td>$${o.total}</td></tr>`).join("")}</table>` : ""}` : ""}${show(q, res)}</div>`;
}

async function reliability() {
  const st = await fetch("/api/state").then((r) => r.json());
  const s = st.slo;
  const ups = st.upstreams.map((u) => `<tr><td>${u.name} ${u.critical ? '<span class="pill">critical</span>' : '<span class="pill ok">optional</span>'}</td><td><span class="pill ${u.mode === "ok" ? "ok" : "bad"}">${u.mode}</span></td><td><span class="pill ${u.breaker === "open" ? "bad" : "ok"}">breaker ${u.breaker}</span></td><td>${u.calls}/${u.failures}</td><td>${["down", "slow", "flaky", "ok"].map((m) => `<button class="act alt" data-f="${u.name}" data-m="${m}">${m}</button>`).join(" ")}</td></tr>`).join("");
  $("#view").innerHTML = `<div class="card"><p class="step">Reliability. SLO: ${s.target * 100}% of requests succeed within ${s.latency_target_ms} ms. Upstream latency is simulated on a virtual clock (no real sleeping), so experiments are instant and repeatable. Start with <b>Send 30 requests</b>, then run an experiment and watch the budget and alerts.</p>
  <div class="row"><button class="act" id="traffic">Send 30 requests</button> <button class="act alt" data-x="inventory-down">Experiment: stock down</button> <button class="act alt" data-x="orders-down">Experiment: orders down</button> <button class="act alt" data-x="catalog-slow">Experiment: catalog slow</button> <button class="act alt" data-x="policy-flaky">Experiment: policy flaky</button> <button class="act alt" id="reset">Reset</button></div><div id="xr"></div>
  <div class="grid"><div class="kpi"><b>${(s.sli * 100).toFixed(1)}%</b><span>good requests (${s.requests} in window)</span></div><div class="kpi"><b>${s.latency_p95_ms} ms</b><span>p95 latency (target ${s.latency_target_ms})</span></div><div class="kpi"><b>${(s.budget_spent * 100).toFixed(0)}%</b><span>error budget spent</span></div><div class="kpi"><b>${s.failed} / ${s.degraded}</b><span>failed / degraded</span></div></div>
  <div class="row">${s.firing.length ? s.firing.map((f) => `<span class="pill bad">FIRING ${esc(f)}</span>`).join(" ") : '<span class="pill ok">no alerts firing</span>'}</div>
  <h4>Upstream services (calls / failures)</h4><table>${ups}</table>
  <h4>Alerts</h4><pre>${esc(s.alerts.map((a) => `#${a.seq} ${a.alert}: ${a.detail}`).join("\n") || "none yet")}</pre>
  <h4>Structured logs (latest)</h4><pre>${esc(s.logs.slice().reverse().join("\n") || "none yet")}</pre></div>`;
  $("#view").onclick = async (e) => {
    const b = e.target;
    if (b.id === "traffic") { await post("/api/traffic"); reliability(); }
    if (b.id === "reset") { await post("/api/reset"); reliability(); }
    if (b.dataset.f) { await post("/api/fault", { service: b.dataset.f, mode: b.dataset.m }); reliability(); }
    if (b.dataset.x) {
      const r = await post("/api/experiment", { name: b.dataset.x });
      await reliability();
      $("#xr").innerHTML = `<div class="msg"><b>${esc(r.title)}: ${r.passed ? "behaved as designed" : "did NOT behave as designed"}</b><br>${esc(r.expectation)}<br>40 requests: ${r.result.failed} failed, ${r.result.degraded} degraded, breaker ${r.result.breaker_opened ? "opened" : "stayed closed"}, ${r.result.upstream_failures} upstream failures, ${r.result.alerts} alerts. Faults were cleared after the run.</div>`;
    }
  };
}

async function rollouts() {
  const st = await fetch("/api/state?user=" + user).then((r) => r.json());
  const rows = st.flags.map((f) => `<tr><td><b>${f.flag}</b><br><small>${esc(f.note)}</small></td><td><input type="range" min="0" max="100" value="${f.percent}" data-flag="${f.flag}"> <span>${f.percent}%</span></td><td>${f.killed ? '<span class="pill bad">killed</span>' : ""}<button class="act alt" data-kill="${f.flag}" data-k="${f.killed ? 0 : 1}">${f.killed ? "restore" : "kill switch"}</button></td><td>bucket ${f.bucket}</td><td><span class="pill ${f.enabled ? "ok" : "bad"}">${f.enabled ? "ON" : "off"} for ${esc(user)}</span></td></tr>`).join("");
  $("#view").innerHTML = `<div class="card"><p class="step">Phased rollout. A customer is in a flag when a stable hash bucket (0 to 99) is below the rollout percentage, so raising 10% to 50% only adds customers, never reshuffles them. Drag <b>genai_list_builder</b> and watch who is in. Customer: <select id="usr">${["u-ana", "u-ben", "u-cy", "u-dee"].map((u) => `<option ${u === user ? "selected" : ""}>${u}</option>`).join("")}</select></p><table>${rows}</table></div>`;
  $("#usr").onchange = (e) => { user = e.target.value; rollouts(); };
  document.querySelectorAll("input[type=range]").forEach((i) => { i.onchange = async () => { await post("/api/flag", { flag: i.dataset.flag, percent: +i.value, user }); rollouts(); }; });
  $("#view").onclick = async (e) => { if (e.target.dataset.kill) { await post("/api/flag", { flag: e.target.dataset.kill, killed: e.target.dataset.k === "1", user }); rollouts(); } };
}

function render() { nav(); $("#view").onclick = null; [returns, lists, pro, reliability, rollouts][tab](); }
render();
