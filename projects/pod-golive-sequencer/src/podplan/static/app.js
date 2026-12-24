"use strict";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const KEY = "pod-golive-sequencer";
const DAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const at = (d) => new Date(d + "T00:00:00Z");
const say = (d) => `${DAY[at(d).getUTCDay()]} ${at(d).getUTCDate()} ${MONTH[at(d).getUTCMonth()]}`;
const count = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;

let sample, state, answer, failure, typing, queue = Promise.resolve();

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body ? {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body), signal: AbortSignal.timeout(20000)} : {signal: AbortSignal.timeout(20000)});
  } catch {
    throw new Error("The server did not answer. Your plan is kept in this browser. Try again in a few seconds.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw Object.assign(new Error(data?.error || "The server could not work this out. Try again, or press Reset sample data."), {refused: r.status === 422});
  return data;
}

const fresh = () => ({plan: structuredClone(sample.plan), moves: [], file: null});

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: the plan lives until reload */ }
}

// Only a state the server accepted is kept, so a wrong entry never replaces a working plan.
async function change(next) {
  try {
    const a = await call("/api/plan", {plan: next.plan, moves: next.moves});
    state = {...next, plan: a.plan};
    answer = a;
    save();
    $("error").hidden = true;
    draw();
    return true;
  } catch (e) {
    failure = e;
    if (answer) draw();
    $("error").textContent = e.message;
    $("error").hidden = false;
    $("error").scrollIntoView({block: "nearest"});
    return false;
  }
}

// One change after the other, so that a quick second one builds on the first instead of replacing it.
const inTurn = (fn) => (queue = queue.catch(() => false).then(fn));
const edit = (fn) => inTurn(() => { const next = structuredClone(state); fn(next); return change(next); });
const impls = () => Object.values(answer.now.implementations);
const colour = (id) => `var(--c${state.plan.implementations.findIndex((i) => i.id === id) % 6})`;
const person = (id) => state.plan.people.find((p) => p.id === id).name;
const feed = (id) => state.plan.feeds.find((f) => f.id === id);

function draw() {
  const {feedDate, feedNeed, hours} = document.activeElement?.dataset || {};
  drawVerdict(); drawChain(); drawAdvice(); drawFeeds(); drawFile(); drawBoard(); drawPeople();
  $("note").textContent = answer.note;
  // The tables are drawn anew: keep the keyboard where it was.
  const [name, n] = Object.entries({"feed-date": feedDate, "feed-need": feedNeed, hours}).find(([, v]) => v) || [];
  if (name) document.querySelector(`[data-${name}="${n}"]`)?.focus({preventScroll: true});
}

function drawVerdict() {
  const late = impls().filter((i) => i.days_late), holds = impls().filter((i) => !i.days_late);
  const names = (list) => list.map((i) => i.name).join(" and ");
  let head;
  if (!late.length) head = `${impls().length === 1 ? names(holds) + " keeps its go-live date" : "Every go-live date holds"}.`;
  else head = late.map((i) => `${i.name} misses its go-live by ${count(i.days_late, "working day")}`).join(". ") + "." +
    (holds.length ? ` ${names(holds)} ${holds.length === 1 ? "holds" : "hold"}.` : "");
  const cards = impls().map((i) => {
    const left = Math.round((i.sow_hours - i.forecast_hours) * 100) / 100;
    return `<div class="date ${i.days_late ? "is-late" : ""}"><b style="color:${colour(i.id)}">${esc(i.name)}</b>
      <div>Promised ${say(i.promised)}. ${i.days_late ? `<strong class="late">Now ${say(i.forecast)}</strong>` : `<strong class="ok">Holds</strong>, ${i.spare_days ? count(i.spare_days, "spare day") : "no spare day"}`}</div>
      <div>${i.forecast_hours} of ${i.sow_hours} SOW hours, ${left >= 0 ? `${left} left` : `<strong class="late">${-left} over</strong>`}</div>
      ${i.change_request ? `<div><span class="tag ask">Change request needed</span></div>` : ""}</div>`;
  }).join("");
  $("verdict").innerHTML = `<p class="hint">Plan as of ${say(answer.plan.today)} ${at(answer.plan.today).getUTCFullYear()}</p>
    <h1 class="${late.length ? "late" : "ok"}">${esc(head)}</h1>
    <p>${late.length ? answer.advice.best ? "The app tried several moves on the whole team's plan. Press <strong>Apply this move</strong> to take the best one." : "None of the moves tried brings the date forward. See below what holds it back."
      : "Change a file date, a person's hours or the whole plan, and see whether the dates still hold."}</p>
    <div class="dates">${cards}</div>`;
}

