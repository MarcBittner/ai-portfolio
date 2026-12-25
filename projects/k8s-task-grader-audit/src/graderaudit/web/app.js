const KEY = "k8s-task-grader-audit-1";
const FIELDS = ["title", "text", "grader", "goals", "start", "reference"];
const WHERE = { start: "Start state", reference: "Reference solution", grader: "Grader", goals: "Goals", text: "Task text", yours: "Your solution", page: "This page" };
const LIMIT = 30000;

const $ = (id) => document.getElementById(id);
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k in node) node[k] = v;
    else node.setAttribute(k, v);
  }
  node.append(...kids.flat().filter((x) => x !== null && x !== ""));
  return node;
}

let samples = [];
let first = null;
let state = null; // { id, task, history }
let result = null;
let open = -1;
let busy = false;
let drawn = {}; // what draw() last put into the fields: typing that was not handed in stays when the page is drawn again

/* The checker runs in a worker, so a hard task cannot freeze the page and can be stopped. */
let worker = null, waiting = new Map(), number = 0, loaded = false;
function startWorker() {
  loaded = false;
  worker = new Worker("worker.js");
  worker.onmessage = ({ data }) => {
    if (data.ready) { loaded = true; return; }
    if (data.failed) { stopAll(`The checker did not load (${data.failed}). Reload the page to try again.`); return; }
    waiting.get(data.id)?.resolve(data.result);
    waiting.delete(data.id);
  };
  worker.onerror = () => stopAll("The checker stopped. Reload the page to try again.");
}
function stopAll(message) {
  worker?.terminate();
  worker = null;
  for (const w of waiting.values()) w.reject(new Error(message));
  waiting = new Map();
}
function audit(task) {
  if (!worker) startWorker();
  const id = ++number;
  return new Promise((resolve, reject) => {
    let left = LIMIT;
    const tick = setInterval(() => {
      if (!waiting.has(id)) { clearInterval(tick); return; }
      if (loaded) left -= 500;
      if (left <= 0) stopAll("This task took longer than 30 seconds and was stopped. Try a smaller one.");
    }, 500);
    waiting.set(id, { resolve, reject });
    worker.postMessage({ id, task });
  });
}

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* the page works without it */ }
}
function restore() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    if (s && s.task && FIELDS.every((f) => typeof s.task[f] === "string") && Array.isArray(s.history)) return s;
  } catch { /* start from the sample */ }
  return null;
}
const fresh = (i) => ({ id: samples[i].id, task: { ...samples[i], yours: "" }, history: [] });

function say(message) {
  $("error").hidden = !message;
  $("error").textContent = message;
  if (message) $("error").scrollIntoView({ block: "nearest" });
}

/** Audits first; the page changes only when the task could be read. */
async function move(next, anew) {
  if (busy) return false;
  busy = true;
  document.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  if (!loaded) $("copied").textContent = "Loading the checker, about 5 MB. This happens once.";
  try {
    const answer = await audit(next.task);
    if (answer.problem) { say(`${WHERE[answer.problem.where] || "Task"}: ${answer.problem.message}`); return false; }
    if (anew) drawn = {}; // a sample starts with its own texts in the boxes
    state = next;
    result = answer;
    open = -1;
    say("");
    save();
    return true;
  } catch (e) { say(e.message); return false; }
  finally {
    busy = false;
    $("copied").textContent = "";
    document.querySelectorAll("button").forEach((b) => { b.disabled = false; });
    draw();
  }
}

/** Lines that differ between the reference and a solution, by longest common subsequence. */
function diff(a, b) {
  const x = a.trimEnd().split("\n"), y = b.trimEnd().split("\n");
  if (x.length * y.length > 400000) return y.map((t) => [" ", t]);
  const len = Array.from({ length: x.length + 1 }, () => new Uint16Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--) len[i][j] = x[i] === y[j] ? len[i + 1][j + 1] + 1 : Math.max(len[i + 1][j], len[i][j + 1]);
  const out = [];
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) { out.push([" ", x[i++]]); j++; }
    else if (j >= y.length || (i < x.length && len[i + 1][j] >= len[i][j + 1])) out.push(["-", x[i++]]);
    else out.push(["+", y[j++]]);
  }
  return out;
}
const marked = (lines, wrap) => el("pre", { className: wrap ? "wrap" : "", tabIndex: 0 }, lines.map(([m, t]) => el("span", { className: m === "+" ? "plus" : m === "-" ? "minus" : "" }, `${m} ${t}`)));

