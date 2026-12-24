"use strict";
const KEY = "hire-run";
const main = document.getElementById("main"), visitor = Math.random().toString(36).slice(2);
let base = null, data = null, picked = "h1", target = "", text = "", approvedInput = "", read = null, skip = {}, error = "", busy = "", turn = 0, just = [], fault = {step: "laptop", kind: "lost_answer"};
const KIND = {look_up: ["no answer, look it up", "bad"], cancel_extra: ["done twice, cancel one", "bad"], create: ["to do", ""], update: ["change it", "warn"], replace: ["cancel and order again", "warn"],
  undo: ["undo it", "warn"], keep: ["done", "ok"], wait: ["waits for another step", ""], wait_finance: ["waits for finance", "bad"], person: ["needs a person", "bad"]};
const FAULTS = {lost_answer: "does it, but the answer is lost", lost_request: "never gets the request", refuse: "refuses it once", down: "stays down until repaired"};
const FIELD = {name: "Name", role: "Role", manager: "Manager", start: "Start date", salary: "Salary", laptop: "Laptop", withdrawn: "Offer withdrawn"};

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter(x => x != null && x !== false && x !== ""));
  return el;
}
const day = d => new Date(d + "T12:00:00Z").toLocaleDateString("en-US", {weekday: "short", day: "numeric", month: "short", year: "numeric", timeZone: "UTC"});
const money = n => "$" + Number(n).toLocaleString("en-US");
const value = (k, v) => k === "salary" ? money(v) : k === "start" ? day(v) : v === true ? "yes" : v === false ? "no" : String(v);
const brief = d => new Date(d + "T12:00:00Z").toLocaleDateString("en-US", {day: "numeric", month: "short", year: "numeric", timeZone: "UTC"});
const holds = p => Object.entries(p).map(([k, v]) => `${k} ${k === "salary" ? money(v) : /^\d{4}-\d\d-\d\d$/.test(v) ? brief(v) : v}`).join(", ");
const tag = k => h("span", {class: "tag " + KIND[k][1]}, KIND[k][0]);
const hire = () => data.hires.find(x => x.id === picked) || data.hires[0];

