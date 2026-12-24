"use strict";
const KEY = "agent-branch-merge-check";
const $ = id => document.getElementById(id);
let sample = null, state = null, report = null, busy = false, retry = null;

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k.includes("-")) node.setAttribute(k, v);
    else node[k] = v;
  }
  node.append(...kids.flat().filter(x => x !== null && x !== undefined && x !== false));
  return node;
}
const button = (text, click, props = {}) => el("button", { type: "button", onclick: click, disabled: busy, ...props }, text);
const names = list => list.length < 2 ? list.join("") : list.slice(0, -1).join(", ") + " and " + list.at(-1);
const count = (n, one, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: the page works without it */ }
}
function saved() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    return s?.request && typeof s.request.base === "string" && Array.isArray(s.request.branches) ? s : null;
  } catch { return null; }
}

async function call(path, body) {
  const reply = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const json = await reply.json().catch(() => null);
  if (reply.status === 422 || reply.status === 413 || reply.status === 400) throw Object.assign(new Error(json?.message ?? "The input was refused."), { problem: json ?? {} });
  if (!reply.ok || !json) throw new Error("no answer");
  return json;
}

/** Runs one request at a time. The screen keeps the last checked state until the new answer is in. */
async function work(says, job) {
  if (busy) return;
  busy = true; retry = null;
  $("problem").hidden = true;
  $("status").textContent = says;
  document.querySelectorAll("button").forEach(b => { b.disabled = true; });
  $("report").classList.add("stale");
  let done = "";
  try { done = await job() ?? ""; }
  catch (e) {
    if (e.problem) problem(e.problem);
    else {
      retry = () => work(says, job);
      $("problem").replaceChildren(el("h2", {}, "The check did not answer."),
        el("p", {}, "Your files and choices are still here. What you see below is the last finished check."), el("button", { type: "button", onclick: retry }, "Try again"));
      $("problem").hidden = false;
    }
  }
  busy = false;
  $("status").textContent = done;
  $("report").classList.remove("stale");
  document.querySelectorAll("button").forEach(b => { b.disabled = false; });
  draw();
}

function problem(p) {
  $("problem").replaceChildren(el("h2", {}, p.where ? `${p.where}, line ${p.line}` : "This cannot be checked"), el("p", {}, p.message ?? "The input was refused."));
  $("problem").hidden = false;
  $("problem").scrollIntoView({ block: "center" });
}

async function check(next, note) {
  const answer = await call("/api/check", next.request);
  state = next; report = answer; save();
  return note;
}
const change = (fields, note, more = {}) => check({ ...state, repair: null, ...more, request: { ...state.request, ...fields } }, note);

function draw() {
  const box = $("report");
  if (!report) { box.replaceChildren(); return; }
  box.replaceChildren(verdict(), branches(), ...(report.verdict === "conflict" ? [conflicts()] : [findings()]), repair(), pairs(), ...(report.pinnedTests ? [pinned()] : []));
  // Bring the deciding or repaired line into view inside the code box, without moving the page.
  const line = box.querySelector("#repair .hit, #repair .del, #repair .add"), pre = line?.closest("pre");
  if (pre) pre.scrollTop = line.getBoundingClientRect().top - pre.getBoundingClientRect().top - 120;
}