function drawTasks() {
  const known = samples.some((s) => s.id === state.id);
  $("tasks").replaceChildren(...samples.map((s, i) => el("button", { "aria-pressed": String(s.id === state.id), onclick: () => move(fresh(i), true) }, s.title)),
    el("button", { "aria-pressed": String(!known), onclick: () => { $("edit").open = true; $("edit").scrollIntoView({ behavior: "smooth" }); $("f-title").focus({ preventScroll: true }); } }, "Your own task"));
}

function drawVerdict() {
  const n = result.findings.length, s = result.solutions;
  const right = s.filter((x) => x.right), wrong = s.filter((x) => !x.right);
  const mistakes = s.filter((x) => x.right !== x.accepted).length;
  $("verdict").className = n ? "" : "ok";
  $("verdict").replaceChildren(
    el("p", { className: `big ${n ? "bad" : "good"}` }, n ? `Send it back: ${plural(n, "point")} to correct` : "Ready to use"),
    el("p", {}, `${plural(s.length, "solution")} handed in, ${right.length} right and ${wrong.length} wrong. The grader accepts ${right.filter((x) => x.accepted).length} of the right ones and ${wrong.filter((x) => x.accepted).length} of the wrong ones${mistakes ? "." : ", as it should."}`),
    result.untested.length ? el("p", {}, `Not shown: no solution made here breaks the goal "${result.untested.join('", "')}", so this page cannot say whether the grader tests it.`) : "",
    result.notes.length ? el("p", { className: "bad" }, `This verdict is not complete. The page ignores: ${result.notes.join(", ")}.`) : "",
    el("blockquote", {}, el("b", {}, state.task.title), el("br"), ...withCode(state.task.text)));
}