async function call(path, body) {
  let r;
  try { r = await fetch(path, {signal: AbortSignal.timeout(40000), ...(body && {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)})}); }
  catch { throw new Error("The server did not answer. Nothing was changed. Try again in a few seconds."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error((d && d.error) || "The server could not do this. Nothing was changed. Try again.");
  return d;
}
async function act(action, more, after) {
  if (busy) return;
  const mine = ++turn, before = data.world.journal.length;
  busy = action; error = ""; draw();
  try {
    const next = await call("/api/act", {world: data.world, action, ...more});
    if (mine !== turn) return;
    data = next;
    if (after) after();
    just = data.world.journal.slice(before);
    save();
  } catch (e) { if (mine !== turn) return; error = e.message; }
  busy = ""; draw();
}
// Another hire, another message or a reset makes an answer that is still on its way worthless.
function leave() { turn++; busy = ""; read = null; error = ""; just = []; }
const toTop = () => scrollTo({top: 0, behavior: "smooth"});
function save() { try { sessionStorage.setItem(KEY, JSON.stringify({data, picked})); } catch { /* the page works without it */ } }

function draw() {
  if (!data) { main.replaceChildren(h("div", {class: "card"}, error ? [h("p", {class: "error"}, error), h("button", {onclick: start}, "Try again")] : "Loading the hires...")); return; }
  const one = hire();
  main.replaceChildren(
    h("div", {class: "bar"}, h("strong", {}, `Sample date: ${day(data.today)}`), h("div", {class: "row"}, h("button", {disabled: !!busy, onclick: () => act("next_day")}, "Next working day"), h("button", {onclick: reset}, "Reset sample data"))),
    h("div", {class: "hires"}, data.hires.map(x => h("button", {"aria-pressed": String(x.id === one.id), onclick: () => { leave(); picked = x.id; target = ""; save(); draw(); }},
      h("b", {}, x.facts.name), h("span", {class: "small soft"}, `${x.facts.role}, starts ${day(x.facts.start)}`), 
      h("span", {class: "tag " + (x.ready ? "ok" : "bad")}, x.facts.withdrawn ? (x.ready ? "all undone" : "to be undone") : x.ready ? "ready" : `not ready, ${x.reasons.length} open`)))),
    ...[error && h("p", {class: "error", role: "alert"}, error), verdict(one), steps(one), h("div", {class: "two"}, message(one), h("div", {class: "card"}, truth(one))),
      h("div", {class: "two", style: "margin-top:14px"}, h("div", {class: "card"}, breaker()), h("div", {class: "card"}, journal(one)))].filter(Boolean));
}
function verdict(x) {
  const f = x.facts, runnable = x.steps.filter(s => s.runnable).length;
  const title = f.withdrawn ? (x.ready ? `Everything for ${f.name} was undone` : `The offer to ${f.name} was withdrawn, but not all is undone`)
    : x.ready ? `${f.name} is ready for ${day(f.start)}` : `${f.name} is not ready for ${day(f.start)}`;
  return h("section", {class: "card verdict" + (x.ready ? " ok" : "")}, h("strong", {class: "big"}, title),
    x.ready ? h("p", {}, f.withdrawn ? "No system holds a live record for this hire." : "Each system holds what the offer says now, once.") : h("ul", {}, x.reasons.map(r => h("li", {}, r))),
    x.steps.some(s => s.kind === "look_up") && h("p", {}, "A run asks the silent system what it holds before it sends anything."),
    just.some(e => e.hire === x.id) && h("div", {class: "just", role: "status"}, h("b", {}, "What just happened"), h("ul", {}, just.filter(e => e.hire === x.id).map(e => h("li", {}, `${base.systems[e.step]}: ${e.note}`))),
      twice(x)),
    h("div", {class: "row"}, runnable > 0 && h("button", {class: "main", disabled: !!busy, onclick: () => act("run", {hire: x.id})}, busy === "run" ? "Running..." : "Run the open steps"),
      x.steps.some(s => s.kind === "wait_finance") && h("button", {disabled: !!busy, onclick: () => act("approve", {hire: x.id, amount: f.salary})}, `Approve as finance: ${money(f.salary)}`)));
}
function twice(x) {
  return x.steps.filter(s => s.kind === "look_up").map(s => x.records.filter(r => r.system === s.step && r.state !== "cancelled")).filter(l => l.length > 1)
    .map(l => h("p", {}, h("b", {}, `${l[0].name} now holds ${l.length} live records for one hire: ${l.map(r => r.id).join(", ")}.`), " The tool learns this when it asks."));
}
function steps(x) {
  return h("section", {class: "card"}, h("h2", {}, `What each system needs for ${x.facts.name}`),
    h("div", {class: "scroll"}, h("table", {class: "steps"}, h("thead", {}, h("tr", {}, ["System", "Next move", "Why", "What the tool knows", "Due by"].map(t => h("th", {}, t)))),
      h("tbody", {}, [...x.steps].sort((a, b) => (a.kind === "keep") - (b.kind === "keep")).map(s => h("tr", {}, h("td", {}, h("strong", {}, s.name)), h("td", {}, tag(s.kind)),
        h("td", {}, s.why, s.repeatable && h("div", {}, h("button", {disabled: !!busy, onclick: () => act("repeat", {hire: x.id, step: s.step}, toTop)}, "Send it again without looking")),
          s.kind === "person" && h("div", {}, h("button", {disabled: !!busy, onclick: () => act("settle", {hire: x.id, step: s.step}, toTop)}, "A person has done this"))),
        h("td", {class: "small"}, s.holds.length ? s.holds.map(r => h("div", {}, h("b", {}, r.id), r.state !== "live" ? ` (${r.state})` : "", ": ", holds(r.payload))) : s.kind === "look_up" ? "Unknown" : "Nothing yet"),
        h("td", {class: "small due"}, h("span", {class: s.late ? "tag bad" : ""}, (s.late ? "late, " : "") + day(s.due)))))))));
}
function message(x) {
  const isNew = target === "new", area = h("textarea", {rows: 6, maxlength: 5000, "aria-label": "Message", oninput: e => { text = e.target.value; if (read || busy === "read") { leave(); main.querySelectorAll(".found").forEach(n => n.remove()); main.querySelectorAll("button").forEach(b => { b.disabled = false; }); } }});
  area.value = text;
  return h("section", {class: "card"}, h("h2", {}, "A message arrived about an offer"),
    h("p", {class: "small soft"}, "Paste an email or a signed letter. ", base.model ? "A language model reads it and code checks each value against the sentence it came from." : "No model address is set, so rules read it."),
    h("div", {class: "row"}, h("label", {}, "It is about", h("select", {onchange: e => { leave(); target = e.target.value; draw(); }}, h("option", {value: "", selected: !isNew}, x.facts.name), h("option", {value: "new", selected: isNew}, "a new hire"))),
      h("button", {onclick: () => { leave(); text = isNew ? base.letter : base.message; if (!isNew && data.hires.some(q => q.id === "h3")) picked = "h3"; draw(); }}, isNew ? "Load the sample letter" : "Load the sample message for Omar Lind")),
    h("div", {style: "margin:10px 0"}, area),
    h("button", {class: read ? "" : "main", disabled: !!busy, onclick: readIt}, busy === "read" ? "Reading..." : "Read the message"),
    read && found(x, isNew));
}
async function readIt() {
  if (busy) return;
  leave();
  const mine = turn;
  busy = "read"; draw();
  try { const got = await call("/api/read", {world: data.world, text, hire: target === "new" ? "" : hire().id, visitor}); if (mine !== turn) return; read = got; skip = {}; }
  catch (e) { if (mine !== turn) return; error = e.message; }
  busy = ""; draw();
}
function found(x, isNew) {
  const use = () => Object.fromEntries(read.facts.filter(f => !skip[f.field]).map(f => [f.field, f.value]));
  const done = () => { read = null; text = ""; };
  return h("div", {class: "found", style: "margin-top:12px"},
    h("p", {}, h("span", {class: "tag"}, read.source === "model" ? "Read by a model, checked by code" : "Read by rules, no model"), " ", h("span", {class: "small soft"}, read.note)),
    read.questions.map(q => h("p", {class: "q"}, q)),
    read.facts.length ? h("div", {class: "scroll"}, h("table", {}, h("thead", {}, h("tr", {}, ["Use", "Fact", "The message says", "Its words"].map(t => h("th", {}, t)))),
      h("tbody", {}, read.facts.map(f => h("tr", {}, h("td", {}, h("input", {type: "checkbox", style: "min-height:0;width:20px;height:20px", checked: !skip[f.field], "aria-label": `Use ${FIELD[f.field]}`, onchange: e => { skip[f.field] = !e.target.checked; }})),
        h("td", {}, FIELD[f.field]), h("td", {}, h("b", {}, value(f.field, f.value)), !isNew && h("div", {class: "small soft"}, `offer so far: ${value(f.field, x.facts[f.field])}`)), h("td", {class: "small"}, `"${f.quote}"`))))))
      : h("p", {}, "No fact of an offer was found in this text. Nothing changes."),
    read.facts.length > 0 && h("p", {class: "small soft", style: "margin-top:8px"}, "Only what is listed here was understood. Check the message for anything else."),
    read.facts.length > 0 && h("div", {class: "row"}, isNew && h("label", {}, "Salary finance approved for this role", h("input", {type: "number", min: 0, max: 5000000, value: approvedInput, oninput: e => { approvedInput = e.target.value; }})),
      h("button", {class: "main", disabled: !!busy, onclick: () => isNew ? act("add", {facts: use(), amount: Math.max(0, Math.min(5000000, Math.round(Number(approvedInput) || 0)))}, () => { picked = data.hires[data.hires.length - 1].id; target = ""; approvedInput = ""; done(); save(); scrollTo({top: 0, behavior: "smooth"}); })
        : act("facts", {hire: x.id, facts: use()}, () => { done(); scrollTo({top: 0, behavior: "smooth"}); })}, isNew ? "Add this hire" : "Use these facts and plan again")));
}
function truth(x) {
  return [h("h2", {}, "What the systems really hold"), h("p", {class: "small soft"}, "Only you see this list. The tool learns it when it asks a system."),
    x.records.length ? h("div", {class: "scroll"}, h("table", {class: "small really"}, h("tbody", {}, x.records.map(r => h("tr", {}, h("td", {style: "white-space:nowrap"}, h("b", {}, r.id)), h("td", {}, r.name), h("td", {}, h("span", {class: "tag " + (r.state === "cancelled" ? "" : "ok")}, r.state)), h("td", {}, holds(r.payload))))))) : h("p", {}, "Nothing yet.")];
}
function breaker() {
  const active = Object.entries(data.world.faults);
  return [h("h2", {}, "Make a system fail"), h("p", {class: "small soft"}, "Choose what goes wrong with the next change sent to a system. Then give it something to change, for example with a message, and run the open steps."),
    h("div", {class: "row"}, h("label", {}, "System", h("select", {onchange: e => { fault.step = e.target.value; }}, Object.entries(base.systems).map(([k, v]) => h("option", {value: k, selected: k === fault.step}, v)))),
      h("label", {}, "What happens", h("select", {onchange: e => { fault.kind = e.target.value; }}, Object.entries(FAULTS).map(([k, v]) => h("option", {value: k, selected: k === fault.kind}, v)))),
      h("button", {disabled: !!busy, onclick: () => act("fault", {step: fault.step, fault: fault.kind})}, "Set this failure")),
    active.map(([k, v]) => h("p", {class: "q"}, `${base.systems[k]} ${FAULTS[v]}. `, h("button", {disabled: !!busy, onclick: () => act("fault", {step: k})}, "Repair it")))];
}
function journal(x) {
  const color = {"done": "ok", "no answer": "bad", "refused": "warn", "person": ""};
  return [h("h2", {}, "Journal of this hire, newest first"), x.journal.length ? h("ul", {class: "log"}, x.journal.map(e => h("li", {}, h("span", {class: "tag " + (color[e.outcome] || "")}, e.outcome), ` ${day(e.day)}, ${base.systems[e.step]}: ${e.note}`))) : h("p", {}, "No step has run yet.")];
}
function reset() { leave(); try { sessionStorage.removeItem(KEY); } catch { /* nothing was kept */ } data = null; picked = "h1"; target = text = approvedInput = ""; start(); }
async function start() {
  error = ""; draw();
  try {
    base = await call("/api/sample");
    let kept = null;
    try { kept = JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch { /* start from the sample */ }
    if (kept && kept.data && kept.data.hires) { data = kept.data; picked = kept.picked; } else data = base;
  } catch (e) { error = e.message; }
  draw();
}
start();