function verdict() {
  const all = state.request.branches.map(b => b.name), r = report;
  const passed = r.tests.filter(t => t.alone && t.merged).length;
  const open = r.findings.filter(f => f.open);
  const wrong = open.filter(f => f.kind === "surprise").reduce((n, f) => n + f.count, 0);
  const clash = open.filter(f => f.kind === "clash" && !f.choice).reduce((n, f) => n + f.count, 0);
  const against = open.filter(f => f.kind === "clash" && f.choice).reduce((n, f) => n + f.count, 0);
  const rest = all.filter(n => !r.mergeNow.includes(n));
  const tried = `${count(r.cases, "case")}${r.sampled ? ", a sample of all combinations," : ""}`;
  if (r.verdict === "ready") return el("section", { class: "verdict ready" },
    el("h2", {}, all.length === 2 ? "Both branches can go in together." : "All three branches can go in together."),
    el("ul", {}, el("li", {}, r.tests.length ? `${passed} of ${r.tests.length} tests pass after the merge.` : "The branches bring no tests of their own."),
      el("li", {}, `${r.sampled ? "A sample of" : "All"} ${count(r.cases, "tried case")} ${r.cases === 1 ? "gives" : "give"} the decision that a ticket or you asked for.`),
      state.request.merged && el("li", {}, "This is the repaired file, not the plain merge. Commit the repair together with the tests below.")));
  if (r.verdict === "conflict") return el("section", { class: "verdict conflict" }, el("h2", {}, "The branches change the same lines."),
    el("p", {}, "This is a normal text conflict. Settle it in the merged file below. Then the decisions can be compared."));
  return el("section", { class: "verdict" },
    el("h2", {}, r.tests.some(t => !t.alone || !t.merged) ? `Do not merge all ${all.length === 2 ? "of this" : "three"} yet.` : `Every test is green. Do not merge ${all.length === 2 ? "both" : "all three"} yet.`),
    el("ul", {},
      el("li", {}, `${passed} of ${r.tests.length} tests pass alone and after the merge. ${state.request.merged ? "This is your repaired file." : "The merge has no text conflict."}`),
      wrong > 0 && el("li", {}, el("b", {}, `${wrong.toLocaleString("en-US")} of ${count(r.cases, "tried case")} ${wrong === 1 ? "gets" : "get"} a decision that no ticket asked for.`)),
      clash > 0 && el("li", {}, el("b", {}, `In ${count(clash, "case")} two tickets want different decisions.`), " You have to choose."),
      against > 0 && el("li", {}, el("b", {}, `${count(against, "case")} ${against === 1 ? "goes" : "go"} against your own choice.`)),
      r.mergeNow.length > 0 && rest.length > 0 && el("li", {}, `These can go in now: ${names(r.mergeNow)}. Hold back: ${names(rest)}.`)),
    el("p", { class: "soft" }, `Tried: ${tried} of ${r.entry}, from the limits in the code and the values next to them.`),
    open.length > 0 && button(clash ? "Go to the choice you have to make" : "Go to the first open case", () => {
      const at = document.querySelector(clash ? "[data-ask]" : "[data-open]") ?? document.querySelector(".finding");
      at.scrollIntoView({ block: "start", behavior: "smooth" }); at.focus({ preventScroll: true });
    }, { class: "main" }));
}

function findings() {
  const box = el("section", {}, el("h2", {}, "Decisions the merge changed"),
    el("p", { class: "soft" }, "The rule: if one branch changes a decision, the merged file must give that branch's decision. If no branch changes it, it stays as it was."));
  if (!report.findings.length) box.append(el("p", {}, report.tests.some(t => !t.merged || !t.alone) ? "No case breaks the rule, but a test fails. See the branches below." : "None. Each branch keeps its meaning after the merge."));
  for (const f of report.findings) box.append(finding(f));
  return box;
}

function finding(f) {
  const movers = Object.entries(f.branches).filter(([, out]) => out !== f.base);
  const wanted = [...new Set(movers.map(([, out]) => out))];
  const right = f.choice ?? f.expected;
  const options = [...new Set([...(f.expected ? [f.expected] : wanted), ...(f.plain ? [f.plain] : []), ...(f.choice ? [f.choice] : [])])];
  const why = f.kind === "clash" ? movers.map(([name, out]) => `${name} asks for ${out}.`).join(" ") + (f.choice ? ` You chose ${f.choice}.` : " The code cannot know which one is right.")
    : movers.length ? `Only ${names(movers.map(m => m[0]))} ${movers.length === 1 ? "changes" : "change"} this case, to ${f.expected}.`
      : `No branch changes this case. It was ${f.base}.`;
  const tag = !f.open ? ["good", "Settled"] : f.kind === "clash" && !f.choice ? ["ask", "Two tickets disagree"] : ["bad", f.kind === "clash" ? "Against your choice" : "Nobody asked for this"];
  const props = { class: "finding", tabIndex: -1, "data-key": f.key };
  if (f.open) props["data-open"] = "1";
  if (f.open && !right) props["data-ask"] = "1";
  return el("div", props,
    el("h3", {}, el("span", { class: `tag ${tag[0]}` }, tag[1]), count(f.count, "case") + ", for example"),
    el("div", { class: "case" }, Object.entries(f.example).map(([k, v]) => `${k} ${v}`).join(", ")),
    el("ul", { class: "answers" },
      el("li", {}, el("span", {}, "before"), f.base),
      Object.entries(f.branches).map(([name, out]) => el("li", {}, el("span", {}, `${name} alone`), out)),
      el("li", {}, el("span", {}, "merged"), el("b", { class: f.open ? "bad" : "good" }, f.merged))),
    el("p", {}, why, f.open && right ? ` The merged file must give ${right}.` : "", f.line ? ` Line ${f.line} of the merged file decides it.` : ""),
    el("div", { class: "row" }, options.map(o => button(`${o} is right`, () => choose(f, o), { "aria-pressed": String(right === o) }))));
}

