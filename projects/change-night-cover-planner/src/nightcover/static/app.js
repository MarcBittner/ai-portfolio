const KEY = "change-night-cover-planner-1";
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const TABS = ["Changes", "Team", "Systems and skills", "Security advisories", "Message"];
const SKILLS = ["cannot", "with the runbook", "alone"];
let week, out, selected = "", tab = 0, note = null, busy = false, history = [], paste = "", sampleText = "", rest = null, fresh = {};
const root = document.getElementById("app");

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value") el.value = v;
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter(k => k != null && k !== false && k !== ""));
  return el;
}
// A second quick press of these would do the next thing in the same place
let pressed = 0;
const once = f => () => { if (Date.now() - pressed < 700) return; pressed = Date.now(); f(); };
const button = (label, onclick, cls = "", more = {}) => h("button", { type: "button", class: cls, onclick, ...more }, label);
const clone = x => JSON.parse(JSON.stringify(x));
const person = id => week.people.find(p => p.id === id)?.name || "nobody";
const system = id => week.systems.find(s => s.id === id);
const change = id => week.changes.find(c => c.id === id);
const names = ids => ids.length ? ids.map(person).join(" and ") : "nobody";
const list = xs => xs.length < 2 ? xs[0] || "" : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
const dateOf = n => { const d = new Date(`${week.monday}T12:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d; };
const say = d => d.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const due = c => c.due ? say(new Date(`${c.due}T12:00:00Z`)) : "";

async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The server did not answer. Your week is kept in this browser. Try again in a moment."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error(typeof d?.detail === "string" ? d.detail : "The server could not do that. Try again in a moment.", { cause: r.status });
  return d;
}
async function work(job) {
  if (busy) return;
  busy = true;
  const slow = setTimeout(() => root.classList.add("planning"), 300);
  try { await job(); } catch (e) { note = { err: true, lines: [e.message] }; }
  clearTimeout(slow); root.classList.remove("planning");
  busy = false;
  render();
}
const where = v => v.night == null ? "waits" : `${DAYS[v.night]}${v.late ? ", late" : ""}`;
async function take(next, lead, remember = true) {
  const res = await api("/api/plan", next), before = out?.plan.changes || {}, awayBefore = (out?.plan.away || []).map(String);
  if (remember && week) history = [...history, clone(week)].slice(-30);
  week = next; out = res;
  if (!change(selected)) selected = out.plan.missed[0] || week.changes[0]?.id || "";
  const moved = week.changes.map(c => [c, before[c.id] ? where(before[c.id]) : "new", where(out.plan.changes[c.id])])
    .filter(([, a, b]) => a !== b).map(([c, a, b]) => `${c.title}: ${a} → ${b}.`);
  const gap = out.plan.away.filter(a => !awayBefore.includes(String(a))).map(([n, id]) => `${person(id)} is on call that ${DAYS[n]}. Choose somebody else in the table.`);
  note = lead ? { lines: [lead, ...(moved.length ? moved : ["No change moves."]), ...gap] } : null;
  try { localStorage.setItem(KEY, JSON.stringify(week)); } catch { /* private window: the page still works */ }
}
const edit = (lead, f) => work(async () => { const n = clone(week); f(n); await take(n, lead); });
const undo = () => work(async () => { const back = history.at(-1); if (back) { await take(back, "The last step is undone.", false); history.pop(); } });
const reset = () => work(async () => {
  const s = await api("/api/sample");
  sampleText = s.advisories;
  await take(s.week, "");
  selected = out.plan.missed[0]; tab = 0; paste = ""; rest = null;
  note = { lines: ["The sample week is back. Undo returns to the week you had."] };
});
const apply = m => edit(m.kind === "drill" ? `Drill planned: ${person(m.learner)} on ${system(m.system).name}.` : `Swapped: ${DAYS[m.nights[0]]} and ${DAYS[m.nights[1]]}.`, w => {
  if (m.kind === "drill") w.drills.push({ system: m.system, learner: m.learner, teacher: m.teacher });
  else { const [a, b] = m.nights, x = w.oncall[a].first; w.oncall[a].first = w.oncall[b].first; w.oncall[b].first = x; }
});
const pick = id => { selected = id; tab = 0; render(); document.getElementById("tabs").scrollIntoView(); };

function verdict() {
  const p = out.plan, all = week.changes, forced = all.filter(c => p.changes[c.id].broken.length), go = all.filter(c => p.changes[c.id].night != null && !forced.includes(c));
  const best = out.moves[0], more = out.moves.slice(1);
  const alone = {};
  for (const a of p.alone) (alone[a.person] ||= []).push(system(a.system).name);
  const box = (m, other) => h("div", { class: `move${other ? " other" : ""}` }, h("div", {}, h("b", {}, other ? "Or: " : m.gains.length ? "What helps most this week: " : "What makes the team safer: "), m.why), button("Do this", once(() => apply(m)), other ? "" : "main"));
  return h("section", { class: "card" },
    h("p", { class: "verdict" }, all.length ? `${go.length} of ${all.length} changes can go this week. ` : "No changes are planned. ",
      p.missed.length ? h("span", { class: "bad" }, `${p.missed.length} ${p.missed.length === 1 ? "misses its" : "miss their"} deadline: ${list(p.missed.map(i => `${change(i).title}, due ${due(change(i))}`))}.`) : all.length ? "No deadline of this week is missed." : ""),
    forced.length ? h("p", {}, h("b", { style: "color:var(--bad)" }, `Against the rules, because you put ${forced.length === 1 ? "it" : "them"} there: ${list(forced.map(c => c.title))}.`)) : "",
    p.uncovered.length ? h("p", {}, h("b", { style: "color:var(--bad)" }, `${list(p.uncovered.map(i => change(i).title))} would go out with nobody on call who can undo it.`)) : "",
    Object.entries(alone).map(([id, s]) => h("p", {}, id ? [h("b", {}, `Only ${person(id)} can bring back: `), `${list(s)}.`] : [h("b", {}, "Nobody can bring back: "), `${list(s)}.`])),
    p.away.map(([n, id]) => h("p", { class: "small" }, `${person(id)} is on call on ${DAYS[n]} and away that day.`)),
    best ? box(best) : h("p", { class: "soft" }, "No drill and no swap of the first on call would improve this week."),
    more.length ? h("details", {}, h("summary", { class: "small", style: "padding:9px 0 0;cursor:pointer" }, more.length === 1 ? "Another way" : "Other ways"), more.map(m => box(m, true))) : "",
    week.drills.map((d, k) => h("div", { class: "row small", style: "margin-top:9px" }, h("span", {}, h("b", {}, "Drill planned: "), `${person(d.learner)} restores a test copy of ${system(d.system).name}, ${person(d.teacher)} watches. `, p.drills[k].problem ? h("b", { style: "color:var(--bad)" }, `It does not count: ${p.drills[k].problem}`) : "It counts from Wednesday."), button("Take it out", once(() => edit("The drill is taken out.", w => { w.drills.splice(k, 1); }))))),
    p.complete ? "" : h("p", { class: "small" }, "There are very many ways to plan this week. The search stopped early, and this is the best one it found."));
}

function grid() {
  const p = out.plan;
  const call = (n, k) => h("select", { id: `call-${n}-${k}`, "aria-label": `${DAYS[n]}, ${k} on call`, onchange: e => { const v = e.target.value; edit(`${person(v)} is ${k} on call on ${DAYS[n]}.`, w => { w.oncall[n][k] = v; }); } },
    week.people.map(x => h("option", { value: x.id, selected: x.id === week.oncall[n][k] }, x.name + (x.off.includes(n) ? " (away)" : ""))));
  return h("section", { class: "card" }, h("h2", {}, "Who on call could bring each system back, night by night"),
    h("p", { class: "small soft phone" }, "Swipe the table sideways to see the whole week."),
    h("div", { class: "scroll" }, h("table", { class: "grid" },
      h("thead", {}, h("tr", {}, h("th", {}, ""), DAYS.map((d, n) => h("th", { class: week.frozen.includes(n) ? "off" : "" }, d, h("div", { class: "small soft", style: "font-weight:400" }, week.frozen.includes(n) ? "freeze" : say(dateOf(n))))))),
      h("tbody", {},
        h("tr", { class: "calls" }, h("th", {}, "First on call"), DAYS.map((_, n) => h("td", {}, call(n, "first")))),
        h("tr", { class: "calls" }, h("th", {}, "Second on call"), DAYS.map((_, n) => h("td", {}, call(n, "second")))),
        week.systems.map(s => h("tr", {}, h("th", {}, s.name), DAYS.map((_, n) => {
          const who = p.cover[s.id][n], open = s.nights.includes(n) && !week.frozen.includes(n);
          return h("td", { class: open ? who.length ? "can" : "no" : "shut" }, open ? h("b", {}, who.length ? names(who) : "Nobody") : "closed",
            week.changes.filter(c => c.system === s.id && p.changes[c.id].night === n).map(c => button(c.title, () => pick(c.id), `chip${p.changes[c.id].undo.length && !p.changes[c.id].broken.length ? "" : " risk"}${c.id === selected ? " on" : ""}`)));
        })))))),
    h("div", { class: "key" }, h("span", {}, h("i", { style: "background:var(--ok-bg)" }), "someone on call can bring it back"), h("span", {}, h("i", { style: "background:var(--bad-bg)" }), "nobody on call can"), h("span", {}, h("i", { style: "background:#e4e0e8" }), "outside the change window"), h("span", {}, h("i", { style: "background:var(--plum)" }), "a planned change")));
}

function changesTab() {
  const p = out.plan, c = change(selected), v = c && p.changes[c.id];
  const tag = x => x.night == null ? h("span", { class: `tag ${x.due_this_week ? "bad" : ""}` }, "Waits") : h("span", { class: `tag ${x.late || !x.undo.length || x.broken.length ? "bad" : "ok"}` }, where(x));
  return h("div", { class: "two" }, h("section", { class: "card" }, h("h2", {}, "This week's changes"),
    week.changes.map(x => { const r = p.changes[x.id]; return h("button", { type: "button", class: `ch${x.id === selected ? " on" : ""}`, onclick: () => { selected = x.id; render(); if (innerWidth < 900) document.getElementById("detail").scrollIntoView({ block: "center" }); } }, h("b", {}, x.title), tag(r), h("small", {}, r.night == null ? r.short : `${r.doer ? person(r.doer) : "Nobody"} does it, ${names(r.undo)} can undo it.`, x.due ? ` Due ${due(x)}.` : "")); }),
    addForm()),
  c ? h("section", { class: "card", id: "detail" }, h("h2", {}, c.title), h("p", { class: "soft" }, `${system(c.system).name}, ${c.hours} hours${c.due ? `, due ${due(c)}` : ", no deadline"}. ${c.why}`),
    v.night == null ? h("p", {}, h("b", {}, "It waits. "), v.short) : h("p", {}, h("b", {}, `${DAYS[v.night]}. `), `${v.doer ? person(v.doer) : "Nobody who can do it is there"}${v.doer ? " does it" : ""}. If it goes wrong, ${names(v.undo)} can bring the system back.${v.late ? ` That is ${v.late} ${v.late === 1 ? "day" : "days"} after its deadline.` : ""}`),
    v.broken.length ? h("div", { class: "note err", style: "position:static" }, h("div", {}, h("b", {}, "You put it there against these rules:"), v.broken.map(b => h("p", {}, b)))) : "",
    h("div", { class: "row" }, h("label", { class: "row" }, "Your call", h("select", { id: "pin", onchange: e => { const x = e.target.value; edit(x === "" ? `${c.title} follows the plan again.` : x === "-1" ? `${c.title} does not go this week.` : `${c.title} goes on ${DAYS[x]}, whatever the rules say.`, w => { w.changes.find(y => y.id === c.id).pin = x === "" ? null : Number(x); }); } },
      [["", "Follow the plan"], ["-1", "Not this week"], ...DAYS.map((d, n) => [String(n), `${d}, whatever the rules say`])].map(([k, t]) => h("option", { value: k, selected: k === (c.pin == null ? "" : String(c.pin)) }, t)))),
      button("Remove this change", once(() => edit(`${c.title} is removed.`, w => { w.changes = w.changes.filter(y => y.id !== c.id); w.changes.forEach(y => { if (y.after === c.id) y.after = null; }); })))),
    h("h3", {}, "Each night, and what stands against it"), h("ul", { class: "nights" }, v.nights.map(n => h("li", {}, h("b", {}, DAYS[n.night]), n.night === v.night && !n.against.length ? h("span", { class: "yes" }, "Goes here.") : n.against.length ? h("span", {}, (/^(Outside|Change freeze)/.test(n.against[0]) ? n.against.slice(0, 1) : n.against).join(" ")) : h("span", { class: "yes" }, "Possible."))))) : h("section", { class: "card" }, "No change to show."));
}

function addForm() {
  const f = fresh, set = k => e => { f[k] = e.target.value; };
  return h("details", { open: Boolean(f.open), ontoggle: e => { f.open = e.target.open; } }, h("summary", { style: "cursor:pointer;padding:12px 8px 6px;font-weight:700" }, "Add a change"),
    h("div", { class: "form", style: "padding:0 8px" }, h("label", {}, "What", h("input", { id: "n-title", maxlength: 80, value: f.title || "", oninput: set("title") })),
      h("label", {}, "System", h("select", { id: "n-system", onchange: set("system") }, week.systems.map(s => h("option", { value: s.id, selected: s.id === f.system }, s.name)))),
      h("label", {}, "Hours", h("input", { id: "n-hours", type: "number", min: 1, max: 60, value: f.hours ?? 2, oninput: set("hours") })),
      h("label", {}, "Due", h("input", { id: "n-due", type: "date", value: f.due || "", oninput: set("due") }))),
    h("div", { style: "padding:10px 8px" }, button("Add it to the week", once(() => {
      if (!(f.title || "").trim()) { note = { err: true, lines: ["Give the change a name first."] }; return render(); }
      const hours = Number(f.hours ?? 2);
      if (!Number.isInteger(hours) || hours < 1 || hours > 60) { note = { err: true, lines: ["Give the hours as a whole number from 1 to 60."] }; return render(); }
      if (week.changes.length >= 14) { note = { err: true, lines: ["The week is full: 14 changes at most. Remove one first."] }; return render(); }
      const id = `c-${Date.now().toString(36)}`, title = f.title.trim();
      work(async () => { const n = clone(week); n.changes.push({ id, title, system: system(f.system) ? f.system : week.systems[0].id, hours, due: f.due || null, why: "" }); await take(n, `${title} is added.`); selected = id; fresh = {}; });
    }))));
}

const nameField = (x, kind, k) => h("input", { id: `name-${x.id}`, maxlength: 80, value: x.name, "aria-label": "Name", style: "width:160px;font-weight:700", onchange: e => { const v = e.target.value.trim(); if (!v) { note = { err: true, lines: ["A name cannot be empty."] }; return render(); } edit(`${x.name} is now called ${v}.`, w => { w[kind][k].name = v; }); } });
const stop = text => { note = { err: true, lines: [text] }; render(); };
function addPerson() {
  if (week.people.length >= 10) return stop("The page plans for 10 people at most.");
  edit("A person is added. Give them a name, hours and skills.", w => { w.people.push({ id: `p-${Date.now().toString(36)}`, name: `Person ${w.people.length + 1}`, hours: 8, off: [] }); });
}
function removePerson(p) {
  if (week.oncall.some(o => o.first === p.id || o.second === p.id)) return stop(`${p.name} is still on call this week. Give those nights to someone else first.`);
  edit(`${p.name} is removed.`, w => { w.people = w.people.filter(x => x.id !== p.id); w.drills = w.drills.filter(d => d.learner !== p.id && d.teacher !== p.id); w.systems.forEach(s => { delete s.skills[p.id]; }); });
}
function addSystem() {
  if (week.systems.length >= 12) return stop("The page plans for 12 systems at most.");
  edit("A system is added. Give it a name, nights and skills.", w => { w.systems.push({ id: `s-${Date.now().toString(36)}`, name: `System ${w.systems.length + 1}`, customers: true, nights: [1, 3], packages: [], restore_tested: null, runbook_tested: null, skills: {} }); });
}
function removeSystem(s) {
  if (week.changes.some(c => c.system === s.id)) return stop(`${s.name} still has changes this week. Remove them first.`);
  if (week.systems.length === 1) return stop("One system has to stay.");
  edit(`${s.name} is removed.`, w => { w.systems = w.systems.filter(x => x.id !== s.id); w.drills = w.drills.filter(d => d.system !== s.id); });
}

function teamTab() {
  return h("section", { class: "card" }, h("h2", {}, "The team this week"), h("p", { class: "soft" }, "Press a day to mark someone as away. The plan is made again."), h("p", { class: "small soft phone" }, "Swipe the table sideways to reach the days."),
    h("div", { class: "row", style: "margin-bottom:8px" }, h("label", { class: "row" }, "The week starts on Monday", h("input", { id: "monday", type: "date", value: week.monday, onchange: e => { const v = e.target.value; if (v) edit("The week has changed.", w => { w.monday = v; }); } })), button("Add a person", addPerson)),
    h("div", { class: "scroll" }, h("table", { class: "plain" }, h("tr", {}, ["Name", "Hours for planned work", "Used", "First or second on call", "Night work", "Away on", ""].map(t => h("th", {}, t))),
      out.plan.people.map((v, k) => { const p = week.people[k]; return h("tr", {}, h("td", {}, nameField(p, "people", k)),
        h("td", {}, h("input", { id: `h-${p.id}`, type: "number", min: 0, max: 60, value: p.hours, "aria-label": `Hours of ${p.name}`, onchange: e => { const x = Number(e.target.value); if (!e.target.value.trim() || !Number.isInteger(x) || x < 0 || x > 60) return stop("Give the hours as a whole number from 0 to 60."); edit(`${p.name} has ${x} hours.`, w => { w.people[k].hours = x; }); } })),
        h("td", {}, h("div", { class: "row" }, h("div", { class: "bar" }, h("i", { style: `width:${v.hours ? Math.min(100, 100 * v.used / v.hours) : 0}%` })), `${v.used} h`)),
        h("td", {}, `${v.on_call.length} ${v.on_call.length === 1 ? "night" : "nights"}`), h("td", {}, v.works.map(n => DAYS[n]).join(", ") || "none"),
        h("td", {}, h("div", { class: "row", style: "gap:4px;flex-wrap:nowrap" }, DAYS.map((d, n) => button(d.slice(0, 3), () => edit(`${p.name} is ${p.off.includes(n) ? "back" : "away"} on ${d}.`, w => { const o = w.people[k].off; w.people[k].off = o.includes(n) ? o.filter(x => x !== n) : [...o, n]; }), `day${p.off.includes(n) ? " away" : ""}`, { "aria-pressed": String(p.off.includes(n)) })))),
        h("td", {}, button("Remove", () => removePerson(p), "", { "aria-label": `Remove ${p.name}` }))); }))));
}

function systemsTab() {
  const date = (s, k, label) => h("input", { id: `${k}-${s.id}`, type: "date", value: s[k] || "", "aria-label": `${label}, ${s.name}`, onchange: e => { const v = e.target.value || null; edit(`${s.name}: ${label.toLowerCase()} changed.`, w => { w.systems.find(x => x.id === s.id)[k] = v; }); } });
  return h("section", { class: "card" }, h("h2", {}, "Systems and who can bring them back"), h("p", { class: "soft" }, "A restore test counts for 90 days. A runbook counts for 180 days after somebody last worked through it."), h("p", { class: "small soft phone" }, "Swipe the tables sideways to see everything."),
    h("div", { class: "scroll" }, h("table", { class: "plain" }, h("tr", {}, ["System", "Restore last tested", "Runbook last tried", ...week.people.map(p => p.name)].map(t => h("th", {}, t))),
      week.systems.map((s, k) => h("tr", {}, h("td", {}, nameField(s, "systems", k), h("label", { class: "small soft", style: "display:block;margin-top:3px" }, h("input", { id: `cust-${s.id}`, type: "checkbox", style: "min-height:0;margin-right:6px", checked: s.customers, onchange: e => { const v = e.target.checked; edit(`${s.name}: ${v ? "customers use it" : "internal"}.`, w => { w.systems[k].customers = v; }); } }), "customers use it")), h("td", {}, date(s, "restore_tested", "Restore test")), h("td", {}, date(s, "runbook_tested", "Runbook try")),
        week.people.map(p => h("td", {}, h("select", { id: `s-${s.id}-${p.id}`, "aria-label": `${p.name} and ${s.name}`, onchange: e => { const v = Number(e.target.value); edit(`${p.name} ${v ? "brings back" : "cannot bring back"} ${s.name}${v ? ` ${SKILLS[v]}` : ""}.`, w => { w.systems[k].skills[p.id] = v; }); } }, SKILLS.map((t, i) => h("option", { value: i, selected: i === (s.skills[p.id] || 0) }, t))))))))),
    h("div", { class: "row", style: "margin-top:10px" }, button("Add a system", addSystem)),
    h("h3", {}, "Nights open for changes"), h("p", { class: "small soft" }, "Press a night to open or close it."), h("div", { class: "scroll" }, h("table", { class: "plain" }, h("tr", {}, ["System", "Nights", "Packages it runs", ""].map(t => h("th", {}, t))), week.systems.map((s, k) => h("tr", {}, h("td", {}, h("b", {}, s.name)), h("td", {}, h("div", { class: "row", style: "gap:4px;flex-wrap:nowrap" }, DAYS.map((d, n) => button(d.slice(0, 3), () => edit(`${s.name}: ${d} is ${s.nights.includes(n) ? "closed" : "open"}.`, w => { const o = w.systems[k].nights; w.systems[k].nights = o.includes(n) ? o.filter(x => x !== n) : [...o, n]; }), `day${s.nights.includes(n) ? " open" : ""}`, { "aria-pressed": String(s.nights.includes(n)) })))),
        h("td", {}, h("input", { id: `pk-${s.id}`, value: s.packages.join(", "), "aria-label": `Packages on ${s.name}`, style: "width:170px", onchange: e => { const v = e.target.value.split(/[ ,]+/).filter(Boolean); edit(`${s.name}: packages changed.`, w => { w.systems[k].packages = v; }); } })), h("td", {}, button("Remove", () => removeSystem(s), "", { "aria-label": `Remove ${s.name}` })))),
      h("tr", {}, h("td", {}, h("b", {}, "Freeze for all")), h("td", {}, h("div", { class: "row", style: "gap:4px;flex-wrap:nowrap" }, DAYS.map((d, n) => button(d.slice(0, 3), () => edit(`${d}: ${week.frozen.includes(n) ? "the freeze is lifted" : "change freeze"}.`, w => { w.frozen = w.frozen.includes(n) ? w.frozen.filter(x => x !== n) : [...w.frozen, n]; }), `day${week.frozen.includes(n) ? " away" : ""}`, { "aria-pressed": String(week.frozen.includes(n)) }))))))));
}

function advisoriesTab() {
  return h("section", { class: "card" }, h("h2", {}, "Security advisories"), h("p", { class: "soft" }, "Paste what a Linux host prints for ", h("b", {}, "dnf updateinfo info --security"), ". Each advisory becomes work on the system that runs the package. Critical is due 15 days after the advisory, important 30, moderate 90, low 180."),
    h("textarea", { id: "paste", rows: 13, "aria-label": "Advisories", spellcheck: "false", value: paste, oninput: e => { paste = e.target.value; } }),
    h("div", { class: "row", style: "margin:10px 0" }, button("Use the sample text", async () => { if (!sampleText) await work(async () => { sampleText = (await api("/api/sample")).advisories; }); paste = sampleText; render(); }),
      button("Add them to the week", () => work(async () => { const r = await api("/api/advisories", { week, text: paste }); rest = r.rest; if (r.changed) await take(r.week, `${r.found} ${r.found === 1 ? "advisory" : "advisories"} read.`); else note = { lines: [`${r.found} ${r.found === 1 ? "advisory" : "advisories"} read. Nothing new for the week.`] }; }), "main")),
    rest?.length ? [h("h3", {}, "Not added: no system here runs the package, or the week is full"), h("ul", {}, rest.map(a => h("li", {}, `${a.id}: ${a.package}, ${a.severity.toLowerCase()}, due ${say(new Date(`${a.due}T12:00:00Z`))}`)))] : "");
}

const messageTab = () => h("section", { class: "card" }, h("h2", {}, "Message for the team and for your own management"), h("pre", {}, out.message), button("Copy the message", () => work(async () => {
  try { await navigator.clipboard.writeText(out.message); } catch { throw new Error("The browser did not allow copying. Select the text instead."); }
  note = { lines: ["The message is copied."] };
}), "main"));

function render() {
  const focus = document.activeElement?.id, y = scrollY, was = root.dataset.tab, x = [...document.querySelectorAll(".scroll")].map(s => s.scrollLeft);
  root.dataset.tab = tab;
  root.replaceChildren(
    h("header", {}, h("div", {}, h("h1", {}, "Who can bring it back at 2 a.m.?"), h("p", {}, "For whoever leads IT operations. It plans this week's production changes so that somebody on call can undo each one, and finds the one step in the team that lets more urgent work go. Press Do this to see the plan change. The company and its people are invented.")),
      h("div", { class: "row" }, button("Undo", undo, "", { disabled: !history.length }), button("Reset sample data", reset))),
    h("div", { class: "notes", "aria-live": "polite" }, note ? h("div", { class: `note${note.err ? " err" : ""}` }, h("div", {}, note.lines.map((l, k) => h("p", {}, k ? l : h("b", {}, l)))), button("Close", () => { note = null; render(); })) : ""),
    verdict(), grid(),
    h("nav", { class: "tabs", id: "tabs", "aria-label": "Details" }, TABS.map((t, i) => button(t, () => { tab = i; render(); }, i === tab ? "on" : "", { "aria-pressed": String(i === tab) }))),
    [changesTab, teamTab, systemsTab, advisoriesTab, messageTab][tab]());
  if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
  document.querySelectorAll(".scroll").forEach((s, i) => { if (!i || was === String(tab)) s.scrollLeft = x[i] || 0; });
  scrollTo(0, y);
}

async function start() {
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem(KEY)); } catch { /* unreadable: start from the sample */ }
  try {
    if (kept) { try { await take(kept, "", false); } catch (e) { if (!(e.cause < 500)) throw e; kept = null; } }
    if (!kept) { const s = await api("/api/sample"); sampleText = s.advisories; await take(s.week, "", false); }
    render();
  } catch (e) { root.replaceChildren(h("p", { class: "loading" }, e.message), button("Try again", start, "main")); }
}
start();
