"use strict";
const $ = id => document.getElementById(id);
const FIRST = () => ({ version: "A", scan: "clean", height: 26, moves: {}, typed: {} });
let wanted = FIRST(), answer = null, shownAs = null, turn = -0.55, tilt = 0.95, busy = false;
const COLOR = { "duct": "#2f7fc1", "drain pipe": "#8a5a2b", "conduit": "#d98e04" };
const HEIGHTS = [22, 24, 26, 28, 30, 32, 34];
const OFFSETS = [-96, -72, -48, -24, 0, 24, 48, 72, 96];

const el = (tag, text, props) => Object.assign(document.createElement(tag), text == null ? {} : { textContent: text }, props);
const option = (value, text) => el("option", text, { value });
const moveWords = (offset, northSouth = true) => offset === 0 ? "As drawn"
  : `${Math.abs(offset)} in ${northSouth ? (offset > 0 ? "east" : "west") : (offset > 0 ? "south" : "north")}`;

HEIGHTS.forEach(h => $("height").append(option(h, `${h} in`)));
["B-1", "B-2", "B-3"].forEach(b => $("beam").append(option(b, b)));
$("beam").value = "B-3";
OFFSETS.forEach(o => $("move").append(option(o, moveWords(o))));

function showControls() {
  $("height").value = wanted.height;
  $("version").value = wanted.version;
  $("scan").value = wanted.scan;
  $("move").value = wanted.moves[$("beam").value] || 0;
}

async function route() {
  if (busy) return;
  busy = true;
  const go = $("go");
  go.disabled = true;
  go.textContent = "Finding all routes anew…";
  const sent = structuredClone(wanted);
  try {
    const response = await fetch("api/route", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(sent) });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || "The server refused the request.");
    const before = answer, was = shownAs;
    answer = body;
    shownAs = sent;
    show();
    showChanges(before, was);
  } catch (error) {
    const box = $("verdict");
    box.className = "bad";
    box.replaceChildren(el("p", "No new result.", { className: "big" }),
      el("p", error instanceof TypeError || error instanceof SyntaxError ? "The server could not be reached. Press Route again." : error.message));
  } finally {
    busy = false;
    go.disabled = false;
    go.textContent = "Route again";
  }
}

const list = items => items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;

function show() {
  const box = $("verdict");
  const waiting = answer.held.length ? ` ${answer.held.length} wait${answer.held.length === 1 ? "s" : ""} for a size.` : "";
  const lines = [el("p", `${answer.fitted} of ${answer.total} runs fit.${waiting}`, { className: "big" })];
  const good = answer.fitted === answer.total;
  box.className = good ? "good" : "bad";
  if (good) lines.push(el("p", "Every run has a route, clear of the steel and of each other."));
  const word = { Proven: "Proven: no such route exists", Gap: "Proven: these cannot all pass", TimedOut: "Not decided", NotFound: "Not found" };
  answer.misses.slice(0, 2).forEach(m => {
    lines.push(el("p", `Run ${m.tag} does not: ${m.reason}. (${word[m.verdict]}.)`));
    if (m.fixes.length) lines.push(el("p", "What would let it fit: " + m.fixes.map(f =>
      `${f.text} (tried: ${f.fitted} of ${answer.total} fit)`).join(", or ") + "."));
  });
  if (answer.misses.length > 2) lines.push(el("p", `Also without a route: ${list(answer.misses.slice(2).map(m => m.tag))}.`));
  if (answer.held.length) lines.push(el("p", `Waiting for you to confirm a size: ${list(answer.held)}. See the drawing below.`));
  if (answer.checkerProblems.length) lines.push(el("p", "The checker rejects this layout: " + answer.checkerProblems.join("; ")));
  box.replaceChildren(...lines);
  $("checked").textContent = answer.checkerProblems.length ? "This layout failed it." : "This layout passed it.";
  showRuns();
  showSchedule();
  draw();
}

function showRuns() {
  $("runs").replaceChildren(...answer.runs.map(r => {
    const row = el("tr", null, { className: r.state === "routed" ? "" : r.state });
    const size = r.width == null ? "not confirmed" : r.kind === "duct" ? `${r.width} wide, ${r.height} high` : `${r.width} across`;
    const state = r.state === "routed" ? `${Math.round(r.lengthIn / 12)} ft` : r.state === "held" ? "waiting for its size" : "no route";
    row.append(el("td", r.tag), el("td", r.kind), el("td", size), el("td", state));
    return row;
  }));
  $("plain").textContent = `Routing one run after another in list order fits ${answer.plainFitted} on this floor; the search fits ${answer.fitted}. This search took ${(answer.millis / 1000).toFixed(1)} seconds.`;
}

