"use strict";
const $ = (id) => document.getElementById(id);
const KEY = "patch-day-files", SVG = "http://www.w3.org/2000/svg";
const fmt = (n) => n.toLocaleString("en-US");
let files, checked, report, tab = "release", last = "", past = [], busy = false;

function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in n ? (n[k] = v) : n.setAttribute(k, v);
  n.append(...kids.filter((k) => k !== null && k !== undefined));
  return n;
}
function svg(tag, attrs = {}, text) {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}
function clock(minute, withDay) {
  const d = new Date(Date.parse(report.start) + minute * 60000);
  const hm = d.toISOString().slice(11, 16);
  return withDay ? `${d.toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" })} ${hm}` : hm;
}
function fail(text) {
  $("error").textContent = text || "";
  $("error").hidden = !text;
  if (text) $("error").scrollIntoView({ block: "center" });
}
const lock = () => { document.querySelectorAll("button").forEach((b) => (b.disabled = busy)); if (!busy) $("undo").disabled = !past.length; };

async function call(path, body) {
  if (busy) return null;
  busy = true; lock();
  try {
    const r = await fetch(path, { signal: AbortSignal.timeout(20000), ...(body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }) });
    const data = await r.json().catch(() => null);
    if (!r.ok || !data) throw new Error(data?.error || "The server could not answer. Your files are still here. Try again.");
    fail("");
    return data;
  } catch (e) {
    const gone = e instanceof TypeError || e.name === "TimeoutError" || e.name === "AbortError";
    if (!report) $("verdict").textContent = "Nothing to show yet.";
    fail(!report ? "The page could not load its sample. Press Reset sample data to try again."
      : gone ? "The server did not answer. Your files are still here. Try again." : e.message);
    return null;
  } finally { busy = false; lock(); }
}
const keep = () => { try { sessionStorage.setItem(KEY, JSON.stringify(files)); } catch { /* private mode: the page still works */ } };

function take(data, text) {
  ({ files, report } = data);
  checked = files; last = text;
  $("sheet-box").hidden = true;
  keep(); draw();
}
async function change(fix) {
  const before = { files, report, last };
  const data = await call("/api/change", { ...files, fix });
  if (!data) return;
  past.push(before);
  tab = ["release", "fleets", "cluster"].find((k) => data.files[k] !== before.files[k]) || tab;
  take(data, data.applied);
  $("verdict").scrollIntoView({ block: "nearest" });
}
async function check(text) {
  const before = { files: checked, report, last };
  const data = await call("/api/check", files);
  if (!data) return false;
  if (text) past.push(before);
  take(data, text);
  return true;
}
async function sheet() {
  const data = await call("/api/run-sheet", files);
  if (!data) return;
  $("sheet").textContent = data.text;
  $("sheet-box").hidden = false;
  $("sheet-box").scrollIntoView({ block: "start" });
}

function drawVerdict() {
  const n = report.problems.length, s = report.summary;
  const head = el("div", { className: "head" }, el("strong", { className: "word" }, report.go ? "Go" : "Hold the patch"),
    el("span", { className: "note" }, `Patch ${report.patch}, ${clock(0, true)} to ${clock(report.minutes, true)} UTC` + (last ? `. Last change: ${last}` : "")));
  const both = report.compatible ? "Both builds speak the same protocol, so any server can take any player."
    : `Old and new servers run side by side for ${Math.round(s.both_minutes / 60)} hours. The peak needs ${s.peak_nodes} of ${s.nodes_max} nodes.`;
  const thin = report.go && report.thin_minutes ? ` For ${report.thin_minutes} minutes fewer than 20 spare servers are ready, so watch the peak.` : "";
  const r = report.rush, ready = r ? `No match is cut short and every player finds a server, on one condition: start ${fmt(r.need - r.ready)} more new servers before ${clock(r.at, true)}. That minute needs ${fmt(r.need)} at once and only ${fmt(r.ready)} stand ready. The run sheet has the command.`
    : "Every player finds a server and no match is cut short.";
  const text = report.go ? `${ready} ${both}${thin}` : `${n} problem${n === 1 ? "" : "s"} to solve first. Press a blue button: it changes the files and works the day out again.`;
  $("verdict").className = `verdict ${report.go ? "go" : ""}`;
  $("verdict").replaceChildren(head, el("p", {}, text),
    n ? el("ul", { className: "problems" }, ...report.problems.map((p) => el("li", {}, el("h3", {}, p.title), el("p", {}, p.why),
      el("div", { className: "line" }, ...p.fixes.map((f, i) => el("button", { type: "button", className: i === 0 ? "main" : "", onclick: () => change(f.id) }, f.label))))))
      : el("div", { className: "line go-line" }, el("button", { type: "button", className: "main", onclick: sheet }, "Write the run sheet")));
}

