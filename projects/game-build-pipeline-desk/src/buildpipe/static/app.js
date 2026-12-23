const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
let data;

async function api(path, options) {
  $("error").hidden = true;
  const res = await fetch(path, options);
  const type = res.headers.get("content-type") || "";
  const body = type.includes("json") ? await res.json() : await res.text();
  if (!res.ok) {
    $("error").textContent = (body && body.detail) || "The request failed. Try again.";
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "center" });
    throw new Error(res.status);
  }
  return body;
}

const post = (path, body) =>
  api(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body || {}) });

const table = (head, rows) =>
  `<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody>`;

function renderState() {
  $("failures").innerHTML = table(["Cause", "Failed builds", "Hours lost", "Platforms", "Owner", "Next step"],
    data.failures.map((f) => `<tr data-cause="${f.key}"><td><strong>${esc(f.name)}</strong><br><code>${esc(f.log)}</code></td>
      <td>${f.count}</td><td>${f.hours_lost}</td><td>${f.platforms.join(", ")}</td><td>${esc(f.owner)}</td>
      <td>${esc(f.fix)}<br>
      <button data-guard="${f.key}" ${f.guarded ? "disabled" : ""}>${f.guarded ? "Check added" : "Add check before full build"}</button>
      <button class="quiet" data-postmortem="${f.key}">Draft postmortem</button></td></tr>`));
  $("health").innerHTML = table(["Platform", "Builds", "Success rate", "Average good build"],
    data.health.map((h) => `<tr><td>${h.platform}</td><td>${h.builds}</td>
      <td class="${h.success >= 90 ? "good" : "bad"}">${h.success}%</td><td>${h.minutes} min</td></tr>`));
  $("recent").innerHTML = table(["Changelist", "Game", "Platform", "Result", "Artifact", "Send to"],
    data.recent.map((b) => `<tr><td>${b.changelist}</td><td>${esc(b.title)}</td><td>${b.platform}</td>
      <td class="${b.status}">${b.status}</td>
      <td>${b.artifact ? `<code>${esc(b.artifact.path)}</code><br>${b.artifact.gb} GB, sha256 ${b.artifact.sha256.slice(0, 12)}` : "none"}</td>
      <td>${b.artifact ? data.sites.map((s) => `<button class="quiet" data-build="${b.id}" data-site="${esc(s)}"
        ${b.sent_to.includes(s) ? "disabled" : ""}>${b.sent_to.includes(s) ? "Sent: " : ""}${esc(s)}</button>`).join("") : ""}</td></tr>`));
}

function renderPlatforms() {
  $("platforms").innerHTML = data.titles[$("title").value]
    .map((p) => `<label class="check"><input type="checkbox" value="${p}" checked> ${p}</label>`).join("");
}

async function refresh() {
  data = await api("/api/state");
  renderState();
}

async function renderPlan() {
  const q = new URLSearchParams({ build_agents: $("agents").value, mac_agents: $("macs").value,
    cache: $("cache").checked, incremental: $("incremental").checked });
  const { now, today } = await api(`/api/plan?${q}`);
  const diff = now.monthly_cost - today.monthly_cost;
  $("verdict").innerHTML = `Last build finishes at <strong class="${now.on_time ? "good" : "bad"}">${now.finish_clock}</strong>,
    ${now.on_time ? "in time" : "too late"}. Today's setup finishes at ${today.finish_clock}. Longest wait in the queue:
    ${now.longest_wait} min. Agent hours: ${now.agent_hours}. Monthly cost: $${now.monthly_cost.toLocaleString("en-US")}
    (${diff >= 0 ? "+" : "-"}$${Math.abs(diff).toLocaleString("en-US")} against today).`;
  const span = Math.max(now.finish_minutes, 660);
  const agents = [...new Set(now.jobs.map((j) => j.agent))].sort();
  $("timeline").innerHTML = agents.map((a) => `<div class="lane"><b>${a.replace("build", "win")}</b><div class="track">
    ${now.jobs.filter((j) => j.agent === a).map((j) => {
      const label = `${j.title}, ${j.platform}, ${j.minutes} min`;
      return `<div class="job" title="${esc(label)}" style="left:${(100 * j.start) / span}%;width:calc(${(100 * j.minutes) / span}% - 1px)">${j.platform}</div>`;
    }).join("")}<div class="deadline" title="07:00" style="left:calc(${(100 * 660) / span}% - 2px)"></div></div></div>`).join("");
}

$("run").onclick = async () => {
  const platforms = [...document.querySelectorAll("#platforms input:checked")].map((i) => i.value);
  const { builds } = await post("/api/changes",
    { title: $("title").value, platforms, fault: $("fault").value || null });
  $("result").innerHTML = builds.map((b) => `<div class="build"><strong>CL ${b.changelist}, ${b.platform}:
    <span class="${b.status}">${b.status}</span></strong> after ${b.minutes} min
    <div class="stages">${b.stages.map((s) => `<span class="${s.state}">${s.name} ${s.minutes}m</span>`).join("")}</div>
    ${b.log ? `<code>${esc(b.log)}</code>` : ""}</div>`).join("");
  await refresh();
};

document.addEventListener("click", async (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (t.dataset.guard) {
    data = await post(`/api/guards/${t.dataset.guard}`);
    renderState();
    if (!$("jenkinsfile").hidden) $("jenkinsfile").textContent = await api("/api/jenkinsfile");
  } else if (t.dataset.postmortem) {
    $("postmortem").textContent = await api(`/api/postmortem/${t.dataset.postmortem}`);
    $("postmortem").hidden = false;
    $("postmortem").scrollIntoView({ block: "nearest" });
  } else if (t.dataset.build) {
    await post(`/api/builds/${t.dataset.build}/send`, { site: t.dataset.site });
    await refresh();
  }
});

$("showjf").onclick = async () => {
  $("jenkinsfile").textContent = await api("/api/jenkinsfile");
  $("jenkinsfile").hidden = false;
};

$("reset").onclick = async () => {
  await post("/api/reset");
  location.reload();
};

async function start() {
  await refresh();
  const option = (value, text) => `<option value="${esc(value)}">${esc(text)}</option>`;
  $("title").innerHTML = Object.keys(data.titles).map((t) => option(t, t)).join("");
  $("fault").innerHTML = option("", "Nothing, a clean change")
    + Object.entries(data.faults).map(([k, f]) => option(k, f.name)).join("");
  $("agents").innerHTML = [2, 3, 4, 5, 6, 8, 10].map((n) => option(n, n)).join("");
  $("macs").innerHTML = [1, 2].map((n) => option(n, n)).join("");
  $("agents").value = 4;
  renderPlatforms();
  $("title").onchange = renderPlatforms;
  for (const id of ["agents", "macs", "cache", "incremental"]) $(id).onchange = renderPlan;
  await renderPlan();
}

start();
