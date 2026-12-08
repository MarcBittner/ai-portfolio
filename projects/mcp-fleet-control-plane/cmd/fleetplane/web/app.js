const $ = (id) => document.getElementById(id);
const colors = ["#2563eb", "#c2410c", "#7c3aed", "#0f766e", "#be185d", "#4d7c0f"];
let scen = null, applied = [], pending = null, scenarios = [];

async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  return { ok: r.ok, data: await r.json() };
}
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function init() {
  scenarios = await (await fetch("/api/scenarios")).json();
  $("scen").innerHTML = scenarios.map((s) => `<button class="scen" data-id="${s.ID}">${esc(s.Name)}<span class="cls">${s.Class}</span></button>`).join("");
  document.querySelectorAll(".scen").forEach((b) => b.onclick = () => pick(b.dataset.id));
  document.querySelectorAll("nav button").forEach((b) => b.onclick = () => tab(b.dataset.tab));
  $("ask").onclick = () => ask("model");
  $("rules").onclick = () => ask("rules");
  document.querySelectorAll("[data-bad]").forEach((b) => b.onclick = () => ask("bad:" + b.dataset.bad));
  $("reset").onclick = () => scen && pick(scen);
  pick("zone-outage-c");
}

function tab(t) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.tab === t));
  ["cluster", "eval", "export"].forEach((n) => $(n).hidden = n !== t);
  if (t === "eval") loadEval();
  if (t === "export") loadExport();
}

async function pick(id) {
  scen = id; applied = []; pending = null;
  document.querySelectorAll(".scen").forEach((b) => b.classList.toggle("sel", b.dataset.id === id));
  $("prop").innerHTML = "";
  $("audit").innerHTML = '<li class="small">nothing applied yet</li>';
  await refresh();
}

async function refresh() {
  const { ok, data } = await post("/api/state", { scenario: scen, applied });
  if (!ok) { $("health").innerHTML = `<span class="bad">${esc(data.error)}</span>`; return; }
  $("log").innerHTML = `<strong>${esc(data.scenario)}</strong><ul>${data.log.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>`;
  const v = data.violations;
  $("health").innerHTML = v.length
    ? `<span class="bad"><b>${v.length} problem${v.length > 1 ? "s" : ""}</b></span><ul>${v.map((x) => `<li>${esc(x.kind)}: ${esc(x.detail)}</li>`).join("")}</ul>`
    : `<span class="good"><b>All instances placed, no problems.</b></span>` +
      (data.fragile.length ? ` <span class="warn">Losing one of ${esc(data.fragile.join(", "))} would strand an instance.</span>` : ` <span class="good">Survives the loss of any single node.</span>`);
  const dedicated = new Set(data.workloads.filter((w) => w.dedicated).map((w) => w.tenant + "/" + w.name));
  const tenants = [...new Set(data.workloads.map((w) => w.tenant))];
  const zones = {};
  data.nodes.forEach((n) => (zones[n.zone] = zones[n.zone] || []).push(n));
  $("zones").innerHTML = Object.keys(zones).sort().map((z) => `<div class="zone"><h3>${z}</h3>${zones[z].map((n) => {
    const cls = !n.up ? "down" : n.cordoned ? "cord" : "";
    const tag = !n.up ? " DOWN" : n.cordoned ? " cordoned" : "";
    const chips = n.instances.map((k) => {
      const w = k.slice(0, k.lastIndexOf("#"));
      return `<span class="chip ${dedicated.has(w) ? "dedicated" : ""}" style="background:${colors[tenants.indexOf(w.split("/")[0]) % colors.length]}" title="${esc(k)}">${esc(w.replace("-mcp", ""))}#${k.slice(k.lastIndexOf("#") + 1)}</span>`;
    }).join("");
    return `<div class="node ${cls}"><div class="h"><span>${n.id}${tag}</span><span class="small">${n.used_cpu}/${n.cpu}m</span></div><div class="bar"><i style="width:${Math.min(100, n.used_cpu * 100 / n.cpu)}%"></i></div>${chips}</div>`;
  }).join("")}</div>`).join("");
  $("zones").insertAdjacentHTML("beforeend", `<div class="small" style="grid-column:1/-1">Colours are tenants (${tenants.map((t, i) => `<span class="chip" style="background:${colors[i % colors.length]}">${t}</span>`).join("")}); an outlined chip is a dedicated-hosting tenant.${data.unplaced.length ? ` <b class="bad">Unplaced: ${data.unplaced.map(esc).join(", ")}</b>` : ""}</div>`);
}

async function ask(mode) {
  $("busy").hidden = mode !== "model"; $("ask").disabled = true;
  const { ok, data } = await post("/api/propose", { scenario: scen, applied, mode });
  $("busy").hidden = true; $("ask").disabled = false;
  if (!ok) { $("prop").innerHTML = `<p class="bad">${esc(data.error)}</p>`; return; }
  pending = data;
  const v = data.verdict, m = data.model;
  const moved = v.diff.moved.length + v.diff.started + v.diff.stopped;
  $("prop").innerHTML = `<div class="act">${esc(data.action)}</div>
    <span class="badge ${data.source}">${data.source === "model" ? "model" : data.source === "rules" ? "rule planner" : "injected"}</span>
    ${m ? `<span class="badge">${esc(m.tier)}${m.tier !== "free" && m.label ? ": " + esc(m.label) : ""}</span>` : ""}
    <p class="small">${esc(data.note)}</p>
    ${m ? `<p class="small">Model said: <code>${esc(m.text.slice(0, 120))}</code></p>` : ""}
    <p class="${v.ok ? "good" : "bad"}"><b>${v.ok ? "Checker: accepted" : "Checker: refused"}</b><br>${esc(v.reason)}</p>
    ${v.ok ? `<p class="small">Problems ${v.before.length} → ${v.after.length}. Instances touched: ${moved}${v.diff.moved.length ? ` (${v.diff.moved.slice(0, 4).map((x) => esc(x.instance.replace("-mcp", "")) + " " + x.from + "→" + x.to).join(", ")}${v.diff.moved.length > 4 ? ", ..." : ""})` : ""}.</p><button class="ok" id="approve">Approve and apply</button>` : ""}`;
  if (v.ok) $("approve").onclick = approve;
}

async function approve() {
  applied.push(pending.action);
  $("audit").innerHTML = applied.map((a, i) => `<li><code>${esc(a)}</code> approved</li>`).join("");
  $("prop").innerHTML = "";
  await refresh();
}

async function loadEval() {
  const r = await (await fetch("/api/eval")).json();
  $("evaltext").textContent = r.text;
}

async function loadExport() {
  const { data } = await post("/api/export", { scenario: scen, applied });
  $("nomad").textContent = data.nomad; $("tf").textContent = data.terraform;
}
init();
