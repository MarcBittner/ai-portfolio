let board, selected, message = "";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const list = (items) => `<ul class="gaps">${items.map((i) => `<li>${i}</li>`).join("")}</ul>`;

async function send(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const result = await response.json();
  if (response.ok) { board = result; message = ""; }
  else message = typeof result.detail === "string" ? result.detail : "Check the values entered";
  render();
}

function renderVerdict() {
  const r = board.readiness;
  const box = $("verdict");
  box.className = r.verdict === "Hold" ? "hold" : r.limitations.length ? "limited" : "ready";
  const line = (i) => `<b>${esc(i.id)}</b> (${esc(i.severity)}) ${esc(i.title)}: ${esc(i.reason)}`;
  box.innerHTML = `<h2>Release readiness: ${esc(board.release.name)}, build ${esc(board.release.build)}, due ${esc(board.release.drive_date)}</h2>
    <strong>${esc(r.verdict)}</strong>
    ${r.holds.length ? `<h3>Blocking release</h3>${list(r.holds.map(line))}` : ""}
    ${r.limitations.length ? `<h3>Known limitations and residual risk</h3>${list(r.limitations.map(line))}` : ""}
    ${r.minor.length ? `<h3>Open, not blocking</h3>${list(r.minor.map(line))}` : ""}`;
}

function renderDetail() {
  const issue = board.issues.find((i) => i.id === selected);
  const box = $("detail");
  box.hidden = !issue;
  if (!issue) return;
  const open = issue.status !== "Closed";
  const field = (label, value) => `<dt>${label}</dt><dd>${value ? esc(value) : '<span class="bad">Missing</span>'}</dd>`;
  const limits = issue.criteria.map((c) => `${esc(c.label)} at most ${c.max} ${esc(c.unit)}`);
  const runs = issue.runs.map((run) => `<tr><td>${esc(run.id)}</td><td>${esc(run.build)}${run.counts ? "" : ' <span class="bad">older build</span>'}</td>
    <td>${esc(run.setup)}</td>${issue.criteria.map((c) => `<td>${esc(run.values[c.id])} ${esc(c.unit)}</td>`).join("")}
    <td class="${run.passes ? "good" : "bad"}">${run.passes ? "Within limits" : "Outside limits"}</td></tr>`).join("");
  box.innerHTML = `<h2>${esc(issue.id)}: ${esc(issue.title)}</h2>
    <dl>${field("Symptom", issue.symptom)}${field("How to reproduce", issue.reproduce)}${field("Containment", issue.containment)}
    ${field("Root cause", issue.root_cause)}${field("Corrective action", issue.corrective_action)}
    <dt>Source</dt><dd>${esc(issue.source)}</dd>${issue.seen_before ? `<dt>Seen before</dt><dd>${esc(issue.seen_before)}</dd>` : ""}</dl>
    <h3>Test validation request</h3>
    ${issue.criteria.length ? `<p>${esc(issue.objective)}</p>${list(limits)}` : '<p class="bad">No test request yet.</p>'}
    ${issue.runs.length ? `<div class="scroll"><table><thead><tr><th>Run</th><th>Build</th><th>Setup</th>${issue.criteria.map((c) => `<th>${esc(c.label)}</th>`).join("")}<th>Result</th></tr></thead><tbody>${runs}</tbody></table></div>` : issue.criteria.length ? "<p>No validation runs yet.</p>" : ""}
    ${open && issue.criteria.length ? `<form id="run"><label>Build<select name="build"><option>${esc(board.release.build)}</option><option>4.6.2</option></select></label>
      <label>Setup<select name="setup"><option>Vehicle</option><option>Bench</option></select></label>
      ${issue.criteria.map((c) => `<label>${esc(c.label)} (${esc(c.unit)})<input type="number" step="any" min="0" required name="v_${esc(c.id)}"></label>`).join("")}
      <button>Add run</button></form>` : ""}
    ${issue.regression.length ? `<h3>Regression checks</h3>${list(issue.regression.map((c, n) => `${esc(c.name)}: <span class="${c.result === "pass" ? "good" : "bad"}">${c.result === "pass" ? "Passed" : c.result === "fail" ? "Failed" : "Not run"}</span>
      ${open && c.result !== "pass" ? `<button class="quiet" data-check="${n}" data-result="pass">Mark passed</button> <button class="quiet" data-check="${n}" data-result="fail">Mark failed</button>` : ""}`))}` : ""}
    <h3>Closure</h3>
    ${open ? (issue.gaps.length ? list(issue.gaps.map((g) => `<span class="bad">${esc(g)}</span>`)) : '<p class="good">Objective evidence is complete.</p>') : '<p class="good">Closed with evidence.</p>'}
    ${open ? '<p><button id="close">Request closure</button></p>' : ""}
    ${issue.limitation ? `<p>Accepted as a known limitation: ${esc(issue.limitation)}</p>` : ""}
    ${issue.can_accept && !issue.limitation ? '<form id="limit"><label>Known limitation statement<input name="text" size="50" minlength="15" maxlength="300" required></label><button class="quiet">Accept as known limitation</button></form>' : ""}
    ${message ? `<p role="alert">${esc(message)}</p>` : ""}`;

  const base = `/api/issues/${issue.id}`;
  box.querySelector("#run")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const form = new FormData(e.target);
    const values = Object.fromEntries(issue.criteria.map((c) => [c.id, Number(form.get(`v_${c.id}`))]));
    send(`${base}/runs`, { build: form.get("build"), setup: form.get("setup"), values });
  });
  box.querySelectorAll("[data-check]").forEach((b) => b.addEventListener("click", () =>
    send(`${base}/regression`, { name: issue.regression[b.dataset.check].name, result: b.dataset.result })));
  box.querySelector("#close")?.addEventListener("click", () => send(`${base}/close`));
  box.querySelector("#limit")?.addEventListener("submit", (e) => {
    e.preventDefault();
    send(`${base}/limitation`, { text: new FormData(e.target).get("text") });
  });
}

function render() {
  renderVerdict();
  const m = board.metrics;
  $("metrics").innerHTML = [[m.open, "open issues"], [m.oldest_days, "days, oldest open issue"], [m.recurring, "recurring"], [m.supplier_open, "open in supplier software"]]
    .map(([v, label]) => `<div><strong>${v}</strong>${label}</div>`).join("");
  $("issues").innerHTML = board.issues.map((i) => `<tr class="${i.id === selected ? "selected" : ""}">
    <td><button class="link" data-id="${esc(i.id)}">${esc(i.id)} ${esc(i.title)}</button></td><td>${esc(i.severity)}</td><td>${esc(i.system)}</td>
    <td>${i.owner ? esc(i.owner) : '<span class="bad">No owner</span>'}</td><td>${esc(i.status)}${i.limitation ? " (known limitation)" : ""}</td>
    <td>${i.gaps.length || "None"}</td></tr>`).join("");
  document.querySelectorAll("[data-id]").forEach((b) => b.addEventListener("click", () => {
    selected = b.dataset.id;
    message = "";
    render();
    $("detail").scrollIntoView();
  }));
  renderDetail();
}

$("reset").addEventListener("click", () => { selected = undefined; send("/api/reset"); });
fetch("/api/board").then((r) => r.json()).then((b) => { board = b; render(); });
