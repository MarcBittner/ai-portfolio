const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const session = Math.random().toString(36).slice(2, 12);
const api = async (path, body) => {
  const r = await fetch(path, { method: body ? "POST" : "GET", headers: { "x-session": session, "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
};
let state, last = null, sel = null;
const rev = () => state.revisions.find((r) => r.id === $("rev").value);
const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs, text) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text) e.textContent = text; return e; };

function drawSite(r, hits) {
  const svg = $("site"); svg.replaceChildren();
  const s = 3, H = 120;
  const y = (v) => (H - v) * s;
  svg.appendChild(el("rect", { class: "lot", x: r.lot.x * s, y: y(r.lot.y + r.lot.h), width: r.lot.w * s, height: r.lot.h * s }));
  const b = r.building, hit = hits.get("building") || hits.get("building west side") || hits.get("building east side") || hits.get("lot");
  svg.appendChild(el("rect", { class: "bld" + (hit ? " " + hit : ""), x: b.x * s, y: y(b.y + b.h), width: b.w * s, height: b.h * s }));
  svg.appendChild(el("text", { x: b.x * s + 6, y: y(b.y + b.h) + 14 }, `height ${r.heightFt} ft`));
  svg.appendChild(el("text", { x: 4, y: 358 - 4 }, "street (front)"));
  const ramp = r.ramps[0]; if (ramp) {
    const len = Math.min(ramp.runFt, b.y - 1);
    svg.appendChild(el("rect", { class: "bld" + (hits.get(ramp.id) ? " " + hits.get(ramp.id) : ""), x: (b.x + 7) * s, y: y(b.y), width: 8 * s, height: len * s }));
    svg.appendChild(el("text", { x: (b.x + 16) * s, y: y(b.y) + 14 }, `ramp ${ramp.runFt} ft`));
  }
  const bx = (b.x - r.lot.x), fr = b.y - r.lot.y;
  svg.appendChild(el("text", { x: 4, y: y(b.y + b.h / 2) }, `west ${bx} ft`));
  svg.appendChild(el("text", { x: (b.x + b.w / 2 - 8) * s, y: y(0) - 4 }, `front ${fr} ft`));
}

function drawFloor(r, hits) {
  const svg = $("floor"); svg.replaceChildren();
  const y = (v, h = 0) => 40 - v - h;
  for (const room of r.rooms) {
    const cls = room.use === "corridor" ? "room corr" : "room";
    const hit = hits.get(room.id);
    svg.appendChild(el("rect", { class: cls + (hit ? " " + hit : ""), x: room.x, y: y(room.y, room.h), width: room.w, height: room.h }));
    svg.appendChild(el("text", { x: room.x + 1, y: y(room.y, room.h) + 3 }, room.name));
  }
  for (const d of r.doors) {
    const hit = hits.get(d.id);
    svg.appendChild(el("rect", { class: "door" + (hit ? " " + hit : ""), x: d.x - 1.2, y: y(d.y) - 0.6, width: 2.4, height: 1.2 }));
    svg.appendChild(el("text", { x: d.x - 1, y: y(d.y) - 1.4 }, d.id));
  }
}

const hitMap = (f) => { const m = new Map(); if (f) m.set(f.element, f.verdict === "violation" ? "hit" : "hitj"); return m; };
const redraw = () => { const f = last && last.result.findings.find((x) => x.id === sel); drawSite(rev(), hitMap(f)); drawFloor(rev(), hitMap(f)); };

function showFinding(f) {
  sel = f.id; redraw();
  document.querySelectorAll("#findings tr.f").forEach((t) => t.classList.toggle("sel", t.dataset.id === f.id));
  const c = f.comment, d = $("detail"); d.hidden = false;
  const model = c.source === "model" ? `<span class="pill model">model sentence (${esc(c.tier)})</span>` : `<span class="pill rules">template sentence</span>`;
  d.innerHTML = `<b>${esc(f.text)}</b><br>Where: ${esc(f.sheet)}, element <b>${esc(f.element)}</b><br>Clause: ${esc(f.clause)}<br>Measured ${esc(f.measured)} ${esc(f.unit)}, required ${f.op === "min" ? "at least" : "at most"} ${esc(f.required)} ${esc(f.unit)}${f.verdict === "judgment" ? ". Within 2% of the limit: a human reviewer decides." : ""}<br><br>Comment to designer ${model}<br>${esc(c.text)}${c.note ? `<br><span class="mut">${esc(c.note)}</span>` : ""}<br>${state.llm ? '<button id="word" class="sec">Word this with the model</button> <span id="wordstat" class="mut"></span>' : '<span class="mut">No model configured on this server.</span>'}`;
  if ($("word")) $("word").onclick = () => word(f);
}

