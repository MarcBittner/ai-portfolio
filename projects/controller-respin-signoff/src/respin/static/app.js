"use strict";
const $ = (id) => document.getElementById(id);
const KEY = "controller-respin-files", SVG = "http://www.w3.org/2000/svg", NAMES = ["release", "cases", "results", "issues"];
const AREA = { update: "Updates and factory", flight: "Flights", app: "App and controls" };
let files, checked, report, tab = "release", last = "", past = [], busy = false, picked = null;

function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in n ? (n[k] = v) : n.setAttribute(k, v);
  n.append(...kids.filter((k) => k !== null && k !== undefined && k !== ""));
  return n;
}
function svg(tag, attrs = {}, text) {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}
const fill = (id, ...kids) => $(id).replaceChildren(...kids.filter(Boolean));
const many = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
// The server sends local times without a zone. Reading them all as UTC keeps every browser on the same clock.
const time = (iso) => Date.parse(iso + "Z") / 60000;
const hm = (m) => new Date(m * 60000).toISOString().slice(11, 16);
const day = (m) => new Date(m * 60000).toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" });
const caseOf = (id) => report.cases.find((c) => c.id === id);
const configOf = (id) => report.configs.find((c) => c.id === id);
const place = (id) => { const c = configOf(id); return `${c.controller} with ${c.vehicle}`; };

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
    const r = await fetch(path, { signal: AbortSignal.timeout(60000), ...(body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }) });
    const data = await r.json().catch(() => null);
    if (!r.ok || !data) throw new Error(data?.error || "The server could not answer. Your files are still here. Try again.");
    fail("");
    return data;
  } catch (e) {
    fail(e instanceof TypeError || e.name === "TimeoutError" ? "The server did not answer. Your files are still here. Try again." : e.message);
    return null;
  } finally { busy = false; lock(); }
}
const keep = () => { try { sessionStorage.setItem(KEY, JSON.stringify(files)); } catch { /* private mode: the page still works */ } };

function take(data, text) {
  ({ files, report } = data);
  checked = files; last = text;
  $("post-box").hidden = true;
  keep(); draw();
}
async function step(path, extra, top = true) {
  const before = { files, report, last };
  const data = await call(path, { ...files, ...extra });
  if (!data) return;
  past.push(before);
  tab = NAMES.find((k) => data.files[k] !== before.files[k]) || tab;
  take(data, data.applied);
  if (top) $("verdict").scrollIntoView({ block: "nearest" });
}
const change = (fix) => step("/api/change", { fix });
async function check(text) {
  const before = { files: checked, report, last };
  const data = await call("/api/check", files);
  if (!data) return false;
  if (text) past.push(before);
  take(data, text);
  return true;
}
async function post() {
  const data = await call("/api/post", files);
  if (!data) return;
  $("post").textContent = data.text;
  $("post-box").hidden = false;
  $("post-box").scrollIntoView({ block: "nearest" });
}

