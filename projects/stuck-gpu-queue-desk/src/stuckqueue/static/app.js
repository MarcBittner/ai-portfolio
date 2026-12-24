"use strict";
const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const n = (v) => Number(v).toLocaleString("en-US");
const pct = (v, d = 0) => `${(v * 100).toFixed(d)}%`;

let state = {};
let turn = 0;

function fresh(incident) {
  return { incident, dump: null, log: null, settings: {}, view: null, options: null, steps: [], rehearsal: null, after: null };
}

function body(extra = {}) {
  const source = state.dump !== null ? { dump: state.dump, log: state.log } : { incident: state.incident };
  return JSON.stringify({ ...source, settings: state.settings, ...extra });
}

async function ask(path, extra) {
  let r;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: body(extra) });
  } catch {
    throw new Error("The server did not answer. Press the button again in a few seconds.");
  }
  const text = await r.text();
  let data;
  try { data = JSON.parse(text); } catch { throw new Error(`The server answered ${r.status}. Press the button again.`); }
  if (!r.ok) throw new Error(data.error || `The server answered ${r.status}.`);
  return data;
}

function say(message) {
  $("#error").textContent = message || "";
  $("#error").hidden = !message;
  if (message) $("#error").scrollIntoView({ block: "nearest" });
}

// Answers that arrive after the visitor has moved on are dropped.
async function busy(work) {
  const mine = ++turn;
  say("");
  $("main").classList.add("busy");
  try {
    const show = await work();
    if (mine === turn && show) show();
  } catch (e) {
    if (mine === turn) say(e.message);
  } finally {
    if (mine === turn) $("main").classList.remove("busy");
  }
}

