"use strict";
const $ = (id) => document.getElementById(id);
const NAMES = { task: "task-definition.json", tf: "platform.tf", k8s: "manifests.yaml" };
const KEY = "carryover-files";
const RESULT = {
  lost: ["Lost in the move", "bad"], new_gap: ["New duty, open", "bad"], unknown: ["Not shown in the files", "warn"],
  changed: ["Holds, new wording", "warn"], already_open: ["Open before the move", "warn"], carried: ["Carried over", "ok"],
  improved: ["Better than before", "ok"], new_ok: ["New duty, covered", "ok"],
};
const LINK = { open: ["Works", "ok"], blocked: ["Blocked", "bad"], unknown: ["Not settled", "warn"], "not needed": ["Not needed", "none"] };
const VERDICT = { stop: "Do not cut over", accept: "Needs a signature", ready: "Ready for the cutover review" };
const ROUTES = ["sgp", "netpol"];
const OPEN = ["lost", "new_gap", "unknown", "already_open"];

let files, assessed, report, fixes = {}, tab = "tf", history = [], opened = new Set(), changed = {}, last = "", busy = false, workload = null;

function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in n ? (n[k] = v) : n.setAttribute(k, v);
  n.append(...kids.filter((k) => k !== null && k !== undefined));
  return n;
}
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const tag = ([text, kind]) => el("span", { className: `tag ${kind}` }, text);

function fail(text) {
  $("error").textContent = text || "";
  $("error").hidden = !text;
  if (text) $("error").scrollIntoView({ block: "center" });
}

async function call(path, body) {
  if (busy) return null;
  busy = true;
  document.querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    const signal = AbortSignal.timeout(90000);
    const r = await fetch(path, !body ? { signal } : { signal, method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => null);
    if (!r.ok || !data) throw new Error(data?.error || "The server could not answer. Your files are still here. Try again.");
    fail("");
    return data;
  } catch (e) {
    fail(e instanceof TypeError || e.name === "TimeoutError" ? "The server did not answer. Your files are still here. Try again." : e.message);
    return null;
  } finally {
    busy = false;
    document.querySelectorAll("button").forEach((b) => (b.disabled = false));
    $("undo").disabled = !history.length;
  }
}

const body = (extra) => ({ ...files, workload, ...extra });
function keep() {
  try { sessionStorage.setItem(KEY, JSON.stringify(files)); } catch { /* private mode: the page still works */ }
}

function take(data, text) {
  files = assessed = data.files;
  report = data.report;
  changed = data.changed || {};
  last = text;
  $("record-box").hidden = true;
  keep();
  draw();
}

async function applyFix(id) {
  const before = { files, assessed, last, changed, report, workload };
  const data = await call("/api/fix", body({ fix: id }));
  if (!data) return;
  history.push(before);
  const lines = Object.values(data.changed).reduce((n, l) => n + l.length, 0);
  take(data, `${data.applied.join(", ")}. ${plural(lines, "line")} changed.`);
  tab = Object.keys(changed).find((k) => changed[k].length) || tab;
  drawFiles();
  $("top").scrollIntoView({ block: "start" });
}

const fixButton = (id, primary) => el("button", { type: "button", className: primary ? "primary" : "", onclick: () => applyFix(id) }, fixes[id]);

function nextStep() {
  const rows = [...report.controls, ...report.connections];
  const offered = [...new Set(rows.flatMap((r) => r.fixes))];
  const broken = report.connections.filter((c) => c.eks === "blocked" && c.fargate === "open");
  const repair = broken.filter((c) => c.fixes.length && !(c.fixes.includes("sgp") && offered.includes("netpol")));
  if (offered.includes("sgp") && offered.includes("netpol")) {
    return ["Decide how the network rules move", "On Fargate the task had a security group of its own. On EKS the pod leaves and enters with the node's. There are two ways to carry the old rules over, and they cost different things. Try one, then Undo and try the other.",
      [fixButton("sgp", true), fixButton("netpol")]];
  }
  if (repair.length) {
    repair.sort((a, b) => (b.id === "dns") - (a.id === "dns"));
    return [`Repair what no longer connects`, el("ul", {}, ...repair.map((c) => el("li", {}, el("b", {}, `${c.title}. `), c.why))),
      [...new Set(repair.flatMap((c) => c.fixes))].map((id, i) => fixButton(id, i === 0))];
  }
  const rest = offered.filter((id) => !["sgp", "netpol", "dbnode"].includes(id));
  if (rest.length) {
    return ["Close the gaps that need no decision", rest.map((id) => fixes[id]).join(". ") + ".",
      [el("button", { type: "button", className: "primary", onclick: () => applyFix("rest") }, rest.length === 1 ? "Apply the last fix" : `Apply the other ${rest.length} fixes`)]];
  }
  const write = el("button", { type: "button", className: "primary", onclick: writeRecord }, "Write the change record");
  if (report.verdict === "ready") {
    const old = report.counts.already_open;
    return ["Take it to review", old ? `The move opens nothing new. ${old === 1 ? "One control was" : `${old} controls were`} already open on Fargate. The record lists ${old === 1 ? "it" : "them"} for the POA&M.`
      : "Every control has a line that proves it or a new sentence for the security plan. The record lists both.", [write]];
  }
  const stuck = broken.map((c) => `${c.title}: ${c.why}`).concat(
    report.controls.filter((c) => OPEN.includes(c.result)).map((c) => `${c.control} ${c.title}: ${c.eks.why}`));
  return ["What is left needs a person", stuck.length ? el("ul", {}, ...stuck.map((x) => el("li", {}, x))) : "Some answers are not in these files.", [write]];
}

