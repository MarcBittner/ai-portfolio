const KEY = "home-care-model-switch-1";
const CALLS = { switch: "Switch", read: "Stay, keep reading", keep: "Stay on live model", person: "Hand to a nurse" };
const CHECKS = { contract: "Vendor agreement", safety: "Critical errors", quality: "Usable without edits", speed: "Speed", money: "Worth the money" };
const VERDICT = { ok: "fine", minor: "needs a small edit", critical: "critical error" };
const EMPTY = { csv: null, settings: null, reads: {}, marks: {}, history: [] };

const $ = (id) => document.getElementById(id);
const plural = (n, word) => `${n.toLocaleString("en-US")} ${word}${n === 1 ? "" : "s"}`;
const money = (n) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
const pct = (n) => `${(n * 100).toFixed(1)}%`;
const about = (n) => (n < 0.5 ? "0" : Number(n.toPrecision(2)).toLocaleString("en-US"));
const one = (n) => String(Math.round(n * 10) / 10);

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k in node && k !== "list") node[k] = v;
    else node.setAttribute(k, v);
  }
  node.append(...kids.flat().filter((x) => x !== null && x !== ""));
  return node;
}

let state = structuredClone(EMPTY);
let board = null;
let open = null;
let opened = null;
let changes = [];
let busy = false;

function restore() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    if (saved && typeof saved === "object") state = { ...structuredClone(EMPTY), ...saved };
  } catch { /* storage is off or damaged: start from the sample */ }
}
function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* the page still works, a reload starts over */ }
}

async function send(path, body) {
  let response;
  try {
    response = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
      signal: AbortSignal.timeout(60000),
    });
  } catch {
    throw new Error("The server did not answer. Nothing was changed. Please try again.");
  }
  const text = await response.text();
  if (response.ok) return path.startsWith("/api/format") ? text : JSON.parse(text);
  let detail = "";
  try { detail = JSON.parse(text).detail; } catch { /* not our own error text */ }
  const error = new Error(typeof detail === "string" && detail ? detail : "The server could not do that. Please try again.");
  error.refused = response.status === 422;
  throw error;
}
const payload = (s) => ({ csv: s.csv, settings: s.settings, reads: s.reads, marks: s.marks });

function say(message) {
  $("error").hidden = !message;
  $("error").textContent = message || "";
  if (message) $("error").scrollIntoView({ block: "nearest" });
}

/** Ask the server first; keep the new state only when it was accepted. */
async function move(next, after) {
  if (busy) return false;
  busy = true;
  lock(true);
  try {
    const answer = await send("/api/board", payload(next));
    const before = board;
    state = { ...next, settings: answer.settings };
    board = answer;
    if (open && !answer.groups.some((g) => g.id === open)) open = null;
    opened = open ? await send(`/api/cases?group=${encodeURIComponent(open)}`, payload(state)) : null;
    say("");
    save();
    $("note").replaceChildren();
    if (after) after(before, answer);
    return true;
  } catch (e) {
    say(e.message);
    return e;
  } finally {
    busy = false;
    lock(false);
    if (board) draw();
  }
}
function lock(on) {
  document.querySelectorAll("button, input, select").forEach((b) => { b.disabled = on; });
}

const groupName = (id) => { const g = board.groups.find((x) => x.id === id); return `${g.task}, ${g.group}`; };
const pill = (call) => el("span", { className: `pill ${call}` }, CALLS[call]);

