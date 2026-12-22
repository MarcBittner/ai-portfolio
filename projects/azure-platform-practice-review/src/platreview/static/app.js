const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const tag = (sev) => `<span class="tag ${sev}">${sev}</span>`;
const modes = {};
let data, open, samples;

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const json = await r.json();
  if (!r.ok) throw new Error(typeof json.detail === "string" ? json.detail : "The request was not accepted.");
  return json;
}

function gapBlock(row) {
  return `<div class="gap"><h3>${tag(row.severity)}${esc(row.id)} ${esc(row.title)}</h3><p>${esc(row.why)}</p>
    <ul>${row.gaps.map((g) => `<li><code>${esc(g.subject)}</code>: ${esc(g.evidence)}</li>`).join("")}</ul>
    <p>Fix:</p><pre>${esc(row.fix)}</pre></div>`;
}

function showDetail() {
  if (!open) return ($("detail").innerHTML = "");
  const team = data.teams.find((t) => t.name === open.team);
  const rows = team.rows.filter((r) => r.area === open.area && r.gaps.length);
  $("detail").innerHTML = rows.length
    ? `<h2>${esc(team.name)}: ${esc(open.area)}</h2>${rows.map(gapBlock).join("")}`
    : "";
}

function render() {
  const last = data.plan.phases[2].score_after;
  $("summary").innerHTML = [
    [`${data.score}%`, "of required standards met, weighted by severity"],
    [data.open_gaps, "open gaps"],
    [data.critical, "critical gaps"],
    [`${last}%`, "expected after 90 days"],
  ].map(([n, label]) => `<div class="card"><b>${n}</b>${label}</div>`).join("");
  $("scorecard").innerHTML =
    `<tr><th>Team</th><th>Met</th>${data.areas.map((a) => `<th>${a}</th>`).join("")}<th>Cloud spend a month</th></tr>` +
    data.teams.map((t) => `<tr><td><b>${esc(t.name)}</b><br>${esc(t.what)}</td><td>${t.score}%</td>${data.areas
      .map((a) => {
        const c = t.areas[a];
        if (c.gaps) return `<td><button class="${c.worst}" data-team="${esc(t.name)}" data-area="${a}"
          aria-label="${esc(t.name)} ${a}: ${c.gaps} gaps, worst ${c.worst}">${c.gaps}</button></td>`;
        return `<td class="ok">${c.checked ? "met" : "-"}</td>`;
      }).join("")}<td>$${t.monthly_cost.toLocaleString("en-US")}</td></tr>`).join("");
  const item = (i) => `<li>${tag(i.severity)}<b>${esc(i.team)}</b>: ${esc(i.title)} (${i.days} days)</li>`;
  $("plan").innerHTML = `<div class="phases">${data.plan.phases.map((p) =>
    `<div class="phase"><h3>${p.name}</h3><p>${p.days} days of work. Score then: <b>${p.score_after}%</b></p>
     <ul>${p.items.map(item).join("") || "<li>Nothing left to schedule</li>"}</ul></div>`).join("")}</div>` +
    (data.plan.later.length ? `<div class="phase"><h3>Does not fit in 90 days</h3><ul>${data.plan.later.map(item).join("")}</ul></div>` : "");
  showDetail();
}

function renderRules() {
  const seen = new Map();
  data.teams.forEach((t) => t.rows.forEach((r) => {
    const s = seen.get(r.id) || { ...r, count: 0 };
    s.count += r.gaps.length;
    seen.set(r.id, s);
  }));
  Object.entries(modes).forEach(([id, m]) => { if (m === "off" && allRules.has(id)) seen.set(id, { ...allRules.get(id), count: 0 }); });
  seen.forEach((v, k) => allRules.set(k, v));
  $("rules").innerHTML = `<tr><th>Standard</th><th>Severity</th><th>Gaps</th><th>Applies as</th></tr>` +
    [...allRules.keys()].map((id) => {
      const s = seen.get(id) || allRules.get(id);
      const mode = modes[id] || "required";
      return `<tr><td><b>${id}</b> ${esc(s.title)}</td><td>${tag(s.severity)}</td><td>${mode === "off" ? "-" : s.count}</td>
        <td><select data-rule="${id}" aria-label="${id} applies as">${["required", "advisory", "off"]
          .map((m) => `<option${m === mode ? " selected" : ""}>${m}</option>`).join("")}</select></td></tr>`;
    }).join("");
}
const allRules = new Map();

async function refresh() {
  const days = Math.min(200, Math.max(1, Number($("days").value) || 12));
  data = await post("/api/review", { modes, days_per_month: days });
  render();
  renderRules();
}

function loadSample() {
  const s = samples[$("sample").value];
  $("text").value = s.text;
  $("kind").value = s.kind;
  $("verdict").innerHTML = "";
}

async function runCheck() {
  try {
    const r = await post("/api/check", { kind: $("kind").value, text: $("text").value, modes });
    $("verdict").innerHTML =
      `<p class="verdict ${r.blocked ? "blocked" : "ok"}">${r.blocked ? "Blocked" : "Passed"}: ${r.blocking.length} blocking,
       ${r.warnings.length} warnings, ${r.checked} standards checked</p>` + r.blocking.concat(r.warnings).map(gapBlock).join("");
  } catch (e) {
    $("verdict").innerHTML = `<p class="verdict blocked">${esc(e.message)}</p>`;
  }
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.tab) {
    document.querySelectorAll("nav button").forEach((n) => n.classList.toggle("on", n === b));
    document.querySelectorAll("main > section").forEach((s) => (s.hidden = s.id !== b.dataset.tab));
  } else if (b.dataset.area) {
    open = { team: b.dataset.team, area: b.dataset.area };
    showDetail();
    $("detail").scrollIntoView({ behavior: "smooth", block: "start" });
  } else if (b.id === "run") runCheck();
});
document.addEventListener("change", (e) => {
  if (e.target.dataset.rule) { modes[e.target.dataset.rule] = e.target.value; refresh(); }
  else if (e.target.id === "days") refresh();
  else if (e.target.id === "sample") loadSample();
});

(async () => {
  samples = await (await fetch("/api/samples")).json();
  $("sample").innerHTML = Object.entries(samples).map(([k, s]) => `<option value="${k}">${s.label}</option>`).join("");
  loadSample();
  await refresh();
})();