// Words between backticks are shown as code. They stay text, never HTML.
function withCode(text) {
  return text.split(/`([^`\n]+)`/).map((part, i) => i % 2 ? el("code", {}, part) : part);
}

function look(i) {
  open = i;
  draw();
  document.querySelector(".solution.open")?.scrollIntoView({ block: "start", behavior: "smooth" });
}

function drawFindings() {
  const isLead = (i) => i === result.findings.findIndex((f) => f.fix);
  $("findings").replaceChildren(...(result.findings.length ? result.findings.map((f, i) => el("div", { className: "finding" },
    el("h3", {}, `${i + 1}. ${f.title}`), el("p", {}, f.detail),
    f.solutions?.length ? el("div", { className: "examples" }, f.solutions.slice(0, 4).map((n) => el("button", { onclick: () => look(n) }, `See: ${result.solutions[n].name}`))) : "",
    f.fix ? [el("p", { className: "small" }, `${f.fix.label}:`), marked(f.fix.change.split("\n").map((l) => [l[0], l.slice(2)]), true),
      el("button", { className: isLead(i) ? "primary" : "", onclick: () => use(f.fix) }, "Use this change")]
      : el("p", { className: "small" }, "The page has no tested change for this. The author has to decide."),
  )) : [el("p", {}, "Nothing. The grader was right about each solution below two minutes after the change, and it accepts the right ones at once too. That is no proof for solutions nobody tried.")]));
  $("back").hidden = !state.history.length;
}
const showVerdict = () => $("verdict").scrollIntoView({ behavior: "smooth" });
async function use(fix) {
  const { yours, ...before } = state.task;
  if (await move({ ...state, task: { ...state.task, [fix.field]: fix.value }, history: [...state.history, before] })) showVerdict();
}

function drawTried() {
  const s = result.solutions;
  const order = s.map((_, i) => i).sort((a, b) => (s[b].kind === "yours") - (s[a].kind === "yours") || (s[b].right !== s[b].accepted) - (s[a].right !== s[a].accepted) || a - b);
  $("tried").replaceChildren(el("div", { className: "heads", "aria-hidden": "true" }, el("span", {}, "Solution"), el("span", {}, "What it does"), el("span", {}, "Grader")),
    ...order.map((i) => {
      const x = s[i], bad = x.right !== x.accepted;
      const node = el("div", { className: `solution${bad ? " wrong" : ""}${open === i ? " open" : ""}` },
        el("button", { "aria-expanded": String(open === i), onclick: () => { open = open === i ? -1 : i; draw(); } }, el("span", {}, x.name),
          el("span", { className: `tag ${x.right ? "yes" : "no"}` }, x.right ? "meets the goals" : "misses a goal"),
          el("span", { className: `tag grader ${x.accepted ? "yes" : "no"}` }, x.accepted ? "accepts it" : "rejects it")));
      if (open === i) node.append(detail(x));
      return node;
    }));
  $("yours-error").textContent = result.yoursProblem;
  $("yours").placeholder = s[1].yaml;
}

function detail(x) {
  const reference = result.solutions[1].yaml;
  return el("div", { className: "body" }, x.why ? el("p", {}, x.why) : "",
    x.refused?.length ? el("p", { className: "bad" }, `The API server refuses: ${x.refused.join("; ")}`) : "",
    el("h3", {}, "What it does"),
    el("ul", {}, x.goals.map((g) => el("li", { className: g.met ? "" : "bad" }, `${g.met ? "Yes" : "No"}: ${g.name}. `, el("span", { className: "small" }, g.why)))),
    el("h3", {}, "What the grader says"),
    el("ul", {}, x.checks.map((c) => el("li", { className: c.pass ? "" : "bad" }, `${c.pass ? "Pass" : "Fail"}: ${c.name}. `, el("span", { className: "small" }, "Wants ", el("code", {}, c.wanted), ", gets ", el("code", {}, c.got))))),
    x.kind === "start" ? "" : [el("h3", {}, x.kind === "reference" ? "The manifest" : "The manifest, compared with the reference"),
      marked(x.kind === "reference" ? x.yaml.trimEnd().split("\n").map((t) => [" ", t]) : diff(reference, x.yaml))]);
}

function draw() {
  if (!result) return;
  drawTasks(); drawVerdict(); drawFindings(); drawTried();
  const other = drawn.id !== state.id;
  for (const f of [...FIELDS, "yours"]) {
    const value = state.task[f] || "", box = $(f === "yours" ? f : `f-${f}`);
    if (other || drawn[f] !== value) box.value = value;
    drawn[f] = value;
  }
  drawn.id = state.id;
}

$("back").addEventListener("click", async () => {
  const history = [...state.history];
  if (await move({ ...state, task: { ...history.pop(), yours: state.task.yours }, history })) showVerdict();
});
$("again").addEventListener("click", async () => {
  const task = { id: "own", yours: "" };
  for (const f of FIELDS) task[f] = $(`f-${f}`).value;
  const same = samples.find((s) => FIELDS.slice(3).every((f) => s[f] === task[f]));
  if (await move({ id: same ? same.id : "own", task, history: same ? state.history : [] })) showVerdict();
});
$("hand-in").addEventListener("click", async () => {
  const yours = $("yours").value;
  if (!yours.trim()) { $("yours-error").textContent = "The box is empty. Paste one or more manifests."; return; }
  if (await move({ ...state, task: { ...state.task, yours } }) && !result.yoursProblem) look(result.solutions.findIndex((s) => s.kind === "yours"));
});
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(result.feedback);
    $("copied").textContent = "The feedback is copied.";
  } catch {
    $("copied").replaceChildren("Your browser does not allow copying. Select the text:", el("pre", { className: "wrap" }, result.feedback));
  }
});
$("reset").addEventListener("click", async () => {
  if (await move(fresh(0), true)) { $("edit").open = false; $("yours-box").open = false; scrollTo({ top: 0, behavior: "smooth" }); }
});

async function json(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(path);
  return r.json();
}
try {
  startWorker();
  json("cluster-check.json").then((c) => {
    const same = c.verdicts - c.differences.length;
    $("cluster").textContent = `Compared with a real cluster on ${c.date}: ${plural(c.solutions, "solution")}, among them all that the three sample tasks start with, were applied to Kubernetes ${c.version} and graded there with the same commands. ${same} of ${c.verdicts} verdicts were the same.`;
  }).catch(() => { $("cluster").textContent = "The record of the comparison with a real cluster could not be loaded."; });
  ({ samples, first } = await json("first.json"));
  state = fresh(0);
  result = first;
  draw();
  const kept = restore();
  if (kept) await move(kept);
} catch {
  say("The page could not load its samples. Reload the page to try again.");
}
