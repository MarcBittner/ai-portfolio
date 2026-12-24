import { draw } from "./chart.js";
import { clock, esc, num } from "./text.js";

const $ = (id) => document.getElementById(id);
const JOB = [
  ["name", "Name", "text"], ["table", "Table", "text"], ["changes", "Row changes", "number"], ["changedTwice", "Of these, second changes to a record", "number"],
  ["startsAt", "Starts at", "time"], ["arriveOverMinutes", "Made over (minutes, 0 = all waiting)", "number"], ["deadlineMinutes", "Time allowed (minutes)", "number"],
  ["logicMsPerRow", "Plug-in time (ms per row)", "number"], ["logicCanWait", "Plug-in logic can wait until after the load", "checkbox"],
  ["allowedAppUsers", "Application users the client allows", "number"], ["lostReplyEvery", "One lost reply per (writes, 0 = none)", "number"],
  ["outageAtMinute", "Outage starts after (minutes)", "number"], ["outageMinutes", "Outage lasts (minutes)", "number"],
  ["earlyRows", "Rows ahead of their parent record", "number"], ["parentDelayMinutes", "Parent arrives after (minutes)", "number"],
];
const DESIGN = [
  ["route", "Route", { worker: "Queue + C# worker", flow: "Cloud flow" }],
  ["write", "Write", { lookupThenWrite: "Look up, then write", upsert: "Upsert (alternate key)", upsertMultiple: "UpsertMultiple (alternate key)" }],
  ["batchSize", "Rows per call", "number"], ["parallel", "In parallel", "number"], ["appUsers", "Application users", "number"],
  ["logic", "Plug-in logic", { inSave: "In every save", bulkPlugin: "Rewritten for bulk", afterLoad: "After the load (bypass)" }],
  ["lanes", "Order", { false: "Any worker, any order", true: "One lane per record" }],
  ["throttle", "On 429", { fixedRetries: "4 tries, 5 seconds apart", honourRetryAfter: "Wait as Retry-After says" }],
  ["failedRows", "Failed rows", { park: "Park the whole call", splitAndReplay: "Split, park, replay" }],
];
const ASSUME = [
  ["Platform limits, per application user", [["requestsPerWindow", "Requests per 5 minutes"], ["execSecondsPerWindow", "Execution time per 5 minutes (s)"], ["concurrentRequests", "Calls at once"],
    ["saveTimeoutSeconds", "Longest save (s)"], ["flowRequestsPerDay", "Flow: Power Platform requests a day"]]],
  ["Timings", [["requestMs", "Each request (ms)"], ["singleRowMs", "Row written alone (ms)"], ["bulkRowMs", "Row written in bulk (ms)"], ["lookupMs", "Lookup (ms)"], ["networkMs", "Network (ms)"],
    ["bulkLogicPercent", "Rewritten plug-in, % of today's time"], ["flowOverheadMs", "Flow overhead per row (ms)"], ["flowActionsPerRow", "Flow actions per row"],
    ["replyTimeoutSeconds", "Worker waits for a reply (s)"], ["replayEveryMinutes", "Replay parked rows every (minutes)"]]],
  ["Build days", [["daysWorker", "Queue and worker"], ["daysFlow", "Cloud flow"], ["daysAlternateKey", "Alternate key and clean-up"], ["daysBulkWrite", "Bulk calls"], ["daysLanes", "Lanes"],
    ["daysSplitReplay", "Split and replay"], ["daysBulkPlugin", "Rewrite the plug-in for bulk"], ["daysCatchUp", "Catch-up job"], ["daysPerExtraUser", "Each extra application user"]]],
];

let samples = [], defaults = {}, state = {}, turn = 0;
const copy = (o) => JSON.parse(JSON.stringify(o));
const body = (extra = {}) => ({ job: state.job, design: state.design, assumptions: state.assumptions, ...extra });

async function send(path, data) {
  let r;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) });
  } catch {
    throw new Error("The app did not answer. Your inputs are still here, try again.");
  }
  if (r.ok) return r;
  if (r.status === 413) throw new Error("That is more than 2 MB. Use a shorter log.");
  const e = await r.json().catch(() => null);
  throw new Error(e?.errors?.join(" ") ?? `The app answered ${r.status}.`);
}

function showProblem(message) {
  $("problem").hidden = !message;
  $("problem").textContent = message ?? "";
}

