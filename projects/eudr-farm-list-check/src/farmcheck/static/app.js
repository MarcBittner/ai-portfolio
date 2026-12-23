const $ = id => document.getElementById(id);
const NAMES = { ready: "Ready", needs_fix: "Needs fixing", flagged: "Forest loss flag" };
let report = null, open = null;

function el(tag, attrs = {}, ...kids) {
  const node = tag === "svg" || tag === "path"
    ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...kids);
  return node;
}

async function call(url, options) {
  $("message").textContent = "";
  const res = await fetch(url, options);
  const body = await res.json().catch(() => ({ error: "The server did not answer. Try again in a moment." }));
  if (!res.ok) { $("message").textContent = body.error || "That did not work."; throw new Error(body.error); }
  return body;
}

const q = () => "?rules=" + $("rules").value;

function show(data) {
  report = data;
  $("listname").textContent = data.name;
  $("export").href = `/api/lists/${data.id}/export.csv${q()}`;
  $("counts").replaceChildren(...Object.entries(NAMES).map(([k, label]) =>
    el("div", { class: "count " + k }, el("b", {}, String(data.counts[k])), label)));
  $("farms").replaceChildren(...data.farms.map(f => {
    const bad = f.checks.filter(c => c.status === "fix" || c.status === "flag");
    const why = bad.length ? bad.map(c => c.label + ": " + c.detail).join(". ") : "";
    const fixed = f.transforms.length ? "Fixed on intake: " + f.transforms.join(", ") : "";
    const result = el("td", { class: "tag " + f.verdict }, NAMES[f.verdict]);
    if (f.verdict !== f.current_verdict) result.append(el("span", { class: "changed" }, "was " + NAMES[f.current_verdict]));
    const button = el("button", { "aria-label": "Trace " + f.farmer_ref }, "Trace");
    button.onclick = () => trace(f.row_no);
    return el("tr", { "data-row": f.row_no }, el("td", {}, f.farmer_ref), result,
      el("td", {}, why, why && fixed ? el("br") : "", el("span", { class: "hint" }, fixed)), el("td", {}, button));
  }));
}

function drawing(farm) {
  if (!farm.shape) return el("p", { class: "hint" }, "No shape to draw: the row has no usable coordinates.");
  const items = [
    ...farm.neighbours.map(n => [n.shape, "none", "#8a978e"]),
    [farm.shape, "rgba(31,122,69,.3)", "#1f7a45"],
    ...farm.detections.map(d => [d.shape, d.after_cutoff ? "rgba(179,38,30,.5)" : "rgba(120,120,120,.35)",
      d.after_cutoff ? "#b3261e" : "#666"]),
  ];
  const rings = g => g.type === "Polygon" ? g.coordinates : g.coordinates.flat();
  const own = rings(farm.shape).flat();
  const xs = own.map(p => p[0]), ys = own.map(p => p[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
  const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) * 2.4 || 0.005;
  const s = Math.min(400 / span, 300 / span);
  const at = p => ((p[0] - cx) * s + 200).toFixed(1) + " " + ((cy - p[1]) * s + 150).toFixed(1);
  return el("svg", { viewBox: "0 0 400 300", role: "img", "aria-label": "Farm plot and nearby forest loss" },
    ...items.map(([g, fill, stroke]) => el("path", {
      d: rings(g).map(r => "M" + r.map(at).join("L") + "Z").join(""), fill, stroke, "stroke-width": "2" })));
}

async function trace(row) {
  open = row;
  const farm = await call(`/api/lists/${report.id}/farms/${row}${q()}`);
  for (const tr of $("farms").children) tr.classList.toggle("selected", tr.dataset.row === String(row));
  const checks = el("table", {}, el("tbody", {}, ...farm.checks.map(c => el("tr", {},
    el("td", { class: "tag " + c.status }, c.status.toUpperCase()), el("td", {}, c.label), el("td", {}, c.detail)))));
  $("trace").replaceChildren(
    el("h2", {}, `Trace ${farm.farmer_ref}: `, el("span", { class: farm.verdict }, NAMES[farm.verdict])),
    drawing(farm),
    el("p", { class: "hint" }, (farm.kind === "POINT" ? "Green: circle of the declared area around the point. " : "Green: supplied polygon. ")
      + "Red: forest loss after the cut-off. Grey: older loss. Outlines: neighbouring farms."),
    el("div", { class: "scroll" }, checks),
    el("h2", {}, "What arrived"),
    el("pre", {}, JSON.stringify(farm.raw, null, 1)),
    el("p", {}, farm.transforms.length ? "Changed on intake: " + farm.transforms.join(", ") + "." : "Nothing was changed on intake."));
}

async function loadSample() { open = null; show(await call("/api/lists/sample" + q())); }

$("sample").onclick = async () => { await loadSample(); if (report) await trace(3); };
$("rules").onchange = async () => {
  show(await call(`/api/lists/${report.id}${q()}`));
  if (open) await trace(open);
};
$("check").onclick = async () => {
  const data = await call("/api/lists" + q(), { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ csv: $("csv").value }) });
  open = null; show(data);
};
$("plan").onclick = async () => {
  $("planout").textContent = "Running both queries...";
  const p = await call(`/api/lists/${report.id}/plan`);
  const line = (label, r) => el("tr", {}, el("td", {}, label), el("td", {}, r.scan || "n/a"),
    el("td", {}, r.ms + " ms"), el("td", {}, String(r.buffers)));
  $("planout").replaceChildren(
    el("p", {}, `Farms in this list joined to ${p.detections.toLocaleString("en-US")} forest loss detections.`),
    el("table", {}, el("thead", {}, el("tr", {}, ...["Run", "Scan on detections", "Time", "Pages read"].map(h => el("th", {}, h)))),
      el("tbody", {}, line("With the spatial index", p.with_index), line("Index switched off", p.without_index))));
};

(async () => {
  $("csv").value = await (await fetch("/api/sample.csv")).text();
  await loadSample();
})();
