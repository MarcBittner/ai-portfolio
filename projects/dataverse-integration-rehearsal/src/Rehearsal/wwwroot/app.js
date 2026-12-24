import { draw } from "./chart.js";
import { clock, esc, num } from "./text.js";

const $ = (id) => document.getElementById(id);
const JOB = [
  ["name", "Name", "text"], ["table", "Table", "text"], ["changes", "Row changes", "number"], ["changedTwice", "Of these, second changes to a record", "number"],
  ["startsAt", "Starts at", "time"], ["arriveOverMinutes", "Changes arrive over (minutes, 0 = all at the start)", "number"], ["deadlineMinutes", "Time allowed (minutes)", "number"],
  ["logicMsPerRow", "Plug-in time (ms per row)", "number"], ["logicCanWait", "Plug-in logic can wait until after the load", "checkbox"],
  ["allowedAppUsers", "Application users the client allows", "number"], ["lostReplyEvery", "One reply lost in every (writes, 0 = none)", "number"],
  ["outageAtMinute", "Outage starts after (minutes)", "number"], ["outageMinutes", "Outage lasts (minutes)", "number"],
  ["earlyRows", "Rows ahead of their parent record", "number"], ["parentDelayMinutes", "Parent arrives after (minutes)", "number"],
];
const DESIGN = [
  ["route", "Route", { worker: "Queue + C# worker", flow: "Cloud flow" }],
  ["write", "Write", { lookupThenWrite: "Look up, then write", upsert: "Upsert (alternate key)", upsertMultiple: "UpsertMultiple (alternate key)" }],
  ["batchSize", "Rows per call", "number"], ["parallel", "Parallel workers", "number"], ["appUsers", "Application users", "number"],
  ["logic", "Plug-in logic", { inSave: "In every save", bulkPlugin: "Rewritten for bulk", afterLoad: "After the load (bypass)" }],
  ["lanes", "Order", { false: "Any worker, any order", true: "One lane per record" }],
  ["throttle", "On 429 or outage", { fixedRetries: "4 tries, 5 seconds apart", honourRetryAfter: "Wait as Retry-After says" }],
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

const WHOLE = ["changes", "changedTwice", "allowedAppUsers", "lostReplyEvery", "earlyRows", "batchSize", "parallel", "appUsers", "requestsPerWindow", "concurrentRequests", "flowRequestsPerDay", "flowActionsPerRow"];

let samples = [], defaults = {}, state = {}, turn = 0;
const copy = (o) => JSON.parse(JSON.stringify(o));
const body = (extra = {}) => ({ job: state.job, design: state.design, assumptions: state.assumptions, ...extra });

async function send(path, data) {
  let r;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) });
  } catch {
    throw away();
  }
  if (r.ok) return r;
  if (r.status === 413) throw new Error("That is more than 2 MB. Use a shorter log.");
  const e = await r.json().catch(() => null);
  if (r.status === 409 || !e?.errors) throw away(e?.errors?.join(" "));
  throw new Error(e.errors.join(" "));
}

const away = (message = "The app did not answer. Your inputs are still here.") => Object.assign(new Error(message), { away: true });

function keep() {
  try { sessionStorage.setItem("work", JSON.stringify({ id: state.id, job: state.job, design: state.design, assumptions: state.assumptions })); } catch { /* storage can be blocked */ }
}

function kept() {
  try {
    const w = JSON.parse(sessionStorage.getItem("work"));
    const s = samples.find((x) => x.id === w.id);
    return { id: s.id, job: { ...s.job, ...w.job }, design: { ...s.draft, ...w.design }, assumptions: { ...defaults, ...w.assumptions } };
  } catch { return null; }
}

function showProblem(message) {
  $("problem").hidden = !message;
  $("problem").textContent = message ?? "";
}