function open(id) {
  const s = samples.find((x) => x.id === id);
  state = { id, job: copy(s.job), design: copy(s.draft), assumptions: copy(defaults), verdict: null, before: null, advice: null };
  $("csv").value = "";
  $("logout").innerHTML = "";
  $("logbox").open = false;
  forms();
  return rehearse();
}

function field(group, [key, label, type], value) {
  const id = `${group}-${key}`;
  if (typeof type === "object")
    return `<div class="field"><label for="${id}">${label}</label><select id="${id}" data-key="${key}">${Object.entries(type).map(([v, t]) =>
      `<option value="${v}" ${String(value) === v ? "selected" : ""}>${t}</option>`).join("")}</select></div>`;
  const attrs = type === "checkbox" ? (value ? "checked" : "") : `value="${esc(value)}" ${type === "number" ? 'min="0" step="any" inputmode="decimal"' : ""}`;
  return `<div class="field ${type}"><label for="${id}">${label}</label><input id="${id}" data-key="${key}" type="${type}" ${attrs}></div>`;
}

function forms() {
  $("samples").innerHTML = samples.map((s) => `<button type="button" data-id="${s.id}" aria-pressed="${s.id === state.id}">${esc(s.label)}</button>`).join("");
  $("job").innerHTML = JOB.map((f) => field("job", f, state.job[f[0]])).join("");
  $("design").innerHTML = DESIGN.map((f) => field("design", f, state.design[f[0]])).join("");
  $("assumptions").innerHTML = ASSUME.map(([title, rows]) => `<h3>${title}</h3>` + rows.map(([k, l]) => field("assumptions", [k, l, "number"], state.assumptions[k])).join("")).join("");
  settle();
}

function settle() {
  const flow = state.design.route === "flow";
  $("design-batchSize").disabled = state.design.write !== "upsertMultiple";
  for (const [id, off] of [["design-lanes", ["true"]], ["design-write", ["upsertMultiple"]], ["design-logic", ["afterLoad", "bulkPlugin"]]])
    for (const o of $(id).options) if (off.includes(o.value)) o.disabled = flow || (o.value === "bulkPlugin" && state.design.write !== "upsertMultiple");
  $("design-appUsers").disabled = flow;
}

function edited(group, e) {
  const el = e.target, key = el.dataset.key;
  if (!key) return;
  let value = el.type === "checkbox" ? el.checked : el.value;
  if (el.type === "number") {
    if (el.value === "" || !Number.isFinite(el.valueAsNumber)) { showProblem(`${el.labels[0].textContent} needs a number.`); return; }
    value = el.valueAsNumber;
  }
  if (key === "lanes") value = value === "true";
  state[group] = { ...state[group], [key]: value };
  if (group === "design") {
    const d = state.design;
    if (d.route === "flow") Object.assign(d, { write: d.write === "upsertMultiple" ? "upsert" : d.write, lanes: false, logic: "inSave", appUsers: 1, parallel: Math.min(50, d.parallel) });
    if (d.write !== "upsertMultiple") { d.batchSize = 1; if (d.logic === "bulkPlugin") d.logic = "inSave"; }
    else if (key === "write") d.batchSize = 100;
    for (const f of DESIGN) $(`design-${f[0]}`).value = String(d[f[0]]);
    settle();
  } else state.advice = null;
  state.before = null;
  rehearse();
}

async function rehearse() {
  const mine = ++turn;
  $("verdict").classList.add("busy");
  try {
    const v = await (await send("api/rehearse", body())).json();
    if (mine !== turn) return;
    state.verdict = v;
    showProblem();
    show();
  } catch (e) {
    if (mine !== turn) return;
    state.verdict = null;
    showProblem(e.message);
    $("verdict").className = "verdict";
    $("verdict").innerHTML = "<h2>Not rehearsed</h2><p>Correct the input named below. The results on this page are cleared until then.</p>";
    for (const id of ["findings", "chart", "caps", "bottleneck"]) $(id).innerHTML = "";
    $("advice").hidden = true;
  }
  if (mine === turn) $("verdict").classList.remove("busy");
}

const line = (v) => ({ series: v.outcome.series, step: v.outcome.seriesStepMinutes, end: v.outcome.finishedMinute });

