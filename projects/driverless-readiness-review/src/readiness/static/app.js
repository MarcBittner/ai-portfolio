const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
let state, open;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed");
  return data;
}

const rate = (r) => r.rate === null ? '<span class="tag warn">not run</span>'
  : `<span class="tag ${r.verdict}">${(r.rate * 100).toFixed(1)}%</span><small>${r.passes}/${r.runs}</small>`;

function render() {
  $("build").textContent = state.candidate;
  $("rows").innerHTML = state.scenarios.map((s) => `<tr>
    <td><b>${s.id}</b> ${esc(s.name)}<small>${esc(s.condition)}, ${s.lighting}, ${s.weather}. Needs ${s.pass_rate * 100}%</small></td>
    ${s.results.map((r) => `<td>${rate(r)}</td>`).join("")}
    <td>${s.disagrees ? '<span class="tag fail">disagree</span>' : ""}
        ${s.gaps.length ? '<span class="tag warn">scope gap</span>' : ""}
        ${s.regressed ? '<span class="tag fail">worse than last build</span>' : ""}</td>
    <td>${s.disposition ? `<span class="tag ${s.disposition.outcome}">${s.disposition.outcome}</span>` : "open"}</td>
    <td><button data-investigate="${s.id}">Investigate ${s.id}</button></td></tr>`).join("");

  $("risklist").innerHTML = state.risks.map((r) => `<article>
    <h3><span class="tag ${r.priority}">${r.priority}</span> ${r.id} ${esc(r.name)}</h3>
    <p>${esc(r.condition)}. Severity ${r.severity} x exposure ${r.exposure}${r.regressed ? " x 2 (got worse)" : ""}
       = <b>${r.score}</b>. Owner: ${esc(r.team)}. Reported: <b>${esc(r.outcome)}</b>.</p>
    <p>${esc(r.why)}</p>
    <form data-mitigate="${r.id}">
      <label>Mitigation
        <select name="action"><option value="">Choose...</option>
          ${Object.entries(state.mitigations).map(([k, v]) =>
            `<option value="${k}" ${r.mitigation?.action === k ? "selected" : ""}>${esc(v)}</option>`).join("")}
        </select></label>
      <label>Note <input name="note" maxlength="300" value="${esc(r.mitigation?.note)}"></label>
      <button>Save mitigation</button>
      ${r.mitigation ? '<span class="tag pass">saved</span>' : ""}
    </form></article>`).join("") || "<p>No open risks.</p>";

  const tone = { "Keep in domain": "pass", Restrict: "fail", Hold: "warn", "Not reviewed": "" };
  $("oddrows").innerHTML = state.odd.map((c) => `<tr><td>${esc(c.condition)} <small>${c.scenario}</small></td>
    <td>${c.lighting}</td><td>${c.weather}</td><td>${c.scope}</td>
    <td><span class="tag ${tone[c.status]}">${c.status}</span></td></tr>`).join("");
  $("roadmap").innerHTML = state.roadmap.map((r) =>
    `<li><b>${r.priority}</b> ${esc(r.team)}: ${esc(r.ask)} <small>(${r.scenario})</small></li>`).join("")
    || "<li>Nothing yet. Save a software fix on the Risks tab.</li>";
}

async function investigate(sid) {
  open = sid;
  const d = await api(`/api/scenarios/${sid}/investigation`);
  const table = (rows) => rows.length ? `<div class="scroll"><table><thead><tr>${Object.keys(rows[0]).map((k) =>
    `<th>${k}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${Object.values(r).map((v) =>
    `<td>${esc(typeof v === "number" && !Number.isInteger(v) ? v.toFixed(3) : v)}</td>`).join("")}</tr>`).join("")}
    </tbody></table></div>` : "<p>No rows.</p>";
  $("detail").innerHTML = `<article>
    <h2>${sid} ${esc(d.scenario.name)}</h2>
    <p class="cause"><b>${esc(d.cause)}</b> Suggested outcome: <span class="tag ${d.suggested}">${d.suggested}</span></p>
    ${d.scenario.gaps.length ? `<p>Scope gaps: ${esc(d.scenario.gaps.join("; "))}.</p>` : ""}
    <ol>${d.steps.map((s) => `<li class="${s.ok ? "ok" : "bad"}">${esc(s.question)}
      <b>${esc(s.finding)}</b>
      <details><summary>Query and rows</summary><pre>${esc(s.sql)}</pre>${table(s.rows)}</details></li>`).join("")}</ol>
    <form id="report">
      <label>Outcome <select name="outcome"><option>pass</option><option>fail</option><option>inconclusive</option></select></label>
      <label>Reason <input name="reason" maxlength="500" placeholder="What the evidence shows"></label>
      <button>Record outcome</button>
    </form>
    <p id="refused" class="refused"></p></article>`;
  $("report").outcome.value = d.scenario.disposition?.outcome ?? "pass";
  $("report").reason.value = d.scenario.disposition?.reason ?? "";
  $("detail").scrollIntoView({ behavior: "smooth" });
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.investigate) return investigate(b.dataset.investigate);
  if (b.dataset.tab) {
    for (const s of document.querySelectorAll("main section")) s.hidden = s.id !== b.dataset.tab;
    for (const t of document.querySelectorAll("nav button")) t.classList.toggle("on", t === b);
  }
  if (b.id === "reset") {
    state = await api("/api/reset", {});
    $("detail").innerHTML = $("readout").innerHTML = "";
    render();
  }
  if (b.id === "write") {
    $("readout").textContent = "Writing...";
    const r = await api("/api/readout", {});
    $("readout").innerHTML = `<pre class="note">${esc(r.text)}</pre>
      <p><small>Written by: ${esc(r.source)}. Check: ${esc(r.checked)}.</small></p>`;
  }
});

document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target, data = Object.fromEntries(new FormData(form));
  const risk = form.dataset.mitigate;
  const out = $(risk ? "message" : "refused");
  out.textContent = "";
  try {
    state = await api(risk ? `/api/risks/${risk}/mitigation` : `/api/scenarios/${open}/outcome`, data);
    render();
    if (!risk) out.textContent = "Recorded.";
  } catch (err) {
    out.textContent = err.message;
  }
});

api("/api/state").then((s) => { state = s; render(); });
