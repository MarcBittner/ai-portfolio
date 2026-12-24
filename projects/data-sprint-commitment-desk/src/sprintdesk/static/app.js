const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");
const hours = (n) => `${Math.round(n)} h`;
const day = (iso) => new Date(iso + "T12:00:00Z")
  .toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", day: "numeric", month: "short" }).replace(",", "");
const DAY = 864e5;
const shift = (iso, days) => new Date(Date.parse(iso) + days * DAY).toISOString().slice(0, 10);
const list = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs.at(-1)}`);

let sample, state, good, view, open = null, turn = 0;
const work = (id) => state.sprint.work.find((w) => w.id === id);
const code = (id, cls) => `<span class="code c-${cls ?? work(id).kind}">${esc(id)}</span>`;

/* Edits outlive a reload. They stay in this browser tab. */
const KEY = "sprint-desk";
function remember() {
  try {
    if (JSON.stringify(good.sprint) === JSON.stringify(sample.sprint) && !good.files) sessionStorage.removeItem(KEY);
    else sessionStorage.setItem(KEY, JSON.stringify(good));
  } catch { /* private mode or files too large for the tab's storage */ }
}
function recall() {
  try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; }
}

function say(html) {
  $("changedText").innerHTML = html;
  $("changed").hidden = !html;
}

async function refresh(what) {
  const mine = ++turn, before = view, asked = structuredClone(state);
  $("page").classList.add("busy");
  const slow = setTimeout(() => {
    if (mine !== turn) return;
    $("status").textContent = "Working out the plan…";
    $("status").className = "";
    $("status").hidden = false;
  }, 700);
  let answer, problem;
  try {
    const r = await fetch("/api/plan", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(asked), signal: AbortSignal.timeout(90000) });
    answer = await r.json();
    if (!r.ok) problem = answer.detail;
  } catch { problem = "The desk did not answer. Wait a moment and try again."; }
  clearTimeout(slow);
  if (mine !== turn) return true;
  $("page").classList.remove("busy");
  if (problem) {
    $("status").textContent = view ? `${problem} The plan below is still the last one that worked.` : problem;
    $("changed").hidden = true;
    $("status").className = "error";
    $("status").hidden = false;
    if (good) state = structuredClone(good);
    if (view) draw();
    return problem;
  }
  good = asked;
  view = answer;
  $("status").hidden = true;
  $("page").hidden = false;
  draw();
  say(before && what ? changes(before, what) : "");
  remember();
  return false;
}

function changes(before, what) {
  const was = new Map(before.work.map((w) => [w.id, w])), now = new Map(view.work.map((w) => [w.id, w]));
  const names = (ids) => list(ids.map((i) => `${code(i)} ${esc((now.get(i) ?? was.get(i)).title)}`));
  const joined = view.work.filter((w) => w.in_plan && was.has(w.id) && !was.get(w.id).in_plan).map((w) => w.id);
  const left = before.work.filter((w) => w.in_plan && now.has(w.id) && !now.get(w.id).in_plan).map((w) => w.id);
  const a = before.summary, b = view.summary, bits = [];
  if (left.length) bits.push(`Out: ${names(left)}.`);
  if (joined.length) bits.push(`In: ${names(joined)}.`);
  if (!left.length && !joined.length) bits.push("The same work stays in the plan.");
  if (a.team_hours !== b.team_hours) bits.push(`The team has ${hours(b.team_hours)} instead of ${hours(a.team_hours)}.`);
  if (a.repair_hours_planned !== b.repair_hours_planned) bits.push(`Repairs take ${hours(b.repair_hours_planned)} instead of ${hours(a.repair_hours_planned)}.`);
  const more = b.cost - a.cost;
  if (more) bits.push(`Missed dates, late deliveries and later repairs cost ${money(Math.abs(more))} ${more > 0 ? "more" : "less"}: ${money(b.cost)}.`);
  return `<strong>${esc(what)}</strong> ${bits.join(" ")}`;
}

function draw() {
  const { days, history } = view, n = state.sprint.team.filter((p) => !p.lead).length;
  $("when").textContent = `Sprint of ${day(days[0])} to ${day(days[9])} ${days[9].slice(0, 4)}, team of ${n}${state.sprint.team.some((p) => p.lead) ? " and you" : ""}${state.files ? "" : ". Invented sample data"}`;
  // Drawing replaces the controls, so put the keyboard back where it was.
  const had = document.activeElement, on = Object.entries(had?.dataset ?? {}).map(([k, v]) => `[data-${k}="${CSS.escape(v)}"]`).join("");
  drawVerdict(); drawPlan(); drawCalendar(); drawCauses(history); drawSettings();
  if (on && !had.isConnected) document.querySelector(had.localName + on)?.focus({ preventScroll: true });
}

function drawVerdict() {
  const s = view.summary, fixes = view.work.filter((w) => w.kind === "fix" && w.in_plan);
  const top = fixes.filter((w) => w.pin === "in" || w.without?.out.some((i) => work(i).kind === "promise")).sort((a, b) => b.saves_hours - a.saves_hours);
  const repaired = list([...new Set((top.length ? top : fixes).map((w) => w.cause))].map((c) => `<code style="font-size:.9em">${esc(c)}</code>`));
  const used = (kind) => view.people.reduce((t, p) => t + p.days.reduce((u, d) => u + Object.entries(d.work).reduce((v, [i, h]) => v + (work(i).kind === kind ? h : 0), 0), 0), 0);
  const promised = used("promise"), fixing = used("fix"), repair = Math.min(s.repair_hours_planned, s.team_hours);
  const free = Math.max(0, s.team_hours - promised - fixing - repair), asked = s.promised_hours + s.repair_hours;
  const scale = Math.max(asked, s.team_hours, 1);
  const seg = (h, cls, text) => (h > 0.5 ? `<span class="b-${cls}" style="width:${(100 * h) / scale}%" title="${esc(text)} ${hours(h)}">${esc(text)} ${hours(h)}</span>` : "");
  // The bars are too narrow for their labels on a phone, so the plan's hours are written out there.
  const legend = (xs) => `<p class="legend">${xs.filter(([, , h]) => h > 0.5).map(([c, t, h]) => `<span><i class="b-${c}"></i>${t} ${hours(h)}</span>`).join("")}</p>`;
  const none = s.nothing_fixed;
  $("verdict").innerHTML = `<h2>${s.promised ? `Promise ${s.kept === s.promised ? `all ${s.kept}` : `${s.kept || "none"} of the ${s.promised}`}.` : "No promise falls due in this sprint."}${fixes.length ? ` Fix ${repaired} first.` : ""}</h2>
    <p>The promises were estimated at ${hours(s.estimated_hours)}. Work like this usually ends up at ${hours(s.promised_hours)}, and repairing bad nights takes another ${hours(s.repair_hours)} a sprint.
    ${fixes.length ? `Fix nothing and ${none.kept} fit, and missed dates, late deliveries and later repairs cost ${money(none.cost - s.cost)} more.` : ""}
    ${s.unmet.length ? `<span class="slips">Your must-do ${list(s.unmet.map((i) => code(i, "move")))} cannot be finished in time.</span>` : ""}</p>
    <div class="bars"><span data-hours="${hours(s.promised_hours)} of promises, ${hours(s.repair_hours)} of repairs">Asked of the team</span><div class="bar">${seg(s.promised_hours, s.kept < s.promised ? "over" : "promise", "Promises")}${seg(s.repair_hours, "repair", "Repairs")}</div>
    <span>This plan, ${hours(s.team_hours)}</span><div class="bar">${seg(promised, "promise", "Promises")}${seg(fixing, "fix", "Fixes")}${seg(repair, "repair", "Repairs")}${seg(free, "free", "Free")}</div></div>
    ${legend([["promise", "Promises", promised], ["fix", "Fixes", fixing], ["repair", "Repairs", repair], ["free", "Free", free]])}
    ${free > 8 && view.work.some((w) => !w.in_plan && w.matters && w.reason.kind === "trade" && w.kind === "promise") ? '<p class="soft" style="margin:8px 0 0">The free hours are in pieces: no one with the right skill has enough of them in time for the work left out.</p>' : ""}`;
}

const CALLS = { auto: "Desk decides", in: "Must do", out: "Leave out" };
function drawPlan() {
  const rows = (items, cls) => items.map((w) => `<tr>
    <td>${code(w.id, cls)}</td>
    <td><button class="text" data-edit="${esc(w.id)}" title="Edit">${esc(w.title)}</button><br><small>${w.kind === "fix" ? `Repairs <code>${esc(w.cause)}</code>` : `${esc(w.promised_to || "No one named")}${w.due ? `, due ${day(w.due)}` : ""}, ${money(w.cost)} if missed`}</small></td>
    <td><select data-call="${esc(w.id)}" aria-label="Your call on ${esc(w.title)}">${Object.entries(CALLS).map(([v, t]) => `<option value="${v}"${v === w.pin ? " selected" : ""}>${t}</option>`).join("")}</select></td>
    <td><select data-owner="${esc(w.id)}" aria-label="Who does ${esc(w.title)}"><option value="">${w.by && !w.owner ? esc(w.by) : "Anyone able"}</option>${state.sprint.team.map((p) => `<option${p.name === w.owner ? " selected" : ""} value="${esc(p.name)}">Only ${esc(p.name)}</option>`).join("")}</select></td>
    <td class="num" title="Your estimate, times the usual overrun for ${esc(w.skill)}">${w.hours} h, likely ${w.planned_hours} h</td>
    <td>${why(w)}</td></tr>`).join("");
  const group = (title, items, cls) => (items.length ? `<tr class="group"><th colspan="6">${title}</th></tr>${rows(items, cls)}` : "");
  const by = (a, b) => (a.done ?? "").localeCompare(b.done ?? "") || b.cost - a.cost;
  const has = (kind, inPlan) => view.work.filter((w) => w.kind === kind && w.in_plan === inPlan).sort(by);
  const moved = has("promise", false);
  $("plan").innerHTML = `<thead><tr><th></th><th>Work</th><th>Your call</th><th>Who</th><th class="num">Estimate</th><th>Why</th></tr></thead><tbody>
    ${group("Fix", has("fix", true), "fix")}${group("Promise", has("promise", true), "promise")}
    ${group("Move, and tell them today", moved.filter((w) => w.matters), "move")}${group("Can wait", [...moved.filter((w) => !w.matters), ...has("fix", false)], "move")}</tbody>`;
  $("planNote").textContent = view.summary.complete ? "" : "This is a crowded list. The desk stopped searching early, so a slightly better plan may exist.";
}

function trade(t, self) {
  const out = t.out.filter((i) => work(i));
  const into = t.in.filter((i) => work(i) && i !== self);
  return `${out.length ? `pushes out ${list(out.map((i) => code(i)))}` : "pushes nothing out"}${into.length ? `, lets in ${list(into.map((i) => code(i)))}` : ""} and costs ${t.extra ? `${money(t.extra)} more` : "about the same"}`;
}

function why(w) {
  if (w.in_plan) {
    let t = `Done ${day(w.done)}.`;
    if (w.kind === "fix") {
      t += ` Saves ${w.saves_hours} h${w.saves_cost ? ` and ${money(w.saves_cost)} of late deliveries` : ""} a sprint.`;
      if (w.without) t += ` Skipping it ${trade({ ...w.without, out: w.without.out.filter((i) => i !== w.id) }, w.id)}.`;
    } else if (w.holds === false) t += ` <span class="slips">Slips if repairs run as high as in the worst recent two weeks.</span>`;
    else if (w.holds) t += " Holds even in a bad sprint.";
    return t;
  }
  const r = w.reason;
  let t = esc(r.text);
  if (r.kind === "trade" && r.out) t += ` Putting it in ${trade(r, w.id)}.`;
  if (w.message) t += `<br>${w.next_date ? `New date ${day(w.next_date)}. ` : "No safe new date yet. "}<button data-message="${esc(w.id)}">Write the message</button>`;
  return t;
}

function drawCalendar() {
  const s = view.summary;
  $("calendar").innerHTML = `<thead><tr><th></th>${view.days.map((d, k) => `<th class="${k === 5 ? "gap" : ""}">${day(d)}</th>`).join("")}</tr></thead><tbody>${view.people.map((p) => `<tr>
    <td><strong>${esc(p.name)}</strong><br><small>${hours(p.build)} to build, ${hours(p.repair)} of it repairs${p.repair_if_nothing_fixed - p.repair >= 1 ? `, down from ${hours(p.repair_if_nothing_fixed)}` : ""}</small></td>
    ${p.days.map((d, k) => cell(p, d, k)).join("")}</tr>`).join("")}</tbody>`;
  const notes = [], slip = view.work.filter((w) => w.kind === "promise" && w.holds === false);
  if (s.bad_sprint) notes.push(slip.length ? `In the worst recent two weeks repairs took ${s.bad_sprint} times the usual hours. In a sprint like that, ${list(slip.map((w) => code(w.id)))} would slip.` : s.kept ? `The promises in the plan hold even if repairs take ${s.bad_sprint} times the usual hours, as in the worst recent two weeks.` : "The plan holds no promise that is due in this sprint.");
  else notes.push("Fewer than four weeks of nights, so the desk cannot test the plan against a bad sprint.");
  for (const c of view.causes.filter((c) => c.hours >= 5 && c.handlers[0][1] >= 0.75 * c.total_hours)) {
    const [who, h] = c.handlers[0], fix = view.work.find((w) => w.kind === "fix" && w.cause === c.task && w.in_plan);
    notes.push(`${esc(who)} does ${Math.round((100 * h) / c.total_hours)}% of the repairs on <code>${esc(c.task)}</code>.${fix && fix.by !== who ? ` Giving ${code(fix.id)} to ${esc(fix.by)} spreads the knowledge.` : fix ? "" : " Nobody else is learning it in this plan."}`);
  }
  $("peopleNotes").innerHTML = notes.map((n) => `<li>${n}</li>`).join("");
}

function cell(p, d, k) {
  const cls = k === 5 ? ' class="gap"' : "", label = `${p.name}, ${day(view.days[k])}`;
  if (d.off) return `<td${cls}><button class="day off" data-day="${k}" data-who="${esc(p.name)}" aria-label="${esc(label)}: away. Click to bring back">away</button></td>`;
  const w = (h) => `width:${Math.min(100, (100 * h) / d.build)}%`;
  const parts = Object.entries(d.work).map(([i, h]) => `<span class="w-${work(i).kind}" style="${w(h)}">${h / d.build > 0.2 ? esc(i) : ""}</span>`).join("");
  const text = `${label}: ${d.repair.toFixed(1)} h repairs${Object.entries(d.work).map(([i, h]) => `, ${h.toFixed(1)} h on ${work(i).title}`).join("")}`;
  return `<td${cls}><button class="day" data-day="${k}" data-who="${esc(p.name)}" title="${esc(text)}" aria-label="${esc(text)}. Click to mark away">${d.repair > 0.01 ? `<span class="b-repair" style="${w(d.repair)}"></span>` : ""}${parts}</button></td>`;
}

function drawCauses(h) {
  const cs = view.causes, logged = new Map();
  for (const c of cs) for (const [t, n] of c.logged_as) logged.set(t, (logged.get(t) ?? 0) + n);
  const [blamed, much] = [...logged].sort((a, b) => b[1] - a[1])[0] ?? [];
  const roots = new Set(cs.map((c) => c.task));
  $("causeLead").innerHTML = `${h.nights} nights, ${day(h.first)} to ${day(h.last)}, ${h.logged_hours} repair hours logged. ${blamed && !roots.has(blamed)
    ? `The on-call log blames <code>${esc(blamed)}</code> most (${Math.round(much)} h), but no trouble started there. It was waiting for the tasks below.` : ""}
    ${h.unexplained_hours ? `The runs do not explain ${h.unexplained_hours} h.` : ""}${h.outside_hours ? ` ${h.outside_hours} h were logged outside these nights and are not counted.` : ""}${h.log_starts_late ? ` The log starts on ${day(h.log_starts_late)}. The nights before that count as nights without repairs, so the hours a sprint may be too low.` : ""}${h.ignored ? ` ${h.ignored} rows name tasks that are not in the manifest and were skipped.` : ""}`;
  $("causes").innerHTML = `<thead><tr><th>Starts at</th><th>What the log blamed, ${h.nights} nights</th><th class="num">Hours a sprint</th><th>Deliveries made late, ${h.nights} nights</th><th>Who repairs it</th><th>Fix</th><th></th></tr></thead><tbody>${cs.map((c) => `<tr>
    <td><strong><code>${esc(c.task)}</code></strong>${c.healed ? `<br><small>${c.healed} more failures healed on retry</small>` : ""}</td>
    <td data-label="The log blamed">${c.logged_as.slice(0, 3).map(([t, n]) => `<code>${esc(t)}</code> ${n} h`).join("<br>") || "Nobody logged it"}</td>
    <td class="num" data-label="Hours a sprint">${c.hours}</td>
    <td data-label="Made late">${c.late.map(([d, n]) => `${esc(d)}, ${n === 1 ? "once" : `${n} times`}`).join("<br>") || "None"}${c.late_cost ? `<br><small>${money(c.late_cost)} a sprint</small>` : ""}</td>
    <td data-label="Who repairs it">${c.handlers.map(([w, n]) => `${esc(w)} ${Math.round((100 * n) / c.total_hours)}%`).join("<br>")}</td>
    <td data-label="Fix">${c.fixes.map((f) => code(f)).join(" ") || `<button data-newfix="${esc(c.task)}">Add a fix</button>`}</td>
    <td><button data-nights="${esc(c.task)}" aria-expanded="${open?.task === c.task}">${open?.task === c.task ? "Hide" : "Show the nights"}</button></td></tr>`).join("") || '<tr><td colspan="7">No repair hours and no late delivery in these files.</td></tr>'}</tbody>`;
  drawNight();
}

function drawNight() {
  const c = open && view.causes.find((x) => x.task === open.task);
  if (!c) { $("night").innerHTML = ""; return; }
  const i = c.incidents.find((x) => x.night === open.night) ?? c.incidents.at(-1);
  const how = { failed: "ran out of automatic retries and waited for a person", slow: "ran far over its usual time", healed: "failed once and healed on its own retry" }[i.how];
  $("night").innerHTML = `<div class="row"><label>Night <select id="pickNight">${c.incidents.map((x) => `<option value="${x.night}"${x === i ? " selected" : ""}>${day(x.night)}</option>`).join("")}</select></label>
    <span><code>${esc(c.task)}</code> ${how}. ${i.logged.length ? `The log says: ${i.logged.map((l) => `${esc(l.engineer)}, ${l.hours} h on <code>${esc(l.task)}</code>`).join("; ")}.` : "Nobody logged time on it."}</span></div>
    <ol class="chain">${i.chain.map((s) => `<li class="${s.task === c.task ? "root" : ""}"><strong>${esc(s.task)}</strong><br>${s.started ?? "not run"} to ${s.ended ?? "not finished"}<br><small>${s.minutes ?? 0} min, usually ${s.usual ?? "unknown"}${s.failures ? `, ${s.failures} failed ${s.failures > 1 ? "tries" : "try"}` : ""}</small></li>`).join("")}
    ${i.late.map((l) => `<li class="end"><strong>${esc(l.label)}</strong><br>due ${l.due}<br><span class="slips">Late that morning</span></li>`).join("")}</ol>`;
}

function drawSettings() {
  const s = state.sprint;
  $("ahead").innerHTML = [0, 1, 2, 3, 4, 5, 6].map((n) => `<option value="${n}"${n === s.ahead ? " selected" : ""}>${n === 0 ? "this sprint only" : n === 1 ? "1 sprint after this one" : `${n} sprints after this one`}</option>`).join("");
  $("hourCost").value = s.hour_cost;
  $("start").value = s.start;
  $("team").innerHTML = `<thead><tr><th>Name</th><th>Build hours a day</th><th>Skills, with commas</th><th></th></tr></thead><tbody>${s.team.map((p, k) => `<tr>
    <td><input data-team="${k}" data-field="name" value="${esc(p.name)}" maxlength="80" aria-label="Name"></td>
    <td data-label="Build hours a day"><input data-team="${k}" data-field="hours" type="number" min="0.5" max="12" step="0.5" value="${p.hours}" aria-label="Build hours a day for ${esc(p.name)}"></td>
    <td data-label="Skills, with commas"><input data-team="${k}" data-field="skills" autocapitalize="none" value="${esc(p.skills.join(", "))}" aria-label="Skills of ${esc(p.name)}"></td>
    <td><button data-drop="${k}"${s.team.length < 2 ? " disabled" : ""}>Remove</button></td></tr>`).join("")}</tbody>`;
  $("skills").innerHTML = [...new Set(s.team.flatMap((p) => p.skills))].map((x) => `<option value="${esc(x)}">`).join("");
  $("tasks").innerHTML = view.tasks.map((x) => `<option value="${esc(x)}">`).join("");
}

let editing = null;
function editWork(w) {
  editing = w;
  const f = $("workForm").elements;
  $("workTitle").textContent = w.title ? `${w.id}: ${w.title}` : "Add work";
  f.needs.innerHTML = `<option value="">Nothing</option>${state.sprint.work.filter((x) => x.id !== w.id).map((x) => `<option value="${esc(x.id)}">${esc(x.id)} ${esc(x.title)}</option>`).join("")}`;
  for (const k of ["kind", "title", "skill", "hours", "promised_to", "due", "cost", "cause"]) f[k].value = w[k] ?? "";
  f.removes.value = Math.round(100 * (w.removes ?? 0.9));
  f.needs.value = w.needs?.[0] ?? "";
  $("workError").textContent = "";
  $("removeWork").hidden = !work(w.id);
  showKind();
  $("workBox").showModal();
}
function showKind() {
  const kind = $("workForm").elements.kind.value;
  for (const el of document.querySelectorAll("[data-for]")) el.hidden = el.dataset.for !== kind;
  $("workForm").elements.cause.required = kind === "fix";
}
function newId(kind) {
  const letter = kind === "fix" ? "F" : "P";
  for (let n = 1; ; n++) if (!work(letter + n)) return letter + n;
}
function forget(id) {
  state.sprint.work = state.sprint.work.filter((w) => w.id !== id);
  for (const w of state.sprint.work) w.needs = (w.needs ?? []).filter((n) => n !== id);
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.edit) editWork(structuredClone(work(d.edit)));
  if (d.newfix) editWork({ id: newId("fix"), kind: "fix", title: "", skill: "", hours: 8, cause: d.newfix, removes: 0.9 });
  if (d.nights) { open = open?.task === d.nights ? null : { task: d.nights }; drawCauses(view.history); if (open) $("night").scrollIntoView({ block: "nearest" }); }
  if (d.message) {
    const w = view.work.find((x) => x.id === d.message);
    $("messageTitle").textContent = `To ${w.promised_to || "whoever is waiting"}`;
    $("messageText").value = w.message;
    $("copied").textContent = "";
    $("messageBox").showModal();
  }
  if (d.day) {
    const p = state.sprint.team.find((x) => x.name === d.who), date = view.days[d.day], away = p.off.includes(date);
    p.off = away ? p.off.filter((x) => x !== date) : [...p.off, date];
    refresh(`${p.name} is ${away ? "back" : "away"} on ${day(date)}.`);
  }
  if (d.drop) { const [p] = state.sprint.team.splice(d.drop, 1); for (const w of state.sprint.work) if (w.owner === p.name) w.owner = null; refresh(`${p.name} is off the team.`); }
});

document.addEventListener("change", (e) => {
  const d = e.target.dataset, v = e.target.value;
  if (d.call) { work(d.call).pin = v; refresh(`${d.call} is now "${CALLS[v]}".`); }
  if (d.owner) { work(d.owner).owner = v || null; refresh(v ? `Only ${v} may do ${d.owner}.` : `Anyone able may do ${d.owner}.`); }
  if (d.team) {
    const p = state.sprint.team[d.team], old = p.name;
    p[d.field] = d.field === "skills" ? v.split(",").map((x) => x.trim()).filter(Boolean) : d.field === "hours" ? Number(v) : v.trim();
    if (d.field === "name") for (const w of state.sprint.work) if (w.owner === old) w.owner = p.name;
    refresh(`${p.name || old} changed.`);
  }
  if (e.target.id === "ahead") { state.sprint.ahead = Number(v); refresh(v === "0" ? "Counting this sprint only." : `Counting ${v} more sprint${v === "1" ? "" : "s"} of repairs and late deliveries.`); }
  if (e.target.id === "hourCost") { state.sprint.hour_cost = Number(v); refresh(`An engineer hour costs ${money(v)}.`); }
  if (e.target.id === "start") {
    if (!v) { drawSettings(); return; }
    const s = state.sprint, by = Math.round((Date.parse(v) - Date.parse(s.start)) / DAY);
    s.start = v;
    // An unfinished or odd date is refused by the server; moving the others by it could leave the calendar.
    if (by % 7 === 0 && Math.abs(by) < 3700) {
      for (const w of s.work) if (w.due) w.due = shift(w.due, by);
      for (const p of s.team) p.off = p.off.map((x) => shift(x, by));
    }
    refresh(`The sprint starts ${day(v)}. Due dates and days away moved with it.`);
  }
  if (e.target.id === "pickNight") { open.night = v; drawNight(); $("pickNight").focus(); }
  if (e.target.name === "kind") showKind();
});

$("add").onclick = () => editWork({ id: newId("promise"), kind: "promise", title: "", skill: "", hours: 16, cost: 1000, due: view.days[9] });
$("addPerson").onclick = () => {
  let n = state.sprint.team.length + 1;
  while (state.sprint.team.some((p) => p.name === `Person ${n}`)) n++;
  state.sprint.team.push({ name: `Person ${n}`, hours: 5.5, skills: ["dbt"], off: [], lead: false });
  refresh(`Person ${n} joined with the skill dbt.`);
};
$("cancelWork").onclick = () => $("workBox").close();
$("removeWork").onclick = () => { forget(editing.id); $("workBox").close(); refresh(`${editing.id} is off the list.`); };
$("workForm").onsubmit = async (e) => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target)), isNew = !work(editing.id), fix = f.kind === "fix";
  const id = isNew ? newId(f.kind) : editing.id;
  const w = { ...editing, id, kind: f.kind, title: f.title, skill: f.skill.trim(), hours: Number(f.hours), promised_to: fix ? "" : f.promised_to,
    due: (!fix && f.due) || null, cost: fix ? 0 : Number(f.cost) || 0, cause: fix ? f.cause : null, removes: Number(f.removes) / 100 || 0.9, needs: f.needs ? [f.needs] : [] };
  if (isNew) state.sprint.work.push(w);
  else state.sprint.work = state.sprint.work.map((x) => (x.id === id ? w : x));
  const save = e.submitter ?? {};
  save.disabled = true;
  const problem = await refresh(isNew ? `${id} added.` : `${id} changed.`);
  save.disabled = false;
  if (typeof problem === "string") $("workError").textContent = problem;
  else $("workBox").close();
};

$("closeNote").onclick = () => say("");
$("worst").onclick = () => {
  const c = view.causes[0];
  if (c) { open = { task: c.task }; drawCauses(view.history); }
  // On a phone the table is a long list, so go straight to the night itself.
  const phone = matchMedia("(max-width: 600px)").matches && c;
  (phone ? $("night") : $("causeLead").parentElement).scrollIntoView({ behavior: "smooth" });
};
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("messageText").value); $("copied").textContent = "Copied."; }
  catch { $("messageText").select(); $("copied").textContent = "The text is selected. Copy it by hand."; }
};

/* A real manifest runs to many megabytes. Only the graph and the deadlines leave the browser. */
function slim(text) {
  const m = JSON.parse(text), meta = (n) => ({ ...n.meta, ...n.config?.meta });
  const pick = (group, keep) => Object.fromEntries(Object.entries(group ?? {}).filter(([, n]) => keep(n)).map(([k, n]) => {
    const { airflow_task, deadline, late_cost } = meta(n);
    return [k, { name: n.name, label: n.label, resource_type: n.resource_type, meta: { airflow_task, deadline, late_cost }, depends_on: { nodes: n.depends_on?.nodes ?? [] } }];
  }));
  return JSON.stringify({ nodes: pick(m.nodes, (n) => ["model", "seed", "snapshot"].includes(n.resource_type)), sources: pick(m.sources, () => true), exposures: pick(m.exposures, () => true) });
}
$("own").onclick = () => { $("filesError").textContent = ""; $("filesBox").showModal(); };
$("cancelFiles").onclick = () => $("filesBox").close();
$("filesForm").onsubmit = async (e) => {
  e.preventDefault();
  const files = { ...(state.files ?? sample.files) }, chosen = [...e.target.elements].filter((x) => x.type === "file" && x.files[0]);
  if (!chosen.length) { $("filesError").textContent = "Choose at least one file."; return; }
  try {
    for (const x of chosen) files[x.name] = x.name === "manifest.json" ? slim(await x.files[0].text()) : await x.files[0].text();
  } catch { $("filesError").textContent = "manifest.json cannot be read as a dbt manifest."; return; }
  state.files = files;
  open = null;
  const problem = await refresh("Your files are in.");
  if (typeof problem === "string") { $("filesError").textContent = problem; return; }
  e.target.reset();
  $("filesBox").close();
};

async function start() {
  try {
    const r = await fetch("/api/sample");
    if (!r.ok) throw 0;
    sample = await r.json();
  } catch { $("status").textContent = "The desk did not answer. Reload the page in a moment."; $("status").className = "error"; return; }
  $("samples").innerHTML = Object.entries(sample.files).map(([n, t]) => `<a download="${n}" href="${URL.createObjectURL(new Blob([t]))}">${n}</a>`).join(", ");
  view = good = undefined; open = null;
  state = recall();
  if (state && await refresh() === false) { say("Your changes are still here. <strong>Reset sample data</strong> starts over."); return; }
  state = { sprint: structuredClone(sample.sprint), files: null };
  await refresh();
}
$("reset").onclick = async () => {
  if (!sample) return start();
  state = { sprint: structuredClone(sample.sprint), files: null };
  open = null;
  await refresh();
};
start();
