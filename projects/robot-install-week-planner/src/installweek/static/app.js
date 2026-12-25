const $ = (s) => document.querySelector(s);
const esc = (x) => String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const money = (x) => "$" + Math.round(x).toLocaleString("en-US");
const WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri"];
const day = (d) => (d > 5 ? "next " : "") + WEEK[(d - 1) % 5];
const days = (n) => `${n} day${n === 1 ? "" : "s"}`;
const plus = (n) => (n > 0 ? "+" + money(n) : "same cost");
const nobody = (p) => (p === "hold" ? "Nobody" : p);
const KEY = "install-week-1";

let meta, state, advice, error = "", edit = null, extra = null, notes = false, own = null, busy = false, turn = 0;
const open = new Set();
let pressed = false, waiting = false; // a redraw waits while a button is held down or a number is half typed

function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: the page works without it */ }
}
function load() {
  try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; }
}
function say(text) {
  $("#say").textContent = text;
  clearTimeout(say.t);
  say.t = setTimeout(() => ($("#say").textContent = ""), 3500);
}
async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw new Error("No connection to the planner. Your entries are kept. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(data?.error || `The planner answered with fault ${r.status}. Try again in a moment.`);
  if (!data) throw new Error("The planner sent no answer. Try again in a moment.");
  return data;
}
const ask = () => ({ territory: state.territory, focus: state.focus, who: state.who });
const lateOf = (a) => Object.fromEntries(a.jobs.map((j) => [j.id, a.best_plan.held.includes(j.id) ? null : a.best_plan.bookings[j.id].days_late]));

async function plan(change) {
  const mine = ++turn, before = advice;
  working(true); if (!advice) draw();
  try {
    const a = await call("api/advise", ask());
    if (mine !== turn) return;
    advice = a; error = ""; state.focus = a.focus;
    if (change) edit = { what: change, before, after: a };
    save();
  } catch (e) {
    if (mine !== turn) return;
    error = e.message;
  }
  working(false); draw();
}
function working(on) {
  busy = on;
  $("#app").classList.toggle("busy", on);
  clearTimeout(working.t);
  $("#wait").textContent = "";
  if (on) working.t = setTimeout(() => ($("#wait").textContent = "Working it out. A full team with ten jobs can take half a minute."), 1000);
}
function changed(what) {
  state.who = null; extra = null; notes = false;
  plan(what);
}