function drawVerdict() {
  const r = report, all = r.tracker.all, green = r.tracker.passed === all;
  const word = { hold: `Hold ${r.candidate}`, track: `${r.candidate} is on track, not signed yet`, sign: `${r.candidate} is ready to sign` }[r.verdict];
  const tracker = `The tracker shows ${r.tracker.passed} of ${all} passed`;
  const say = r.verdict === "sign" ? `${r.excused ? `${r.counts} of ${r.counts + r.excused} results count for ${r.candidate}, ${many(r.excused, "failed test")} ${r.excused === 1 ? "ships as a known issue" : "ship as known issues"}` : `All ${r.counts} results count for ${r.candidate}`}${r.stepped ? `, ${many(r.stepped, "update")} ${r.stepped === 1 ? "goes" : "go"} through a newer version first` : ""}, and every open issue has a decision.`
    : r.verdict === "track" ? `${r.counts} of ${all} results count. The other ${r.open} fit before the go/no-go, and the last one ends ${r.end}.`
    : r.open ? `${tracker}. Only ${r.counts} of them count for ${r.candidate}.`.replace("Only 0 of them count", "None of them counts") : `${r.counts} of ${all} results count for ${r.candidate}.`;
  const part = (word, on) => { const c = r.changed.filter((x) => x.in === on).map((x) => `${x.id} (${x.title})`); return c.length ? `${word} ${c.join(" and ")}` : ""; };
  const diff = r.previous && r.changed.length ? `${r.candidate} is ${r.previous} ${[part("plus", true), part("without", false)].filter(Boolean).join(", ")}.` : "";
  const buttons = [r.play ? el("button", { type: "button", className: "main", onclick: () => step("/api/play") }, "Fill in invented results for this plan") : null,
    el("button", { type: "button", className: r.verdict === "sign" ? "main" : "", onclick: post }, "Write the status post")];
  $("verdict").className = `verdict ${r.verdict}`;
  fill("verdict", el("p", { className: "call" }, word), el("p", { className: "say" }, say),
    el("p", { className: "note" }, [`Release ${r.release}, now ${r.now}, go/no-go ${r.go}.`, diff, last && `Last change: ${last}.`, r.invented && !last.includes("invented") && "The app filled in invented results."].filter(Boolean).join(" ")),
    r.problems.length ? el("ul", { className: "problems" }, ...r.problems.map((p) => el("li", {}, el("h3", {}, p.title), el("p", {}, p.why),
      el("div", { className: "line" }, ...p.fixes.map((f, i) => el("button", { type: "button", className: i ? "" : "main", onclick: () => change(f.id) }, f.label)))))) : null,
    el("div", { className: "line next" }, ...buttons.filter(Boolean)));
  $("matrix-title").textContent = green && r.open ? `The tracker is all green. This is what counts for ${r.candidate}` : `What counts for ${r.candidate}`;
}

const WORDS = { counts: (c) => [`Counts, ${c.build}`, c.build], stepped: () => ["Stepped", "Step"], again: () => ["Run again", "Again"], missing: () => ["Never run", "Never"], failed: (c) => [`Failed, ${c.build}`, "Failed"] };
function drawMatrix() {
  const byKey = new Map(report.cells.map((c) => [`${c.case} ${c.config}`, c]));
  const shown = report.configs.filter((c) => !c.held);
  $("matrix").style.setProperty("--n", Math.max(1, shown.length));
  $("matrix").tHead.replaceChildren(el("tr", {}, el("th", {}, "Test"), ...shown.map((c) => el("th", { scope: "col" }, c.controller, el("br"), c.vehicle))));
  const rows = [];
  for (const area of ["update", "flight", "app"]) {
    const cases = report.cases.filter((c) => c.area === area && shown.some((k) => byKey.has(`${c.id} ${k.id}`)));
    if (cases.length) rows.push(el("tr", { className: "group" }, el("th", { colSpan: shown.length + 1 }, AREA[area])));
    for (const c of cases) rows.push(el("tr", {}, el("th", { scope: "row" }, c.title), ...shown.map((k) => {
      const cell = byKey.get(`${c.id} ${k.id}`);
      if (!cell) return el("td", {}, el("span", { className: "none", "aria-label": "not needed" }, "–"));
      const [long, short] = WORDS[cell.state](cell);
      const on = picked && picked.case === cell.case && picked.config === cell.config;
      return el("td", {}, el("button", { type: "button", className: `cell ${cell.state}`, "aria-pressed": String(Boolean(on)), "aria-label": `${c.title}, ${place(k.id)}: ${long}`,
        onclick: () => pick(cell, true) }, el("span", { className: "long" }, long), el("span", { className: "short" }, short)));
    })));
  }
  $("matrix").tBodies[0].replaceChildren(...rows);
}
function drawCell() {
  const cell = picked && report.cells.find((c) => c.case === picked.case && c.config === picked.config);
  if (!cell) { $("cell").replaceChildren(el("p", {}, "No test is chosen.")); return; }
  const c = caseOf(cell.case), job = report.jobs.find((j) => j.case === cell.case && j.config === cell.config), left = report.left.some((j) => j.case === cell.case && j.config === cell.config);
  const wait = time(report.window.ready) > time(report.window.from);
  const planned = job ? `Planned for ${day(time(job.start))} ${hm(time(job.start))} to ${hm(time(job.end))}, ${job.who === "unattended" ? "without a tester" : job.who}, on ${job.unit}.` : left ? "It does not fit before the go/no-go." : "";
  const enter = (status) => () => step("/api/record", { case: cell.case, config: cell.config, status }, false);
  fill("cell", el("h3", {}, c.title), el("p", { className: "where" }, `${place(cell.config)}, ${c.minutes} minutes`), el("p", {}, cell.why), planned ? el("p", {}, planned) : null,
    cell.state === "stepped" ? null : wait ? el("p", { className: "where" }, `${report.candidate} is ready to test at ${report.ready}. Results can be entered from then on.`)
      : el("div", { className: "line" }, el("button", { type: "button", onclick: enter("passed"), "aria-label": `Enter a pass on ${report.candidate}` }, `Passed on ${report.candidate}`), el("button", { type: "button", onclick: enter("failed"), "aria-label": `Enter a fail on ${report.candidate}` }, `Failed on ${report.candidate}`)));
}
function pick(cell, scroll) {
  picked = { case: cell.case, config: cell.config };
  drawMatrix(); drawCell(); drawChart();
  if (!scroll) return;
  $("matrix").querySelector("[aria-pressed=true]")?.focus({ preventScroll: true });
  $("cell").scrollIntoView({ block: "nearest" });
}

