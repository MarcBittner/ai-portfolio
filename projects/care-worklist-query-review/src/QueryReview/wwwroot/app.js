const $ = (id) => document.getElementById(id);
const tasks = JSON.parse($("tasks").textContent);
const SAVED = "worklist-review-1";

const fresh = (t) => ({ today: t.today, code: t.attempts[0].code, title: t.attempts[0].title, kept: [], intended: [] });
let state = { task: tasks[0].id, by: {} };
try {
  const old = JSON.parse(localStorage.getItem(SAVED));
  if (tasks.some((t) => t.id === old?.task) && old.by) state = old;
} catch { /* unreadable storage counts as empty */ }

const task = () => tasks.find((t) => t.id === state.task);
const mine = () => (state.by[state.task] ??= fresh(task()));
const save = () => { try { localStorage.setItem(SAVED, JSON.stringify(state)); } catch { /* works without storage */ } };

function el(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in e ? (e[k] = v) : e.setAttribute(k, v);
  e.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== "" && c !== false));
  return e;
}
const n = (x) => x.toLocaleString("en-US");
const plural = (count, word) => `${n(count)} ${word}${count === 1 ? "" : "s"}`;

async function post(path, body) {
  let r;
  try {
    r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your code is still here, so try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error ?? "The server did not answer. Try again in a moment.");
  return data;
}

function fail(text) {
  $("error").textContent = text;
  $("error").hidden = !text;
}

const ask = () => ({ task: state.task, today: mine().today, code: mine().code, kept: mine().kept, intended: mine().intended });
let turn = 0;

async function run() {
  const me = ++turn;
  save();
  frame();
  $("verdict").setAttribute("aria-busy", "true");
  try {
    const v = await post("/api/review", ask());
    if (me !== turn) return;
    fail("");
    show(v);
  } catch (e) {
    if (me !== turn) return;
    fail(e.message);
    clear();
  } finally {
    if (me === turn) $("verdict").removeAttribute("aria-busy");
  }
}

function frame() {
  const t = task(), m = mine();
  for (const b of document.querySelectorAll("[data-task]")) b.setAttribute("aria-pressed", String(b.dataset.task === t.id));
  $("who").textContent = t.who;
  $("signature").textContent = t.signature;
  $("title").textContent = m.title ? `The agent's change. ${m.title}` : "The agent's change. Edited by you";
  if ($("today").value !== m.today) $("today").value = m.today;
  if ($("code").value !== m.code) $("code").value = m.code;
}

function clear() {
  $("verdict").replaceChildren(el("p", {}, "No result yet."));
  for (const id of ["groups", "cost", "kept", "sql", "brief"]) $(id).replaceChildren();
  $("again").hidden = true;
}

const TONE = { Stop: "stop", "Cannot run": "stop", "Send back": "rework", "Can merge": "ok" };
const MARK = { stop: "✕", rework: "!", ok: "✓", note: "i" };

function show(v) {
  $("verdict").className = TONE[v.word];
  $("verdict").replaceChildren(
    el("p", { className: "word" }, v.word),
    el("div", {}, el("p", { className: "headline" }, v.headline),
      el("ul", { className: "findings" }, v.findings.filter((f) => f.text !== v.headline).map((f) => el("li", { className: f.level }, el("b", {}, MARK[f.level]), " ", f.text)))));
  groups(v);
  cost(v);
  kept(v);
  sql(v);
  $("again").hidden = !v.brief;
  $("brief").textContent = v.brief;
}

const SAID = { lost: "missing from the list", added: "new on the list", different: "listed with other values" };

function groups(v) {
  const thing = task().thing;
  const box = $("groups");
  box.replaceChildren();
  if (!v.after) return box.append(el("p", {}, "The change did not run, so there is nothing to compare."));
  if (v.lost + v.added + v.different === 0) return box.append(el("p", {}, `No ${thing} was lost, added or changed.`));
  box.append(el("p", { className: "hint" }, `No ${thing} that stayed the same has these facts. One ${thing} can have more than one.`));
  for (const g of v.groups) {
    const id = `${g.kind} ${g.fact}`;
    const has = mine().kept.some((k) => k.fact === g.fact);
    const toggle = () => { mine().intended = g.intended ? mine().intended.filter((x) => x !== id) : [...mine().intended, id]; void run(); };
    box.append(el("div", { className: `group ${g.intended ? "wanted" : ""}` },
      el("p", {}, el("b", {}, g.fact), el("br"), `${plural(g.matches, thing)} ${SAID[g.kind]}, for example ${g.example}.`),
      el("div", { className: "buttons" },
        g.kind !== "different" && !g.intended && el("button", { disabled: has, onclick: () => { mine().kept.push({ key: g.example, fact: g.fact, listed: g.kind === "lost" }); void run(); } }, has ? "Kept as a test" : "Keep as a test"),
        el("button", { onclick: toggle }, g.intended ? "Not intended after all" : "This was intended"))));
  }
  if (v.unexplained) box.append(el("p", {}, `${plural(v.unexplained, thing)} share no fact that sets them apart. Look at them one by one.`));
  if (v.examples.length) box.append(el("div", { className: "scroll" }, table(["", "Column", "Today", "With the change"], v.examples.map((e) => [e.key, e.column, e.was, e.is]))));
}