function reason(t) {
  const h = t.held_by, parts = [];
  if (h?.kind === "feed") parts.push(`waits for ${feed(h.feed).name}, ${feed(h.feed).expected <= state.plan.today ? `due ${say(feed(h.feed).expected)}, so the plan counts on the next working day` : `expected ${say(feed(h.feed).expected)}`}`);
  if (h?.kind === "task") parts.push(`follows "${answer.now.tasks[h.task].name}"`);
  if (h?.kind === "person") parts.push(`${person(h.person)} is busy with "${answer.now.tasks[h.task].name}"`);
  if (t.time_off) parts.push(`${person(t.person)} is off`);
  if (t.paused_for.length) parts.push(`pauses for "${t.paused_for.map((k) => answer.now.tasks[k].name).join('", "')}"`);
  const words = parts.join(", ") || "can start at once";
  return words[0].toUpperCase() + words.slice(1);
}

function drawChain() {
  const worst = impls().reduce((a, b) => (b.days_late > a.days_late || (b.days_late === a.days_late && b.spare_days < a.spare_days) ? b : a));
  const items = worst.chain.map((k, n) => {
    const t = answer.now.tasks[k];
    return `<li class="${n === 0 && worst.days_late ? "cause" : ""}"><strong>${esc(t.name)}</strong>
      <small>${say(t.start)}${t.finish === t.start ? "" : ` to ${say(t.finish)}`}, ${esc(person(t.person))}, ${t.hours} h. ${esc(reason(t))}.</small></li>`;
  }).join("");
  const file = worst.chain.map((k) => answer.now.tasks[k]).find((t) => t.held_by?.kind === "feed" && checkable(t.held_by.feed));
  $("chain").innerHTML = `<h2>${worst.days_late ? `Why ${esc(worst.name)} is late` : `What sets ${esc(worst.name)}'s date`}</h2>
    <p class="hint">These tasks set the date, from the first cause down to go-live.</p>
    <ol class="chain">${items}<li><strong>Go-live ${say(worst.forecast)}</strong><small>Promised ${say(worst.promised)}</small></li></ol>
    ${file ? `<button data-check="${esc(file.held_by.feed)}">See why the file failed</button>` : ""}`;
}

const TAG = {holds: ["ok", "Holds"], "change request": ["ask", "Change request"], late: ["late", "Late"]};
const tag = (o) => `<span class="tag ${TAG[o.tier][0]}">${TAG[o.tier][1]}</span>`;
const same = (a, b) => JSON.stringify(a.moves) === JSON.stringify(b.moves);

function drawAdvice() {
  const {best, options, tried} = answer.advice;
  const applied = answer.applied.length ? `<div class="applied"><strong>In the plan now</strong><ul>${answer.applied.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>
    ${deadlines(answer.latest)}<button data-undo>Undo last move</button></div>` : "";
  let body;
  if (!impls().some((i) => i.days_late)) {
    body = `<h2>No move needed</h2><p>Every go-live date holds with the plan as it stands.</p>${applied ? "" : deadlines(answer.latest)}`;
  } else {
    const others = options.filter((o) => !best || !same(o, best));
    body = best ? `<h2>${best.tier === "late" ? "Best move, and it is not enough" : "Best move"}</h2>
      <p class="first">${best.words.map((w) => `<span>${esc(w)}</span>`).join("")}</p>
      <p>${tag(best)} ${esc(best.why)}</p>${deadlines(best.latest)}
      <button class="main" data-option="best">Apply this move</button>`
      : `<h2>No move found that brings the date forward</h2><p>${count(tried, "move")} tried, alone and in pairs. Agree a new date with the customer, or change the scope.</p>`;
    if (others.length) body += `<h3 style="margin-top:16px">Other moves, tried on the whole plan</h3><ul class="others">${others.map((o) => `<li>
      <div><strong>${o.words.map(esc).join("<br>")}</strong><br>${tag(o)} ${esc(o.why)}</div>
      <button data-option="${options.indexOf(o)}" aria-label="Try: ${esc(o.words.join(", "))}">Try it</button></li>`).join("")}</ul>`;
  }
  $("advice").innerHTML = applied + body;
}

function deadlines(latest) {
  const list = Object.entries(latest || {}).filter(([, d]) => d);
  const others = Object.keys(latest || {}).length > 1 ? ", if the other files come as planned" : "";
  return list.map(([k, d]) => `<p>Every date holds if ${esc(feed(k).name)} arrives, correct, by <strong>${say(d)}</strong>${others}.</p>`).join("");
}

const checkable = (id) => sample.file.feed === id && feed(id)?.name === sample.plan.feeds.find((f) => f.id === id)?.name;

function drawFeeds() {
  const rows = state.plan.feeds.map((f, n) => {
    const out = !answer.now.implementations[f.implementation].left_out.includes(f.name);
    const kind = {accepted: "ok", rejected: "late", waiting: "ask"}[f.state];
    return `<tr><td>${esc(f.name)}<br><span class="hint">${esc(state.plan.implementations.find((i) => i.id === f.implementation).name)}</span></td>
      <td>${out ? `<span class="tag ${kind}">${f.state}</span>` : `<span class="tag ask">left out</span>`}</td>
      <td>${f.state === "accepted" ? `Arrived ${say(f.expected)}` : `Expected <input type="date" value="${f.expected}" data-feed-date="${n}" aria-label="${esc(f.name)}, corrected file expected">`}</td>
      <td><select data-feed-need="${n}" aria-label="${esc(f.name)}, needed for go-live"><option value="1"${f.required ? " selected" : ""}>needed for go-live</option><option value=""${f.required ? "" : " selected"}>can follow later</option></select></td>
      <td>${checkable(f.id) ? `<button data-check="${esc(f.id)}">Check file</button>` : ""}</td></tr>`;
  }).join("");
  $("feeds").innerHTML = rows ? `<table><tr><th>File</th><th>State</th><th>Date</th><th>Go-live</th><th></th></tr>${rows}</table>` : "<p>This plan has no partner files.</p>";
}

const newFile = () => ({open: true, text: sample.file.rejected, stock: sample.file.stock, rows: sample.file.control_rows, units: sample.file.control_units, result: null});

const whole = (v) => (/^\d+$/.test(String(v).trim()) ? Number(v) : null);

async function runCheck(file) {
  try {
    file.result = await call("/api/check-file", {text: file.text, stock: file.stock, control_rows: whole(file.rows), control_units: whole(file.units)});
  } catch (e) {
    file.result = {accepted: false, error: e.message, checks: []};
  }
  state.file = file;
  save();
  drawFile();
  $("file").scrollIntoView({behavior: "smooth", block: "start"});
}

function drawFile() {
  const f = state.file;
  $("file").hidden = !f?.open || !checkable(sample.file.feed);
  if ($("file").hidden) return;
  const r = f.result, bad = r.checks.filter((c) => !c.passed);
  const table = (rows) => `<div class="scroll"><table><tr>${Object.keys(rows[0]).map((k) => `<th>${esc(k)}</th>`).join("")}</tr>${rows.map((x) => `<tr>${Object.values(x).map((v) => `<td>${v === "" ? "(empty)" : esc(v)}</td>`).join("")}</tr>`).join("")}</table></div>`;
  const checks = r.checks.map((c) => `<details class="check" ${c.passed ? "" : "open"}><summary><span class="tag ${c.passed ? "ok" : "late"}">${c.passed ? "Pass" : "Fail"}</span><strong>${esc(c.title)}</strong>: ${esc(c.result)}</summary>
    ${c.rows.length ? table(c.rows) : ""}${c.more ? `<p class="hint">And ${c.more} more.</p>` : ""}<pre>${esc(c.sql)}</pre></details>`).join("");
  const totalsHide = bad.some((c) => c.id === "duplicates") && !bad.some((c) => c.id === "rows" || c.id === "units");
  const accepted = feed(sample.file.feed).state === "accepted";
  $("file").innerHTML = `<h2>${esc(feed(sample.file.feed).name)}: ${r.error ? "not readable" : r.accepted ? "all checks pass" : `${bad.length} of ${r.checks.length} checks fail`}</h2>
    ${r.error ? `<p class="late"><strong>${esc(r.error)}</strong></p>` : ""}
    ${totalsHide ? "<p>The control totals agree, so a count alone would have let this file in. Dispenses sent twice hide the ones that never came.</p>" : ""}
    <div class="row">${r.accepted ? (accepted ? "<strong class='ok'>This file is accepted in the plan.</strong>" : `<button class="main" data-accept>Accept file and replan</button>`) : ""}
      ${r.accepted ? "" : `<button class="main" data-corrected>Check the corrected file</button>`}
      <button data-close-file>Close</button></div>
    ${checks}
    <details class="check"${r.error ? " open" : ""}><summary><strong>Edit the file or paste your own</strong></summary>
      <label>Dispense file <textarea id="f-text" rows="10" spellcheck="false">${esc(f.text)}</textarea></label>
      <label>Stock at the pharmacy, from the distributor's shipments <textarea id="f-stock" rows="5" spellcheck="false">${esc(f.stock)}</textarea></label>
      <div class="row fields"><label>Control total, rows <input id="f-rows" inputmode="numeric" size="8" value="${esc(f.rows)}"></label>
      <label>Control total, units <input id="f-units" inputmode="numeric" size="8" value="${esc(f.units)}"></label>
      <button data-recheck>Check this file</button></div></details>`;
}

function drawBoard() {
  const tasks = Object.values(answer.now.tasks);
  const ends = [...tasks.map((t) => t.finish), ...impls().map((i) => i.forecast), ...impls().map((i) => i.promised)].sort();
  const closed = new Set(state.plan.holidays), days = [];
  for (let d = at(answer.plan.today); d <= at(ends.at(-1)) && days.length < 130; d.setUTCDate(d.getUTCDate() + 1)) {
    const iso = d.toISOString().slice(0, 10);
    if (d.getUTCDay() % 6 && !closed.has(iso)) days.push(iso);
  }
  const cut = ends.at(-1) > days.at(-1) && days.length === 130;
  const col = (d) => { const i = days.findIndex((x) => x >= d); return (i < 0 ? days.length - 1 : i) + 2; };
  const holding = new Set(impls().filter((i) => i.days_late).flatMap((i) => i.chain));
  let html = `<div class="who" style="grid-row:1;grid-column:1"></div>` + days.map((d, i) => `<div class="day ${at(d).getUTCDay() === 1 ? "week" : ""}" style="grid-row:1;grid-column:${i + 2}">${DAY[at(d).getUTCDay()]}<br>${at(d).getUTCDate()}${i === 0 || at(d).getUTCDate() < at(days[i - 1]).getUTCDate() ? " " + MONTH[at(d).getUTCMonth()] : ""}</div>`).join("");
  let row = 2;
  for (const p of state.plan.people) {
    html += `<div class="who" style="grid-row:${row};grid-column:1">${esc(p.name)}</div>`;
    for (const d of days) if (p.off.some((r) => d >= r.slice(0, 10) && d <= r.slice(12))) html += `<div class="off" title="Off" style="grid-row:${row};grid-column:${col(d)}"></div>`;
    for (const t of tasks.filter((x) => x.person === p.id)) {
      const runs = [];
      for (const d of t.days) if (d <= days.at(-1)) {
        const c = col(d);
        if (runs.length && runs.at(-1)[1] === c) runs.at(-1)[1] = c + 1; else runs.push([c, c + 1]);
      }
      for (const [a, b] of runs) html += `<div class="bar ${holding.has(t.id) ? "holds" : ""}" title="${esc(t.name)}: ${say(t.start)} to ${say(t.finish)}, ${t.hours} h, ${esc(reason(t))}" style="grid-row:${row};grid-column:${a}/${b};background:${colour(t.implementation)}"><span>${esc(t.name)}</span></div>`;
    }
    row++;
  }
  for (const i of impls()) {
    html += `<div class="who" style="grid-row:${row};grid-column:1">${esc(i.name)}</div>`;
    const flag = (d, words) => { const c = col(d), right = c > days.length - 3; return `<div class="flag" style="grid-row:${row};color:${colour(i.id)};${right ? `grid-column:1/${c + 1};justify-self:end;border-left:0;border-right:3px solid` : `grid-column:${c}/-1`}">${words}</div>`; };
    html += i.promised > days.at(-1) && cut ? "" : flag(i.promised, i.days_late ? "promised" : "go-live holds");
    if (i.days_late && !(cut && i.forecast > days.at(-1))) html += `<div class="who" style="grid-row:${row + 1};grid-column:1"></div>`.replace(`${row + 1}`, String(++row)) + flag(i.forecast, "go-live now");
    row++;
  }
  $("board").innerHTML = `<div class="board" style="grid-template-columns:minmax(108px,130px) repeat(${days.length},minmax(40px,1fr))">${html}</div>`;
  $("legend").innerHTML = state.plan.implementations.map((i) => `<strong style="color:${colour(i.id)}">${esc(i.name)}</strong>`).join(", ") +
    `. Weekends and holidays are left out. Striped means time off.${holding.size ? " A black frame marks a task that holds a late date back." : ""}${cut ? " Only the first 130 working days are shown." : ""} On a small screen, scroll sideways.`;
}

function drawPeople() {
  $("people").innerHTML = `<table><tr><th>Person</th><th>Skill</th><th>Hours a day</th><th>Off</th></tr>${state.plan.people.map((p, n) =>
    `<tr><td>${esc(p.name)}</td><td>${esc(p.skills.join(", "))}</td><td><input type="number" min="1" max="12" step="0.5" value="${p.hours_per_day}" data-hours="${n}" aria-label="Hours a day, ${esc(p.name)}"></td>
    <td>${p.off.map((r) => { const [a, b] = r.split(".."); return a === b ? say(a) : `${say(a)} to ${say(b)}`; }).join("<br>") || "none"}</td></tr>`).join("")}</table>`;
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b || !answer) return;
  if (b.dataset.option) {
    const o = b.dataset.option === "best" ? answer.advice.best : answer.advice.options[Number(b.dataset.option)];
    b.disabled = true;
    if (await edit((s) => s.moves.push(...o.moves))) $("verdict").scrollIntoView({behavior: "smooth", block: "start"});
  } else if ("undo" in b.dataset) {
    b.disabled = true;
    edit((s) => s.moves.pop());
  } else if (b.dataset.check) {
    const why = b.closest("#chain") && state.file?.result.accepted;  // that button promises the failure
    inTurn(() => runCheck(state.file && !why ? {...state.file, open: true} : newFile()));
  } else if ("corrected" in b.dataset) inTurn(() => runCheck({...newFile(), text: sample.file.corrected}));
  else if ("recheck" in b.dataset) {
    const own = {open: true, text: $("f-text").value, stock: $("f-stock").value, rows: $("f-rows").value, units: $("f-units").value};
    inTurn(() => runCheck(own));
  }
  else if ("closeFile" in b.dataset) { state.file.open = false; save(); drawFile(); }
  else if ("accept" in b.dataset) {
    b.disabled = true;
    const ok = await edit((s) => {
      const f = s.plan.feeds.find((x) => x.id === sample.file.feed);
      f.state = "accepted"; f.expected = s.plan.today; s.file.open = false;
      // With the real file here, building from the spec or going live without it has lost its reason.
      const moot = (m) => (m.type === "drop" && m.feed === f.id) || [m.task, m.other].some((k) => k?.includes("-retest")) ||
        (m.type === "spec" && s.plan.tasks.find((t) => t.id === m.task)?.feed === f.id);
      s.moves = s.moves.filter((m) => !moot(m));
    });
    if (ok) $("verdict").scrollIntoView({behavior: "smooth", block: "start"});
  } else if (b.id === "reset") { await edit((s) => Object.assign(s, fresh())); scrollTo({top: 0, behavior: "smooth"}); }
  else if (b.id === "open-text") {
    for (const [k, v] of Object.entries(answer.text)) document.querySelector(`#text [name=${k}]`).value = v;
    $("text-error").hidden = true;
    $("text").showModal();
  } else if (b.id === "use-text") {
    const body = Object.fromEntries(new FormData(document.querySelector("#text form")));
    try {
      const {plan} = await call("/api/import", body);
      if (await edit((s) => Object.assign(s, {plan, moves: [], file: null}))) { $("text").close(); scrollTo({top: 0}); }
      else throw new Error($("error").textContent);
    } catch (err) { $("text-error").textContent = err.message; $("text-error").hidden = false; $("text-error").scrollIntoView({block: "nearest"}); }
  } else if (b.id === "copy") {
    try { await navigator.clipboard.writeText(answer.note); $("copied").textContent = "Copied"; }
    catch { getSelection().selectAllChildren($("note")); $("copied").textContent = "Selected. Press Ctrl+C or Cmd+C."; }
    setTimeout(() => { $("copied").textContent = ""; }, 4000);
  }
});