function drawChart() {
  const W = Math.max(300, $("chart").clientWidth), small = W < 600, left = small ? 84 : 118, right = 14;
  const lanes = [...report.platforms.map((p) => ({ ...p, kind: "store" })), { name: "Old servers", kind: "old" }, { name: small ? "Node upd." : "Node updates", kind: "node" }];
  const laneH = 24, top = 4, plotTop = top + lanes.length * laneH + 40, plotH = small ? 170 : 210, H = plotTop + plotH + 30;
  const rows = report.rows, x = (m) => left + ((W - left - right) * m) / report.minutes;
  const clampX = (m) => x(Math.max(0, Math.min(report.minutes, m)));
  const most = Math.max(report.summary.slots, ...rows.map((r) => r.old + r.new + r.spare), 1);
  const stepY = [50, 100, 200, 250, 500, 1000, 2000, 5000, 10000, 50000, 100000].find((s) => most / s <= 5) || most;
  const maxY = Math.ceil((most * 1.04) / stepY) * stepY, y = (v) => plotTop + plotH - (plotH * v) / maxY;
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H });
  const every = small ? 12 : report.minutes > 48 * 60 ? 6 : 3, startHour = new Date(report.start).getUTCHours() + new Date(report.start).getUTCMinutes() / 60;
  const taken = [], hours = [];
  for (let h = Math.ceil(startHour); h <= startHour + report.minutes / 60; h++) hours.push(h);
  // Midnights are labelled first. Another hour gets a label only where there is room.
  for (const h of hours.sort((a, b) => (b % 24 === 0) - (a % 24 === 0) || a - b)) {
    if (h % every) continue;
    const m = (h - startHour) * 60, mid = h % 24 === 0;
    root.append(svg("line", { x1: x(m), x2: x(m), y1: top, y2: plotTop + plotH, class: mid ? "midnight" : "grid" }));
    const at = x(m), label = mid ? clock(m, true) : clock(m), wide = label.length * 7 + 10;
    const from = at > W - 40 ? at - wide : at < left + 20 ? at : at - wide / 2;
    if (taken.some(([p, q]) => from < q && from + wide > p)) continue;
    taken.push([from, from + wide]);
    root.append(svg("text", { x: at, y: H - 10, "text-anchor": at > W - 40 ? "end" : at < left + 20 ? "start" : "middle", class: mid ? "strong" : "" }, label));
  }
  const bar = (i, a, b, cls) => { const p = clampX(a), q = clampX(b); if (q > p) root.append(svg("rect", { x: p, y: top + i * laneH + 4, width: Math.max(2, q - p), height: laneH - 9, rx: 2, class: cls })); };
  lanes.forEach((l, i) => {
    root.append(svg("text", { x: 0, y: top + i * laneH + 17, class: "strong" }, l.name.length > (small ? 11 : 15) ? l.name.slice(0, small ? 10 : 14) + "…" : l.name));
    if (l.kind === "store") {
      bar(i, 0, l.live, "oldfill");
      for (let k = 0, n = 6; k < n && l.done > l.live; k++) bar(i, l.live + ((l.done - l.live) * k) / n, l.live + ((l.done - l.live) * (k + 1)) / n, k % 2 ? "newfill" : "oldfill");
      bar(i, l.done, report.minutes, "newfill");
    } else if (l.kind === "old") {
      const gone = report.retire_at ?? report.minutes;
      bar(i, 0, gone, "oldfill");
      if (!report.compatible && gone < report.safe_retire) bar(i, gone, report.safe_retire, "lostfill");
    } else report.maintenance.forEach(([a, b]) => bar(i, a, b, `updates ${report.problems.some((p) => /^(evicted|stalled|overrun|no-surge)/.test(p.id) && p.to === b) ? "bad" : ""}`));
  });
  root.append(svg("text", { x: 0, y: plotTop - 18, class: "strong" }, "Match servers in use"));
  for (let v = 0; v <= maxY; v += stepY) {
    root.append(svg("line", { x1: left, x2: W - right, y1: y(v), y2: y(v), class: "grid" }));
    root.append(svg("text", { x: left - 8, y: y(v) + 4, "text-anchor": "end" }, fmt(v)));
  }
  const area = (lo, hi, cls) => {
    const up = rows.map((r) => `${x(r.t).toFixed(1)},${y(hi(r)).toFixed(1)}`), down = rows.map((r) => `${x(r.t).toFixed(1)},${y(lo(r)).toFixed(1)}`).reverse();
    root.append(svg("polygon", { points: [...up, ...down].join(" "), class: cls }));
  };
  const line = (f, cls) => root.append(svg("polyline", { points: rows.map((r) => `${x(r.t).toFixed(1)},${y(f(r)).toFixed(1)}`).join(" "), class: cls }));
  area(() => 0, (r) => r.new, "newfill");
  area((r) => r.new, (r) => r.new + r.old, "oldfill");
  area((r) => r.new + r.old, (r) => r.new + r.old + r.spare, "sparefill");
  line((r) => r.new, "edge"); line((r) => r.new + r.old, "edge");
  const cap = report.summary.slots;
  if (rows.some((r) => r.old + r.new > cap)) area(() => cap, (r) => Math.max(cap, r.old + r.new), "lostfill");
  root.append(svg("line", { x1: left, x2: W - right, y1: y(cap), y2: y(cap), class: "limit" }));
  const cross = svg("line", { y1: top, y2: plotTop + plotH, class: "cross", visibility: "hidden" });
  root.append(cross);
  $("chart").replaceChildren(root);

  let at = Math.floor(rows.length / 2);
  const show = (i) => {
    at = Math.max(0, Math.min(rows.length - 1, i));
    const r = rows[at], px = x(r.t);
    cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
    const item = (k, v) => el("span", {}, k, el("em", {}, fmt(v)));
    $("tip").replaceChildren(el("b", {}, `${clock(r.t, true)} UTC`), item("Old servers in use", r.old), item("New servers in use", r.new), item("Spare servers", r.spare),
      item("Nodes", r.nodes), item("Players locked out", r.locked), item("Players waiting", r.waiting));
    $("tip").hidden = false;
    const box = $("chart").offsetLeft + px;
    $("tip").style.left = `${box + 250 > $("day").clientWidth ? Math.max(4, box - 242) : box + 12}px`;
    $("tip").style.top = `${$("chart").offsetTop + plotTop + 6}px`;
  };
  const hide = () => { $("tip").hidden = true; cross.setAttribute("visibility", "hidden"); };
  $("chart").onpointermove = $("chart").onpointerdown = (e) => {
    const b = $("chart").getBoundingClientRect(), m = ((e.clientX - b.left - left) / (W - left - right)) * report.minutes;
    m < 0 ? hide() : show(Math.round(m / report.step));
  };
  $("chart").onpointerleave = hide;
  $("chart").onblur = hide;
  $("chart").onkeydown = (e) => { const d = { ArrowLeft: -3, ArrowRight: 3 }[e.key]; if (d) { e.preventDefault(); show(at + d); } };
}