function tab(name) {
  $$("#tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === name));
  $$("[data-panel]").forEach((p) => { p.hidden = p.dataset.panel !== name; });
  $("#next").hidden = name !== "now";
  state.tab = name;
  if (name === "now" && state.view) drawCharts();
  fill();
}

// Every incident and step has its own address, so Back, Forward and Reload stay in the desk.
let ownQueue = null;
function remember() {
  const hash = `#${state.dump !== null ? "own" : state.incident}/${state.tab}`;
  if (location.hash !== hash) history.pushState(null, "", hash);
}

function follow() {
  const [id, step] = location.hash.slice(1).split("/");
  const name = $$("#tabs button").some((b) => b.dataset.tab === step) ? step : "now";
  if (id === "own" && ownQueue) {
    if (state !== ownQueue) { state = ownQueue; mark("own"); $("#own").hidden = true; turn++; $("main").classList.remove("busy"); say(""); redraw(); }
    return tab(name);
  }
  const known = $$("#incidents button").map((b) => b.dataset.id).filter((x) => x !== "own");
  const next = known.includes(id) ? id : known[0];
  if (state.dump === null && state.incident === next && state.view) return tab(name);
  state.tab = name;
  choose(next);
  tab(name);
}

function fill() {
  if (!state.view) return;
  if (state.tab === "ways" && !state.options) busy(async () => { const o = await ask("/api/options"); return () => { state.options = o; drawOptions(); }; });
  if (state.tab === "drain" && !state.rehearsal) rehearse([]);
  if (state.tab === "after" && !state.after) replay();
}

function load(settings = state.settings) {
  busy(async () => {
    const v = await ask("/api/queue", { settings });
    return () => {
      Object.assign(state, { settings, view: v, options: null, rehearsal: null, after: null, steps: [] });
      drawNow();
      fill();
    };
  });
}

function hover(el, html) {
  const tip = $("#tip");
  const move = (e) => {
    tip.innerHTML = html;
    tip.hidden = false;
    tip.style.left = `${Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8)}px`;
    tip.style.top = `${Math.max(8, e.clientY - tip.offsetHeight - 10)}px`;
  };
  el.addEventListener("pointermove", move);
  el.addEventListener("pointerleave", () => { tip.hidden = true; });
}

function bars(host, rows, { height, label, top, parts, tip }) {
  const W = host.clientWidth || 720, L = 46, R = 8, T = 20, B = 20;
  const every = Math.ceil(52 / ((W - L - R) / rows.length));
  const x = (i) => L + (i * (W - L - R)) / rows.length;
  const w = (W - L - R) / rows.length;
  const y = (v) => T + (height - T - B) * (1 - v / top);
  let s = `<svg viewBox="0 0 ${W} ${height}" role="img" aria-label="${esc(label)}"><text x="${L}" y="12">${esc(label)}</text>`;
  for (const v of [0, top / 2, top]) s += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#e4e7ea"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${n(Math.round(v))}</text>`;
  rows.forEach((r, i) => {
    let base = 0;
    for (const [key, colour] of parts) {
      if (r[key] <= 0) continue;
      const h = y(base) - y(base + r[key]);
      s += `<rect x="${x(i) + 1}" y="${y(base + r[key])}" width="${Math.max(1, w - 2)}" height="${Math.max(0.5, h - (base ? 1.5 : 0))}" rx="2" fill="${colour}"/>`;
      base += r[key];
    }
    if (i % every === 0 && x(i) + 34 < W) s += `<text x="${x(i)}" y="${height - 5}">${r.at}</text>`;
    s += `<rect class="hit" x="${x(i)}" y="${T}" width="${w}" height="${height - T - B}" fill="transparent"/>`;
  });
  host.innerHTML = `${s}</svg>`;
  $$(".hit", host).forEach((el, i) => hover(el, tip(rows[i])));
}

function nice(v) {
  const p = 10 ** Math.floor(Math.log10(Math.max(v, 1)));
  return [1, 2, 4, 5, 10].map((m) => m * p).find((m) => m >= v);
}

function drawCharts() {
  const v = state.view;
  const minutes = v.minutes;
  const css = getComputedStyle(document.documentElement);
  const colour = (c) => css.getPropertyValue(c).trim();
  bars($("#gpu-chart"), minutes, {
    height: 260, label: "GPU minutes finished in each minute", top: Math.max(4, Math.ceil(Math.max(...minutes.map((m) => m.useful + m.late), v.gpus) / 4) * 4),
    parts: [["useful", colour("--useful")], ["late", colour("--dead")]],
    tip: (m) => `${m.at}<br><b>${m.useful.toFixed(1)}</b> GPU min in time<br><b>${m.late.toFixed(1)}</b> GPU min too late<br>${m.gpus} GPUs finished jobs`,
  });
  bars($("#depth-chart"), minutes, {
    height: 150, label: "Jobs in the queue", top: nice(Math.max(...minutes.map((m) => m.depth), 4)), parts: [["depth", "#7b8794"]],
    tip: (m) => `${m.at}<br><b>${n(m.depth)}</b> jobs in the queue<br>${n(m.accepted)} arrived, ${n(m.done)} done`,
  });
}

function redraw() {
  drawNow();
  if (state.options) drawOptions();
  if (state.rehearsal) drawRehearsal();
  if (state.after) drawAfter();
}

function drawNow() {
  const v = state.view;
  $("#page").textContent = `${v.now} · ${v.page}`;
  $("#headline").textContent = v.headline;
  $("#explain").textContent = v.explain.replace(/(\d) (s|min|GPUs)\b/g, "$1\u00a0$2");
  const minutes = v.minutes;
  drawCharts();
  $("#minutes-table").innerHTML = `<table><tr><th>Minute</th><th class="num">GPU min in time</th><th class="num">GPU min too late</th><th class="num">GPUs seen</th><th class="num">Arrived</th><th class="num">Done</th><th class="num">In queue</th></tr>${minutes.map((m) => `<tr><td>${m.at}</td><td class="num">${m.useful.toFixed(1)}</td><td class="num">${m.late.toFixed(1)}</td><td class="num">${m.gpus}</td><td class="num">${n(m.accepted)}</td><td class="num">${n(m.done)}</td><td class="num">${n(m.depth)}</td></tr>`).join("")}</table>`;

  const groups = v.groups.filter((g) => g.jobs);
  $("#who").innerHTML = `<p><strong>${n(v.depth)}</strong> jobs in the queue</p><div class="stack">${groups.map((g) => `<div class="${g.id}" style="flex:${g.jobs} 1 0"></div>`).join("")}</div>
    <div class="scroll"><table class="who"><tr><th></th><th>Waiting for it</th><th class="num">Jobs</th><th class="num">GPU min</th></tr>${groups.map((g) => `<tr><td><i class="k ${g.id}"></i></td><td>${esc(g.label)}</td><td class="num">${n(g.jobs)}</td><td class="num">${n(Math.round(g.gpu_min))}</td></tr>`).join("")}</table></div>`;
  $$("#who .stack div").forEach((el, i) => hover(el, `<b>${n(groups[i].jobs)}</b> jobs<br>${esc(groups[i].label)}`));

  const scale = Math.max(v.gpus, v.fresh_gpus, v.retry_gpus) * 1.05 || 1;
  const want = (label, value) => `<div class="want"><div class="label"><span>${label}</span><strong>${Math.round(value)}</strong></div><div class="track"><div class="fill ${value >= v.gpus ? "over" : ""}" style="width:${(value / scale) * 100}%"></div><div class="mark" style="left:${(v.gpus / scale) * 100}%"></div></div></div>`;
  $("#gpus-wanted").innerHTML = want("For first attempts", v.fresh_gpus) + (v.has_sync ? want(`When every caller sends ${v.settings.attempts}`, v.retry_gpus) : "") + `<p class="muted">The line marks the ${n(v.gpus)} GPUs you have.</p>`;

  for (const [k, value] of Object.entries(v.settings)) $("#settings").elements[k].value = value;
  $("#settings").elements.sync_rate.disabled = !v.has_sync;
  $("#models").textContent = `Read from the log: ${v.models.map((m) => `${m.model} ${m.gpu_s} s on a GPU, ${m.rate.toFixed(2)} new a second, ${m.reply === "sync" ? "caller on the line" : "webhook"}`).join("; ")}.`;
  $("#command").textContent = v.command;
  $("#plan-result").textContent = "";
}

const back = (r) => (r.recovered_min === null ? `<span class="never">not in 30 min</span>` : r.recovered_min === 0 ? "at once" : `${r.recovered_min} min`);

function drawOptions() {
  const o = state.options;
  const best = o.rows.find((r) => r.id === o.pick);
  $("#advice").innerHTML = `<strong>${esc(best.title)}</strong>${esc(o.because)}`;
  $("#options").innerHTML = `<tr><th>Way out</th><th class="num">Service back</th><th class="num">Callers failed</th><th class="num">Callers refused</th><th class="num">Webhook jobs lost</th><th class="num">GPU min wasted</th><th class="num">30-day error budget used</th></tr>${o.rows.map((r) => `<tr class="${r.id === o.pick ? "pick" : ""}"><td><strong>${esc(r.title)}</strong>${r.id === o.pick ? " · advised" : ""}<span class="why">${esc(r.why)}</span></td><td data-label="Service back" class="num">${back(r)}</td><td data-label="Callers failed" class="num">${n(r.failed)}</td><td data-label="Callers refused" class="num">${n(r.refused)}</td><td data-label="Webhook jobs lost" class="num ${r.webhook_lost ? "loss" : ""}">${n(r.webhook_lost)}</td><td data-label="GPU min wasted" class="num">${n(r.late_gpu_min)}</td><td data-label="30-day error budget used" class="num">${r.budget === null ? "–" : pct(r.budget, 1)}</td></tr>`).join("")}`;
  const sync = state.view.has_sync;
  const most = Math.max(...o.rows.flatMap((r) => r.depth), 1);
  $("#served").innerHTML = `<h3 style="margin-top:18px">${sync ? "Share of admitted callers served, by minute" : "Jobs in the queue, by minute"}</h3><div class="small">${o.rows.map((r) => `<div><h4>${esc(r.title)}</h4>${spark(sync ? r.served_share : r.depth.map((d) => d / most), r.id === o.pick, sync ? ["100%", "0%"] : [n(most), "0"])}</div>`).join("")}</div>`;
  $$("#served svg").forEach((svg, i) => {
    const r = o.rows[i];
    $$(".hit", svg).forEach((el, m) => hover(el, `Minute ${m + 1}<br>${sync && r.served_share[m] !== null ? `<b>${pct(r.served_share[m])}</b> served<br>` : ""}<b>${n(r.depth[m])}</b> in the queue`));
  });
}

function spark(values, on, [hi, lo]) {
  const W = 240, H = 70, L = 40, step = (W - L - 4) / Math.max(1, values.length - 1);
  const y = (v) => 6 + (H - 14) * (1 - v);
  let d = "", pen = "M";
  values.forEach((v, i) => { if (v === null) { pen = "M"; return; } d += `${pen}${(L + i * step).toFixed(1)},${y(v).toFixed(1)}`; pen = "L"; });
  return `<div class="chart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="by minute"><line x1="${L}" x2="${W}" y1="${y(1)}" y2="${y(1)}" stroke="#e4e7ea"/><line x1="${L}" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="#c9ced4"/><text x="${L - 5}" y="${y(1) + 5}" text-anchor="end">${hi}</text><text x="${L - 5}" y="${y(0) + 3}" text-anchor="end">${lo}</text><path d="${d}" fill="none" stroke="${on ? "#257de0" : "#7b8794"}" stroke-width="2" stroke-linejoin="round"/>${values.map((_, i) => `<rect class="hit" x="${L + (i - 0.5) * step}" y="0" width="${step}" height="${H}" fill="transparent"/>`).join("")}</svg></div>`;
}

function rehearse(steps) {
  busy(async () => {
    const r = await ask("/api/rehearse", { steps });
    return () => { state.steps = steps; state.rehearsal = r; drawRehearsal(); };
  });
}

function drawRehearsal() {
  const r = state.rehearsal;
  $("#drain-plan").textContent = r.dead
    ? `${n(r.dead)} of ${n(r.before)} jobs would be parked and ${n(r.live)} stay. ${r.before_next_pass ? `${n(r.before_next_pass)} of the parked jobs still have a caller on the line. If they stayed until the next pass in 10 s, no GPU could finish them in time. ` : ""}Your real queue is not touched.`
    : `All ${n(r.before)} jobs are live, so the drain would park nothing.`;
  $("#reasons").innerHTML = `<tr><th>Why a job is parked</th><th class="num">Jobs</th></tr>${r.reasons.map((x) => `<tr><td>${esc(x.label)}</td><td class="num">${n(x.jobs)}</td></tr>`).join("")}`;
  const names = { run: "Drain", kill: "Drain, killed half way", undo: "Undo" };
  $("#ledger").innerHTML = `<tr><th>Step</th><th class="num">In queue</th><th class="num">Parked</th><th class="num">Live jobs kept</th><th class="num">Live jobs doubled</th><th class="num">Jobs lost</th></tr><tr><td>Before</td><td data-label="In queue" class="num">${n(r.before)}</td><td data-label="Parked" class="num">0</td><td data-label="Live jobs kept" class="num">${n(r.live)}</td><td data-label="Live jobs doubled" class="num">0</td><td data-label="Jobs lost" class="num">0</td></tr>${r.ledger.map((l) => `<tr><td>${names[l.do]}</td><td data-label="In queue" class="num">${n(l.queue)}</td><td data-label="Parked" class="num">${n(l.parked)}</td><td data-label="Live jobs kept" class="num">${n(l.live_kept)}</td><td data-label="Live jobs doubled" class="num">${n(l.live_doubled)}</td><td data-label="Jobs lost" class="num">${n(l.lost)}</td></tr>`).join("")}`;
  const last = r.ledger.at(-1);
  let text = "";
  if (last?.killed) text = "The process died after copying a job to the parking queue and before acknowledging the original. The broker gave back everything it held, so that one job is in both places. Nothing is lost. Press Run the drain to finish.";
  else if (last?.do === "undo") text = `${n(last.report.restored)} parked jobs are back in the queue${last.report.copies_dropped ? `, and ${n(last.report.copies_dropped)} extra parked copy was dropped` : ""}. Nothing is lost.`;
  else if (last) text = `${n(last.queue)} live jobs remain and none was lost${last.parked_twice ? `. ${n(last.parked_twice)} job was parked twice because of the kill. That is harmless, because nothing runs from the parking queue` : ""}.`;
  $("#ledger-says").textContent = text;
  const full = r.ledger.length >= 8;
  const left = last && !last.killed && last.do !== "undo";
  $("#run").disabled = full || !r.dead || Boolean(left);
  $("#kill").disabled = full || !r.dead || Boolean(left) || Boolean(last?.killed);
  $("#undo").disabled = full || !last || last.parked === 0;
}

function alertSettings() {
  const f = $("#alerts").elements;
  return { depth_over: +f.depth_over.value, share_under: +f.share_under.value / 100, for_min: +f.for_min.value };
}

function replay() {
  busy(async () => {
    const a = await ask("/api/after", { alerts: alertSettings() });
    return () => { state.after = a; drawAfter(); };
  });
}

function drawAfter() {
  const a = state.after;
  const [deep, waste] = a.alerts;
  $("#fired").innerHTML = `<tr><th>Alert</th><th>Asks</th><th>Fired in this incident</th></tr><tr><td>QueueDeep</td><td>Are many jobs waiting?</td><td>${deep.at || "never"}</td></tr><tr><td>GpuWorkForNobody</td><td>Do GPUs finish jobs after the caller has left?</td><td>${waste.at || "never"}</td></tr>`;
  let text;
  if (a.real) text = waste.at ? "This one needed a person, and GpuWorkForNobody says so." : "This one needed a person, and with these numbers GpuWorkForNobody stays quiet. Raise the percentage or shorten the time.";
  else text = waste.at ? "This queue clears by itself, so with these numbers GpuWorkForNobody wakes somebody for nothing." : `This queue clears by itself. GpuWorkForNobody stays quiet${deep.at ? ", while QueueDeep would have woken somebody" : ""}.`;
  $("#fired-says").textContent = text;
  $("#rules").textContent = a.rules;
  $("#note").textContent = a.note;
}

function choose(id) {
  const kept = state.tab || "now";
  state = fresh(id);
  state.tab = kept;
  mark(id);
  $("#own").hidden = true;
  links(id);
  load();
}

function mark(id) {
  $$("#incidents button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === id));
}

function links(id) {
  $("#sample-dump").href = `/api/incidents/${id}/queue.json`;
  $("#sample-log").href = `/api/incidents/${id}/jobs.jsonl`;
}

function changed(form, base) {
  const out = {};
  for (const el of form.elements) {
    if (el.name && !el.disabled && Number(el.value) !== Number(base[el.name])) out[el.name] = Number(el.value);
  }
  return out;
}

$("#settings").addEventListener("submit", (e) => {
  e.preventDefault();
  if (state.view) load({ ...state.settings, ...changed(e.target, state.view.settings) });
});

$("#plan").addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target.elements;
  const levers = { park: f.park.value, retry_cap_pct: f.retry_cap_pct.value === "" ? null : +f.retry_cap_pct.value, refuse_pct: +f.refuse_pct.value, add_gpus: +f.add_gpus.value };
  busy(async () => {
    const r = await ask("/api/plan", { levers });
    return () => { $("#plan-result").innerHTML = `Service back: <strong>${back(r)}</strong>. Callers failed: <strong>${n(r.failed)}</strong>, refused: <strong>${n(r.refused)}</strong>. Webhook jobs lost: <strong>${n(r.webhook_lost)}</strong>. GPU minutes wasted: <strong>${n(r.late_gpu_min)}</strong>.`; };
  });
});