function drawBand() {
  const s = board.summary, c = s.calls;
  const verb = s.everywhere.net >= 0 ? "saves" : "loses";
  const list = [
    c.switch && `${plural(c.switch, "group")} can switch`, c.read && `${c.read} ${c.read === 1 ? "needs" : "need"} more nurse reads`,
    c.keep && `${c.keep} ${c.keep === 1 ? "stays" : "stay"} on the live model`, c.person && `${c.person} must go to a nurse now`].filter(Boolean);
  $("band").replaceChildren(
    el("div", {}, el("p", { className: "title" }, "If you go by the average"),
      el("p", {}, "Usable without edits: ", el("b", {}, `${pct(s.new_usable)} new, ${pct(s.live_usable)} live`), ". Model bill: ",
        el("b", {}, `${money(s.new_cost)} instead of ${money(s.live_cost)} a month`), "."),
      el("p", {}, `Switching everywhere ${verb} ${money(Math.abs(s.everywhere.net))} a month after fixing time and lets through about `,
        el("b", { className: "bad-text" }, `${about(s.everywhere.critical)} critical errors a month`), "."),
      el("p", { className: "small" }, `At 95% confidence the reads so far cannot rule out ${about(s.everywhere.worst)}.`)),
    el("div", {}, el("p", { className: "title" }, `Group by group: ${list.join(", ")}.`),
      el("p", {}, "This route saves ", el("b", {}, `${money(s.route.net)} a month`), " with about ",
        el("b", {}, `${about(s.route.critical)} critical errors a month`), " from the models",
        s.person_hours ? `, and needs ${plural(Math.round(s.person_hours), "nurse hour")} a month for the group handed over.` : "."),
      el("p", { className: "small" }, `A group where the nurses found no error counts as 0 here. At 95% confidence the reads so far cannot rule out ${about(s.route.worst)}.`),
      el("p", { className: "small" }, s.judge.found
        ? `The automatic judge caught ${s.judge.caught} of the ${plural(s.judge.found, "critical error")} the nurses confirmed.${s.judge.caught < s.judge.found ? " That is why only nurse reads can clear a model." : ""}`
        : "The nurses have confirmed no critical error so far.")));
}

function drawPlan() {
  const p = board.plan, box = $("plan");
  $("hours").value = board.settings.hours;
  $("read_minutes").value = board.settings.read_minutes;
  const parts = [];
  if (p.picks.length) {
    parts.push(el("p", {}, `${one(board.settings.hours)} hours is ${plural(p.capacity, "read")}. Half a group decides nothing, so finish these:`));
    parts.push(el("ul", {}, p.picks.map((x) => el("li", {}, el("b", {}, groupName(x.id)),
      `: ${plural(x.reads, "read")}, ${one(x.hours)} hours. If all are clean (about ${Math.round(x.chance * 100)} in 100) the switch is worth ${money(x.gain)} a month.`))));
    const e = p.even;
    parts.push(el("p", { className: "small" },
      p.waiting.length ? `Has to wait: ${p.waiting.map((x) => `${groupName(x.id)} (${x.reads} reads needed, ${p.left} left this week)`).join("; ")}. ` : "",
      e.groups > 1 ? `The same hours spread evenly over all ${e.groups} groups short of reads: ${e.each} each, which finishes ${e.closed}.` : ""));
    if (board.own) {
      parts.push(el("p", {}, "Give this list to your nurses. Then paste the table again with their verdicts, or open a group and enter them one by one."));
    } else {
      parts.push(el("button", { className: "primary", id: "bring", onclick: bring }, "Bring in this week's reads"));
    }
    parts.push(el("details", {}, el("summary", {}, "Reading list for the nurses"), p.picks.map((x) => el("p", { className: "ids" }, `${groupName(x.id)}: ${x.cases.join(", ")}`))));
  } else if (p.waiting.length) {
    const least = p.waiting.reduce((a, b) => (b.reads < a.reads ? b : a));
    parts.push(el("p", {}, `${plural(p.capacity, "read")} cannot finish any group. The nearest is ${groupName(least.id)}: ${plural(least.reads, "read")}, ${one(least.hours)} hours.`));
  } else {
    parts.push(el("p", {}, "No reading would change a call this week. The groups that stay need a better model, a cheaper one, or new test cases."));
  }
  box.replaceChildren(...parts);
  $("changes").replaceChildren(...(changes.length ? [
    el("b", {}, "What the reads changed"),
    el("ul", {}, changes.map((c) => el("li", {}, `${c.name}: ${plural(c.reads, "read")}, ${c.found ? plural(c.found, "new critical error") : "no critical error"}`,
      c.missed ? `, ${c.missed === c.found ? "passed" : `${c.missed} passed`} by the automatic judge` : "", ". ", pill(c.call), " ",
      el("button", { onclick: () => show(c.id, true) }, "Open")))),
  ] : []), state.history.length ? el("button", { onclick: takeBack }, "Take back the last reads") : "");
}

