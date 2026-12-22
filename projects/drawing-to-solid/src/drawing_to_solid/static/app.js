const $ = (s) => document.querySelector(s);
let samples = [], result = null, image = new Image(), yaw = -0.5, pitch = 0.9;

async function call(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const d = body.detail;
    throw new Error(Array.isArray(d) ? d[0].msg.replace("Value error, ", "") : d || "Request failed.");
  }
  return res;
}
const post = (path, data) =>
  call(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data ?? {}) });

function say(text, bad = false) {
  $("#message").textContent = text;
  $("#message").className = bad ? "fail" : "";
}

async function guard(button, work) {
  button.disabled = true;
  try { await work(); } catch (e) { say(e.message, true); } finally { button.disabled = false; }
}

function showImage(src) {
  image = new Image();
  image.onload = drawPlan;
  image.src = src;
}

function drawPlan() {
  const c = $("#drawing").getContext("2d");
  c.clearRect(0, 0, 360, 260);
  c.drawImage(image, 0, 0);
  if (!result) return;
  const { x0, x1, y1 } = result.frame, scale = result.part.width / (x1 - x0);
  c.strokeStyle = "#e8710a";
  c.fillStyle = "#c25c00";
  c.lineWidth = 2;
  c.font = "bold 11px system-ui";
  result.part.holes.forEach((h, i) => {
    const x = x0 + h.x / scale, y = y1 - h.y / scale, r = h.diameter / 2 / scale;
    c.beginPath();
    c.arc(x, y, r, 0, 2 * Math.PI);
    c.stroke();
    c.fillText(i + 1, x + r + 1, y - r);
  });
}

function drawSolid() {
  const c = $("#view").getContext("2d");
  c.clearRect(0, 0, 360, 260);
  if (!result) return;
  const p = result.part, scale = 290 / Math.hypot(p.width, p.height);
  const project = (x, y, z) => {
    x -= p.width / 2; y -= p.height / 2; z -= p.thickness / 2;
    const rx = x * Math.cos(yaw) - y * Math.sin(yaw), ry = x * Math.sin(yaw) + y * Math.cos(yaw);
    return [180 + rx * scale, 130 - (ry * Math.cos(pitch) + z * Math.sin(pitch)) * scale];
  };
  const path = (points) => {
    points.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
    c.closePath();
  };
  const paint = (colour, points) => {
    c.beginPath();
    path(points);
    c.fillStyle = colour;
    c.fill();
    c.strokeStyle = "#24425c";
    c.lineWidth = 0.8;
    c.stroke();
  };
  const corners = [[0, 0], [p.width, 0], [p.width, p.height], [0, p.height]];
  const normals = [[0, -1], [1, 0], [0, 1], [-1, 0]];
  corners.forEach(([x, y], i) => {
    const [nx, ny] = normals[i], facing = nx * Math.sin(yaw) + ny * Math.cos(yaw);
    if (facing >= 0) return;
    const [u, v] = corners[(i + 1) % 4];
    paint(i % 2 ? "#3f6284" : "#4d759b",
      [project(x, y, 0), project(u, v, 0), project(u, v, p.thickness), project(x, y, p.thickness)]);
  });
  const ring = (h, z) => Array.from({ length: 40 }, (_, k) => {
    const a = (k / 40) * 2 * Math.PI;
    return project(h.x + (h.diameter / 2) * Math.cos(a), h.y + (h.diameter / 2) * Math.sin(a), z);
  });
  c.beginPath();
  path(corners.map(([x, y]) => project(x, y, p.thickness)));
  p.holes.forEach((h) => path(ring(h, p.thickness)));
  c.fillStyle = "#7ea6c9";
  c.fill("evenodd");
  c.strokeStyle = "#24425c";
  c.stroke();
  p.holes.forEach((h) => {
    c.save();
    c.beginPath();
    path(ring(h, p.thickness));
    c.clip();
    paint("#2f4a63", ring(h, p.thickness));
    paint("#ffffff", ring(h, 0));
    c.restore();
  });
}

function row(h, i) {
  const tr = document.createElement("tr");
  const conf = result.confidence?.[i];
  const check = conf ? `${Math.round(conf.ink_on_circle * 100)}%` : "entered by hand";
  tr.innerHTML = `<td>Hole ${i + 1}</td>` +
    ["x", "y", "diameter"].map((k) =>
      `<td><input type="number" step="0.1" data-k="${k}" aria-label="Hole ${i + 1} ${k}" value="${h[k].toFixed(2)}"></td>`).join("") +
    `<td>${check}</td><td><button aria-label="Remove hole ${i + 1}">Remove</button></td>`;
  tr.querySelector("button").onclick = () => { tr.remove(); say("Press Apply changes to rebuild."); };
  return tr;
}

function readPart() {
  const holes = [...document.querySelectorAll("#features tbody tr")].map((tr) =>
    Object.fromEntries([...tr.querySelectorAll("input")].map((i) => [i.dataset.k, Number(i.value)])));
  const { width, height, thickness } = result.part;
  return { width, height, thickness, holes };
}

function render() {
  $("#features tbody").replaceChildren(...result.part.holes.map(row));
  const p = result.part;
  $("#stats").textContent = `${p.width.toFixed(0)} x ${p.height.toFixed(0)} x ${p.thickness} mm, ` +
    `${p.holes.length} holes, ${result.volume_cm3.toFixed(1)} cm³. Drag to rotate.`;
  $("#warnings").replaceChildren(...result.warnings.map((w) => Object.assign(document.createElement("li"), { textContent: w })));
  drawPlan();
  drawSolid();
}