function drawTop() {
  const n = report.counts, gone = n.lost + n.new_gap;
  const bits = [gone ? `${gone} of ${report.controls.length} controls ${gone === 1 ? "is" : "are"} not met after the move.`
    : `None of the ${report.controls.length} controls is lost.`,
    `${report.broken || "No"} connection${report.broken === 1 ? "" : "s"} would fail.`];
  if (n.unknown + report.unsure) bits.push(`${plural(n.unknown + report.unsure, "answer")} not in the files.`);
  if (n.already_open) bits.push(`${plural(n.already_open, "control")} ${n.already_open === 1 ? "was" : "were"} open before the move.`);
  if (n.changed) bits.push(`${plural(n.changed, "sentence")} of the security plan must be rewritten.`);
  const [title, text, buttons] = nextStep();
  $("top").replaceChildren(
    el("div", { className: `verdict ${report.verdict}` },
      el("small", {}, `${report.service}: Fargate to cluster ${report.cluster}`), el("strong", {}, VERDICT[report.verdict]),
      el("p", {}, bits.join(" ")), last ? el("small", {}, `Last change: ${last}`) : null),
    el("div", { className: "next" }, el("small", {}, "Next step"), el("h2", {}, title), typeof text === "string" ? el("p", {}, text) : text, el("div", { className: "line" }, ...buttons)));
}

function snippet({ file, line }) {
  const rows = assessed[file].split("\n"), from = Math.max(0, line - 3), to = Math.min(rows.length, line + 2);
  const box = el("div", { className: "code", tabIndex: 0 }, el("b", {}, `${NAMES[file]}, line ${line}`));
  for (let i = from; i < to; i++) box.append(el("span", { className: i === line - 1 ? "hit" : "" }, `${String(i + 1).padStart(4)}  ${rows[i]}`));
  return box;
}
const sideBox = (title, s) => el("div", { className: "side" }, el("h3", {}, title), el("p", {}, s.why), ...s.cites.slice(0, 3).map(snippet));

function detail(c) {
  const list = el("dl");
  const add = (k, v) => v && list.append(el("dt", {}, k), el("dd", {}, v));
  const bad = OPEN.includes(c.result);
  if (bad) add("What to change", c.change);
  add(bad ? "Not yet true for the plan" : "Sentence for the plan", c.sentence);
  add("Live proof afterwards", el("code", {}, c.evidence));
  return el("div", { className: "detail" }, el("div", { className: "sides" }, sideBox("On Fargate", c.fargate), sideBox("On EKS", c.eks)),
    list, el("div", { className: "line" }, ...c.fixes.map((id, i) => fixButton(id, i === 0))));
}

function drawControls() {
  const order = ["lost", "new_gap", "unknown", "already_open", "changed", "carried", "improved", "new_ok"], risk = ["High", "Moderate", "Low"];
  const rows = [...report.controls].sort((a, b) => order.indexOf(a.result) - order.indexOf(b.result) || risk.indexOf(a.risk) - risk.indexOf(b.risk));
  $("controls").replaceChildren(...rows.map((c) => {
    const open = opened.has(c.id);
    const toggle = () => {
      open ? opened.delete(c.id) : opened.add(c.id);
      drawControls();
      document.querySelector(`[data-row="${c.id}"]`)?.focus();
    };
    const b = el("button", { type: "button", onclick: toggle, "aria-expanded": String(open), "data-row": c.id },
      el("span", { className: "num" }, c.control), el("span", { className: "title" }, c.title),
      el("span", { className: "risk" }, `${c.risk} risk`), tag(RESULT[c.result]), el("span", { className: "arrow", "aria-hidden": "true" }, "›"));
    return el("div", { className: "row" }, b, open ? detail(c) : null);
  }));
}

