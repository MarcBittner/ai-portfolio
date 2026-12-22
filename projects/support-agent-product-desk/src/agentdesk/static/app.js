const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const table = (heads, rows) =>
  `<div class="scroll"><table><thead><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
   <tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;

let state, tab = "review", selected = "C-2041", proposed = null;
const weights = { volume: 3, impact: 4, revenue: 3 };

async function api(path, body) {
  const res = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const json = await res.json();
  if (!res.ok) { toast(json.detail); throw new Error(json.detail); }
  return json;
}

function toast(text) {
  const el = $("#toast");
  el.textContent = text; el.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => (el.hidden = true), 4500);
}

function review() {
  const c = state.conversations.find((x) => x.id === selected);
  const done = state.reviews[c.id];
  const list = state.conversations.map((x) => {
    const r = state.reviews[x.id];
    return `<button class="conv" data-conv="${x.id}" aria-current="${x.id === selected}">${x.id} · ${x.channel} · CSAT ${x.csat}/5
      <br><span class="muted">${esc(state.topics[x.topic])}${r ? ` · scored ${r.score}/${r.out_of}` : ""}</span></button>`;
  }).join("");
  const rubric = Object.entries(state.criteria).map(([k, v]) =>
    `<label><input type="checkbox" name="${k}" ${done?.yours[k] ? "checked" : ""}> ${esc(v)}</label>`).join("");
  let result = "";
  if (done) {
    const inTests = state.case_sources.includes(c.id);
    result = `<div class="card"><h2>Calibration</h2>
      <p>You and the team lead agree on <b>${done.agreement}%</b> of the rubric.</p>
      ${done.differ.length ? `<p class="muted">Talk through: ${done.differ.map(esc).join("; ")}.</p>` : ""}
      <p><b>Where the fix belongs: ${esc(done.fix)}.</b> ${esc(done.why)}</p>
      <div class="row">${done.fix === "No fix needed" ? "" : inTests
        ? `<span class="good">In the test set.</span> <button data-go="change">Test a fix</button>`
        : `<button id="addcase">Add to test set</button>`}</div></div>`;
  }
  return `<div class="cols"><div class="card list"><h2>Today's review queue</h2>${list}</div>
    <div class="detail"><div class="card"><h2>${c.id}: ${esc(state.topics[c.topic])}</h2>
      ${c.lines.map(([who, text]) => `<div class="msg ${who === "Agent" ? "agent" : ""}"><b>${who}:</b> ${esc(text)}</div>`).join("")}</div>
      <form class="card" id="rubric"><h2>QA rubric: tick what the agent got right</h2>${rubric}
        <div class="row"><button class="primary">Save score</button></div></form>${result}</div></div>`;
}

async function change() {
  proposed ??= new Set(state.live);
  const out = await api("/api/test", { rules: [...proposed] });
  const rules = state.rules.map((r) => `<label><input type="checkbox" data-rule="${r.id}" ${proposed.has(r.id) ? "checked" : ""}>
    <span><b>${r.kind}:</b> ${esc(r.label)}${state.live.includes(r.id) ? ' <span class="good">(live)</span>' : ""}
    <br><span class="muted">${esc(r.note)}</span></span></label>`).join("");
  const rows = out.rows.map((r) => [
    `${r.id}${r.source ? `<br><span class="muted">from ${r.source}</span>` : ""}`, esc(r.message), esc(r.expected),
    `${esc(r.reply)}${r.note ? `<details><summary>Handoff note to ${r.note.queue}</summary>
       Customer: ${esc(r.note.summary)}<br>Already told: ${esc(r.note.told_customer)}<br>Attached: ${esc(r.note.attached)}<br>
       Reply by: ${esc(r.note.reply_by)}</details>` : ""}`,
    `<span class="${r.passed ? "good" : "bad"}">${r.passed ? "Pass" : "Fail"}</span>${r.change ? ` <b>${r.change}</b>` : ""}`]);
  return `<div class="card"><h2>Instructions, escalation rules and help articles</h2>${rules}</div>
    <div class="card"><h2>Test on real conversations: ${out.passed} of ${out.total} pass</h2>
      <p class="verdict">${esc(out.verdict)}</p>
      <div class="row"><button class="primary" id="publish" ${out.publishable ? "" : "disabled"}>Publish to the agent</button></div>
      ${table(["Case", "Customer said", "Should", "Agent would reply", "Result"], rows)}
      <p class="muted">The replies are scripted so each rule's effect can be seen. No language model is called.</p></div>`;
}

