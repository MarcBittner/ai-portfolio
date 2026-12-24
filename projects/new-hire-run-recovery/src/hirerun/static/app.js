"use strict";
const KEY = "hire-run";
const main = document.getElementById("main"), visitor = Math.random().toString(36).slice(2);
let base = null, data = null, picked = "h1", target = "", text = "", approvedInput = "", read = null, skip = {}, error = "", busy = "", fault = {step: "laptop", kind: "lost_answer"};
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
const tag = k => h("span", {class: "tag " + KIND[k][1]}, KIND[k][0]);
const hire = () => data.hires.find(x => x.id === picked) || data.hires[0];

async function call(path, body) {
  let r;
  try { r = await fetch(path, body ? {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)} : undefined); }
  catch { throw new Error("The server did not answer. Nothing was changed. Try again in a few seconds."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error((d && d.error) || "The server could not do this. Nothing was changed. Try again.");
  return d;
}
async function act(action, more, after) {
  if (busy) return;
  busy = action; error = ""; draw();
  try { data = await call("/api/act", {world: data.world, action, ...more}); save(); if (after) after(); } catch (e) { error = e.message; }
  busy = ""; draw();
}
function save() { try { sessionStorage.setItem(KEY, JSON.stringify({data, picked})); } catch { /* the page works without it */ } }

function draw() {
  if (!data) { main.replaceChildren(h("div", {class: "card"}, error ? [h("p", {class: "error"}, error), h("button", {onclick: start}, "Try again")] : "Loading the hires...")); return; }
  const one = hire();
  main.replaceChildren(
    h("div", {class: "bar"}, h("strong", {}, `Today is ${day(data.today)}`), h("button", {disabled: !!busy, onclick: () => act("next_day")}, "Go to the next working day")),
    h("div", {class: "hires"}, data.hires.map(x => h("button", {"aria-pressed": String(x.id === one.id), onclick: () => { picked = x.id; target = ""; read = null; error = ""; save(); draw(); }},
      h("b", {}, x.facts.name), h("span", {class: "small soft"}, `${x.facts.role}, starts ${day(x.facts.start)}`), h("br"),
      h("span", {class: "tag " + (x.ready ? "ok" : "bad")}, x.facts.withdrawn ? (x.ready ? "all undone" : "to be undone") : x.ready ? "ready" : `not ready, ${x.reasons.length} open`)))),
    ...[error && h("p", {class: "error", role: "alert"}, error), verdict(one), steps(one), h("div", {class: "two"}, message(one), h("div", {class: "card"}, truth(one))),
      h("div", {class: "two", style: "margin-top:14px"}, h("div", {class: "card"}, breaker()), h("div", {class: "card"}, journal(one)))].filter(Boolean));
}
function verdict(x) {
  const f = x.facts, runnable = x.steps.filter(s => s.runnable).length;
  const title = f.withdrawn ? (x.ready ? `Everything for ${f.name} was undone` : `The offer to ${f.name} was withdrawn, but not all is undone`)
    : x.ready ? `${f.name} is ready for ${day(f.start)}` : `${f.name} is not ready for ${day(f.start)}`;
  return h("section", {class: "card verdict" + (x.ready ? " ok" : "")}, h("strong", {class: "big"}, title),
    x.ready ? h("p", {}, "Each system holds what the offer says now, once.") : h("ul", {}, x.reasons.map(r => h("li", {}, r))),
    x.steps.some(s => s.kind === "look_up") && h("p", {}, "A run asks the silent system what it holds before it sends anything."),
    h("div", {class: "row"}, runnable > 0 && h("button", {class: "main", disabled: !!busy, onclick: () => act("run", {hire: x.id})}, busy === "run" ? "Running..." : "Run the open steps"),
      x.steps.some(s => s.kind === "wait_finance") && h("button", {disabled: !!busy, onclick: () => act("approve", {hire: x.id, amount: f.salary})}, `Approve as finance: ${money(f.salary)}`)));
}
function steps(x) {
  return h("section", {class: "card"}, h("h2", {}, `What each system needs for ${x.facts.name}`),
    h("div", {class: "scroll"}, h("table", {class: "steps"}, h("thead", {}, h("tr", {}, ["System", "Next move", "Why", "What the run knows", "Due by"].map(t => h("th", {}, t)))),
      h("tbody", {}, [...x.steps].sort((a, b) => (a.kind === "keep") - (b.kind === "keep")).map(s => h("tr", {}, h("td", {}, h("strong", {}, s.name)), h("td", {}, tag(s.kind)),
        h("td", {}, s.why, s.kind === "look_up" && h("div", {}, h("button", {disabled: !!busy, onclick: () => act("repeat", {hire: x.id, step: s.step})}, "Send it again without looking")),
          s.kind === "person" && h("div", {}, h("button", {disabled: !!busy, onclick: () => act("settle", {hire: x.id, step: s.step})}, "A person has done this"))),
        h("td", {class: "small"}, s.holds.length ? s.holds.map(r => h("div", {}, h("b", {}, r.id), r.state !== "live" ? ` (${r.state})` : "", ": ", Object.entries(r.payload).map(([k, v]) => `${k} ${v}`).join(", "))) : s.kind === "look_up" ? "Unknown" : "Nothing yet"),
        h("td", {class: "small due"}, h("span", {class: s.late ? "tag bad" : ""}, (s.late ? "late, " : "") + day(s.due)))))))));
}
function message(x) {
  const isNew = target === "new", area = h("textarea", {rows: 6, maxlength: 5000, "aria-label": "Message", oninput: e => { text = e.target.value; }});
  area.value = text;
  return h("section", {class: "card"}, h("h2", {}, "A message arrived about an offer"),
    h("p", {class: "small soft"}, "Paste an email or a signed letter. ", base.model ? "A language model reads it and code checks each value against the sentence it came from." : "No model address is set, so rules read it."),
    h("div", {class: "row"}, h("label", {}, "It is about", h("select", {onchange: e => { target = e.target.value; read = null; draw(); }}, h("option", {value: "", selected: !isNew}, x.facts.name), h("option", {value: "new", selected: isNew}, "a new hire"))),
      h("button", {onclick: () => { text = isNew ? base.letter : base.message; read = null; if (!isNew && data.hires.some(q => q.id === "h3")) picked = "h3"; draw(); }}, isNew ? "Load the sample letter" : "Load the sample message for Omar Lind")),
    h("div", {style: "margin:10px 0"}, area),
    h("button", {class: read ? "" : "main", disabled: !!busy, onclick: readIt}, busy === "read" ? "Reading..." : "Read the message"),
    read && found(x, isNew));
}
async function readIt() {
  if (busy) return;
  busy = "read"; error = ""; read = null; draw();
  try { read = await call("/api/read", {world: data.world, text, hire: picked, visitor}); skip = {}; } catch (e) { error = e.message; }
  busy = ""; draw();
}
function found(x, isNew) {
  const use = () => Object.fromEntries(read.facts.filter(f => !skip[f.field]).map(f => [f.field, f.value]));
  const done = () => { read = null; text = ""; };
  return h("div", {style: "margin-top:12px"},
    h("p", {}, h("span", {class: "tag"}, read.source === "model" ? "Read by a model, checked by code" : "Read by rules, no model"), " ", h("span", {class: "small soft"}, read.note)),
    read.questions.map(q => h("p", {class: "q"}, q)),
    read.facts.length ? h("div", {class: "scroll"}, h("table", {}, h("thead", {}, h("tr", {}, ["Use", "Fact", "The message says", "Its words"].map(t => h("th", {}, t)))),
      h("tbody", {}, read.facts.map(f => h("tr", {}, h("td", {}, h("input", {type: "checkbox", style: "min-height:0;width:20px;height:20px", checked: !skip[f.field], "aria-label": `Use ${FIELD[f.field]}`, onchange: e => { skip[f.field] = !e.target.checked; }})),
        h("td", {}, FIELD[f.field]), h("td", {}, h("b", {}, value(f.field, f.value)), !isNew && h("div", {class: "small soft"}, `now ${value(f.field, x.facts[f.field])}`)), h("td", {class: "small"}, `"${f.quote}"`))))))
      : h("p", {}, "No fact of an offer was found in this text. Nothing changes."),
    read.facts.length > 0 && h("div", {class: "row"}, isNew && h("label", {}, "Salary finance approved for this role", h("input", {type: "number", min: 0, max: 5000000, value: approvedInput, oninput: e => { approvedInput = e.target.value; }})),
      h("button", {class: "main", disabled: !!busy, onclick: () => isNew ? act("add", {facts: use(), amount: Math.max(0, Math.min(5000000, Math.round(Number(approvedInput) || 0)))}, () => { picked = data.hires[data.hires.length - 1].id; target = ""; approvedInput = ""; done(); save(); scrollTo({top: 0, behavior: "smooth"}); })
        : act("facts", {hire: x.id, facts: use()}, () => { done(); scrollTo({top: 0, behavior: "smooth"}); })}, isNew ? "Add this hire" : "Use these facts and plan again")));
}
function truth(x) {
  return [h("h2", {}, "What the systems really hold"), h("p", {class: "small soft"}, "For you only. The run sees this when it asks."),
    x.records.length ? h("div", {class: "scroll"}, h("table", {class: "small"}, h("tbody", {}, x.records.map(r => h("tr", {}, h("td", {style: "white-space:nowrap"}, h("b", {}, r.id)), h("td", {}, r.name), h("td", {}, h("span", {class: "tag " + (r.state === "cancelled" ? "" : "ok")}, r.state)), h("td", {}, Object.entries(r.payload).map(([k, v]) => `${k} ${v}`).join(", "))))))) : h("p", {}, "Nothing yet.")];
}
function breaker() {
  const active = Object.entries(data.world.faults);
  return [h("h2", {}, "Make a system fail"), h("p", {class: "small soft"}, "Choose what goes wrong with the next call, then run the open steps."),
    h("div", {class: "row"}, h("label", {}, "System", h("select", {onchange: e => { fault.step = e.target.value; }}, Object.entries(base.systems).map(([k, v]) => h("option", {value: k, selected: k === fault.step}, v)))),
      h("label", {}, "What happens", h("select", {onchange: e => { fault.kind = e.target.value; }}, Object.entries(FAULTS).map(([k, v]) => h("option", {value: k, selected: k === fault.kind}, v)))),
      h("button", {disabled: !!busy, onclick: () => act("fault", {step: fault.step, fault: fault.kind})}, "Set this failure")),
    active.map(([k, v]) => h("p", {class: "q"}, `${base.systems[k]} ${FAULTS[v]}. `, h("button", {disabled: !!busy, onclick: () => act("fault", {step: k})}, "Repair it")))];
}
function journal(x) {
  const color = {"done": "ok", "no answer": "bad", "refused": "warn", "person": ""};
  return [h("h2", {}, "Journal of this hire, newest first"), x.journal.length ? h("ul", {class: "log"}, x.journal.map(e => h("li", {}, h("span", {class: "tag " + (color[e.outcome] || "")}, e.outcome), ` ${day(e.day)}, ${base.systems[e.step]}: ${e.note}`))) : h("p", {}, "No step has run yet.")];
}
document.getElementById("reset").addEventListener("click", () => { sessionStorage.removeItem(KEY); data = null; picked = "h1"; target = text = approvedInput = error = busy = ""; read = null; start(); });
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