function drawLinks() {
  $("links").tBodies[0].replaceChildren(...report.connections.map((c) => el("tr", {}, el("td", {}, c.title), el("td", {}, tag(LINK[c.fargate])),
    el("td", {}, tag(LINK[c.eks])), el("td", {}, c.why, c.fixes.length ? el("div", { className: "line" }, ...c.fixes.map((id) => fixButton(id))) : null))));
  $("notes").replaceChildren(...report.notes.map((n) => el("li", {}, n)));
}

function ranges(list) {
  const out = [];
  for (const n of list) out.length && out.at(-1)[1] === n - 1 ? (out.at(-1)[1] = n) : out.push([n, n]);
  return out.map(([a, b]) => (a === b ? a : `${a} to ${b}`)).join(", ");
}
function drawFiles() {
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  $("editor").value = files[tab];
  const list = changed[tab] || [];
  $("changed").hidden = !list.length;
  $("changed").textContent = `The last fix changed line ${ranges(list)}.`;
  $("which").hidden = report.workloads.length < 2;
  $("workload").replaceChildren(...report.workloads.map((w) => el("option", { value: w, selected: w === report.workload }, w)));
}

function draw() {
  for (const id of ["controls-box", "links-box", "files-box"]) $(id).hidden = false;
  drawTop(); drawControls(); drawLinks(); drawFiles();
  $("undo").disabled = !history.length;
}

async function writeRecord() {
  const data = await call("/api/record", { ...assessed, workload }); // the files the verdict on the page is about
  if (!data) return;
  $("record").textContent = data.markdown;
  $("record-box").hidden = false;
  $("record-box").scrollIntoView({ block: "start" });
}

async function check(text, chosen = workload) {
  const before = { files: assessed, assessed, last, changed, report, workload };
  const data = await call("/api/assess", body({ workload: chosen }));
  if (!data) return drawFiles();
  workload = chosen;
  if (text) history.push(before);
  take(data, text);
}

$("editor").addEventListener("input", () => { files = { ...files, [tab]: $("editor").value }; keep(); });
$("check").onclick = () => { opened.clear(); check("Your files were checked."); };
$("workload").onchange = (e) => check(`Workload ${e.target.value} was checked.`, e.target.value);
document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; drawFiles(); }));
$("open").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  if (f.size > 80000) return fail(`${f.name} is larger than 80,000 characters.`);
  const text = await f.text();
  tab = /\.json$/i.test(f.name) ? "task" : /\.tf$/i.test(f.name) ? "tf" : /\.ya?ml$/i.test(f.name) ? "k8s" : tab;
  files = { ...files, [tab]: text };
  keep();
  drawFiles();
  $("changed").hidden = false;
  $("changed").textContent = `${f.name} is loaded. Press Check these files.`;
};
$("undo").onclick = () => {
  const h = history.pop();
  if (!h) return;
  ({ files, assessed, last, changed, report, workload } = h);
  $("record-box").hidden = true;
  fail(""); keep(); draw();
};
$("reset").onclick = () => start(true);
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("record").textContent); $("copy").textContent = "Copied"; }
  catch { getSelection().selectAllChildren($("record")); $("copy").textContent = "Selected, press Ctrl+C"; }
  setTimeout(() => ($("copy").textContent = "Copy the record"), 2000);
};
$("save").onclick = () => {
  const url = URL.createObjectURL(new Blob([$("record").textContent], { type: "text/plain" }));
  el("a", { href: url, download: `impact-analysis-${report.service}.txt` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

async function start(fresh) {
  const before = { files, assessed, last, changed, report, workload };
  const data = await call("/api/sample");
  if (!data) return;
  fixes = data.fixes;
  if (fresh && report) history.push(before);
  opened = new Set(); workload = null; tab = "tf";
  let kept = null;
  if (!fresh) try { kept = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* unreadable: use the sample */ }
  take(data, fresh && history.length ? "The sample is back. Undo returns to your files." : "");
  if (kept && ["task", "tf", "k8s"].some((k) => kept[k] !== files[k])) { files = { ...files, ...kept }; await check(""); if (report === data.report) drawFiles(); }
}
start(false);