function choose(f, outcome) {
  const choices = { ...state.request.choices };
  if (outcome === f.expected) delete choices[f.key]; else choices[f.key] = outcome;
  // A repair written for the old choice no longer applies. The reader's own edit is kept.
  const dropped = state.repair ? { merged: null } : {};
  return work("Checking your choice…", () => change({ choices, ...dropped }, `You chose ${outcome}.`, state.repair ? {} : { repair: null }));
}

function conflicts() {
  return el("section", {}, el("h2", {}, "Text conflicts"), report.conflicts.map(c => el("div", { class: "finding" },
    el("h3", {}, `From line ${c.baseLine} of the file before the branches`), code([...lines(c.ours).map(t => ["", t]), ["", "======= or"], ...lines(c.theirs).map(t => ["", t])], false))));
}

const lines = text => { const l = (text ?? "").split("\n"); if (l.at(-1) === "") l.pop(); return l; };

function code(rows, numbered = true) {
  let n = 0;
  return el("pre", { tabIndex: 0 }, el("code", {}, rows.map(([mark, text]) =>
    el("span", { class: `l ${mark}` }, numbered && el("span", { class: "n" }, mark === "del" ? "-" : String(++n)), text || " "))));
}

/** Lines of b, with those that a lacks marked, and the lines of a that are gone. */
function diff(a, b) {
  const t = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) t[i][j] = a[i] === b[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
  const out = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { out.push(["", b[j]]); i++; j++; }
    else if (i < a.length && (j === b.length || t[i + 1][j] >= t[i][j + 1])) out.push(["del", a[i++]]);
    else out.push(["add", b[j++]]);
  }
  return out;
}

function repair() {
  const r = report, hits = new Set(r.findings.filter(f => f.open).map(f => f.line));
  const box = el("section", { id: "repair" }, el("h2", {}, state.request.merged ? "The repaired file" : "The merged file"));
  if (state.repair) box.append(el("p", {}, el("b", {}, state.repair.fromModel ? "Repair from the language model. " : "Repair without a language model. "), state.repair.source));
  else if (state.request.merged) box.append(el("p", {}, "This is your own edit of the merged file."));
  if (r.verdict === "hold") box.append(el("p", { class: "soft" }, "A repair is shown only after the same check has passed on it. Marked lines decide the open cases."));
  const view = el("div", {}, code(state.request.merged && state.before ? diff(lines(state.before), lines(r.mergedText))
    : lines(r.mergedText).map((t, k) => [hits.has(k + 1) ? "hit" : "", t])));
  const actions = el("div", { class: "row" },
    r.verdict === "hold" && button("Ask for a repair", askRepair, { class: "main" }),
    button("Edit the merged file", () => edit(view, actions)),
    r.verdict === "hold" && button("Copy instructions for your agent", copyInstructions),
    state.request.merged && button("Go back to the plain merge", () => work("Checking the plain merge…", () => change({ merged: null }, "This is the plain merge again."))));
  box.append(actions, view);
  return box;
}

function edit(view, actions) {
  const area = el("textarea", { rows: 24, value: report.mergedText, spellcheck: false, "aria-label": "Merged file" });
  view.replaceChildren(area);
  actions.replaceChildren(
    button("Check my edit", () => work("Building, testing and comparing your edit…", () =>
      change({ merged: area.value }, "Your edit was checked.", { before: state.before ?? report.mergedText })), { class: "main" }),
    button("Close the editor", draw));
  area.focus({ preventScroll: true });
}

function askRepair() {
  return work("Asking for a repair and checking it…", async () => {
    const plain = { ...state.request, merged: null }, before = state.before ?? report.mergedText;
    const answer = await call("/api/repair", plain);
    if (!answer.code) return answer.source;
    await check({ ...state, request: { ...plain, merged: answer.code }, before, repair: { source: answer.source, fromModel: answer.fromModel } });
    setTimeout(() => $("report").scrollIntoView({ block: "start", behavior: "smooth" }));
    return "The repair passed the check.";
  });
}

const copyInstructions = () => work("Writing the instructions…", async () => copy((await call("/api/instructions", state.request)).text, "The instructions are copied."));

async function copy(text, says) {
  try { await navigator.clipboard.writeText(text); return says; }
  catch {
    const area = el("textarea", { rows: 10, value: text, readOnly: true, "aria-label": "Text to copy" });
    $("problem").replaceChildren(el("h2", {}, "The browser did not allow copying."), el("p", {}, "Select the text here."), area);
    $("problem").hidden = false; area.select();
    return "";
  }
}