function heading() {
  const t = state.territory, j = t.jobs.find((x) => x.id === advice.focus), a = advice;
  const stuck = j.started && j.trouble;
  return `<section class="card two"><div>
    <div class="row between"><h1>${esc(j.id)}${stuck ? " is stuck. Who goes?" : ": who goes?"}</h1>
      <label class="small">Decide about <select data-set="focus" data-key="focus">${t.jobs.map((x) => `<option ${x.id === j.id ? "selected" : ""}>${esc(x.id)}</option>`).join("")}</select></label></div>
    <p><b>${esc(j.work)}</b> at ${esc(j.site)}, ${esc(j.city)}. Due ${day(j.due)}. Each late day costs ${money(j.late_cost)}.${j.booked ? ` Booked: ${esc(j.booked)}.` : ""}</p>
    ${j.trouble ? `<p class="trouble">${esc(j.trouble)}</p>` : ""}
    <p class="small"><b>Still to do:</b> ${j.tasks.map((k) => `${esc(meta.skills[k.skill])} level ${k.level}, ${days(k.days)}`).join("; ")}.</p>
    ${a.plan ? candidates(a) : ""}</div>
    ${a.plan ? totals(a) : `<div class="error" role="alert">${esc(a.problem)} Set it back to "Let the plan decide" under Sites.</div>`}</section>`;
}
function candidates(a) {
  return `<div class="scroll"><table class="stack"><thead><tr><th>Send</th><th>Done</th><th>What else moves</th><th class="num">Two weeks cost</th><th></th></tr></thead><tbody>${a.candidates.map((c) => {
    const on = c.person === a.chosen, name = `<b>${esc(nobody(c.person))}</b>${c.person === a.best ? ' <span class="tag pick">Best</span>' : ""}${c.booked ? ' <span class="tag plain">Booked</span>' : ""}`;
    if (c.why_not) return `<tr class="no"><td>${name}</td><td class="wide" colspan="4">Cannot: ${esc(c.why_not)}</td></tr>`;
    const gives = [c.swaps.join(", "), c.slips, c.coached.length ? `you coach ${c.coached.join(" and ")}` : ""].filter(Boolean).join("; ");
    return `<tr class="${on ? "on" : ""}"><td>${name}</td><td>${esc(c.done)}${c.days_late ? ` <span class="tag bad">${days(c.days_late)} late</span>` : ' <span class="tag ok">on time</span>'}</td><td class="wide">${esc(gives) || "Nothing else moves"}</td><td class="num">${money(c.cost)}${c.extra ? `<br><span class="small muted">${plus(c.extra)}</span>` : ""}</td><td>${on ? '<span class="small">shown below</span>' : `<button data-who="${esc(c.person)}" data-key="who-${esc(c.person)}">Look at ${c.person === "hold" ? "nobody" : esc(c.person)}</button>`}</td></tr>`;
  }).join("")}</tbody></table></div>`;
}
function totals(a) {
  const late = a.jobs.filter((j) => a.plan.bookings[j.id]?.days_late), b = a.as_booked;
  const old = Object.entries(b.late).filter(([k, v]) => v && !b.held.includes(k)).length;
  const c = a.candidates.find((x) => x.person === a.chosen), pol = state.territory.policy;
  return `<div class="sum"><div><h2>${a.chosen === a.best ? "The plan" : "Your choice"}: ${a.chosen === "hold" ? "nobody goes" : a.chosen === "You" ? "you go" : `send ${esc(a.chosen)}`}</h2>
    <div class="big">${money(a.plan.cost)}</div><p class="small muted">for late days, trips, changes and your hours</p>
    <p>${late.length} job${late.length === 1 ? "" : "s"} late, ${a.plan.held.length} not staffed${state.territory.people.some((p) => p.manager) ? `, ${a.plan.manager_hours} of your ${pol.manager_hours} hours used` : ""}.${c.extra ? ` ${plus(c.extra)} against ${esc(nobody(a.best))}.` : ""}</p></div>
    <div><h3>If nobody changes jobs</h3><p><b>${money(b.cost)}</b>. ${old} job${old === 1 ? "" : "s"} late, ${b.held.length} not staffed${b.held.length ? ` (${b.held.map(esc).join(", ")})` : ""}.</p></div>
    <details data-open="cost"${open.has("cost") ? " open" : ""}><summary>How the cost is counted</summary><p class="small">Late working days at each job's rate. A job nobody takes counts as done at the end of week three. Then trips, changed bookings and your hours at these prices:</p>
      <div class="row small">${[["trip_cost", "One trip leg $"], ["change_cost", "One changed booking $"], ["manager_hour_cost", "One hour of yours $"], ["max_nights", "Nights away, most each"]].map(([k, l]) => `<label>${l} <input class="n" type="number" min="0" max="${k === "max_nights" ? 14 : 100000}" value="${pol[k]}" data-policy="${k}" data-key="pol-${k}"></label>`).join("")}</div></details>
    <div class="row"><button class="main" data-do="notes" data-key="notes">Write the notes for this plan</button></div>${changes(a)}</div>`;
}
function editStrip() {
  if (!edit) return "";
  const { what, before, after } = edit;
  if (!before?.plan || !after.plan || before.focus !== after.focus) return "";
  const x = lateOf(before), y = lateOf(after), diff = [];
  for (const id in y) {
    if (!(id in x) || x[id] === y[id]) continue;
    diff.push(y[id] === null ? `${id} is no longer staffed` : x[id] === null ? `${id} is staffed again` : y[id] === 0 ? `${id} is on time` : `${id} ends ${days(y[id])} late, was ${x[id] ? days(x[id]) : "on time"}`);
  }
  const moved = Object.values(after.best_plan.bookings).filter((b) => before.best_plan.bookings[b.job] && before.best_plan.bookings[b.job].person !== b.person).map((b) => `${b.job} goes to ${b.person}`);
  const best = (a) => a.candidates.find((c) => c.person === a.best).cost;
  const parts = [...moved, ...diff];
  return `<section class="edit" id="edit"><button data-do="close-edit">Close</button><b>${esc(what)}</b> Best was ${esc(nobody(before.best))} at ${money(best(before))}. Now ${esc(nobody(after.best))} at ${money(best(after))}. ${parts.length ? esc(parts.join("; ")) + "." : "No booking moves."}</section>`;
}
function board() {
  const t = state.territory, a = advice, jobs = Object.fromEntries(t.jobs.map((j) => [j.id, j]));
  const col = (s, e) => `grid-column:${s + 1}/${e + 1}`;
  const lines = t.people.map((p) => {
    const mine = Object.values(a.plan.bookings).filter((b) => b.person === p.name);
    const l = a.load.find((x) => x.person === p.name);
    const bars = mine.map((b) => {
      const j = jobs[b.job], cls = b.job === a.focus ? "focus" : b.days_late ? "late" : "";
      const text = `${b.job}: ${j.work}, ${j.city}. ${day(Math.floor(b.start / 2) + 1)} to ${day(Math.ceil(b.end / 2))}, due ${day(j.due)}${b.days_late ? `, ${days(b.days_late)} late` : ""}`;
      return (b.travel_start < b.start ? `<i class="trip" style="${col(b.travel_start, b.start)}" title="Travel"></i>` : "")
        + `<button class="bar ${cls}" style="${col(b.start, b.end)}" title="${esc(text)}" aria-label="${esc(text)}" data-job="${esc(b.job)}">${esc(b.job)}${b.days_late ? ` late ${b.days_late}d` : ""}</button>`
        + (b.travel_end > b.end ? `<i class="trip" style="${col(b.end, b.travel_end)}" title="Trip home"></i>` : "");
    }).join("");
    const off = p.off.map((d) => `<i class="away" style="${col(d * 2 - 2, d * 2)}">off</i>`).join("");
    return `<div class="line"><span><b>${esc(p.name)}</b> <span class="small muted">${days(l.field_days)} out</span></span><div class="lane">${off}${bars}</div></div>`;
  });
  const held = a.plan.held.map((id) => `<button data-job="${esc(id)}">${esc(id)}, ${esc(jobs[id].city)}</button>`).join(" ");
  return `<section class="card"><div class="row between"><h2>Two weeks on the board</h2><span class="small muted legend"><i class="key" style="background:var(--accent)"></i>this job <i class="key" style="background:#cfe0ea"></i>on time <i class="key" style="background:#f3bcb7"></i>late <i class="key" style="background:#b9c1bd"></i>travel</span></div>
    <div class="scroll" tabindex="0" aria-label="Board, scrolls sideways"><div class="board"><div class="line"><span></span><div class="lane head">${Array.from({ length: 10 }, (_, i) => `<span><span class="long">${day(i + 1)}</span><span class="short">${WEEK[i % 5]}</span></span>`).join("")}</div></div>${lines.join("")}</div></div>
    ${held ? `<p class="row small" style="margin-top:10px"><b>Not staffed:</b> ${held}</p>` : ""}</section>`;
}
function changes(a) {
  const moves = a.moves.map((m) => `<li><b>${esc(m.job)}</b> ${esc(m.from)} → ${esc(m.to || "nobody")}<br><span class="muted">${esc(m.reason)}</span></li>`).join("");
  return `<div><h3>What changes, and why</h3><p class="small muted" style="margin:0">The price of leaving the booked engineer on the job, with the two weeks solved again.</p><ul class="list small">${moves || "<li>Nobody changes jobs.</li>"}</ul></div>`;
}
function why() {
  const calls = advice.calls.map((c) => `<li><div class="row between"><b>${esc(c.site)} (${esc(c.job)})</b>${c.saves > 0 ? `<span class="tag ok">worth ${money(c.saves)} if done today</span>` : ""}</div>${esc(c.ask)} <span class="muted">${esc(c.promised[0].toUpperCase() + c.promised.slice(1))}.${c.saves === 0 ? " An earlier fix saves nothing. Confirm the date." : ""}</span></li>`).join("");
  return `<section class="card"><h2>Sites to call before anyone travels</h2><p class="small muted">A site with a failing check gets no engineer until the day after the promised fix.</p><ul class="list pair">${calls || "<li>All sites are ready.</li>"}</ul></section>`;
}
function sites() {
  const t = state.territory, info = advice.plan ? Object.fromEntries(advice.jobs.map((j) => [j.id, j])) : {};
  return `<section class="card"><h2>Sites</h2><p class="small muted">Open a job to change a reading, a date or who takes it. The plan follows.</p>${t.jobs.map((j, i) => {
    const x = info[j.id], b = advice.plan?.bookings[j.id];
    const ready = !x ? "" : x.ready === null ? '<span class="tag bad">Not ready</span>' : x.ready_half ? `<span class="tag plain">Ready ${esc(x.ready)}</span>` : '<span class="tag ok">Ready</span>';
    const who = !x ? "" : b ? `${esc(b.person)}, done ${day(Math.ceil(b.end / 2))}${b.end % 2 ? " noon" : ""} ${b.days_late ? `<span class="tag bad">${days(b.days_late)} late</span>` : ""}` : "Not staffed";
    const opt = (v, l) => `<option value="${esc(v)}" ${(j.pin || "") === v ? "selected" : ""}>${esc(l)}</option>`;
    return `<details class="job" id="job-${i}" data-open="job-${esc(j.id)}"${open.has("job-" + j.id) ? " open" : ""}><summary><b class="id">${esc(j.id)}</b><span class="where">${esc(j.work)}<br><span class="small muted">${esc(j.site)}, ${esc(j.city)}</span></span><span>${ready}</span><span class="who small">${who}</span></summary><div class="body">
      ${x?.note ? `<p class="trouble">${esc(x.note)}</p>` : ""}
      <div class="row"><label>Who goes <select data-j="${i}" data-field="pin" data-key="pin-${i}">${opt("", "Let the plan decide")}${t.people.map((p) => opt(p.name, p.name)).join("")}${opt("hold", "Nobody, hold it")}</select></label>
        <label>Due <select data-j="${i}" data-field="due" data-key="due-${i}">${dayOptions(j.due)}</select></label>
        <label>One late day costs $ <input class="n" type="number" min="0" max="1000000" value="${j.late_cost}" data-j="${i}" data-field="late_cost" data-key="late-${i}"></label></div>
      ${j.checks.length ? `<div class="scroll"><table class="checks"><thead><tr><th>Site check</th><th>Measured</th><th>Rated or needed</th><th>Result</th><th>Fix promised</th></tr></thead><tbody>${j.checks.map((c, k) => {
        const r = x?.checks[k], yes = c.kind === "guarding" || c.kind === "parts", m = meta.checks[c.kind];
        return `<tr><td>${esc(m.label)}</td><td>${yes ? `<select data-j="${i}" data-c="${k}" data-field="have" data-key="c-${i}-${k}"><option value="0">Not yet</option><option value="1" ${c.have >= c.need ? "selected" : ""}>Yes</option></select>` : `<label><input class="n" type="number" step="any" min="0" value="${c.have}" data-j="${i}" data-c="${k}" data-field="have" data-key="c-${i}-${k}" aria-label="${esc(m.label)}, measured"> ${esc(m.unit)}</label>`}</td><td data-label="Rated or needed">${yes ? "" : `${c.need} ${esc(m.unit)}`}</td><td>${r ? `<span class="tag ${r.ok ? "ok" : "bad"}">${r.ok ? "Pass" : "Fail"}</span> <span class="small muted">${yes ? "" : esc(r.reading)}</span>` : ""}</td><td data-label="Fix promised">${r && !r.ok ? `<select data-j="${i}" data-c="${k}" data-field="fixed_by" data-key="f-${i}-${k}" aria-label="Fix promised for"><option value="">No date</option>${dayOptions(c.fixed_by)}</select>` : ""}</td></tr>`;
      }).join("")}</tbody></table></div>` : '<p class="muted">No site checks for this job.</p>'}
      <p class="small"><b>Work:</b> ${j.tasks.map((k) => `${esc(meta.skills[k.skill])} level ${k.level}, ${days(k.days)}${k.note ? ` (${esc(k.note)})` : ""}`).join("; ")}.</p></div></details>`;
  }).join("")}</section>`;
}
const dayOptions = (now) => Array.from({ length: 10 }, (_, i) => `<option value="${i + 1}" ${now === i + 1 ? "selected" : ""}>${day(i + 1)}</option>`).join("");
function team() {
  const t = state.territory, load = advice.plan ? Object.fromEntries(advice.load.map((l) => [l.person, l])) : {};
  return `<section class="card"><h2>The team</h2><p class="small muted">Skill levels: 0 no, 1 helps, 2 works alone, 3 signs off. One level short is possible with your coaching: the task takes half as long again and one hour of yours per half day. Safety cannot be coached. Over 50 hours a week means one day kept free, over 60 means two. Nights count one for each working day at a site more than 60 road miles from home.</p>
    <div class="scroll"><table class="team"><thead><tr><th>Name</th>${Object.values(meta.skills).map((s) => `<th>${esc(s)}</th>`).join("")}<th>Hours a week, last two</th><th>Days off</th><th>This plan</th></tr></thead><tbody>${t.people.map((p, i) => {
      const l = load[p.name];
      return `<tr><td><b>${esc(p.name)}</b><br><span class="small muted">${esc(p.home)}</span></td>${Object.keys(meta.skills).map((s) => `<td data-label="${esc(meta.skills[s])}"><select data-p="${i}" data-skill="${s}" data-key="s-${i}-${s}" aria-label="${esc(p.name)}, ${esc(meta.skills[s])}">${[0, 1, 2, 3].map((n) => `<option ${n === (p.skills[s] || 0) ? "selected" : ""}>${n}</option>`).join("")}</select></td>`).join("")}
        <td data-label="Hours a week, last two"><input class="n" type="number" min="0" max="100" value="${p.recent_hours}" data-p="${i}" data-field="recent_hours" data-key="h-${i}" aria-label="${esc(p.name)}, hours a week"></td>
        <td class="wide" data-label="Days off"><span class="days">${Array.from({ length: 10 }, (_, d) => `<button data-off="${i}" data-day="${d + 1}" data-key="o-${i}-${d}" aria-pressed="${p.off.includes(d + 1)}" aria-label="${esc(p.name)} off ${day(d + 1)}">${WEEK[d % 5][0]}</button>`).join("")}</span></td>
        <td class="small wide">${l ? `${days(l.field_days)} out, ${l.nights} night${l.nights === 1 ? "" : "s"}<br>${l.free_days} free${l.must_free ? `, ${l.must_free} required` : ""}` : ""}</td></tr>`;
    }).join("")}</tbody></table></div>
    ${t.people.some((p) => p.manager) ? `<p class="row" style="margin-top:12px"><label>Hours you can give in these two weeks <input class="n" type="number" min="0" max="80" value="${t.policy.manager_hours}" data-policy="manager_hours" data-key="pol-hours"></label><span class="small muted">20 is a quarter of 80. Trips, site work and coaching all use them.</span></p>` : ""}</section>`;
}
function help() {
  return `<section class="card"><div class="row between"><div><h2>What else would help</h2><p class="small muted">Changes one thing at a time: a site fixed today, one more day of yours, one skill level for one engineer.</p></div><button data-do="levers" data-key="levers">Try each one</button></div>
    ${!extra ? "" : extra.error ? `<p class="error">${esc(extra.error)}</p>` : `<p class="small">${extra.tried} tried${extra.complete ? "" : ", then the time was up"}. ${extra.rows.length ? `${extra.rows.length} would save money.` : "None would save money."}</p>${extra.rows.length ? `<div class="scroll"><table class="stack"><thead><tr><th>Change</th><th>Kind</th><th>Why it helps</th><th class="num">Saves</th></tr></thead><tbody>${extra.rows.map((r) => `<tr><td>${esc(r.what)}</td><td>${esc(r.kind)}</td><td class="wide">${esc(r.then)}</td><td class="num">${money(r.saves)}</td></tr>`).join("")}</tbody></table></div>` : ""}`}</section>`;
}
const noteText = () => advice.notes.map((n) => `TO ${n.to}\n${n.text}`).join("\n\n");
function notesCard() {
  if (!notes || !advice.plan) return "";
  return `<section class="card" id="notes"><div class="row between"><h2>Notes for this plan</h2><div class="row"><button data-do="copy">Copy all notes</button><button data-do="download">Download as text</button><button data-do="close-notes">Close</button></div></div><p class="small muted">Nothing is sent. One note for each engineer, then one for each customer who needs a call.</p><pre>${esc(noteText())}</pre></section>`;
}
function ownCard() {
  if (!own) return "";
  return `<section class="card" id="own"><div class="row between"><h2>Your own team and jobs</h2><button data-do="close-own">Close</button></div>
    <p class="small muted">Edit the tables, or paste yours from a spreadsheet with the header row. Up to 8 people and 10 jobs. A task reads <code>plc3:1.5 what to do</code>: skill, level, days. A check reads <code>air 72/90 by Wed</code>: measured, needed. Your text is used for the answer and not stored on the server.</p>
    ${own.error ? `<p class="error" role="alert">${esc(own.error)}</p>` : ""}
    <label for="t-people"><b>People</b></label><textarea id="t-people" rows="8" spellcheck="false" maxlength="20000">${esc(own.people)}</textarea>
    <label for="t-jobs"><b>Jobs</b></label><textarea id="t-jobs" rows="12" spellcheck="false" maxlength="60000">${esc(own.jobs)}</textarea>
    <details class="small"><summary>Cities the planner knows</summary><p>${meta.cities.map(esc).join(", ")}. For any other place write latitude and longitude, like <code>47.04 -122.90</code>.</p></details>
    <p class="row"><button class="main" data-do="use-own">Plan with these tables</button></p></section>`;
}
const typing = (el) => el?.type === "number" && el.value !== el.defaultValue;
function draw() {
  if (pressed || typing(document.activeElement)) { waiting = true; return; }
  waiting = false;
  const key = document.activeElement?.dataset?.key;
  if (own && $("#t-people")) { own.people = $("#t-people").value; own.jobs = $("#t-jobs").value; }
  const err = error ? `<div class="error" role="alert">${esc(error)} <button data-do="retry">Try again</button></div>` : "";
  const scrolls = [...document.querySelectorAll(".scroll")].map((e) => e.scrollLeft);
  $("#app").innerHTML = ownCard() + err + (advice ? editStrip() + heading() + (advice.plan ? board() + why() : "") + notesCard() + sites() + team() + (advice.plan ? help() : "") : error ? "" : '<p class="muted">Working out the plan.</p>');
  document.querySelectorAll(".scroll").forEach((e, i) => { if (scrolls[i]) e.scrollLeft = scrolls[i]; });
  $("#app").classList.toggle("busy", busy);
  if (key) document.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
}
const show = (id) => $(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

async function reset() {
  const s = await call("api/sample");
  meta = s; state = { territory: s.territory, focus: null, who: null };
  advice = null; edit = extra = own = null; notes = false; error = ""; open.clear();
  await plan();
}
const actions = {
  async reset() { await reset(); say("Sample data is back."); },
  async retry() { if (meta) await plan(); else await start(); },
  async own() { own = { ...(await call("api/tables", ask())), error: "" }; draw(); show("#own"); },
  "close-own"() { own = null; draw(); },
  async "use-own"() {
    own.people = $("#t-people").value; own.jobs = $("#t-jobs").value;
    try {
      const { territory } = await call("api/parse", { people: own.people, jobs: own.jobs, policy: state.territory.policy });
      state = { territory, focus: null, who: null }; advice = own = edit = extra = null; notes = false; open.clear();
      await plan(); scrollTo(0, 0);
    } catch (e) { if (own) { own.error = e.message; draw(); show("#own"); } else throw e; }
  },
  async levers() {
    const mine = turn; working(true);
    let r; try { r = await call("api/levers", ask()); } catch (e) { r = { error: e.message }; }
    if (mine !== turn) return;
    extra = r; working(false); draw();
  },
  "close-edit"() { edit = null; draw(); },
  notes() { notes = true; draw(); show("#notes"); },
  "close-notes"() { notes = false; draw(); },
  async copy() {
    try { await navigator.clipboard.writeText(noteText()); say("Copied."); } catch { say("The browser did not allow copying. Use Download as text."); }
  },
  download() {
    const a = document.createElement("a"), url = URL.createObjectURL(new Blob([noteText()], { type: "text/plain" }));
    a.href = url; a.download = "install-week-notes.txt"; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};
const release = () => setTimeout(() => { pressed = false; if (waiting) draw(); });
document.addEventListener("pointerdown", (e) => { pressed = Boolean(e.target.closest("button, summary")); });
document.addEventListener("pointerup", release);
document.addEventListener("pointercancel", release);
document.addEventListener("focusout", () => setTimeout(() => { if (waiting) draw(); }));
document.addEventListener("click", async (e) => {
  pressed = false;
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.do) {
    try { await actions[d.do](); } catch (x) { error = x.message; working(false); draw(); }
  } else if (d.who) { state.who = d.who; edit = null; notes = false; plan(); }
  else if (d.off) {
    const p = state.territory.people[d.off], n = +d.day, off = !p.off.includes(n);
    p.off = off ? [...p.off, n].sort((x, y) => x - y) : p.off.filter((x) => x !== n);
    changed(`${p.name} is ${off ? "off" : "back"} ${day(n)}.`);
  } else if (d.job) {
    open.add("job-" + d.job); draw(); show("#job-" + state.territory.jobs.findIndex((j) => j.id === d.job));
  }
});
document.addEventListener("toggle", (e) => {
  const k = e.target.dataset?.open;
  if (k) e.target.open ? open.add(k) : open.delete(k);
}, true);
document.addEventListener("change", (e) => {
  const el = e.target, d = el.dataset, t = state?.territory;
  if (d.set === "focus") { state.focus = el.value; state.who = null; edit = null; notes = false; return plan(); }
  if (d.j === undefined && d.p === undefined && !d.policy) return;
  if (el.type === "number" && (el.value === "" || !el.checkValidity())) {
    say(el.max ? `Enter a number from ${el.min} to ${el.max}.` : "Enter a number of 0 or more.");
    el.value = el.defaultValue; return;
  }
  if (el.type === "number") el.defaultValue = el.value;
  const v = el.value;
  if (d.policy) { t.policy[d.policy] = Math.round(+v); return changed("Your limits or prices changed."); }
  if (d.p !== undefined) {
    const p = t.people[d.p];
    if (d.skill) { p.skills[d.skill] = +v; return changed(`${p.name} is now ${meta.skills[d.skill]} ${v}.`); }
    p[d.field] = +v; return changed(`${p.name} averaged ${v} hours a week.`);
  }
  const j = t.jobs[d.j];
  if (d.c !== undefined) {
    const c = j.checks[d.c], label = meta.checks[c.kind].label.toLowerCase();
    c[d.field] = v === "" ? null : +v;
    return changed(d.field === "have" ? `${j.id}: ${label} is now ${el.tagName === "SELECT" ? el.selectedOptions[0].text.toLowerCase() : v}.` : `${j.id}: fix for ${label} ${v ? "promised for " + day(+v) : "has no date"}.`);
  }
  j[d.field] = d.field === "pin" ? v || null : +v;
  changed(d.field === "pin" ? `${j.id}: ${v ? (v === "hold" ? "held" : "given to " + v) + " by you" : "left to the plan"}.` : d.field === "due" ? `${j.id} is now due ${day(+v)}.` : `${j.id}: a late day now costs ${money(+v)}.`);
});
async function start() {
  try {
    const kept = load();
    if (kept?.territory?.jobs) { meta = await call("api/sample"); state = kept; await plan(); } else await reset();
  } catch (e) { error = e.message; draw(); }
}
start();