function bring() {
  const picks = board.plan.picks;
  const reads = { ...state.reads };
  picks.forEach((x) => { reads[x.id] = (reads[x.id] || 0) + x.reads; });
  move({ ...state, reads, history: [...state.history, state.reads] }, (before, now) => {
    changes = picks.map((x) => {
      const a = before.groups.find((g) => g.id === x.id).new, g = now.groups.find((y) => y.id === x.id);
      const found = g.new.critical - a.critical;
      return { id: x.id, name: `${g.task}, ${g.group}`, reads: x.reads, found, missed: found - (g.new.caught - a.caught), call: g.call };
    });
  });
}
function takeBack() {
  const history = [...state.history], reads = history.pop();
  move({ ...state, reads, history }, () => { changes = []; });
}

async function show(id, keepOpen) {
  if (busy) return;
  if (open === id && !keepOpen) { open = null; opened = null; draw(); return; }
  busy = true;
  try {
    opened = await send(`/api/cases?group=${encodeURIComponent(id)}`, payload(state));
    open = id;
    say("");
  } catch (e) { say(e.message); }
  busy = false;
  draw();
  if (keepOpen) document.querySelector(".group.open")?.scrollIntoView({ block: "start", behavior: "smooth" });
}

function groupRow(g) {
  const need = g.new.proof + g.short, bad = g.blocker === "safety" && g.new.critical > 0, isOpen = open === g.id;
  const reads = bad ? `${plural(g.new.critical, "critical error")} in ${g.new.proof} reads`
    : g.short ? `${g.new.proof} of ${need} reads, ${plural(g.new.critical, "critical error")}`
      : `${g.new.proof} reads, ${plural(g.new.critical, "critical error")}`;
  const width = Math.min(100, Math.round((g.new.proof / Math.max(1, need)) * 100));
  const node = el("div", { className: `group${isOpen ? " open" : ""}` },
    el("button", { onclick: () => show(g.id), "aria-expanded": String(isOpen) },
      el("span", { className: "name" }, g.group), el("span", {}, pill(g.call)),
      el("span", {}, el("span", {}, reads), el("div", { className: `bar${bad ? " bad" : ""}` }, el("i", { style: `width:${width}%` }))),
      el("span", {}, el("span", { className: "k" }, "Usable without edits: "), `${pct(g.live.usable)} to ${pct(g.new.usable)}`),
      el("span", { className: g.money.net < 0 ? "bad-text" : "" }, el("span", { className: "k" }, "Worth a month: "), money(g.money.net)),
      el("span", { className: "chev", "aria-hidden": "true" })));
  if (isOpen && opened) node.append(detail(g));
  return node;
}