function branches() {
  return el("section", {}, el("h2", {}, "What each agent was asked and what it did"), el("div", { class: "table" }, el("table", {},
    el("thead", {}, el("tr", {}, ["Branch", "Ticket", "Its tests alone", "After the merge", "Decisions it changes"].map(h => el("th", { scope: "col" }, h)))),
    el("tbody", {}, state.request.branches.map(b => {
      const mine = report.tests.filter(t => t.branch === b.name), ok = k => mine.filter(t => t[k]).length;
      const cell = k => mine.length ? el("span", { class: ok(k) === mine.length ? "good" : "bad" }, `${ok(k)} of ${mine.length} pass`) : "no tests";
      const failed = mine.find(t => !t.alone || !t.merged);
      return el("tr", {}, el("td", { class: "name" }, b.name), el("td", { class: "wide" }, b.ticket || "none given"), el("td", {}, cell("alone")),
        el("td", {}, report.verdict === "conflict" ? "not run" : cell("merged"), failed && report.verdict !== "conflict" && el("div", { class: "bad" }, `${failed.name}: ${failed.message}`)),
        el("td", { class: "wide" }, report.changes.filter(c => c.branch === b.name).map(c => el("div", {}, `${c.from} to ${c.to}, ${count(c.count, "case")}`)), !report.changes.some(c => c.branch === b.name) && "none in the tried cases"));
    })))));
}

const PAIR = { clean: "can go in together", text: "change the same lines", build: "do not build together", tests: "a test fails", clash: "ask for different decisions", surprise: "give decisions nobody asked for" };

function pairs() {
  return el("section", {}, el("h2", {}, "Which branches fit together"), el("p", { class: "soft" }, "Each pair merged on its own, without a repair or a choice of yours."),
    el("div", { class: "table" }, el("table", {}, el("tbody", {}, report.pairs.map(p => el("tr", {}, el("td", {}, `${p.a} with ${p.b}`),
      el("td", { class: p.status === "clean" ? "good" : "bad" }, `${PAIR[p.status]}${p.count ? `, ${count(p.count, "case")}` : ""}`)))))));
}

function pinned() {
  return el("section", {}, el("h2", {}, "Tests that keep the answer"),
    el("p", {}, "One xUnit test for each case above that has an answer. Add them to the merge. A later change that undoes an answer then turns a test red."),
    el("div", { class: "row" }, button("Copy the tests", () => work("Copying…", () => copy(report.pinnedTests, "The tests are copied.")))), code(lines(report.pinnedTests).map(t => ["", t]), false));
}

let forms = [];
function openEditor(list = state.request.branches, base = state.request.base) {
  $("editor").hidden = false; $("base").value = base;
  forms = list.map(b => ({ ...b }));
  drawForms();
}
function drawForms() {
  const field = (f, key, label, tag, rows) => el("label", {}, label, el(tag, { value: f[key] ?? "", spellcheck: false, oninput: e => { f[key] = e.target.value; }, ...(rows ? { rows } : { maxLength: 40 }) }));
  $("forms").replaceChildren(...forms.map((f, i) => el("fieldset", {}, el("legend", {}, `Branch ${i + 1}`), field(f, "name", "Name", "input"), field(f, "ticket", "Ticket: what the agent was asked", "textarea", 2),
    field(f, "code", "The whole file on this branch", "textarea", 10), field(f, "tests", "Its xUnit tests (Fact, Assert.Equal, Assert.True, Assert.False)", "textarea", 6))));
  $("third").textContent = forms.length === 3 ? "Remove the third branch" : "Add a third branch";
}

const start = async () => {
  sample ??= await call("/api/sample");
  return check({ request: { ...sample, merged: null, choices: {} }, before: null, repair: null });
};
$("reset").onclick = () => work("Loading the sample…", async () => { await start(); $("editor").hidden = true; scrollTo(0, 0); return "The sample is back as it was."; });
$("own").onclick = () => { if (state) { openEditor(); $("editor").scrollIntoView({ block: "start" }); $("base").focus({ preventScroll: true }); } };
$("close-own").onclick = () => { $("editor").hidden = true; };
$("third").onclick = () => { if (forms.length === 3) forms.pop(); else forms.push({ name: "third-branch", ticket: "", code: $("base").value, tests: "" }); drawForms(); };
$("run-own").onclick = () => work("Merging, building and running your branches…", async () => {
  await check({ request: { base: $("base").value, branches: forms.map(f => ({ ...f, name: f.name.trim() })), merged: null, choices: {} }, before: null, repair: null });
  $("editor").hidden = true; scrollTo(0, 0);
  return "Your branches were checked.";
});

work("Merging and running the branches…", async () => {
  const old = saved();
  if (!old) return start();
  try { await check(old); }
  catch (e) { if (!e.problem) throw e; await start(); }
});