function drawChart() {
  $("plan-box").hidden = !report.jobs.length;
  if (!report.jobs.length) return;
  $("plan-lead").textContent = `${report.hours} by hand. ${report.left.length ? `${many(report.left.length, "test")} found no place.` : `The last test ends ${report.end}.`} ${report.automate}`;
  $("legend").replaceChildren(...Object.entries(AREA).filter(([a]) => report.jobs.some((j) => caseOf(j.case).area === a)).map(([a, t]) => el("li", {}, el("i", { className: a }), t)), el("li", {}, el("i", { className: "night" }), "Closed, only unattended tests run"), el("li", {}, `The line at the end is the go/no-go, ${report.go}`));
  const W = Math.max(300, $("chart").clientWidth), small = W < 600, right = 12, label = small ? 0 : 130, rowH = small ? 46 : 32, top = 26;
  const units = [...new Set(report.configs.filter((c) => !c.held).map((c) => c.controller))].flatMap((u) => [...new Set(report.jobs.map((j) => j.unit).filter((n) => n === u || n.startsWith(`${u} no. `)))].sort());
  const from = time(report.window.from), to = Math.max(time(report.window.to), from + 60), [open, close] = report.window.work;
  // Closed hours are drawn narrow, so that the working hours get the room.
  const parts = [];
  for (let d = Math.floor(from / 1440) * 1440; d < to; d += 1440) for (const [a, b, shut] of [[0, open, true], [open, close, false], [close, 1440, true]]) {
    const p = Math.max(from, d + a), q = Math.min(to, d + b);
    if (q > p) parts.push({ p, q, shut, w: (q - p) * (shut ? 0.12 : 1) });
  }
  const total = parts.reduce((s, x) => s + x.w, 0), wide = W - label - right;
  let run = label;
  for (const x of parts) { x.x = run; x.px = (x.w / total) * wide; run += x.px; }
  const X = (m) => { const x = parts.find((y) => m <= y.q) || parts.at(-1); return x.x + (x.px * Math.max(0, Math.min(x.q, m) - x.p)) / (x.q - x.p); };
  const H = top + units.length * rowH + 24, bottom = top + units.length * rowH, root = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H });
  units.forEach((u, i) => {
    const y = top + i * rowH;
    root.append(svg("rect", { x: label, y: y + (small ? 18 : 3), width: wide, height: 26, class: "row" }));
    root.append(svg("text", { x: 0, y: y + (small ? 14 : 21), class: "strong" }, small || u.length <= 17 ? u : `${u.slice(0, 9).trimEnd()}…${u.slice(-7)}`));
  });
  for (const x of parts) {
    if (x.shut) { root.append(svg("rect", { x: x.x, y: top, width: x.px, height: bottom - top, class: "night" })); continue; }
    root.append(svg("text", { x: x.x + 2, y: 16, class: "strong" }, day(x.p)));
    const every = (120 * wide) / total < 42 ? (240 * wide) / total < 42 ? 720 : 240 : 120;
    for (let m = Math.ceil(x.p / 60) * 60; m <= x.q; m += 60) {
      if ((m - (Math.floor(x.p / 1440) * 1440 + open)) % every || X(m) > W - right - 34) continue;
      root.append(svg("line", { x1: X(m), x2: X(m), y1: top, y2: bottom, class: "grid" }));
      root.append(svg("text", { x: X(m), y: H - 6 }, hm(m)));
    }
  }
  for (const j of report.jobs) {
    const a = X(time(j.start)), b = X(time(j.end)), y = top + units.indexOf(j.unit) * rowH + (small ? 18 : 3), c = caseOf(j.case), w = Math.max(3, b - a - 2);
    const on = picked && picked.case === j.case && picked.config === j.config;
    const r = svg("rect", { x: a + 1, y: y + 1, width: w, height: 24, rx: 3, class: `job ${c.area}${on ? " on" : ""}` });
    const tip = () => {
      $("tip").replaceChildren(el("b", {}, c.title), place(j.config), el("br"), `${day(time(j.start))} ${hm(time(j.start))} to ${hm(time(j.end))}`, el("br"), j.who === "unattended" ? "Runs without a tester" : j.who);
      $("tip").hidden = false;
      $("tip").style.left = `${Math.max(4, Math.min($("chart").offsetLeft + a, $("plan-box").clientWidth - 252))}px`;
      $("tip").style.top = `${$("chart").offsetTop + y + 32}px`;
    };
    r.addEventListener("pointerenter", tip); r.addEventListener("pointerleave", () => ($("tip").hidden = true));
    r.addEventListener("click", () => { pick(j, false); });
    root.append(r);
    const chars = Math.floor((w - 10) / 6.6), text = c.title.length <= chars ? c.title : chars > 6 ? c.title.slice(0, chars - 1).trimEnd() + "…" : "";
    if (text) root.append(svg("text", { x: a + 6, y: y + 17, class: "in" }, text));
  }
  root.append(svg("line", { x1: X(to), x2: X(to), y1: top - 4, y2: bottom, class: "go" }), svg("text", { x: W - right, y: 16, "text-anchor": "end", class: "strong" }, small && X(to) - parts.filter((x) => !x.shut).at(-1).x < 80 ? "" : `Go/no-go ${hm(to)}`));
  $("chart").replaceChildren(root);
  const who = [...report.people.map((p) => [p.name, p.role === "pilot" ? `${p.name}, pilot` : `${p.name}, bench`]), ["unattended", "Without a tester"]];
  $("people").replaceChildren(...who.map(([id, name]) => [name, report.jobs.filter((j) => j.who === id)]).filter(([, jobs]) => jobs.length).map(([name, jobs]) => el("div", {}, el("h3", {}, name),
    el("ol", {}, ...jobs.map((j) => el("li", {}, `${day(time(j.start))} ${hm(time(j.start))} ${caseOf(j.case).title}, ${j.unit}, ${configOf(j.config).vehicle}`))))));
}