function show() {
  const v = state.verdict, o = v.outcome;
  $("verdict").className = `verdict ${v.passes ? "good" : "bad"}`;
  const count = (n, label) => `<div class="${n ? "hit" : ""}"><b>${num(n)}</b><span>${label}</span></div>`;
  $("verdict").innerHTML = `<h2>${v.passes ? "✓" : "✕"} ${esc(v.headline)}</h2><p>${esc(v.summary)}${v.passes ? "" : ` ${esc(v.bottleneck)}`}</p>
    <div class="counts">${count(o.missing, "changes missing")}${count(o.duplicates, "duplicate records")}${count(o.stale, "old values kept")}${count(o.late, "too late")}
      <div><b>${num(o.throttled)}</b><span>calls refused with 429</span></div><div><b>${num(v.days)}</b><span>build days</span></div></div>
    <div class="row"><button type="button" class="main" id="advise">Find the cheapest design that passes</button>
      <button type="button" id="record">Download decision record</button></div>`;
  $("findings").innerHTML = v.findings.length === 0
    ? `<p class="ok">✓ Nothing. Every change arrives once, in time, and the newest value wins.</p>${o.logicStillToRun ? `<p>The plug-in logic still has to run for ${num(o.logicStillToRun)} written rows. The catch-up job does that.</p>` : ""}`
    : v.findings.map((f) => `<div class="finding"><div class="head"><h3>✕ ${esc(f.title)}</h3>${f.key == null ? "" : `<button type="button" data-trace="${f.key}" data-id="${f.id}" aria-expanded="false">Show one record</button>`}</div>
        <p>${esc(f.why)}</p><div data-out="${f.id}"></div></div>`).join("");
  $("bottleneck").textContent = v.bottleneck;
  const lowest = Math.min(...v.caps.map((c) => c.rowsPerSecond));
  $("caps").innerHTML = `<div class="wide"><table class="tight"><tr><th>Limit</th><th class="num">Rows a second</th><th>Worked out from</th></tr>${v.caps.map((c) =>
    `<tr class="${c.rowsPerSecond === lowest ? "low" : ""}"><td>${esc(c.name)}${c.rowsPerSecond === lowest ? " <b>(lowest)</b>" : ""}</td><td class="num">${num(c.rowsPerSecond)}</td><td>${esc(c.working)}</td></tr>`).join("")}
    <tr><td><b>Needed</b></td><td class="num"><b>${num(v.neededPerSecond)}</b></td><td>to be in time</td></tr></table></div>`;
  draw($("chart"), state.job, line(v), state.before);
  showAdvice();
}

function showAdvice() {
  const a = state.advice;
  $("advice").hidden = !a;
  if (!a) return;
  const same = a.design && JSON.stringify(a.design) === JSON.stringify(state.design);
  const unlocks = a.unlocks.length === 0 ? "" : `<h3>${a.design ? "What would make it cheaper" : "What would make it possible"}</h3><div class="wide"><table class="tight"><tr><th>If the client agrees that</th><th class="num">Build days</th><th></th></tr>
    ${a.unlocks.map((u, i) => `<tr><td>${esc(u.change)}<br><span class="hint">${esc(u.words)}</span></td><td class="num">${num(u.days)}</td><td><button type="button" data-unlock="${i}">Try it</button></td></tr>`).join("")}</table></div>`;
  $("advice").innerHTML = a.design
    ? `<h2>Cheapest design that passes: ${num(a.days)} build days</h2><p>${esc(a.words[0].toUpperCase() + a.words.slice(1))}.</p>
       <p class="hint">${num(a.considered)} kinds of design compared, cheapest first. ${num(a.rehearsed)} were fast enough on paper and were rehearsed.</p>
       <div class="row">${same ? `<span class="ok">✓ This is the design on screen.</span>` : `<button type="button" class="main" id="use">Use this design</button>`}</div>
       <h3>Why each part is in it</h3><div class="wide"><table class="tight"><tr><th>Part</th><th>Instead</th><th>Same job with that instead</th></tr>
       ${a.parts.map((p) => `<tr><td>${esc(p.name)}</td><td>${esc(p.without)}</td><td class="${p.stillPasses ? "ok" : "fail"}">${esc(p.result)}</td></tr>`).join("")}</table></div>${unlocks}`
    : `<h2>No design passes under these rules</h2><p>${num(a.considered)} kinds of design compared, ${num(a.rehearsed)} rehearsed. ${a.unlocks.length ? "Something has to give:" : "None of the usual concessions is enough either. Split the load or cut the plug-in time."}</p>${unlocks}`;
}