async function roadmap() {
  const items = await api(`/api/roadmap?${new URLSearchParams(weights)}`);
  const sliders = Object.entries(weights).map(([k, v]) =>
    `<label>${{ volume: "Volume", impact: "Customer impact", revenue: "Revenue risk" }[k]}
     <input type="range" min="0" max="10" value="${v}" data-weight="${k}"> ${v}</label>`).join("");
  const rows = items.map((i) => [
    `<b>${i.score}</b>`,
    `<b>${esc(i.title)}</b><br><span class="muted">${esc(i.requirement)}</span><br>
     <span class="muted">${i.volume} tickets last week · impact ${i.impact}/5 · $${i.revenue.toLocaleString()} a month at risk</span>`,
    Object.entries(i.owners).map(([team, who]) => `${esc(team)}: ${esc(who)}`).join("<br>") || "none",
    i.due || "none",
    `<select data-stage="${i.id}" aria-label="Stage of ${esc(i.title)}">${[...state.stages, "Declined"].map((s) =>
      `<option ${s === i.stage ? "selected" : ""}>${s}</option>`).join("")}</select>
     ${i.topic ? `<br><button data-brief="${i.id}">Brief for Product</button>` : ""}`]);
  return `<div class="card"><h2>How to rank</h2>${sliders}</div>
    <div class="card"><h2>Agent roadmap</h2>${table(["Priority", "Project and requirement", "Owners", "Due", "Stage"], rows)}</div>
    <div id="brief"></div>`;
}

async function weekly() {
  const w = await api("/api/weekly");
  const last = w.weeks.at(-1), prev = w.weeks.at(-2);
  const tile = (name, key, unit) => `<div class="card tile">${name}<b>${last[key]}${unit}</b>
    <span class="muted">${prev[key]}${unit} the week before</span></div>`;
  return `<div class="tiles">${tile("Containment", "containment", "%")}${tile("Escalation rate", "escalation", "%")}
      ${tile("CSAT (of 5)", "csat", "")}${tile("Tickets", "tickets", "")}</div>
    <div class="card"><h2>The story this week</h2><ul>${w.story.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
      <p><b>Shipped:</b> ${w.shipped.length ? w.shipped.map(esc).join("; ") : "nothing yet"}</p></div>
    <div class="card"><h2>Drivers: last week against two weeks before</h2>${table(["Topic", "More tickets", "More handoffs", "CSAT change"],
      w.drivers.map((d) => [esc(d.topic), d.more_tickets, d.more_handoffs, d.csat_change]))}</div>
    <div class="card"><h2>Four weeks</h2>${table(["Week of", "Tickets", "Containment %", "Escalation %", "CSAT"],
      w.weeks.map((x) => [x.week, x.tickets, x.containment, x.escalation, x.csat]))}
      <details><summary>Show the SQL behind these numbers</summary>${w.sql.map((s) => `<pre>${esc(s)}</pre>`).join("")}</details></div>`;
}

async function render() {
  state = await api("/api/state");
  const html = await { review, change, roadmap, weekly }[tab]();
  $("#view").innerHTML = html;
  document.querySelectorAll("nav [data-tab]").forEach((b) => b.setAttribute("aria-current", b.dataset.tab === tab));
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.tab || b.dataset.go) { tab = b.dataset.tab || b.dataset.go; await render(); }
  else if (b.dataset.conv) { selected = b.dataset.conv; await render(); }
  else if (b.id === "addcase") { await api(`/api/case/${selected}`, {}); await render(); toast("Added to the test set."); }
  else if (b.id === "publish") { const r = await api("/api/publish", { rules: [...proposed] }); await render(); toast(`Published. ${r.verdict}`); }
  else if (b.id === "reset") { await api("/api/reset", {}); proposed = null; selected = "C-2041"; await render(); toast("Sample data restored."); }
  else if (b.dataset.brief) {
    const x = await api(`/api/roadmap/${b.dataset.brief}/brief`);
    $("#brief").innerHTML = `<div class="card"><h2>Brief for Product: ${esc(x.title)}</h2><p><b>Volume:</b> ${esc(x.volume)}</p>
      <p><b>Impact:</b> ${esc(x.impact)}</p><p><b>Example:</b> ${esc(x.example)}</p>
      <p><b>Recommended fix:</b> ${esc(x.recommended_fix)}</p></div>`;
    $("#brief").scrollIntoView();
  }
});

document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const scores = Object.fromEntries(Object.keys(state.criteria).map((k) => [k, e.target.elements[k].checked ? 1 : 0]));
  await api(`/api/review/${selected}`, scores);
  await render();
});

document.addEventListener("change", async (e) => {
  const d = e.target.dataset;
  if (d.rule) { e.target.checked ? proposed.add(d.rule) : proposed.delete(d.rule); await render(); }
  else if (d.weight) { weights[d.weight] = Number(e.target.value); await render(); }
  else if (d.stage) { try { await api(`/api/roadmap/${d.stage}/stage`, { stage: e.target.value }); } finally { await render(); } }
});

render();