const drawingImage = new Image();
function showSchedule() {
  $("drawing").src = answer.drawing;
  const unsure = [];
  $("schedule").replaceChildren(...answer.schedule.map(row => {
    const tr = el("tr", null, { className: answer.held.includes(row.tag) ? "held" : "" });
    const words = row.fields.map(f => `${f.name} ${f.typed != null ? `${f.typed} (you)` : f.value != null ? f.value : "not sure"}`);
    tr.append(el("td", row.tag), el("td", words.join(", ")));
    row.fields.filter(f => f.typed == null && (f.value == null || (!row.tagRead && answer.held.includes(row.tag))))
      .forEach(f => unsure.push([row, f]));
    return tr;
  }));
  $("held").replaceChildren(...unsure.map(([row, field]) => {
    const div = el("div", null, { className: "unsure" });
    const cut = el("canvas", null, { width: field.box[2], height: field.box[3] });
    const paint = () => cut.getContext("2d").drawImage(drawingImage, ...field.box, 0, 0, field.box[2], field.box[3]);
    drawingImage.addEventListener("load", paint, { once: true });
    const pick = el("select", null, { ariaLabel: `${row.tag} ${field.name}` });
    pick.append(option("", "Choose the size"), ...field.allowed.map(v => option(v, `${v} in`)));
    // A guess is preselected only where the size was read surely and just the tag was not.
    if (field.value != null) pick.value = field.value;
    const use = el("button", "Use this size", { type: "button" });
    use.onclick = () => {
      if (!pick.value) { pick.focus(); note.textContent = "Choose a size first."; return; }
      wanted.typed[field.key] = Number(pick.value);
      route();
    };
    const note = el("span", field.value != null ? "The run's tag could not be read. Check the row, then confirm."
      : field.seen ? `Read as “${field.seen}”, not sure enough. Look at the cut-out.` : "Nothing could be read.");
    div.append(el("b", `${row.tag} ${field.name}`), cut, note, pick, use);
    return div;
  }));
  drawingImage.src = answer.drawing;
  if (drawingImage.complete) drawingImage.dispatchEvent(new Event("load"));
}

function showChanges(before, was) {
  if (!before) { $("changed").hidden = true; return; }
  const out = [];
  if (was.height !== shownAs.height) out.push(`Room above the ceiling: ${was.height} in, now ${shownAs.height} in.`);
  for (const b of ["B-1", "B-2", "B-3"]) {
    const a = was.moves[b] || 0, z = shownAs.moves[b] || 0;
    if (a !== z) out.push(`Beam ${b}: ${moveWords(a).toLowerCase()}, now ${moveWords(z).toLowerCase()}.`);
  }
  if (was.version !== shownAs.version) out.push(`Drawing version: ${was.version}, now ${shownAs.version}.`);
  if (was.scan !== shownAs.scan) out.push(`Drawing picture: ${was.scan}, now ${shownAs.scan}.`);
  const rerouted = [];
  for (const run of answer.runs) {
    const old = before.runs.find(r => r.tag === run.tag);
    if (run.width !== old.width || run.height !== old.height) {
      if (run.width != null && old.width != null) out.push(`${run.tag} size changed.`);
    }
    if (old.state === "routed" && run.state === "missing") out.push(`${run.tag} no longer fits.`);
    else if (old.state === "routed" && run.state === "held") out.push(`${run.tag} now waits for a size.`);
    else if (old.state !== "routed" && run.state === "routed") out.push(`${run.tag} now fits.`);
    else if (run.state === "routed" && JSON.stringify(run.path) !== JSON.stringify(old.path)) rerouted.push(run.tag);
  }
  if (rerouted.length) out.push(`Took another route: ${list(rerouted)}.`);
  if (!out.length) out.push("Nothing: the same routes were found again.");
  $("changes").replaceChildren(...out.map(t => el("li", t)));
  $("changed").hidden = false;
}