const chosen = () => samples.find((s) => s.id === $("#sample").value);

function clearModel() {
  result = null;
  $("#features tbody").replaceChildren();
  $("#warnings").replaceChildren();
  $("#stats").textContent = "Drag to rotate.";
  drawSolid();
}

$("#sample").onchange = () => { clearModel(); showImage(chosen().image); say(""); };

$("#build").onclick = (e) => guard(e.target, async () => {
  say("Reading the drawing...");
  showImage(chosen().image);
  result = await (await post("/api/build", { sample: chosen().id })).json();
  render();
  say(`Model ${result.model_version} found ${result.part.holes.length} holes.`);
});

$("#file").onchange = (e) => guard(e.target, async () => {
  const file = e.target.files[0];
  if (!file) return;
  clearModel();
  say("Reading your drawing...");
  const q = new URLSearchParams({ width_mm: $("#uw").value, thickness_mm: $("#ut").value });
  result = await (await call(`/api/upload?${q}`, { method: "POST", body: file })).json();
  showImage(result.image);
  render();
  say(`Model ${result.model_version} found ${result.part.holes.length} holes in your drawing.`);
  e.target.value = "";
});

$("#add").onclick = () => {
  if (!result) return say("Build a model first.", true);
  const hole = { x: result.part.width / 2, y: result.part.height / 2, diameter: 8 };
  const n = document.querySelectorAll("#features tbody tr").length;
  const conf = result.confidence;
  result.confidence = null;
  $("#features tbody").append(row(hole, n));
  result.confidence = conf;
  say("Set the position and size, then press Apply changes.");
};

$("#apply").onclick = (e) => guard(e.target, async () => {
  if (!result) throw new Error("Build a model first.");
  const next = await (await post("/api/model", readPart())).json();
  result = { ...result, ...next, confidence: null };
  render();
  say("Model rebuilt from your edits.");
});

for (const kind of ["scad", "stl"]) {
  $(`#${kind}`).onclick = (e) => guard(e.target, async () => {
    if (!result) throw new Error("Build a model first.");
    const blob = await (await post(`/api/export/${kind}`, readPart())).blob();
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `part.${kind}` });
    a.click();
    URL.revokeObjectURL(a.href);
    say(`Downloaded part.${kind}.`);
  });
}

function showReleases(state) {
  $("#active").textContent = `Serving model ${state.active}`;
  $("#rollback").disabled = !state.can_rollback;
  $("#versions").replaceChildren(...state.versions.map((v) => {
    const div = document.createElement("div");
    div.className = "version";
    div.innerHTML = `<strong>${v.id}</strong><span>${v.note}${v.id === state.active ? " (serving)" : ""}</span>` +
      `<button>Run release check on ${v.id}</button><button>Promote ${v.id}</button>`;
    const [check, promote] = div.querySelectorAll("button");
    check.onclick = () => guard(check, async () => {
      say(`Checking ${v.id} on 50 held-out drawings...`);
      const report = await (await post(`/api/releases/${v.id}/check`)).json();
      showReport(report);
      showReleases(await (await call("/api/releases")).json());
      say(`${v.id} ${report.passed ? "passed" : "failed"} the release check.`, !report.passed);
    });
    promote.onclick = () => guard(promote, async () => {
      showReleases(await (await post(`/api/releases/${v.id}/promote`)).json());
      say(`${v.id} is now serving. Press Build 3D model again.`);
    });
    return div;
  }));
}

function showReport(r) {
  const pct = (v) => `${(v * 100).toFixed(1)}%`;
  $("#report").innerHTML = `<thead><tr><th>${r.version} on</th><th>Holes found</th><th>Reports that are real</th>` +
    `<th>Diameter error</th><th>Drawings fully right</th><th>Result</th></tr></thead><tbody>` +
    r.slices.map((s) => `<tr><td>${s.slice}</td><td>${pct(s.recall)}</td><td>${pct(s.precision)}</td>` +
      `<td>${s.diameter_error_px.toFixed(2)} px</td><td>${s.fully_correct} of ${s.drawings}</td>` +
      `<td class="${s.passed ? "pass" : "fail"}">${s.passed ? "Pass" : "Fail"}</td></tr>`).join("") + "</tbody>";
}

$("#rollback").onclick = (e) => guard(e.target, async () => {
  showReleases(await (await post("/api/releases/rollback")).json());
  say("Rolled back. Press Build 3D model again.");
});

$("#reset").onclick = (e) => guard(e.target, async () => {
  const state = await (await post("/api/reset")).json();
  clearModel();
  $("#report").replaceChildren();
  showImage(chosen().image);
  showReleases(state);
  say("Demo reset.");
});

const view = $("#view");
let last = null;
view.onpointerdown = (e) => { last = [e.clientX, e.clientY]; view.setPointerCapture(e.pointerId); };
view.onpointerup = view.onpointercancel = () => { last = null; };
view.onpointermove = (e) => {
  if (!last) return;
  yaw += (e.clientX - last[0]) * 0.01;
  pitch = Math.min(1.55, Math.max(0, pitch - (e.clientY - last[1]) * 0.01));
  last = [e.clientX, e.clientY];
  drawSolid();
};

(async () => {
  samples = await (await call("/api/samples")).json();
  $("#sample").replaceChildren(...samples.map((s) => new Option(s.name, s.id)));
  $("#sample").value = "scanned-cover";
  showImage(chosen().image);
  showReleases(await (await call("/api/releases")).json());
})().catch((e) => say(e.message, true));
