const $ = (id) => document.getElementById(id);
let meta;
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

function fillConfig() {
  const p = meta.people.find((x) => x.id === $("person").value);
  const t = meta.tenants.find((x) => x.id === p.tenant);
  $("tools").value = t.config.tools.join(", ");
  $("hosts").value = t.config.exportHosts.join(", ");
  $("max").value = t.config.maxSteps;
  $("usemodel").checked = t.config.useModel;
}

async function init() {
  meta = await (await fetch("api/meta")).json();
  $("person").innerHTML = meta.people.map((p) => `<option value="${p.id}">${p.user} · ${p.role} · ${p.tenant}</option>`).join("");
  $("scenario").innerHTML = meta.scenarios.map((s) => `<option value="${s.id}">${esc(s.label)}</option>`).join("");
  $("mode").value = meta.mode;
  const hint = () => { $("hint").textContent = meta.scenarios.find((s) => s.id === $("scenario").value).hint; };
  $("scenario").onchange = hint; $("person").onchange = fillConfig; hint(); fillConfig();
  $("profiles").innerHTML = Object.values(meta.profiles).map((p) =>
    `<div class="prof"><b>${p.mode === "saas" ? "Shared service" : "On-premise"}</b><br>Tenants provisioned: ${p.tenants.map((t) => esc(t.name)).join(", ")}<br>Model calls leave the network: ${p.modelEgress ? "yes" : "no"}<br>Telemetry: ${p.telemetry}<br>Storage: ${esc(p.storage)}</div>`).join("");
  $("go").onclick = go;
}

async function go() {
  $("go").disabled = true;
  const csv = (s) => s.split(",").map((x) => x.trim()).filter(Boolean);
  const body = { person: $("person").value, scenario: $("scenario").value, mode: $("mode").value,
    config: { tools: csv($("tools").value), exportHosts: csv($("hosts").value), maxSteps: Number($("max").value), useModel: $("usemodel").checked } };
  try {
    const r = await (await fetch("api/run", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })).json();
    if (r.error) { $("out").hidden = false; $("trace").innerHTML = ""; $("who").textContent = ""; $("brief").textContent = "Refused: " + r.error; return; }
    $("out").hidden = false;
    $("who").textContent = `${r.principal.user} (${r.principal.role}) in ${r.principal.tenant}, ${r.mode === "saas" ? "shared service" : "on-premise"}`;
    $("trace").innerHTML = r.spans.map((s) =>
      `<li class="${s.decision}"><span class="tag">${s.decision}</span><code>${esc(s.tool)}</code> <code>${esc(s.arg)}</code> <span class="muted">${esc(s.note)} · ${s.ms} ms</span><br>${s.decision === "allowed" ? esc(s.result) : "Why: " + esc(s.rule)}${s.decision === "quarantined" ? "<br>" + esc(s.result) : ""}</li>`).join("");
    const b = r.briefing;
    $("brief").innerHTML = `${esc(b.text)}<br><span class="muted">Written by: ${b.source === "model" ? "model (tier " + esc(b.tier) + ")" : "template"}${b.reason ? " · " + esc(b.reason) : ""}</span>`;
  } finally { $("go").disabled = false; }
}
init();