const table = (head, rows) => el("table", {}, el("thead", {}, el("tr", {}, head.map((h) => el("th", { scope: "col" }, h)))),
  el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c, i) => el(i ? "td" : "th", i ? {} : { scope: "row" }, String(c)))))));

function cost(v) {
  const b = v.before, a = v.after;
  const rows = [["Rows on the list", "rows"], ["Queries sent", "trips"], ["Queries for half the patients", "tripsOnHalf"], ["Rows fetched", "fetched"]];
  const t = table(["", "Today", "Change"], rows.map(([label, k]) => [label, n(b[k]), a ? n(a[k]) : "did not run"]));
  t.id = "cost";
  $("cost").replaceWith(t);
}

function kept(v) {
  const m = mine(), box = $("kept");
  box.replaceChildren();
  if (!m.kept.length) return box.append(el("p", { className: "hint" }, "None yet. A kept test puts one example alone in a small database and is run on each later attempt."));
  box.append(el("ul", { className: "tests" }, m.kept.map((k, i) => {
    const r = v.tests[i];
    return el("li", { className: !r ? "" : r.passed ? "ok" : "stop" },
      el("span", {}, el("b", {}, !r ? "Not run" : r.passed ? "✓ Passes" : "✕ Fails"), ` ${task().thing} ${k.key} must ${k.listed ? "" : "not "}be on the list (${k.fact}). ${r ? `It is ${r.why}.`.replace("It is It", "It") : ""}`),
      el("button", { "aria-label": `Remove the test for ${k.fact}`, onclick: () => { m.kept.splice(i, 1); void run(); } }, "Remove"));
  })));
  const out = el("div");
  box.append(el("button", { onclick: async (e) => {
    e.target.disabled = true;
    try {
      const { text } = await post("/api/tests", ask());
      const copy = el("button", { onclick: () => void toClipboard(text, copy) }, "Copy the tests");
      out.replaceChildren(el("pre", { className: "code" }, text), copy);
    } catch (x) { fail(x.message); } finally { e.target.disabled = false; }
  } }, "Show as xUnit tests"), out);
}

function sql(v) {
  const box = $("sql");
  box.replaceChildren();
  for (const [name, side] of [["In use today", v.before], ["The agent's change", v.after]]) {
    if (!side) continue;
    box.append(el("h3", {}, name));
    box.append(el("p", { className: "hint" }, "As EF Core writes it for SQL Server. No SQL Server runs here, so only the text is shown."));
    for (const q of side.sqlServer) box.append(el("pre", { className: "code" }, q));
    box.append(el("p", { className: "hint" }, "As it ran on SQLite."));
    for (const q of side.queries) box.append(el("p", {}, `Sent ${q.times === 1 ? "once" : `${n(q.times)} times`}, ${plural(q.rows, "row")} fetched. ${q.wholeTables.length ? `SQLite reads all of ${q.wholeTables.join(", ")}.` : "Each table is read through an index."}`), el("pre", { className: "code" }, q.sql));
  }
}

async function toClipboard(text, button) {
  const was = button.textContent;
  try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Select the text and copy it"; }
  setTimeout(() => { button.textContent = was; }, 1800);
}

$("next").onclick = async () => {
  const b = $("next");
  b.disabled = true;
  $("source").textContent = "Waiting for the next attempt…";
  const at = state.task;
  try {
    const body = ask();
    const a = await post("/api/next", body);
    if (at !== state.task) return;
    if (a.source === "none") { $("source").textContent = a.why; return; }
    Object.assign(mine(), { code: a.code, title: a.title });
    $("source").textContent = a.source === "model" ? "This attempt was written by a language model just now. The verdict above comes from running it." : `This attempt was prepared with the sample, not written now. ${a.why}`;
    await run();
    $("verdict").scrollIntoView({ behavior: "smooth", block: "center" });
  } catch (e) { fail(e.message); $("source").textContent = ""; } finally { b.disabled = false; }
};
$("copy").onclick = () => void toClipboard($("brief").textContent, $("copy"));
$("run").onclick = async () => { await run(); $("verdict").scrollIntoView({ behavior: "smooth", block: "center" }); };
$("today").oninput = () => { mine().today = $("today").value; save(); };
$("code").oninput = () => { mine().code = $("code").value; mine().title = ""; save(); frame(); };
$("reset").onclick = () => { state = { task: state.task, by: {} }; $("source").textContent = ""; void run(); };
for (const b of document.querySelectorAll("[data-task]")) b.onclick = () => { state.task = b.dataset.task; $("source").textContent = ""; void run(); };
void run();