function detail(g) {
  const names = board.tasks[g.task];
  const state3 = { pass: "passes", short: "not enough reads", fail: "fails" };
  const row = (label, a, b) => el("tr", {}, el("th", { scope: "row" }, label), el("td", {}, a), el("td", {}, b));
  const both = (f) => [f(g.live), f(g.new)];
  const volume = el("input", { type: "number", min: 0, max: 100000000, value: g.volume, onchange: (e) => {
    const n = Number(e.target.value);
    if (e.target.value === "" || !Number.isInteger(n) || n < 0) { say("Cases a month: enter a whole number, 0 or more."); e.target.value = g.volume; return; }
    move({ ...state, settings: { ...board.settings, volumes: { ...board.settings.volumes, [g.id]: n } } });
  } });
  return el("div", { className: "detail" },
    el("p", { className: "why" }, g.reason),
    g.person_hours ? el("p", {}, `Until one of them is fixed, nurses do this work by hand: about ${plural(Math.round(g.person_hours), "hour")} a month.`) : "",
    el("ul", { className: "checks" }, g.checks.map((c) => el("li", { className: c.state }, `${CHECKS[c.name]}: ${c.name === "safety" && c.state === "fail" && !g.new.critical ? "too few test cases" : state3[c.state]}`))),
    el("p", { className: "small" }, `Critical here means: ${names.critical}. The limit is ${g.limit} in 100, set under "Change the rules".`),
    el("div", { className: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, el("th", {}, `${plural(g.cases, "test case")}`), el("th", { scope: "col" }, names.live), el("th", { scope: "col" }, names.new))),
      el("tbody", {},
        row("Critical errors nurses confirmed", ...both((x) => String(x.critical))),
        row("Estimated critical errors a month", ...both((x) => (!x.proof ? "no reads yet" : x.estimate ? about(x.estimate * g.volume) : "none found so far"))),
        row("Highest rate still possible", ...both((x) => (x.proof ? pct(x.upper) : "no reads yet"))),
        row("Usable without edits", ...both((x) => pct(x.usable))),
        row("Only this one was usable", plural(g.only_live, "case"), plural(g.only_new, "case")),
        row("Slowest 5 in 100 take at least", ...both((x) => `${x.p95.toFixed(1)} s`)),
        row("Model cost for 1,000 cases", ...both((x) => `$${(x.cost * 1000).toFixed(2)}`))))),
    el("p", {}, el("label", {}, "Cases a month ", volume), ` Model bill ${g.money.saving < 0 ? "rises" : "falls"} by ${money(Math.abs(g.money.saving))}, extra fixing costs ${money(g.money.fixing)}, so the switch is worth ${money(g.money.net)} a month.`),
    el("p", { className: "small" }, `Reading in batches and stopping at the first pass has a price: a model exactly at the limit would be cleared by luck about ${one(g.wrong_clear * 100)} times in 100, not 5.`),
    el("h3", {}, opened.errors.length ? `Critical errors the nurses found (${opened.errors.length})` : "The nurses found no critical error in this group"),
    opened.errors.map((c) => caseCard(c, g)),
    opened.marked.filter((c) => !opened.errors.some((e) => e.id === c.id)).length ? el("h3", {}, "Your reads") : "",
    opened.marked.filter((c) => !opened.errors.some((e) => e.id === c.id)).map((c) => caseCard(c, g)),
    opened.next.length ? el("h3", {}, "Next to read") : "",
    opened.next.map((c) => caseCard(c, g, true)));
}

function caseCard(c, g, ask) {
  const names = board.tasks[g.task];
  const line = (label, text, judge, nurse) => [el("dt", {}, label), el("dd", {},
    text ? el("span", { className: nurse === "critical" ? "wrong" : "" }, text) : "",
    el("div", { className: "small" }, `Automatic judge: ${VERDICT[judge]}. ${nurse ? `Nurse: ${VERDICT[nurse]}.` : "Not read by a nurse."}`))];
  const card = el("div", { className: "case" }, el("b", {}, `Case ${c.id}`), el("dl", {},
    c.source ? [el("dt", {}, "Source"), el("dd", {}, c.source)] : "",
    line("Live model", c.live_output, c.live_judge, c.live_nurse), line("New model", c.new_output, c.new_judge, c.new_nurse)));
  const marks = state.marks[g.id] || {};
  if (ask) {
    const choose = (label) => el("select", { "aria-label": label }, Object.entries(VERDICT).map(([k, v]) => el("option", { value: k }, v)));
    const live = choose(`Your verdict on the live model, case ${c.id}`), fresh = choose(`Your verdict on the new model, case ${c.id}`);
    card.append(el("form", { onsubmit: (e) => {
      e.preventDefault();
      move({ ...state, marks: { ...state.marks, [g.id]: { ...marks, [c.id]: [live.value, fresh.value] } } }, () => { changes = []; });
    } }, el("label", {}, "Live model is", live), el("label", {}, "New model is", fresh), el("button", {}, "Save as a nurse read")));
  } else if (marks[c.id]) {
    card.append(el("button", { onclick: () => {
      const rest = { ...marks }; delete rest[c.id];
      move({ ...state, marks: { ...state.marks, [g.id]: rest } });
    } }, "Take back this read"));
  }
  return card;
}

function drawGroups() {
  const out = [el("div", { className: "cols", "aria-hidden": "true" }, ["Patient group", "Call", "Nurse reads that count", "Usable, live to new", "Worth a month", ""].map((x) => el("span", {}, x)))];
  for (const task of [...new Set(board.groups.map((g) => g.task))]) {
    const n = board.tasks[task];
    out.push(el("h3", { className: "task" }, task, " ", el("small", {}, `Live: ${n.live}. New: ${n.new}.`)));
    board.groups.filter((g) => g.task === task).forEach((g) => out.push(groupRow(g)));
  }
  $("groups").replaceChildren(...out);
}

