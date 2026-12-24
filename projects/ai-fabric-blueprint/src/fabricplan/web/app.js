const $ = (s) => document.querySelector(s);
const form = $("#spec");
let query = "";

async function get(path, options) {
  const res = await fetch(path, options);
  const body = await res.text();
  let data = body;
  try { data = JSON.parse(body); } catch { /* plain text */ }
  if (!res.ok) throw new Error(data.detail || `request failed (${res.status})`);
  return data;
}

function table(el, heads, rows, chosen = () => false) {
  el.replaceChildren();
  const head = el.insertRow();
  heads.forEach((h) => head.appendChild(Object.assign(document.createElement("th"), { textContent: h })));
  rows.forEach((r) => {
    const tr = el.insertRow();
    if (chosen(r)) tr.className = "chosen";
    r.cells.forEach((c) => { tr.insertCell().textContent = c; });
  });
}

async function guard(work) {
  $("#error").textContent = "";
  try { await work(); } catch (e) { $("#error").textContent = e.message; }
}

async function design() {
  query = new URLSearchParams(new FormData(form)).toString();
  const [d, b] = await Promise.all([get(`/api/design?${query}`), get(`/api/blueprint?${query}`)]);
  const s = d.summary;
  $("#cards").replaceChildren(...[
    [s.gpus_built.toLocaleString(), `GPUs on ${s.servers} servers`],
    [s.switches, `backend switches: ${s.leaves} leaf, ${s.spines} spine, ${s.cores} core`],
    [`${s.tiers} tiers`, `${s.pods} pod(s), worst path ${s.worst_hops} switches`],
    [`${s.true_oversub}:1`, `${s.leaf_down} ports down, ${s.leaf_up} up on each leaf`],
    [`${s.gbps_across_spine}G`, "per GPU across the spine"],
  ].map(([big, small]) => {
    const div = document.createElement("div");
    div.className = "card";
    div.append(Object.assign(document.createElement("b"), { textContent: big }),
      Object.assign(document.createElement("span"), { textContent: small }));
    return div;
  }));
  $("#reasons").replaceChildren(...d.reasons.map((t) => Object.assign(document.createElement("li"), { textContent: t })));
  table($("#compare"), ["Topology", "Oversubscription", "Switches", "Tiers", "Switch-to-switch links", "G per GPU across spine", "GPUs per unit"],
    d.compare.map((r) => ({ chosen: r.chosen, cells: [r.design === "rail" ? "Rail-optimized" : "Fat-tree", `${r.oversub}:1`, r.switches, r.tiers, r.fabric_links, r.gbps_across_spine, r.unit_gpus] })), (r) => r.chosen);
  table($("#growth"), ["GPUs", "Tiers", "Pods", "Leaves", "Spines", "Core", "Switches"],
    d.growth.map((r) => ({ chosen: r.chosen, cells: [r.gpus_built, r.tiers, r.pods, r.leaves, r.spines, r.cores, r.switches] })), (r) => r.chosen);
  table($("#bom"), ["Fabric", "Part", "Quantity", "Spares"],
    b.bom.map((r) => ({ cells: [r.fabric, r.part, r.quantity.toLocaleString(), r.spares] })));
  for (const [id, rows] of [["#addr-back", b.addressing.backend], ["#addr-front", b.addressing.frontend]])
    table($(id), ["Item", "Plan"], rows.map((r) => ({ cells: [r.item, r.value] })));
  for (const sel of [$("#device"), $("#walk-device")])
    sel.replaceChildren(...b.devices.map((n) => new Option(n)));
  $("#dl-map").href = `/api/export/portmap?${query}`;
  $("#dl-inv").href = `/api/export/inventory?${query}`;
  $("#walk").value = "";
  $("#verdict").textContent = "";
  $("#findings").replaceChildren();
  await ports();
}

async function ports() {
  $("#config").hidden = true;
  const rows = await get(`/api/ports?${query}&device=${encodeURIComponent($("#device").value)}`);
  table($("#ports"), ["Port", "Neighbour", "Neighbour port", "Gb/s", "Media"],
    rows.map((r) => ({ cells: [r.port, r.neighbor, r.neighbor_port, r.speed, r.media] })));
}

form.addEventListener("submit", (e) => { e.preventDefault(); guard(design); });
$("#device").addEventListener("change", () => guard(ports));
$("#show-config").addEventListener("click", () => guard(async () => {
  const text = await get(`/api/config?${query}&device=${encodeURIComponent($("#device").value)}`);
  $("#config").textContent = text;
  $("#config").hidden = false;
}));
$("#load-sample").addEventListener("click", () => guard(async () => {
  $("#walk").value = await get(`/api/bringup/sample?${query}&device=${encodeURIComponent($("#walk-device").value)}`);
  $("#verdict").textContent = "";
  $("#findings").replaceChildren();
}));
$("#run-check").addEventListener("click", () => guard(async () => {
  const r = await get(`/api/bringup/check?${query}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ device: $("#walk-device").value, text: $("#walk").value, min_rx: Number($("#min-rx").value) }),
  });
  $("#verdict").className = r.passed ? "good" : "bad";
  $("#verdict").textContent = `${r.passed ? "PASS" : "HOLD"}: ${r.clean} of ${r.expected} ports match the plan, ${r.findings.length} finding(s).`
    + (r.unreadable.length ? ` Could not read ${r.unreadable.join("; ")}` : "");
  table($("#findings"), ["Port", "Finding", "What was seen", "What to do"],
    r.findings.map((f) => ({ cells: [f.port, f.kind, f.detail, f.action] })));
}));
document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll("section").forEach((s) => { s.hidden = s.id !== b.dataset.tab; });
}));

guard(async () => {
  const list = await get("/api/platforms");
  form.platform.replaceChildren(...list.map((p) => new Option(p.label, p.key)));
  form.platform.value = "roce-400";
  await design();
});
