"use strict";
const $ = (id) => document.getElementById(id);
const STORE = "kafka-listener-crash-bench";
const ANSWERS = [
  ["First answer", "“Credit the account and tell the wallet topic”"],
  ["Second answer", "after “ignore repeated messages”"],
  ["Third answer", "after “use a transaction, wait for the broker”"],
  ["Fourth answer", "after “use an outbox table”"],
];
const KINDS = {
  deliver: "arrives", ack: "done", read: "reads", write: "writes", send: "sends", commit: "commits", rollback: "rolls back", crash: "dies",
  error: "throws", wait: "waits", broker: "broker", database: "database", parked: "gives up",
};
const text = $("text");

let samples = null;
let draft = null;
let pane = "code";
let opened = 0;
let report = null;
let group = null;
let repaired = null;
let turn = 0;
let nowLine = 0;

function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}

function sample(n) {
  return { code: samples.answers[n], schema: samples.schema, events: samples.events, key: samples.key };
}

function changed() {
  const s = sample(opened);
  return ["code", "schema", "events", "key"].some((k) => draft[k] !== s[k]);
}

function save() {
  try {
    if (changed()) localStorage.setItem(STORE, JSON.stringify({ opened, draft }));
    else localStorage.setItem(STORE, JSON.stringify({ opened }));
  } catch {
    // Without browser storage the draft lives until the page is closed.
  }
}

function stored() {
  try {
    const s = JSON.parse(localStorage.getItem(STORE));
    if (!s || !Number.isInteger(s.opened) || s.opened < 0 || s.opened > 3) return null;
    const ok = s.draft && ["code", "schema", "events", "key"].every((k) => typeof s.draft[k] === "string");
    return { opened: s.opened, draft: ok ? s.draft : null };
  } catch {
    return null;
  }
}

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  } catch {
    throw new Error("The server cannot be reached. Check your connection and press the button again.");
  }
  let data = null;
  try {
    data = await r.json();
  } catch {
    // Answered below: a proxy in between may send a page instead of JSON.
  }
  if (!r.ok || !data) throw new Error(data?.error ?? "The server did not answer as expected. Wait a few seconds and press the button again.");
  return data;
}

/* ---------- editor ---------- */

function showNav() {
  $("answers").replaceChildren(...ANSWERS.map(([name, about], i) => {
    const b = el("button", { type: "button", onclick: () => open(i) }, el("b", { textContent: name }), el("span", { textContent: about }));
    b.setAttribute("aria-current", String(i === opened));
    return b;
  }));
}

function showKeys() {
  let fields = [];
  try {
    fields = Object.keys(JSON.parse(draft.events)[0]);
  } catch {
    // While the messages are being typed the old key stays.
  }
  if (!fields.includes(draft.key)) fields.unshift(draft.key);
  $("key").replaceChildren(...fields.map((f) => el("option", { value: f, textContent: f, selected: f === draft.key })));
}

function showEditor() {
  if (text.value !== draft[pane]) text.value = draft[pane];
  for (const b of document.querySelectorAll("[data-pane]")) b.setAttribute("aria-pressed", String(b.dataset.pane === pane));
  gutter();
  marks();
}

function gutter() {
  const n = text.value.split("\n").length;
  $("gutter").textContent = Array.from({ length: n }, (_, i) => i + 1).join("\n") + "\n\n\n";
  $("gutter").scrollTop = text.scrollTop;
}

function marks() {
  const box = $("marks");
  box.replaceChildren();
  if (pane !== "code") return;
  const lines = new Set(report && group ? (current()?.first?.steps ?? []).map((s) => s.line).filter(Boolean) : []);
  const add = (line, cls) => box.append(Object.assign(el("i", { className: cls }), { style: `top:${8 + (line - 1) * 19 - text.scrollTop}px` }));
  if (repaired) for (const l of repaired.newLines) add(l, "new");
  else for (const l of lines) if (l !== nowLine) add(l, "");
  if (nowLine) add(nowLine, "now");
}

function goTo(line) {
  pane = "code";
  nowLine = line;
  showEditor();
  text.scrollTop = Math.max(0, (line - 1) * 19 - text.clientHeight / 2);
  text.scrollLeft = 0;
  marks();
  if (matchMedia("(max-width: 860px)").matches) $("left").scrollIntoView({ behavior: "smooth" });
}

/* ---------- runs ---------- */

function busy(on) {
  $("run").disabled = on;
  for (const b of $("verdict").querySelectorAll("button")) b.disabled = on;
}

function forget() {
  report = null;
  repaired = null;
  group = null;
  nowLine = 0;
  for (const id of ["changes", "groups", "story", "comment"]) $(id).replaceChildren();
}

function say(cls, title, ...lines) {
  $("verdict").replaceChildren(el("div", { className: "box " + cls }, el("strong", { textContent: title }),
    ...lines.map((l) => typeof l === "string" ? el("p", { textContent: l }) : l)));
}

