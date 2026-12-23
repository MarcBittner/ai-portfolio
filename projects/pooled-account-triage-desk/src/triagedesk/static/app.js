const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const money = (n) => (n >= 1e6 ? `$${(n / 1e6).toFixed(1)}M` : `$${Math.round(n / 1000)}k`);
let view = "week", data = null, picked = null, lane = "", query = "";

async function call(url, options) {
  const reply = await fetch(url, options);
  if (!reply.ok) throw new Error(`${reply.status} ${url}`);
  return reply.json();
}
const post = (url, body) =>
  call(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });

function table(rows) {
  return `<div class="scroll"><table><thead><tr><th>Account</th><th>ARR</th><th>Renews</th><th>Seats active</th><th>Route</th><th>Top signal</th></tr></thead><tbody>${rows
    .map(
      (r) => `<tr data-id="${r.id}" class="${r.id === picked ? "picked" : ""}">
      <td><button class="link">${esc(r.name)}</button>${r.status ? ` <span class="tag">${r.status}</span>` : ""}</td>
      <td>${money(r.arr)}</td><td>${r.renewal_days}d</td><td>${Math.round(r.activation * 100)}%</td>
      <td><span class="lane ${r.lane}">${esc(data.lanes[r.lane])}</span></td>
      <td>${esc(r.signals[0]?.text || "Steady")}</td></tr>`,
    )
    .join("")}</tbody></table></div>`;
}

function tiles() {
  const p = data.plan, c = data.counts;
  const tile = (label, value, sub) => `<div><span>${label}</span><b>${value}</b><small>${sub}</small></div>`;
  $("#tiles").innerHTML =
    tile("A person takes", p.scheduled.length, `${p.used} of ${p.hours} hours`) +
    tile("Value covered by people", money(p.covered), "scheduled this week") +
    tile("Waiting for hours", p.overflow.length, `${money(p.uncovered)} not covered`) +
    tile("Agent drafts to approve", c.approve, "a person reads each one") +
    tile("Agent handles", c.auto, `${c.watch} need nothing`);
}

async function renderList() {
  const byId = new Map(data.rows.map((r) => [r.id, r]));
  if (view === "week") {
    const p = data.plan;
    $("#list").innerHTML = `<h2>Scheduled for a person, best value per hour first</h2>${table(p.scheduled.map((i) => byId.get(i)))}
      <h2>Does not fit in the hours (${p.overflow.length})</h2>${table(p.overflow.map((i) => byId.get(i)))}`;
  } else if (view === "book") {
    const rows = data.rows.filter((r) => (!lane || r.lane === lane) && r.name.toLowerCase().includes(query));
    $("#list").innerHTML = `<div class="filters"><input id="search" placeholder="Search accounts" value="${esc(query)}">
      <select id="lane"><option value="">All routes</option>${Object.entries(data.lanes)
        .map(([k, v]) => `<option value="${k}" ${k === lane ? "selected" : ""}>${v}</option>`)
        .join("")}</select><span class="muted">${rows.length} accounts</span></div>${table(rows)}`;
    $("#lane").onchange = (e) => { lane = e.target.value; renderList(); };
    $("#search").oninput = (e) => {
      query = e.target.value.toLowerCase();
      const at = e.target.selectionStart;
      renderList().then(() => { $("#search").focus(); $("#search").setSelectionRange(at, at); });
    };
  } else {
    const themes = await call("/api/themes");
    $("#list").innerHTML = `<h2>What customers are saying, largest value first</h2>${themes
      .map(
        (t) => `<article><h3>${esc(t.title)}</h3>
        <p>${t.accounts.length} accounts, ${money(t.arr)} ARR. ${t.quote ? `"${esc(t.quote)}"` : ""}</p>
        <p>${t.asset ? `Reuse: <b>${esc(t.asset)}</b>` : `<b class="gap">Nothing exists for this yet</b>`}</p>
        <ol>${t.steps.map((s) => `<li>${esc(s)}</li>`).join("")}</ol>
        <button data-queue="${t.key}" ${t.queued ? "disabled" : ""}>${t.queued ? `Queued for ${t.queued.length} accounts` : "Queue this play"}</button></article>`,
      )
      .join("")}`;
  }
}

function spark(values, seats) {
  const points = values.map((v, i) => `${i * 40 + 5},${60 - (v / seats) * 55}`).join(" ");
  return `<svg viewBox="0 0 290 64" role="img" aria-label="Weekly active users, 8 weeks"><polyline points="${points}" fill="none" stroke="currentColor" stroke-width="2"/></svg>`;
}

async function renderDetail() {
  if (!picked) {
    $("#detail").innerHTML = `<p class="muted">Pick an account to see the evidence, the routing reason and the draft.</p>`;
    return;
  }
  const d = await call(`/api/accounts/${picked}`), a = d.account;
  $("#detail").innerHTML = `<h2>${esc(d.name)}</h2>
    <p><span class="lane ${d.lane}">${esc(data.lanes[d.lane])}</span> ${d.hours ? `about ${d.hours} hours` : ""}</p>
    <p><b>Why this route:</b> ${esc(d.why)}</p>
    <ul>${d.signals.map((s) => `<li class="${s.kind}">${esc(s.text)}</li>`).join("") || "<li>No signals</li>"}</ul>
    ${spark(a.weekly_active, a.seats)}
    <p class="muted">${a.seats} seats. Products: ${esc(a.products.join(", "))}. Last human contact ${a.days_since_touch} days ago.</p>
    ${a.note ? `<p><b>They said:</b> "${esc(a.note)}"</p>` : ""}
    ${d.plays.length ? `<p><b>Queued plays:</b> ${esc(d.plays.join(", "))}</p>` : ""}
    ${d.draft ? `<h3>Draft outreach</h3><pre>${esc(d.draft.text)}</pre><p class="muted">${esc(d.draft.note)}</p>
    <div class="actions"><button data-act="approve">Approve draft</button><button data-act="skip">Skip this week</button>
    ${d.lane === "person" ? "" : `<button data-act="take">Give to a person</button>`}</div>
    ${d.status ? `<p><b>Marked ${d.status}.</b> Nothing is sent from this demo.</p>` : ""}` : `<div class="actions"><button data-act="take">Give to a person</button></div>`}`;
}

async function refresh() {
  data = await call(`/api/book?hours=${$("#hours").value}`);
  tiles();
  await renderList();
  await renderDetail();
}

$("#hours").oninput = (e) => { $("#hoursValue").textContent = e.target.value; refresh(); };
$("#reset").onclick = async () => { await post("/api/reset"); picked = null; refresh(); };
document.querySelector("nav").onclick = (e) => {
  if (!e.target.dataset.view) return;
  view = e.target.dataset.view;
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b === e.target));
  renderList();
};
$("#list").onclick = async (e) => {
  if (e.target.dataset.queue) {
    await post(`/api/themes/${e.target.dataset.queue}/queue`);
    return refresh();
  }
  const tr = e.target.closest("tr[data-id]");
  if (!tr) return;
  picked = tr.dataset.id;
  await renderList();
  await renderDetail();
  if (innerWidth < 900) $("#detail").scrollIntoView();
};
$("#detail").onclick = async (e) => {
  if (!e.target.dataset.act) return;
  await post(`/api/accounts/${picked}/decision`, { action: e.target.dataset.act });
  refresh();
};
refresh();
