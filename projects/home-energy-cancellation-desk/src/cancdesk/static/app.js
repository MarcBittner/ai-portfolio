const view = document.getElementById("view");
const message = document.getElementById("message");
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const money = (v) => "$" + Number(v).toLocaleString("en-US");
const table = (heads, rows) =>
  `<div class="scroll"><table><tr>${heads.map((h) => `<th>${h}</th>`).join("")}</tr>${rows.join("")}</table></div>`;
let tab = "numbers";
let capacity = 15;
let saveRate = 0.25;

async function api(path, method = "GET") {
  const res = await fetch(path, { method });
  const body = await res.json().catch(() => ({ detail: "The server did not answer." }));
  if (!res.ok) throw new Error(body.detail);
  return body;
}

const screens = {
  async numbers() {
    const d = await api("/api/numbers");
    const names = { finance: "Finance says", consumer: "Consumer says", operations: "Operations says", agreed: "Agreed definition" };
    const cards = d.cancellation.map((c) => `<div class="card ${c.team === "agreed" ? "agreed" : ""}" id="card-${c.team}">
      <div>${names[c.team]}</div><div class="big">${c.rate}%</div>
      <div class="small">${c.cancelled} cancelled of ${c.of} projects</div>
      <div class="small">${c.team === "agreed" ? "The number every team reports" : `Counts ${c.extra} projects the agreed one does not, leaves out ${c.missing}`}</div>
      <details><summary>Show SQL</summary><pre>${esc(c.sql)}</pre></details></div>`);
    return `<h2>What is our cancellation rate?</h2>
      <p>Three teams, one set of projects, three answers. The difference is only in which projects each one counts.</p>
      <div class="cards">${cards.join("")}</div>
      <p>Median days from signature to install: <b>${d.cycle_days}</b> across ${d.installed} installed projects.</p>`;
  },
  async calls() {
    const d = await api(`/api/calls?capacity=${capacity}&save_rate=${saveRate}`);
    const rows = d.rows.map((r) => `<tr><td>${r.id}<div class="small">${r.region}</div></td><td>${r.product}<div class="small">${r.stage}</div></td>
      <td>${money(r.value)}</td><td class="${r.risk >= 50 ? "bad" : ""}">${r.risk}%</td><td>${r.reasons.map(esc).join(", ") || "no single cause"}</td>
      <td>${r.called ? '<span class="good">Called</span>' : `<button data-call="${r.id}">Mark called</button>`}</td></tr>`);
    return `<h2>Who should the team call this week?</h2>
      <div class="row">
        <label>Calls the team can make<select id="capacity">${[10, 15, 30, 60].map((n) => `<option ${n === capacity ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <label>Share of at-risk projects a call saves (your assumption)<select id="save">${[0.1, 0.25, 0.4].map((n) => `<option value="${n}" ${n === saveRate ? "selected" : ""}>${n * 100}%</option>`).join("")}</select></label>
      </div>
      <div class="cards">
        <div class="card"><div class="small">Cancellations expected among open projects</div><div class="big">${d.expected_cancellations} of ${d.open}</div></div>
        <div class="card agreed"><div class="small">Contract value this list is expected to keep</div><div class="big" id="kept">${money(d.kept_value)}</div><div class="small">Calling the same number at random: ${money(d.random_kept_value)}</div></div>
        <div class="card"><div class="small">Model ${d.model}, tested on later projects</div><div class="big">${d.holdout.caught_top_fifth}%</div><div class="small">of cancellations fall in its riskiest fifth (AUC ${d.holdout.auc})</div></div>
      </div>
      <h2>Ranked by risk times contract value</h2>
      ${table(["Project", "Product, stage", "Value", "Risk", "Why", ""], rows)}`;
  },
  async model() {
    const d = await api("/api/model");
    const score = (s) => `AUC ${s.auc}, error ${s.brier}, ${s.caught_top_fifth}% of cancellations in the riskiest fifth`;
    let body = `<p>Live model: <b id="live">${d.version}</b>, trained on ${d.trained_on} finished projects.</p>
      <div class="row"><button data-model="load" class="primary">Load recent projects</button>
      <button data-model="retrain">Retrain</button><button data-model="promote">Promote retrained model</button></div>`;
    if (!d.loaded) return `<h2>Is the model still right?</h2>${body}<p>Score at launch: ${d.at_launch ? score(d.at_launch) : ""}.</p>`;
    body += `<p>Live model on recent projects: <b id="now">${score(d.now)}</b>.</p>` +
      table(["Input", "Average before", "Average now", "Shift (PSI, 0.2 is large)"], d.drift.map((x) =>
        `<tr><td>${x.feature.replace(/_/g, " ")}</td><td>${x.before}</td><td>${x.after}</td><td class="${x.moved ? "bad" : ""}">${x.psi}${x.moved ? " moved" : ""}</td></tr>`));
    if (d.challenger) body += `<p>Retrained ${d.challenger.version} on the same test projects: <b>${score(d.challenger)}</b>.</p>
      <p class="${d.gate.passes ? "good" : "bad"}" id="gate">${d.gate.passes ? "Passes" : "Fails"} the release check: AUC gain ${d.gate.gain}, needs ${d.gate.needed} and no worse error.</p>`;
    return `<h2>Is the model still right?</h2>${body}`;
  },
  async data() {
    const d = await api("/api/data");
    let body = `<div class="row"><button data-feed="1" class="primary">Load partner file</button></div>`;
    if (d.accepted !== null) body += `<p id="feed"><b>${d.accepted}</b> rows accepted, <b class="bad">${d.held.length}</b> held back.
      Agreed cancellation rate went from ${d.rate_before}% to ${d.rate_after}% using accepted rows only.</p>`;
    body += table(["Rule", "Column", "Owner", "Feeds", "Rows failed"], d.rules.map((r) =>
      `<tr><td>${r.rule}</td><td>${r.column}</td><td>${r.owner}</td><td>${r.used_by.join(", ")}</td><td class="${r.failed ? "bad" : ""}">${r.failed}</td></tr>`));
    if (d.held.length) body += "<h2>Held rows</h2>" + table(["Project", "Broken rule", "Value received", "Who fixes it"], d.held.map((h) =>
      `<tr><td>${h.id}</td><td>${h.why}</td><td>${esc(h.got)}</td><td>${h.owner}</td></tr>`));
    return `<h2>Can this file be trusted?</h2><p>Each rule has an owner and lists what reads that column. A row that breaks a rule never reaches a number.</p>${body}`;
  },
};

async function show() {
  document.querySelectorAll("[data-tab]").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
  try {
    view.innerHTML = await screens[tab]();
  } catch (e) {
    fail(e);
  }
}

function fail(e) {
  message.textContent = e.message;
  message.hidden = false;
}

document.addEventListener("click", async (event) => {
  const b = event.target.closest("button");
  if (!b) return;
  message.hidden = true;
  try {
    if (b.dataset.tab) tab = b.dataset.tab;
    else if (b.id === "reset") await api("/api/reset", "POST");
    else if (b.dataset.call) await api(`/api/calls/${b.dataset.call}`, "POST");
    else if (b.dataset.model) await api(`/api/model/${b.dataset.model}`, "POST");
    else if (b.dataset.feed) await api("/api/data/load", "POST");
    await show();
  } catch (e) {
    fail(e);
  }
});

document.addEventListener("change", (event) => {
  if (event.target.id === "capacity") capacity = Number(event.target.value);
  else if (event.target.id === "save") saveRate = Number(event.target.value);
  else return;
  show();
});

show();