async function run() {
  const mine = ++turn;
  forget();
  marks();
  busy(true);
  say("", "Running the stories...", "The listener is stepped through on PostgreSQL. This takes a few seconds.");
  try {
    const r = await call("/api/check", draft);
    if (mine !== turn) return;
    show(r);
  } catch (e) {
    if (mine === turn) fail(e);
  }
  if (mine === turn) busy(false);
}

function fail(e) {
  const line = /^Line (\d+):/.exec(e.message);
  say("bad", "The stories did not run", e.message);
  if (line) goTo(Number(line[1]));
}

async function repair() {
  const mine = ++turn;
  const before = draft;
  busy(true);
  say("", "Repairing the listener...", "The repair is run through the same stories before you see it. This takes a few seconds, up to half a minute with a model.");
  try {
    const a = await call("/api/repair", draft);
    if (mine !== turn) return;
    forget();
    const diff = compare(before.code, a.draft.code);
    repaired = { by: a.by, newLines: diff.filter((d) => d.kind === "add").map((d) => d.line) };
    draft = { ...a.draft };
    pane = "code";
    save();
    showEditor();
    showKeys();
    showChanges(a, diff, before.schema !== a.draft.schema);
    show(a.report);
    if (repaired.newLines.length) {
      text.scrollTop = Math.max(0, (repaired.newLines[0] - 6) * 19);
      marks();
    }
  } catch (e) {
    if (mine === turn) fail(e);
  }
  if (mine === turn) busy(false);
}

/** Longest common lines, enough for one class. */
function compare(a, b) {
  const x = a.split("\n");
  const y = b.split("\n");
  const n = Array.from({ length: x.length + 1 }, () => new Uint16Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--) {
    for (let j = y.length - 1; j >= 0; j--) n[i][j] = x[i] === y[j] ? n[i + 1][j + 1] + 1 : Math.max(n[i + 1][j], n[i][j + 1]);
  }
  const out = [];
  for (let i = 0, j = 0; i < x.length || j < y.length;) {
    if (i < x.length && j < y.length && x[i] === y[j]) out.push({ kind: "same", line: ++j, text: x[i++] });
    else if (i < x.length && (j === y.length || n[i + 1][j] >= n[i][j + 1])) out.push({ kind: "del", text: x[i++] });
    else out.push({ kind: "add", text: y[j], line: ++j });
  }
  return out;
}

function showChanges(a, diff, tables) {
  const near = diff.filter((d, i) => d.kind !== "same" || diff.slice(Math.max(0, i - 1), i + 2).some((o) => o.kind !== "same"));
  const sign = { add: "+ ", del: "- ", same: "  " };
  $("changes").replaceChildren(
    el("h2", { textContent: a.by === "model" ? "Repaired by a model" : "Repaired by fixed rules" }),
    el("p", { className: "small", textContent: a.label }),
    ...a.changes.map((c) => el("p", { textContent: c })),
    ...(tables ? [el("p", { textContent: "The tables changed too. See the Tables tab." })] : []),
    el("pre", { tabIndex: 0 }, ...near.map((d) => el("span", { className: d.kind, textContent: sign[d.kind] + d.text }))));
}

/* ---------- result ---------- */

const small = (t) => /^(Never|Sent|Missing|Too much|A message|The)\b/.test(t) ? t[0].toLowerCase() + t.slice(1) : t;
const current = () => report?.groups.find((g) => g.id === group);

function show(r) {
  report = r;
  group = (r.groups.find((g) => g.failed) ?? r.groups[0]).id;
  verdict();
  showGroups();
  showStory();
  marks();
}

function verdict() {
  const r = report;
  const extra = r.note ? [r.note] : [];
  if (r.ok && !r.groups[0].first.steps.some((s) => s.kind === "write" || s.kind === "send")) {
    say("", "Nothing to judge", "The listener changed no row and sent no message, so there is no end to compare.", ...extra);
    return;
  }
  if (r.ok) {
    const next = !changed() && opened < 3 ? [nextButton("second")] : [];
    say("good", "Can be merged, as far as these stories go",
      `The end is right in all ${r.tried} stories: the same rows and outgoing messages as when each message comes once.`, ...extra,
      ...(next.length ? [el("div", { className: "row" }, ...next)] : []));
    return;
  }
  const buttons = [];
  if (!changed() && opened < 3) buttons.push(nextButton(""));
  if (r.groups.length > 1) buttons.push(el("button", { type: "button", className: buttons.length ? "second" : "", textContent: "Repair this listener", onclick: repair }));
  buttons.push(el("button", { type: "button", className: "second", textContent: "Copy review comment", onclick: copy }));
  const first = r.groups.find((g) => g.failed).first;
  say("bad", "Do not merge", `${first.title}. At the end: ${small(r.headline)}.`, `${r.failed} of ${r.tried} stories end wrong.`, ...extra, el("div", { className: "row" }, ...buttons));
}

function nextButton(cls) {
  return el("button", { type: "button", className: cls, textContent: "Open the next answer", onclick: () => open(opened + 1) });
}