function sized(canvas, height) {
  const ratio = window.devicePixelRatio || 1, width = canvas.clientWidth;
  const h = height ?? canvas.clientHeight;
  canvas.width = width * ratio;
  canvas.height = h * ratio;
  if (height) canvas.style.height = `${height}px`;
  const g = canvas.getContext("2d");
  g.scale(ratio, ratio);
  g.font = "12px system-ui, sans-serif";
  return [g, width, h];
}

// The boxes a route takes, one for each straight piece.
function pieces(run) {
  const half = run.width / 2, out = [];
  for (let i = 0; i + 1 < run.path.length; i++) {
    const a = run.path[i], b = run.path[i + 1];
    out.push({ x0: Math.min(a[0], b[0]) - half, x1: Math.max(a[0], b[0]) + half, y0: Math.min(a[1], b[1]) - half,
      y1: Math.max(a[1], b[1]) + half, a, b, h: run.height });
  }
  return out;
}

function draw() {
  if (!answer) return;
  draw3d();
  drawPlan();
  drawSide();
}

function draw3d() {
  const [g, w, h] = sized($("three"));
  const W = answer.width, D = answer.depth, H = answer.height, TALL = 3;
  const cos = Math.cos(turn), sin = Math.sin(turn), ct = Math.cos(tilt), st = Math.sin(tilt);
  const flat = (x, y, z) => {
    const px = x - W / 2, py = D / 2 - y, pz = (z - H / 2) * TALL;
    const rx = px * cos - py * sin, ry = px * sin + py * cos;
    return [rx, -(ry * ct + pz * st), ry * st - pz * ct];
  };
  const corners = [];
  for (const x of [0, W]) for (const y of [0, D]) for (const z of [0, H]) corners.push(flat(x, y, z));
  const span = i => Math.max(...corners.map(c => c[i])) - Math.min(...corners.map(c => c[i]));
  const scale = Math.min((w - 24) / span(0), (h - 24) / span(1));
  const at = p => [w / 2 + p[0] * scale, h / 2 + p[1] * scale];
  const faces = [];
  // Long boxes are cut into short ones, so that the nearer of two crossing boxes is painted last.
  function box(x0, x1, y0, y1, z0, z1, color, alpha) {
    const nx = Math.ceil((x1 - x0) / 48) || 1, ny = Math.ceil((y1 - y0) / 48) || 1;
    for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
      const xa = x0 + (x1 - x0) * i / nx, xb = x0 + (x1 - x0) * (i + 1) / nx;
      const ya = y0 + (y1 - y0) * j / ny, yb = y0 + (y1 - y0) * (j + 1) / ny;
      const p = [[xa, ya, z0], [xb, ya, z0], [xb, yb, z0], [xa, yb, z0], [xa, ya, z1], [xb, ya, z1], [xb, yb, z1], [xa, yb, z1]].map(c => flat(...c));
      for (const [ids, shade] of [[[4, 5, 6, 7], 1], [[0, 1, 5, 4], .78], [[2, 3, 7, 6], .78], [[1, 2, 6, 5], .62], [[3, 0, 4, 7], .62]]) {
        const pts = ids.map(k => p[k]);
        faces.push({ pts, z: pts.reduce((s, q) => s + q[2], 0) / 4, color, shade, alpha });
      }
    }
  }
  const floor = [[0, 0, 0], [W, 0, 0], [W, D, 0], [0, D, 0]].map(c => at(flat(...c)));
  g.fillStyle = "#eef0ec";
  g.beginPath(); floor.forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p)); g.closePath(); g.fill();
  for (const s of answer.steel) box(s.x, s.x + s.w, s.y, s.y + s.d, s.bottom, s.top, s.kind === "zone" ? [176, 72, 107] : [107, 117, 128], s.kind === "beam" ? .45 : .6);
  const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
  for (const run of answer.runs) if (run.path)
    for (let i = 0; i + 1 < run.path.length; i++) {
      const a = run.path[i], b = run.path[i + 1], half = run.width / 2;
      box(Math.min(a[0], b[0]) - half, Math.max(a[0], b[0]) + half, Math.min(a[1], b[1]) - half, Math.max(a[1], b[1]) + half,
        Math.min(a[2], b[2]), Math.max(a[2], b[2]) + run.height, rgb(COLOR[run.kind]), 1);
    }
  faces.sort((a, b) => b.z - a.z);
  for (const f of faces) {
    g.beginPath(); f.pts.forEach((p, i) => i ? g.lineTo(...at(p)) : g.moveTo(...at(p))); g.closePath();
    g.fillStyle = `rgba(${f.color.map(c => Math.round(c * f.shade))},${f.alpha})`;
    g.fill();
  }
  for (const run of answer.runs) {
    const mid = p => [p[0], p[1], p[2] + (run.height || 2) / 2];
    if (run.state === "missing") {
      const a = at(flat(...mid(run.start))), b = at(flat(...mid(run.end)));
      g.strokeStyle = "#a61b1b"; g.lineWidth = 3; g.setLineDash([8, 6]);
      g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); g.setLineDash([]);
      label(g, `${run.tag} no route`, a[0], a[1] - 8, "#a61b1b");
    } else if (run.state === "routed") {
      const a = at(flat(...mid(run.start)));
      label(g, run.tag, a[0], a[1] - 6, "#16202b");
    }
  }
  for (const s of answer.steel) if (s.kind === "beam") label(g, s.name, ...at(flat(s.x + s.w / 2, s.y + 8, s.top)), "#52606d");
}