function drawTables() {
  const cell = (v, k, bad) => el("td", { className: `n ${bad === undefined ? "" : v ? "some" : "zero"}`, "data-k": k }, fmt(v));
  $("hours").tBodies[0].replaceChildren(...report.rows.filter((r) => r.t % 60 === 0).map((r) => el("tr", {}, el("td", {}, clock(r.t, true)),
    ...["old", "new", "spare", "nodes", "locked", "waiting"].map((k) => el("td", { className: "n" }, fmt(r[k]))))));
  $("options-box").hidden = !report.options.length;
  $("options").tBodies[0].replaceChildren(...report.options.map((o) => el("tr", {}, el("td", {}, o.label), cell(o.waiting, "Most waiting", true), cell(o.nodes, "Most nodes"),
    el("td", { className: "n", "data-k": "Node cost" }, `$${fmt(o.cost)}`), el("td", o.needs ? { "data-k": "Has to agree" } : {}, o.needs),
    el("td", {}, o.fix ? el("button", { type: "button", onclick: () => change(o.fix), "aria-label": `Use this: ${o.label}` }, "Use this") : null))));
}
function drawFiles() {
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  $("editor").value = files[tab];
}
function draw() {
  $("day").hidden = $("files-box").hidden = false;
  drawVerdict(); drawChart(); drawTables(); drawFiles(); lock();
}

async function copy(button, text) {
  const label = button.textContent;
  try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Copy failed, select the text"; }
  setTimeout(() => (button.textContent = label), 1800);
}
$("copy").onclick = () => copy($("copy"), $("sheet").textContent);
$("copy-file").onclick = () => copy($("copy-file"), files[tab]);
$("editor").oninput = () => { files = { ...files, [tab]: $("editor").value }; keep(); };
$("check").onclick = async () => { if (await check("your edited files")) $("verdict").scrollIntoView({ block: "start" }); };
document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; drawFiles(); }));
$("undo").onclick = () => { const p = past.pop(); if (p) { ({ files, report, last } = p); checked = files; $("sheet-box").hidden = true; fail(""); keep(); draw(); } };
$("reset").onclick = () => start(true);
let timer;
addEventListener("resize", () => { clearTimeout(timer); timer = setTimeout(() => report && drawChart(), 120); });

async function start(fresh) {
  const data = await call("/api/sample");
  if (!data) return;
  let kept = null;
  if (!fresh) try { kept = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* unreadable: use the sample */ }
  past = []; tab = "release";
  take(data, "");
  if (kept && ["release", "fleets", "cluster"].some((k) => typeof kept[k] === "string" && kept[k] !== files[k])) {
    files = { ...files, ...kept };
    if (!(await check(""))) drawFiles();
    keep();
  }
}
start(false);