async function advise() {
  const mine = turn, button = $("advise");
  button.disabled = true;
  button.textContent = "Comparing designs...";
  try {
    const a = await (await send("api/advise", { job: state.job, assumptions: state.assumptions })).json();
    if (mine !== turn) return;
    state.advice = a;
    showAdvice();
    $("advice").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (e) {
    if (mine === turn) showProblem(e.message);
  }
  if (button.isConnected) {
    button.disabled = false;
    button.textContent = "Find the cheapest design that passes";
  }
}

async function trace(button) {
  const out = document.querySelector(`[data-out="${button.dataset.id}"]`);
  if (button.getAttribute("aria-expanded") === "true") {
    out.innerHTML = "";
    button.setAttribute("aria-expanded", "false");
    button.textContent = "Show one record";
    return;
  }
  const mine = turn;
  button.disabled = true;
  try {
    const t = await (await send("api/trace", body({ key: Number(button.dataset.trace) }))).json();
    if (mine !== turn) return;
    out.innerHTML = `<p><b>Record ${esc(t.record)}, call by call</b></p><div class="wide"><table class="tight mono"><tr><th>Time</th><th>Who</th><th>Call</th><th>Answer</th><th>What happened</th></tr>${t.lines.map((l) =>
      `<tr><td>${clock(state.job, l.minute, true)}</td><td>${esc(l.actor)}</td><td>${esc(l.text)}</td><td>${esc(l.result)}</td><td>${esc(l.note)}</td></tr>`).join("")}</table></div>`;
    button.setAttribute("aria-expanded", "true");
    button.textContent = "Hide record";
  } catch (e) { showProblem(e.message); }
  button.disabled = false;
}

async function record() {
  try {
    const text = await (await send("api/decision-record", body())).text();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    a.download = "decision-record.md";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  } catch (e) { showProblem(e.message); }
}

async function readLog() {
  const out = $("logout");
  try {
    const r = await (await send("api/trace-log", { csv: $("csv").value, table: state.job.table })).json();
    out.innerHTML = `<p><b>${num(r.meanMs)} ms per saved row</b> on average, ${num(r.p90Ms)} ms at the 90th percentile, from ${num(r.saves)} saves.</p>
      <p class="hint">Left out: ${num(r.nestedSkipped)} nested steps (already inside an outer step), ${num(r.asyncSkipped)} background steps, ${num(r.bulkSavesSkipped)} bulk saves.</p>
      <div class="wide"><table class="tight"><tr><th>Step</th><th>Message</th><th class="num">Average ms</th></tr>${r.steps.map((s) => `<tr><td>${esc(s.step)}</td><td>${esc(s.message)}</td><td class="num">${num(s.averageMs)}</td></tr>`).join("")}</table></div>
      <div class="row"><button type="button" class="main" id="uselog" data-ms="${r.meanMs}">Use ${num(r.meanMs)} ms</button></div>`;
  } catch (e) { out.innerHTML = `<p class="fail">${esc(e.message)}</p>`; }
}

function setJob(change) {
  state.job = { ...state.job, ...change };
  state.advice = null;
  state.before = null;
  forms();
  return rehearse();
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.id === "reset") open(state.id ?? samples[0].id);
  else if (b.parentElement.id === "samples") open(b.dataset.id);
  else if (b.id === "advise") advise();
  else if (b.id === "record") record();
  else if (b.id === "use") {
    state.before = state.verdict && line(state.verdict);
    state.design = copy(state.advice.design);
    forms();
    await rehearse();
    $("verdict").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else if (b.dataset.unlock) {
    await setJob(state.advice.unlocks[b.dataset.unlock].job);
    if (state.verdict) await advise();
  } else if (b.dataset.trace) trace(b);
  else if (b.id === "logsample") $("csv").value = await (await fetch("sample-trace-log.csv")).text();
  else if (b.id === "logread") readLog();
  else if (b.id === "uselog") setJob({ logicMsPerRow: Number(b.dataset.ms) });
});
for (const g of ["job", "design", "assumptions"]) {
  $(g).addEventListener("change", (e) => edited(g, e));
  $(g).addEventListener("submit", (e) => e.preventDefault());
}
$("logfile").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (f) { $("csv").value = await f.text(); readLog(); }
  e.target.value = "";
});

try {
  const r = await (await fetch("api/samples")).json();
  samples = r.samples;
  defaults = r.assumptions;
  await open(samples[0].id);
} catch {
  showProblem("The app did not answer. Reload the page.");
}