function label(g, text, x, y, color) {
  const width = g.measureText(text).width;
  const left = Math.max(2, Math.min(x - width / 2, g.canvas.clientWidth - width - 4));
  g.fillStyle = "rgba(255,255,255,.85)";
  g.fillRect(left - 2, y - 11, width + 4, 14);
  g.fillStyle = color;
  g.fillText(text, left, y);
}

function drawPlan() {
  const canvas = $("plan"), scaleFor = w => (w - 16) / answer.width;
  const [g, w] = sized(canvas, Math.round(answer.depth * scaleFor(canvas.clientWidth) + 16));
  const k = scaleFor(w), X = x => 8 + x * k, Y = y => 8 + y * k;
  g.strokeStyle = "#16202b";
  g.strokeRect(X(0), Y(0), answer.width * k, answer.depth * k);
  for (const s of answer.steel) {
    g.fillStyle = s.kind === "zone" ? "rgba(176,72,107,.35)" : s.kind === "beam" ? "rgba(107,117,128,.35)" : "rgba(107,117,128,.85)";
    g.fillRect(X(s.x), Y(s.y), s.w * k, s.d * k);
  }
  g.globalAlpha = .78;
  for (const run of answer.runs) if (run.path) {
    g.fillStyle = COLOR[run.kind];
    for (const p of pieces(run)) g.fillRect(X(p.x0), Y(p.y0), (p.x1 - p.x0) * k, (p.y1 - p.y0) * k);
  }
  g.globalAlpha = 1;
  for (const run of answer.runs) {
    const a = [X(run.start[0]), Y(run.start[1])], b = [X(run.end[0]), Y(run.end[1])];
    if (run.state === "missing") {
      g.strokeStyle = "#a61b1b"; g.lineWidth = 2; g.setLineDash([6, 4]);
      g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); g.setLineDash([]);
      for (const p of [a, b]) { g.beginPath(); g.arc(...p, 8, 0, 7); g.stroke(); }
      g.lineWidth = 1;
    }
    label(g, run.tag, a[0], a[1] + 4, run.state === "missing" ? "#a61b1b" : "#16202b");
  }
  for (const s of answer.steel) label(g, s.name, X(s.x + s.w / 2), Y(s.y) + 12, "#52606d");
}