$("#alerts").addEventListener("submit", (e) => { e.preventDefault(); replay(); });
$("#run").addEventListener("click", () => rehearse([...state.steps, { do: "run" }]));
$("#kill").addEventListener("click", () => rehearse([...state.steps, { do: "kill", after: Math.max(1, Math.ceil(state.rehearsal.dead / 2)) }]));
$("#undo").addEventListener("click", () => rehearse([...state.steps, { do: "undo" }]));
$("#again").addEventListener("click", () => rehearse([]));
$$("#tabs button").forEach((b) => b.addEventListener("click", () => { tab(b.dataset.tab); remember(); }));
$$("[data-go]").forEach((b) => b.addEventListener("click", () => { tab(b.dataset.go); remember(); $("#tabs").scrollIntoView({ block: "start" }); }));
$("#copy").addEventListener("click", async (e) => {
  try { await navigator.clipboard.writeText(state.view.command); e.target.textContent = "Copied"; } catch { getSelection().selectAllChildren($("#command")); e.target.textContent = "Selected, press Ctrl+C"; }
  setTimeout(() => { e.target.textContent = "Copy the command"; }, 2000);
});
$("#save-note").addEventListener("click", () => {
  if (!state.after) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([state.after.note], { type: "text/markdown" }));
  a.download = "incident-note.md";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});
