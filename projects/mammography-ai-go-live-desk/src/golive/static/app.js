const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const badge = (ok, yes, no) => `<span class="badge ${ok ? "go" : "nogo"}">${ok ? yes : no}</span>`;
let portfolio, selected;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? undefined :
    { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error((await res.json()).detail);
  return res.json();
}

const table = (head, rows) => `<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody>`;
const engineer = (id) => portfolio.team.find((e) => e.id === id).name;

async function load() {
  portfolio = await api("/api/portfolio");
  const open = portfolio.sites.filter((s) => s.stage !== "Live");
  $("#totals").innerHTML = [
    [open.length, "implementations in progress"],
    [open.filter((s) => s.verdict === "No-go").length, "blocked from go-live"],
    [open.filter((s) => s.verdict === "Go").length, "cleared to go live"],
    [portfolio.team.filter((e) => e.over).length, "engineers over capacity"],
  ].map(([n, label]) => `<div><b>${n}</b>${label}</div>`).join("");
  $("#sites").innerHTML = table(["Site", "Delivery", "Stage", "Go-live", "Engineer", "Verdict", "Open checks"],
    portfolio.sites.map((s) => `<tr class="${s.id === selected ? "selected" : ""}">
      <td><button class="link" data-site="${s.id}">${esc(s.name)}</button></td><td>${s.region} ${s.model}</td>
      <td>${s.stage}</td><td>${s.go_live}</td><td>${engineer(s.engineer)}</td>
      <td>${badge(s.verdict === "Go", "Go", "No-go")}</td><td>${s.blockers}</td></tr>`));
  $("#team").innerHTML = table(["Engineer", "Based in", "Sites", "Hours committed", "Capacity"],
    portfolio.team.map((e) => `<tr><td>${e.name}</td><td>${e.base}</td><td>${e.sites}</td><td>${e.load} of ${e.hours}</td>
      <td>${badge(!e.over, "Has room", "Over")}</td></tr>`));
  $("#recurring").innerHTML = table(["Failing check", "Sites", "Playbook step"],
    portfolio.recurring.map((r) => `<tr><td>${r.title}</td><td>${r.sites.map(esc).join(", ")}</td><td>${r.playbook}</td></tr>`));
}

function show(d) {
  const el = $("#detail");
  el.hidden = false;
  el.innerHTML = `
    <div class="row"><h2 style="margin:0">${esc(d.name)}</h2>${badge(d.verdict === "Go", "Go", "No-go")}
      <label>Assigned engineer <select id="assign">${portfolio.team.map((e) =>
        `<option value="${e.id}" ${e.id === d.engineer ? "selected" : ""}>${e.name} (${e.load} of ${e.hours} h)</option>`).join("")}</select></label></div>
    <h3>Go-live checks</h3>
    <div class="scroll"><table>${table(["Check", "Result", "What is wrong", "Playbook step"], d.checks.map((c) =>
      `<tr><td>${c.title}</td><td>${badge(c.ok, "Pass", "Fail")}</td><td>${esc(c.detail)}</td>
       <td>${c.ok ? "" : `${c.fix}<br><button data-fix="${c.key}">Apply fix and rerun</button>`}</td></tr>`))}</table></div>
    ${d.cloud_plan ? `<h3>Move to cloud-first: ${d.cloud_plan.ready ? "ready to schedule" : "not ready"}</h3>
      <div class="scroll"><table>${table(["Requirement", "Status", "Detail"], d.cloud_plan.steps.map((s) =>
        `<tr><td>${s.step}</td><td>${badge(s.ready, "Ready", "Blocked")}</td><td>${esc(s.note)}</td></tr>`))}</table></div>` : ""}
    <h3>Gateway log</h3>
    <textarea id="log" rows="6" aria-label="Gateway log">${esc(d.log)}</textarea>
    <div class="row"><button class="primary" id="diagnose">Diagnose log</button></div>
    <div id="findings"></div>
    <h3>Test order received (HL7)</h3>
    <pre>${esc(d.order)}</pre>
    <h3>Update for the site's IT contact</h3>
    <button class="primary" id="draft">Draft customer update</button>
    <div id="update"></div>`;
}

async function open(id) {
  selected = id;
  const detail = await api(`/api/sites/${id}`);
  await load();
  show(detail);
}

document.addEventListener("click", async (ev) => {
  const t = ev.target.closest("button");
  if (!t) return;
  if (t.dataset.site) {
    await open(t.dataset.site);
    $("#detail").scrollIntoView({ behavior: "smooth" });
  } else if (t.dataset.fix) {
    await api(`/api/sites/${selected}/fix`, { key: t.dataset.fix });
    await open(selected);
  } else if (t.id === "diagnose") {
    const { findings } = await api("/api/diagnose", { text: $("#log").value });
    $("#findings").innerHTML = findings.length ? findings.map((f) => `<h3>${f.area}</h3><div>${f.cause}</div>
      <pre>${f.evidence.map((e) => `line ${e.line}: ${esc(e.text)}`).join("\n")}</pre><div><b>Next step:</b> ${f.fix}</div>`).join("")
      : "<p>No known failure signature in this log.</p>";
  } else if (t.id === "draft") {
    t.disabled = true;
    $("#update").innerHTML = "<p class=muted>Drafting. Nothing is sent.</p>";
    const u = await api(`/api/sites/${selected}/update`, {});
    $("#update").innerHTML = `<pre>${esc(u.text)}</pre><div class="muted">Written by: ${esc(u.source)}. ${esc(u.checked)}. Nothing is sent.</div>`;
    t.disabled = false;
  } else if (t.id === "reset") {
    await api("/api/reset", {});
    selected = undefined;
    $("#detail").hidden = true;
    await load();
  }
});

document.addEventListener("change", async (ev) => {
  if (ev.target.id !== "assign") return;
  await api(`/api/sites/${selected}/assign`, { engineer: ev.target.value });
  await open(selected);
});

load();