function drawSide() {
  const canvas = $("side"), TALL = 3;
  const [g, w, h] = sized(canvas, Math.round(answer.height * TALL * (canvas.clientWidth - 16) / answer.width + 34));
  const k = (w - 16) / answer.width, X = x => 8 + x * k, Z = z => h - 14 - z * k * TALL;
  for (const s of answer.steel) {
    g.fillStyle = s.kind === "zone" ? "rgba(176,72,107,.18)" : "rgba(107,117,128,.3)";
    g.fillRect(X(s.x), Z(s.top), s.w * k, Z(s.bottom) - Z(s.top));
  }
  g.globalAlpha = .6;
  for (const run of answer.runs) if (run.path) {
    g.fillStyle = COLOR[run.kind];
    for (const p of pieces(run)) {
      // A falling pipe is a slanted strip; everything else is a level rectangle or a riser.
      const slant = p.a[0] !== p.b[0] && p.a[2] !== p.b[2];
      g.beginPath();
      if (slant) {
        g.moveTo(X(p.a[0]), Z(p.a[2])); g.lineTo(X(p.b[0]), Z(p.b[2]));
        g.lineTo(X(p.b[0]), Z(p.b[2] + p.h)); g.lineTo(X(p.a[0]), Z(p.a[2] + p.h));
      } else {
        const low = Math.min(p.a[2], p.b[2]), high = Math.max(p.a[2], p.b[2]) + p.h;
        g.rect(X(p.x0), Z(high), (p.x1 - p.x0) * k, Z(low) - Z(high));
      }
      g.fill();
    }
  }
  g.globalAlpha = 1;
  g.strokeStyle = "#16202b";
  for (const z of [0, answer.height]) { g.beginPath(); g.moveTo(X(0), Z(z)); g.lineTo(X(answer.width), Z(z)); g.stroke(); }
  for (const s of answer.steel) if (s.kind === "beam") label(g, s.name, X(s.x + s.w / 2), Z(s.top) + 12, "#16202b");
  label(g, "slab", X(answer.width) - 14, Z(answer.height) - 3, "#52606d");
  label(g, "ceiling", X(answer.width) - 20, Z(0) + 12, "#52606d");
}

$("change").addEventListener("submit", e => { e.preventDefault(); route(); });
$("height").onchange = () => wanted.height = Number($("height").value);
$("beam").onchange = () => $("move").value = wanted.moves[$("beam").value] || 0;
$("move").onchange = () => wanted.moves[$("beam").value] = Number($("move").value);
// A different drawing has different sizes, so what was typed for the old one is dropped.
$("version").onchange = () => { wanted.version = $("version").value; wanted.typed = {}; };
$("scan").onchange = () => { wanted.scan = $("scan").value; wanted.typed = {}; };
$("reset").onclick = () => {
  if (busy) { $("reset").textContent = "Wait for the search, then reset"; return; }
  $("reset").textContent = "Reset sample data";
  wanted = FIRST(); answer = null; $("beam").value = "B-3"; showControls(); endTour(); route(); scrollTo(0, 0);
};

const TOUR = [
  "The answer is at the top: 11 of 12 runs fit, and why the twelfth does not. The red dashed line shows it.",
  "Set “Room above ceiling” to 28 in, as if the ceiling were 2 in lower. Then press “Route again”.",
  "Read “What changed”: every run was found anew, and D-3 now fits.",
  "Set “Drawing picture” to Smudged scan and press “Route again”. Sizes the reader is not sure of wait for you under “The drawing the sizes come from”.",
];
let step = 0;
function showTour() {
  $("tour").hidden = false;
  $("tour-text").textContent = `${step + 1} of ${TOUR.length}. ${TOUR[step]}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Done" : "Next";
}
function endTour() { $("tour").hidden = true; step = 0; }
$("tour-start").onclick = () => { step = 0; showTour(); };
$("tour-next").onclick = () => { if (step === TOUR.length - 1) endTour(); else { step++; showTour(); } };

let drag = null;
$("three").addEventListener("pointerdown", e => { drag = [e.clientX, e.clientY, turn, tilt]; e.target.setPointerCapture(e.pointerId); });
$("three").addEventListener("pointermove", e => {
  if (!drag) return;
  turn = drag[2] + (e.clientX - drag[0]) / 150;
  tilt = Math.max(0.15, Math.min(1.5, drag[3] + (e.clientY - drag[1]) / 150));
  draw3d();
});
$("three").addEventListener("pointerup", () => drag = null);
addEventListener("resize", draw);

fetch("measurements.json").then(r => r.json()).then(m => {
  const f = m.floors, o = m.ocr, link = el("a", "measurements taken while building", { href: "measurements.json" });
  $("measured").replaceChildren(
    `On ${f.floors.toLocaleString("en-US")} made-up random floors, all ${f.runsPerFloor} runs got through on ${f.search.allFit} with this search and on ${f.plain.allFit} routing one after another. `
    + `On made-up test drawings, ${o.clean.right} of ${o.clean.fields} sizes were read right on clean ones; on smudged ones ${o.smudged.right} of ${o.smudged.fields} were right, `
    + `${o.smudged.heldForAPerson} were left to a person and ${o.smudged.wrongButAccepted} wrong ${o.smudged.wrongButAccepted === 1 ? "size was" : "sizes were"} accepted. Source: `, link, ".");
  $("measured").hidden = false;
}).catch(() => {});
showControls();
route();