function nothing(g) {
  return { broker: "sends nothing", pair: "same key, cannot happen", database: "no statements", crash: "no steps" }[g.id] ?? "not possible";
}

function showGroups() {
  $("groups").replaceChildren(...report.groups.map((g) => {
    const [cls, word] = g.failed ? ["bad", g.id === "clean" ? "wrong" : `${g.failed} of ${g.tried} wrong`]
      : g.tried ? [g.id === "clean" ? "none" : "good", g.id === "clean" ? "to compare with" : `all ${g.tried} right`] : ["none", nothing(g)];
    const b = el("button", { type: "button", disabled: !g.first, onclick: () => { group = g.id; nowLine = 0; showGroups(); showStory(); marks(); } },
      el("b", { textContent: g.name }), el("em", { className: cls, textContent: word }),
      ...(g.id === group ? [el("span", { className: "small", textContent: g.about })] : []));
    b.setAttribute("aria-pressed", String(g.id === group));
    return b;
  }));
}

function showStory() {
  const g = current();
  if (!g?.first) {
    $("story").replaceChildren();
    return;
  }
  const s = g.first;
  const two = s.steps.some((x) => x.consumer === 2);
  $("story").replaceChildren(
    el("h2", { textContent: s.title }),
    ...(s.wrong.length ? [el("p", { className: "end", textContent: "At the end: " + small(s.wrong.join(". ")) + "." }), el("p", { textContent: s.cause })]
      : [el("p", { textContent: "At the end: " + [...report.tables, ...report.sent.map((m) => "sent to " + m)].join(". ") + "." })]),
    ...(g.failed > 1 ? [el("p", { className: "small", textContent: `The shortest of ${g.failed} stories that end wrong.` })] : []),
    el("ol", { className: "steps" }, ...s.steps.map((x) => step(x, two))));
}

function step(x, two) {
  const li = el("li", { className: x.kind + (x.consumer === 2 ? " two" : "") },
    two ? el("span", { className: "who", textContent: "Cons. " + x.consumer })
      : x.line ? el("button", { type: "button", textContent: "line " + x.line }) : el("span"),
    el("span", { className: "kind", textContent: KINDS[x.kind] ?? x.kind }),
    el("span", { className: "what", textContent: x.text + (two && x.line ? ` (line ${x.line})` : "") }));
  if (x.line) {
    li.dataset.line = x.line;
    li.onclick = () => goTo(x.line);
  }
  return li;
}

function comment() {
  const parts = [`Please do not merge this yet. ${report.failed} of ${report.tried} delivery stories end wrong.`];
  for (const g of report.groups.filter((x) => x.failed)) {
    parts.push(`**${g.name}** (${g.failed} of ${g.tried}): ${g.first.title}.\nEnd: ${g.first.wrong.join("; ")}.\nWhy: ${g.first.cause}`);
  }
  return parts.join("\n\n");
}

async function copy() {
  const c = comment();
  let done = true;
  try {
    await navigator.clipboard.writeText(c);
  } catch {
    done = false;
  }
  $("comment").replaceChildren(el("div", { className: "box" }, el("h2", { textContent: done ? "Copied. Paste it into the pull request" : "Select and copy this comment" }),
    el("pre", { tabIndex: 0, textContent: c })));
  $("comment").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/* ---------- start ---------- */

function open(n) {
  opened = n;
  draft = sample(n);
  pane = "code";
  save();
  showNav();
  showKeys();
  showEditor();
  text.scrollTop = 0;
  run();
  if (matchMedia("(max-width: 860px)").matches) $("verdict").scrollIntoView({ block: "center" });
}

text.addEventListener("input", () => {
  draft[pane] = text.value;
  turn++;
  if (report || !$("verdict").textContent.startsWith("You changed")) {
    forget();
    say("", "You changed something", "Press “Run the stories” to see what holds now.");
  }
  busy(false);
  if (pane === "events") showKeys();
  gutter();
  marks();
  save();
});
text.addEventListener("scroll", () => { $("gutter").scrollTop = text.scrollTop; marks(); });
for (const b of document.querySelectorAll("[data-pane]")) b.onclick = () => { pane = b.dataset.pane; text.scrollTop = 0; showEditor(); };
$("key").onchange = () => { draft.key = $("key").value; save(); run(); };
$("run").onclick = run;
$("reset").onclick = () => {
  try {
    localStorage.removeItem(STORE);
  } catch {
    // Nothing is stored then.
  }
  open(0);
};

async function start() {
  busy(true);
  say("", "Loading...", "The first visit after a pause takes some seconds.");
  try {
    samples = await call("/api/samples");
  } catch (e) {
    say("bad", "The samples did not load", e.message, el("div", { className: "row" }, el("button", { type: "button", textContent: "Load again", onclick: start })));
    return;
  }
  const s = stored();
  opened = s?.opened ?? 0;
  draft = s?.draft ?? sample(opened);
  showNav();
  showKeys();
  showEditor();
  run();
}
start();