function drawRules() {
  const s = board.settings;
  const number = (label, value, set) => el("label", {}, label, el("input", { type: "number", step: "any", value, onchange: (e) => {
    const n = Number(e.target.value);
    if (e.target.value === "" || !Number.isFinite(n)) { say(`${label}: enter a number.`); e.target.value = value; return; }
    move({ ...state, settings: set(n) });
  } }));
  const task = (t, change) => ({ ...s, tasks: { ...s.tasks, [t]: { ...s.tasks[t], ...change } } });
  $("rules-body").replaceChildren(
    el("div", { className: "rules-grid" },
      number("Largest allowed drop in usable output, points", s.margin, (n) => ({ ...s, margin: n })),
      number("Minutes to fix a small error", s.fix_minutes, (n) => ({ ...s, fix_minutes: n })),
      number("Cost of a nurse hour, $", s.nurse_rate, (n) => ({ ...s, nurse_rate: n }))),
    ...Object.entries(s.tasks).flatMap(([t, r]) => [el("h3", {}, t), el("div", { className: "rules-grid" },
      number("Critical errors allowed in 100", r.limit, (n) => task(t, { limit: n })),
      number("Slowest 5 in 100 may take, seconds", r.max_seconds, (n) => task(t, { max_seconds: n })),
      number("Minutes for a nurse to do it by hand", r.by_hand_minutes, (n) => task(t, { by_hand_minutes: n })),
      el("label", { className: "check" }, el("input", { type: "checkbox", checked: r.contract,
        onchange: (e) => move({ ...state, settings: task(t, { contract: e.target.checked }) }) }), "New model's vendor signed the patient-data agreement"))]));
}

function draw() {
  $("origin").textContent = board.own ? "You are looking at your own table. Each group starts at 10,000 cases a month: open it to enter yours. Reset sample data takes you back."
    : "Sample data: patients, notes, calls and prices are invented. What you change stays in this browser.";
  drawBand(); drawPlan(); drawGroups(); drawRules();
}

for (const id of ["hours", "read_minutes"]) {
  $(id).addEventListener("change", (e) => {
    const n = Number(e.target.value);
    if (e.target.value === "" || !Number.isFinite(n)) { say("Enter a number."); e.target.value = board.settings[id]; return; }
    move({ ...state, settings: { ...board.settings, [id]: n } });
  });
}
$("reset").addEventListener("click", () => {
  open = null; opened = null; changes = [];
  $("csv").value = ""; $("own-message").textContent = "";
  move(structuredClone(EMPTY));
});
$("write").addEventListener("click", async () => {
  if (busy) return;
  busy = true; lock(true);
  $("note").replaceChildren(el("p", {}, "Writing. This can take half a minute."));
  try {
    const n = await send("/api/note", payload(state));
    $("note").replaceChildren(el("p", { className: "badge" }, n.label), el("pre", {}, n.text));
  } catch (e) { $("note").replaceChildren(el("p", { className: "bad-text" }, e.message)); }
  busy = false; lock(false);
});
$("format").addEventListener("click", async () => {
  try {
    $("csv").value = await send("/api/format");
    $("own-message").textContent = "This is a small table in the right shape. Change it, or press Judge these results.";
  } catch (e) { $("own-message").textContent = e.message; }
});
$("file").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  if (file.size > 2_000_000) { $("own-message").textContent = "That file is over 2 MB. Use fewer cases."; return; }
  $("csv").value = await file.text();
  $("own-message").textContent = `${file.name} is in the box. Press Judge these results.`;
});
$("check").addEventListener("click", async () => {
  if (busy) return;
  const csv = $("csv").value;
  if (!csv.trim()) { $("own-message").textContent = "The box is empty. Paste a table, or press Fill in an example."; return; }
  open = null; opened = null;
  const result = await move({ ...structuredClone(EMPTY), csv }, () => { changes = []; });
  if (result === true) { $("own-message").textContent = "Your table is on the page above."; $("band").scrollIntoView({ behavior: "smooth" }); }
  else if (result) { say(""); $("own-message").textContent = result.message; }
});

restore();
const first = await move(state);
if (first !== true && first?.refused) {
  // what this browser kept no longer fits the page
  state = structuredClone(EMPTY);
  await move(state);
}