// A date typed by hand is a valid date after each digit. It counts once the field is left or Enter is pressed.
document.addEventListener("keydown", (e) => {
  if (!e.target.dataset?.feedDate) return;
  if (e.key === "Enter") commit(); else if (e.key !== "Tab") typing = e.target;
});
document.addEventListener("focusout", (e) => { if (e.target === typing) commit(); });
document.addEventListener("pointerdown", (e) => { if (e.target === typing) commit(); });
function commit() {
  const field = typing;
  typing = null;
  if (field && field.value !== state.plan.feeds[field.dataset.feedDate].expected) setDate(field);
}
const setDate = (field) => { const n = field.dataset.feedDate, v = field.value; edit((s) => { s.plan.feeds[n].expected = v; }); };

document.addEventListener("change", (e) => {
  const d = e.target.dataset;
  if (e.target === typing) return;
  if (d.feedDate) setDate(e.target);
  if (d.feedNeed) edit((s) => { s.plan.feeds[d.feedNeed].required = Boolean(e.target.value); });
  if (d.hours) edit((s) => { s.plan.people[d.hours].hours_per_day = e.target.value; });
});

(async () => {
  try {
    sample = await call("/api/sample");
    let kept = null;
    try { kept = JSON.parse(localStorage.getItem(KEY)); } catch { /* unreadable: start from the sample */ }
    const usable = kept?.plan && Array.isArray(kept.moves);
    if (usable && await change({...kept, file: kept.file?.result ? kept.file : null})) return;
    if (usable && !failure.refused) throw failure;  // the server is away: the kept plan stays as it is
    if (!await change(fresh())) throw failure;
  } catch (e) {
    $("verdict").innerHTML = "<h1>The plan could not be loaded</h1><p>Reload the page in a few seconds.</p>";
    $("error").textContent = e.message;
    $("error").hidden = false;
  }
})();