function drawOptions() {
  $("options-box").hidden = !report.options.length;
  const best = [...report.options].sort((a, b) => !a.fix - !b.fix || a.left - b.left || a.rank - b.rank);
  $("options").tBodies[0].replaceChildren(...best.map((o) => el("tr", { className: o.fix ? "" : "no" }, el("td", {}, o.label), el("td", { "data-k": "By hand" }, `${o.hours} h`),
    el("td", { "data-k": "Do not fit", className: o.left ? "some" : "zero" }, String(o.left)), el("td", { "data-k": "Last test ends" }, o.done), el("td", {}, o.cost),
    el("td", {}, o.fix ? el("button", { type: "button", onclick: () => change(o.fix), "aria-label": `Use this: ${o.label}` }, "Use this") : null))));
}
function drawFiles() {
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  $("editor").value = files[tab];
}
function draw() {
  $("matrix-box").hidden = $("files-box").hidden = false;
  if (!picked || !report.cells.some((c) => c.case === picked.case && c.config === picked.config)) {
    const first = report.cells.find((c) => c.state === "failed") || report.cells.find((c) => c.state === "again" && / which uses /.test(c.why)) || report.cells[0];
    picked = first && { case: first.case, config: first.config };
  }
  const failed = report.cells.find((c) => c.state === "failed");
  if (failed && !report.cells.some((c) => c.state === "failed" && c.case === picked.case && c.config === picked.config)) picked = { case: failed.case, config: failed.config };
  drawVerdict(); drawMatrix(); drawCell(); drawChart(); drawOptions(); drawFiles(); lock();
}

