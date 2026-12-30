const $ = (id) => document.getElementById(id);
let data, lab = "agent";
const answers = {};

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

async function post(url, body) {
  try {
    const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) return { error: typeof j.detail === "string" ? j.detail : "That input is too long or not readable." };
    return j;
  } catch {
    return { error: "No answer from the server. Try again." };
  }
}

function show(tab) {
  for (const b of document.querySelectorAll("nav button")) b.setAttribute("aria-pressed", String(b.dataset.tab === tab));
  for (const s of document.querySelectorAll("main section")) s.hidden = s.id !== tab;
  $("pick").hidden = tab === "lesson";
}

function load(next) {
  if (data.labs[lab] && $("answer").value) answers[lab] = $("answer").value;
  lab = next;
  const l = data.labs[lab];
  $("lab-pick").value = lab;
  $("lab-title").textContent = l.title;
  $("task").textContent = l.task;
  $("answer").value = answers[lab] ?? l.starter;
  $("commands").replaceChildren(...(lab === "agent" ? data.commands.map((c) => el("li", c)) : []));
  $("grade-out").replaceChildren();
  $("test-out").replaceChildren();
  $("spec").href = `/api/labs/${lab}/spec.md`;
}

async function grade() {
  const r = await post(`/api/labs/${lab}/grade`, { answer: $("answer").value });
  const out = $("grade-out");
  if (r.error) return out.replaceChildren(el("p", r.error, "verdict bad"));
  const done = r.results.filter((x) => x.passed).length;
  out.replaceChildren(el("p", `${done} of ${r.results.length} checks pass.`, r.passed ? "verdict" : "verdict bad"));
  for (const c of r.results) {
    const d = el("div", undefined, c.passed ? "res" : "res fail");
    d.append(el("strong", `${c.passed ? "Pass" : "Fail"}: ${c.title}. `), el("span", c.detail));
    out.append(d);
  }
}

async function testLab(strict) {
  const mine = $("answer").value === data.labs[lab].starter ? "" : $("answer").value;
  const r = await post(`/api/labs/${lab}/test`, { strict, answer: mine });
  const out = $("test-out");
  if (r.error) return out.replaceChildren(el("p", r.error, "verdict bad"));
  const version = strict ? "Tightened checks" : "First-draft checks";
  const summary = r.sound ? `${version}: the lab holds. Every wrong answer fails.`
    : `${version}: not ready. ${r.leaks.length} wrong answer(s) get through${r.broken.length ? " and the reference answer fails" : ""}.`;
  out.replaceChildren(el("p", summary, r.sound ? "verdict" : "verdict bad"));
  for (const row of r.rows) {
    const leak = row.should_pass === false && row.passed;
    const card = el("div", undefined, leak ? "ans wrong" : "ans");
    const note = row.should_pass === null ? "" : leak ? " (gets through)" : row.should_pass ? "" : " (caught)";
    card.append(el("strong", `${row.name}: ${row.passed ? "passes" : "fails"}${note}`));
    const marks = el("div", undefined, "marks");
    row.cells.forEach((ok, i) => marks.append(el("span", `${ok ? "✓" : "✗"} ${r.checks[i]}`, ok ? "" : "fail")));
    if (row.error) marks.append(el("span", row.error, "fail"));
    card.append(marks);
    out.append(card);
  }
}

async function review() {
  const r = await post("/api/script", { text: $("script").value });
  const out = $("review-out");
  if (r.error) return out.replaceChildren(el("p", r.error, "verdict bad"));
  out.replaceChildren(el("p", `${r.words} words, about ${r.minutes} minutes spoken.`, "verdict"));
  const list = el("ul");
  for (const s of r.sections) list.append(el("li", `${s.name}: ${s.seconds} s`));
  for (const n of r.notes) list.append(el("li", n));
  for (const s of r.long) list.append(el("li", `Long sentence, split it: ${s}`));
  out.append(list);
}

const STEPS = [
  ["lesson", "The lesson is a script you can edit. It is timed for narration.", review, "review"],
  ["lab", "Then the learner practises. The starting rules trust every kubectl get, and the checks show what that costs.", async () => { load("agent"); $("answer").value = data.labs.agent.starter; await grade(); }, "grade"],
  ["test", "Before a lab ships, test the test. The first-draft checks let a wrong answer through.", () => testLab(false), "test-draft"],
  ["test", "The tightened checks also try commands the learner never saw. Now every wrong answer fails.", () => testLab(true), "test-strict"],
  ["lab", "Try the second lab too: pick “Review what the agent wrote” above.", async () => load("manifest"), "lab-pick"],
];
let step = -1;

async function tour(i) {
  document.querySelector(".spot")?.classList.remove("spot");
  if (i >= STEPS.length || i < 0) { $("tour").hidden = true; step = -1; return; }
  step = i;
  const [tab, text, act, spot] = STEPS[i];
  show(tab);
  $("tour").hidden = false;
  $("tour-text").textContent = `Step ${i + 1} of ${STEPS.length}. ${text}`;
  $("tour-next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  await act();
  $(spot).classList.add("spot");
  $(spot).scrollIntoView({ block: "center" });
}

async function start() {
  data = await (await fetch("/api/labs")).json();
  for (const [k, l] of Object.entries(data.labs)) $("lab-pick").append(new Option(l.title, k));
  $("script").value = data.script;
  load("agent");
  for (const b of document.querySelectorAll("nav button")) b.onclick = () => show(b.dataset.tab);
  $("lab-pick").onchange = (e) => load(e.target.value);
  $("grade").onclick = grade;
  $("show").onclick = () => { $("answer").value = data.labs[lab].reference; $("grade-out").replaceChildren(); };
  $("reset").onclick = () => { $("answer").value = data.labs[lab].starter; $("grade-out").replaceChildren(); };
  $("test-draft").onclick = () => testLab(false);
  $("test-strict").onclick = () => testLab(true);
  $("review").onclick = review;
  $("tour-start").onclick = () => tour(0);
  $("tour-next").onclick = () => tour(step + 1);
  $("tour-end").onclick = () => tour(-1);
  for (const b of document.querySelectorAll("button")) b.disabled = false;
}
start();