async function word(f) {
  $("word").disabled = true; $("wordstat").textContent = "asking the model...";
  try {
    const r = await api("/api/comment", { revision: $("rev").value, id: f.id });
    f.comment = r.comment; last.result.events = r.events; renderTimeline(); showFinding(f);
  } catch (e) { $("wordstat").textContent = String(e.message || e); $("word").disabled = false; }
}

function renderTimeline() {
  $("timeline").tBodies[0].innerHTML = last.result.events.map((e) => `<tr><td>${esc(e.key)}</td><td>${e.attempt || "-"}</td><td class="st-${e.status}">${e.status}</td><td class="n">${e.startMs}</td><td class="n">${e.endMs}</td><td class="small mut">${esc(e.error || "")}</td></tr>`).join("");
}

function render(data) {
  last = data; sel = null; $("detail").hidden = true;
  const r = data.result;
  $("result").hidden = false;
  const done = r.status === "INCOMPLETE" ? "fail" : r.status === "CORRECTIONS REQUIRED" ? "violation" : r.status === "HUMAN REVIEW" ? "judgment" : "pass";
  $("verdict").innerHTML = `<span class="big ${done}">${esc(r.status)}</span> ` + (r.notReviewed.length ? `Not reviewed: <b>${esc(r.notReviewed.join(", "))}</b>. Findings below cover only the agents that finished.` : `${r.findings.length} findings from 3 agents.`);
  renderTimeline();
  const tb = $("findings").tBodies[0]; tb.innerHTML = "";
  for (const f of r.findings) {
    const tr = document.createElement("tr"); tr.className = "f"; tr.dataset.id = f.id;
    tr.innerHTML = `<td>${esc(f.rule)}</td><td>${esc(f.text)}</td><td class="${f.verdict}">${f.verdict === "judgment" ? "judgment call" : "violation"}</td><td>${esc(f.agent)}</td>`;
    tr.onclick = () => showFinding(f); tb.appendChild(tr);
  }
  if (!r.findings.length) tb.innerHTML = '<tr><td colspan="4" class="mut">No findings.</td></tr>';
  const dc = $("diffcard"), d = data.diff; dc.hidden = !d;
  if (d) {
    const list = (t, a, f = (x) => x.text) => `<p><b>${t} (${a.length})</b></p><ul>${a.map((x) => `<li>${esc(f(x))}</li>`).join("") || "<li class='mut'>none</li>"}</ul>`;
    $("diff").innerHTML = list("Fixed", d.resolved) + list("Still open, nobody changed it", d.persisting) + list("New in this revision", d.added) + list("Changed severity", d.changed, (x) => `${x.finding.text}: was ${x.was}, now ${x.finding.verdict}`);
  }
  $("resume").disabled = false;
  redraw();
}

async function run(mode) {
  const btns = ["run", "resume"]; btns.forEach((b) => ($(b).disabled = true)); $("status").textContent = "running...";
  try {
    const down = $("down").checked && mode !== "resume";
    render(await api("/api/review", { revision: $("rev").value, mode: mode === "run" ? "fresh" : "resume", flaky: $("flaky").checked && mode !== "resume", down: down ? "egress" : null }));
    $("status").textContent = "";
  } catch (e) { $("status").textContent = String(e.message || e); $("run").disabled = false; }
  $("run").disabled = false;
}

async function init() {
  state = await api("/api/state");
  $("rev").innerHTML = state.revisions.map((r) => `<option value="${r.id}">${esc(r.label)}</option>`).join("");
  const story = () => ($("story").textContent = state.story[$("rev").value]);
  $("rev").onchange = () => { last = null; $("result").hidden = true; $("diffcard").hidden = true; $("resume").disabled = true; story(); redraw(); };
  $("run").onclick = () => run("run"); $("resume").onclick = () => run("resume");
  story(); redraw();
  const ev = await api("/api/eval");
  $("evsum").textContent = `${ev.passed} of ${ev.cases} cases pass.`;
  $("evt").tBodies[0].innerHTML = ev.classes.map((c) => `<tr><td>${esc(c.name)}</td><td class="n ${c.passed === c.total ? "pass" : "fail"}">${c.passed}/${c.total}</td><td class="small">${esc(c.what)}</td></tr>`).join("");
}
init();