function open(id, work) {
  const s = samples.find((x) => x.id === id);
  state = { id, job: copy(s.job), design: copy(s.draft), assumptions: copy(defaults), verdict: null, before: null, advice: null, ...work };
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
    const whole = WHOLE.includes(key);
    if (el.value === "" || !Number.isFinite(el.valueAsNumber) || (whole && (!Number.isInteger(el.valueAsNumber) || Math.abs(el.valueAsNumber) > 2e9))) {
      showProblem(`${el.labels[0].textContent} needs a ${whole ? "whole " : ""}number.${state.verdict ? ` The results below still use ${num(state[group][key])}.` : ""}`);
      return;
    }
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
  keep();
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
    $("verdict").innerHTML = e.away
      ? `<h2>Not rehearsed</h2><p>${esc(e.message)}</p><div class="row"><button type="button" class="main" id="again">Try again</button></div>`
      : "<h2>Not rehearsed</h2><p>Correct the input named below. The results on this page are cleared until then.</p>";
    if (e.away) showProblem();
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
    <div class="counts" aria-label="Records and calls">${count(o.missing, "never up to date")}${count(o.duplicates, "duplicates")}${count(o.stale, "hold an old value")}${count(o.late, "up to date too late")}
      <div><b>${num(o.throttled)}</b><span>calls refused (429)</span></div><div><b>${num(v.days)}</b><span>build days</span></div></div>
    <div class="row"><button type="button" class="main" id="advise">Find the cheapest design that passes</button>
      <button type="button" id="record">Download decision record</button></div>`;
  $("findings").innerHTML = v.findings.length === 0
    ? `<p class="ok">✓ Nothing. Each record arrives once, in time, with its newest value.</p>${o.logicStillToRun ? `<p>The plug-in logic still has to run for ${num(o.logicStillToRun)} written rows. The catch-up job does that.</p>` : ""}`
    : v.findings.map((f) => `<div class="finding"><div class="head"><h3>✕ ${esc(f.title)}</h3>${f.key == null ? "" : `<button type="button" data-trace="${f.key}" data-id="${f.id}" aria-expanded="false">Show one record</button>`}</div>
        <p>${esc(f.why)}</p><div data-out="${f.id}"></div></div>`).join("");
  $("bottleneck").textContent = v.bottleneck;
  const lowest = Math.min(...v.caps.map((c) => c.rowsPerSecond));
  $("caps").innerHTML = `<div class="wide"><table class="tight"><tr><th>Limit</th><th class="num">Rows a second</th><th>Worked out from</th></tr>${v.caps.map((c) =>
    `<tr class="${c.rowsPerSecond === lowest ? "low" : ""}"><td>${esc(c.name)}${c.rowsPerSecond === lowest ? " <b>(lowest)</b>" : ""}</td><td class="num">${num(c.rowsPerSecond)}</td><td>${esc(c.working)}</td></tr>`).join("")}
    <tr><td><b>Needed</b></td><td class="num"><b>${num(v.neededPerSecond)}</b></td><td>${state.job.arriveOverMinutes > 0 ? "to keep up with the changes" : "to be in time"}</td></tr></table></div>`;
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
  $("advice").innerHTML = (a.changed ? `<p>The job now assumes: <b>${esc(a.changed)}</b>.</p>` : "") + (a.design
    ? `<h2>Cheapest design that passes: ${num(a.days)} build days</h2><p>${esc(a.words[0].toUpperCase() + a.words.slice(1))}.</p>
       <p class="hint">${num(a.considered)} kinds of design compared, cheapest first, in ${num(a.rehearsed)} rehearsals with 25, 100 or 200 rows a call and 4 to 192 workers. Sizes that could not be in time even without a fault were left out.</p>
       <div class="row">${same ? `<span class="ok">✓ This is the design on screen.</span>` : `<button type="button" class="main" id="use">Use this design</button>`}</div>
       <h3>Why each part is in it</h3><div class="wide"><table class="tight"><tr><th>Part</th><th>Instead</th><th>Same job with that instead</th></tr>
       ${a.parts.map((p) => `<tr><td>${esc(p.name)}</td><td>${esc(p.without)}</td><td class="${p.stillPasses ? "ok" : "fail"}">${esc(p.result)}</td></tr>`).join("")}</table></div>${unlocks}`
    : `<h2>No design passes under these rules</h2><p>${num(a.considered)} kinds of design compared with 25, 100 or 200 rows a call and 4 to 192 workers. ${a.rehearsed ? `${num(a.rehearsed)} rehearsals, none passed.` : "None could be in time even without a fault."} ${a.unlocks.length ? "Something has to give:" : "None of the usual concessions is enough either. Split the load or cut the plug-in time."}</p>${unlocks}`);
}

async function advise(changed) {
  const mine = turn, button = $("advise");
  button.disabled = true;
  button.textContent = "Comparing designs, a few seconds...";
  try {
    const a = await (await send("api/advise", { job: state.job, assumptions: state.assumptions })).json();
    if (mine !== turn) return;
    state.advice = { ...a, changed };
    showAdvice();
    $("advice").scrollIntoView({ behavior: "smooth", block: "start" });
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
      <p class="hint">Left out: nested steps ${num(r.nestedSkipped)} (already inside an outer step), background steps ${num(r.asyncSkipped)}, bulk saves ${num(r.bulkSavesSkipped)}.</p>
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
    const u = state.advice.unlocks[b.dataset.unlock];
    await setJob(u.job);
    if (state.verdict) await advise(u.change);
  } else if (b.dataset.trace) trace(b);
  else if (b.id === "again") rehearse();
  else if (b.id === "logsample") {
    try {
      const r = await fetch("sample-trace-log.csv");
      if (!r.ok) throw away();
      $("csv").value = (await r.text()).replaceAll(",salesorder,", `,${state.job.table},`);
      $("logout").innerHTML = "";
    } catch { $("logout").innerHTML = `<p class="fail">The app did not answer. Try again.</p>`; }
  }
  else if (b.id === "logread") readLog();
  else if (b.id === "uselog") setJob({ logicMsPerRow: Number(b.dataset.ms) });
});
for (const g of ["job", "design", "assumptions"]) {
  $(g).addEventListener("change", (e) => edited(g, e));
  $(g).addEventListener("submit", (e) => e.preventDefault());
}
$("logfile").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (f?.size > 1_900_000) $("logout").innerHTML = `<p class="fail">That file is more than 1.9 MB. Use a shorter log.</p>`;
  else if (f) { $("csv").value = await f.text(); readLog(); }
  e.target.value = "";
});

try {
  const r = await (await fetch("api/samples")).json();
  samples = r.samples;
  defaults = r.assumptions;
  const work = kept();
  await open(work?.id ?? samples[0].id, work);
  let wide = $("chart").clientWidth;
  addEventListener("resize", () => {
    if ($("chart").clientWidth === wide || !state.verdict) return;
    wide = $("chart").clientWidth;
    draw($("chart"), state.job, line(state.verdict), state.before);
  });
} catch {
  $("verdict").innerHTML = `<h2>The app did not answer</h2><p>It may still be starting.</p><div class="row"><button type="button" class="main" id="reload">Reload the page</button></div>`;
  $("reload").addEventListener("click", () => location.reload());
}