async function copy(button, text) {
  const label = button.textContent;
  try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Copy failed, select the text"; }
  setTimeout(() => (button.textContent = label), 1800);
}
$("copy").onclick = () => copy($("copy"), $("post").textContent);
$("copy-file").onclick = () => copy($("copy-file"), files[tab]);
$("editor").oninput = () => { files = { ...files, [tab]: $("editor").value }; keep(); };
$("check").onclick = async () => { if (await check("your edited files")) $("verdict").scrollIntoView({ block: "start" }); };
$("open-file").onclick = () => $("picker").click();
$("picker").onchange = async () => {
  const f = $("picker").files[0];
  $("picker").value = "";
  if (!f) return;
  if (f.size > 600000) return fail(`${f.name} is too large. The limit is 200,000 characters.`);
  const text = await f.text();
  tab = NAMES.find((k) => f.name.toLowerCase().includes(k.slice(0, -1))) || tab;
  files = { ...files, [tab]: text };
  keep(); drawFiles(); fail("");
};
document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; drawFiles(); }));
$("undo").onclick = () => { const p = past.pop(); if (p) { ({ files, report, last } = p); checked = files; $("post-box").hidden = true; fail(""); keep(); draw(); } };
$("reset").onclick = () => start(true);
let timer;
addEventListener("resize", () => { clearTimeout(timer); timer = setTimeout(() => report && drawChart(), 120); });

async function start(fresh) {
  const before = report && { files, report, last };
  const data = await call("/api/sample");
  if (!data) {
    if (!report) $("verdict").replaceChildren(el("p", {}, "The sample did not load."), el("div", { className: "line next" }, el("button", { type: "button", className: "main", onclick: () => start(fresh) }, "Try again")));
    return;
  }
  let kept = null;
  if (!fresh) try { kept = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* unreadable: use the sample */ }
  if (before) past.push(before);
  tab = "release"; picked = null;
  take(data, "");
  if (kept && NAMES.some((k) => typeof kept[k] === "string" && kept[k] !== files[k])) {
    files = { ...files, ...Object.fromEntries(NAMES.filter((k) => typeof kept[k] === "string").map((k) => [k, kept[k]])) };
    if (!(await check(""))) drawFiles();
    keep();
  }
}
start(false);