for (const id of ["dump", "log"]) {
  $(`#${id}-file`).addEventListener("change", async (e) => { if (e.target.files[0]) $(`#${id}`).value = await e.target.files[0].text(); });
}
$("#own").addEventListener("submit", (e) => {
  e.preventDefault();
  const sample = state.incident;
  busy(async () => {
    const next = { ...fresh(sample), dump: $("#dump").value, log: $("#log").value, tab: "now" };
    const before = state;
    state = next;
    let v;
    try { v = await ask("/api/queue"); } catch (err) { if (state === next) state = before; throw err; }
    return () => { state.view = v; ownQueue = state; tab("now"); drawNow(); $("#own").hidden = true; mark("own"); remember(); };
  });
});
$("#reset").addEventListener("click", () => {
  for (const f of ["#own", "#plan", "#alerts"]) $(f).reset();
  state.tab = "now";
  ownQueue = null;
  choose($("#incidents button").dataset.id);
  tab("now");
  remember();
});
window.addEventListener("popstate", follow);
let resized;
window.addEventListener("resize", () => { clearTimeout(resized); resized = setTimeout(() => { if (state.view && state.tab === "now") drawCharts(); }, 150); });

(async () => {
  try {
    const list = await (await fetch("/api/incidents")).json();
    $("#incidents").innerHTML = list.map((i) => `<button data-id="${esc(i.id)}">${esc(i.title)}</button>`).join("") + `<button data-id="own">Use your own queue</button>`;
    $$("#incidents button").forEach((b) => b.addEventListener("click", () => {
      if (b.dataset.id !== "own") { choose(b.dataset.id); remember(); return; }
      $("#own").hidden = !$("#own").hidden;
    }));
    follow();
  } catch {
    say("The server did not answer. Reload the page in a few seconds.");
  }
})();
