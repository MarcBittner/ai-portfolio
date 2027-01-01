"use strict";
const $ = (id) => document.getElementById(id);
const STEP_NAMES = { numbers: "Numbers", notes: "Notes", write: "Write", check: "Check" };
const STEP_SAYS = { numbers: "finds the figures", notes: "reads the notes", write: "writes the answer", check: "checks it" };
let options, shownResult, frame;

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

const seconds = (value) => `${value.toFixed(1)} s`;
const signed = (value) => (value > 0 ? `+${value}` : value < 0 ? `−${-value}` : "0");
const change = () => document.querySelector("input[name=change]:checked").value;

function defaults() {
  $("question").value = "q28";
  $("source").value = "ok";
  document.querySelector("input[value=side]").checked = true;
  chosen();
}

function chosen() {
  $("chosen").textContent = options.questions.find((q) => q.id === $("question").value).text;
}

async function start() {
  options = await (await fetch("/api/options")).json();
  for (const q of options.questions) $("question").append(el("option", { value: q.id }, `${q.number}. ${q.text}`));
  for (const [value, text] of Object.entries(options.changes)) {
    $("changes").append(el("label", { class: "choice" }, el("input", { type: "radio", name: "change", value }), text));
  }
  for (const [value, text] of Object.entries(options.sources)) {
    $("source").append(el("option", { value }, text));
  }
  $("limit").textContent = `${options.limit_s} seconds`;
  defaults();
}

async function measure() {
  $("go").disabled = true;
  $("error").hidden = true;
  try {
    const reply = await fetch("/api/measure", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question: $("question").value, change: change(), source: $("source").value }),
    });
    if (!reply.ok) throw new Error();
    shownResult = await reply.json();
    render(shownResult);
    return true;
  } catch {
    $("error").textContent = "The measurement did not run. Press Measure the change to try again.";
    $("error").hidden = false;
    return false;
  } finally {
    $("go").disabled = false;
  }
}

function render(r) {
  $("result").hidden = false;
  $("stale").hidden = true;
  $("verdict").className = r.verdict.release ? "release" : "";
  const decision = r.verdict.release ? "Release it" : "Do not release";
  $("decision").textContent = r.verdict.decided ? decision : "No release decision from this run";
  const read = r.verdict.release && r.worse.length ? " Read what got worse below first." : "";
  $("reason").textContent = `Because ${r.verdict.reason}.${read}`;
  const c = r.compare;
  $("difference").textContent =
    `Right answers: ${r.totals.before.right} of 40 today, ${r.totals.after.right} with the change. With 95% confidence the true change is ` +
    `between ${signed(c.low)} and ${signed(c.high)} answers: ${c.seen === "no difference can be seen" ? c.seen : `they are ${c.seen}`}.`;
  $("note").hidden = !r.note;
  if (r.note) $("note").textContent = `Release note (worded by ${r.note.by === "model" ? "a model, checked by code" : "a fixed rule, not a model"}): ${r.note.text}`;
  totals(r.totals);
  worse(r.worse);
  example(r);
}

function totals(t) {
  const rows = [
    ["First word, typical", "first_word_s", seconds], ["First word, slow", "first_word_p95_s", seconds],
    ["Answer done, typical", "end_s", seconds], ["Answer done, slow", "end_p95_s", seconds],
    ["Right answers of 40", "right", String], ["Answers with a part missing", "missing", String],
  ];
  $("totals").replaceChildren(
    el("tr", {}, el("th", {}, ""), el("th", {}, "Today"), el("th", {}, "With change")),
    ...rows.map(([name, key, show]) => el("tr", {}, el("td", {}, name), el("td", {}, show(t.before[key])), el("td", {}, show(t.after[key])))),
  );
}

function worse(list) {
  if (!list.length) {
    $("worse").replaceChildren(el("li", {}, "None. Every answer that was right today is still right."));
    return;
  }
  $("worse").replaceChildren(...list.map((item) => {
    const button = el("button", { type: "button" }, `Watch question ${item.number}`);
    button.onclick = async () => {
      $("question").value = item.id;
      chosen();
      if (await measure()) $("asked").scrollIntoView({ behavior: "smooth" });
    };
    return el("li", {}, el("div", {}, el("b", {}, `${item.number}. ${item.text}`), el("div", { class: "small" }, `With the change it ${item.why.replace(/^the notes/, "got no notes: the notes")}.`)), button);
  }));
}

function answerNodes(run, upTo) {
  const nodes = [];
  if (run.missing) nodes.push(el("span", { class: "gap" }, "Part missing: the notes to the accounts did not answer in time. "));
  let at = 0;
  for (const figure of run.checked.figures) {
    if (figure.start >= upTo) break;
    nodes.push(run.answer.slice(at, figure.start), el("mark", { class: figure.found ? "ok" : "bad" }, figure.text));
    at = figure.start + figure.text.length;
  }
  nodes.push(run.answer.slice(at, Math.max(at, upTo)));
  return nodes;
}

function side(box, title, run, scale) {
  const rows = run.steps.map((s) => {
    const bar = el("div", { class: `bar ${s.status.replace(" ", "")}` });
    bar.dataset.start = s.start;
    bar.dataset.end = s.end;
    const name = STEP_NAMES[s.step] + (s.attempt > 1 ? " again" : "");
    const time = s.status === "ok" ? seconds(s.end - s.start) : s.status;
    return el("div", { class: "row" }, el("span", {}, name), el("div", { class: "track" }, bar), el("span", {}, time));
  });
  const said = run.steps.filter((s) => s.status === "ok").map((s) => el("div", {},
    el("b", {}, `${STEP_NAMES[s.step]} (${STEP_SAYS[s.step]}), Claude ${s.model[0].toUpperCase()}${s.model.slice(1)}, ${s.tokens_in} tokens in, ${s.tokens_out} out`),
    el("div", { class: "said" }, s.text)));
  const verdict = run.checked.right ? el("span", { class: "badge" }, "Right") :
    el("span", { class: "badge bad" }, run.checked.invented.length ? "Not right: a figure is not in the filing" : "Not right: something needed is not there");
  box.replaceChildren(
    el("h3", {}, title),
    el("p", {}, `First word after ${seconds(run.first_word_s)}, done after ${seconds(run.end_s)}`),
    ...rows,
    el("p", { class: "answer" }),
    el("p", { class: "verdict" }, verdict),
    el("details", {}, el("summary", {}, "What each step said"), ...said),
  );
  paint(box, run, scale, Infinity);
}

// Draws one side as it stood `now` seconds after the question was asked.
function paint(box, run, scale, now) {
  for (const bar of box.querySelectorAll(".bar")) {
    const start = Number(bar.dataset.start);
    const end = Math.min(Number(bar.dataset.end), now);
    bar.style.left = `${(start / scale) * 100}%`;
    bar.style.width = `${(Math.max(0, end - start) / scale) * 100}%`;
    bar.hidden = now < start;
  }
  const share = (now - run.first_word_s) / Math.max(0.01, run.end_s - run.first_word_s);
  let upTo = run.answer.length;
  if (share < 1) {
    const cut = run.answer.indexOf(" ", Math.floor(Math.max(0, share) * run.answer.length));
    upTo = now < run.first_word_s ? 0 : cut < 0 ? run.answer.length : cut;
  }
  box.querySelector(".verdict").hidden = now < run.end_s;
  box.querySelector(".answer").replaceChildren(...(now < run.first_word_s ? [el("span", { class: "small" }, "waiting…")] : answerNodes(run, upTo)));
}

function example(r) {
  cancelAnimationFrame(frame);
  const asked = options.questions.find((q) => q.id === $("question").value);
  $("asked").textContent = `${asked.number}. ${asked.text} (${asked.kind})`;
  const scale = Math.max(r.example.before.end_s, r.example.after.end_s);
  side($("before"), "Today: one step after another", r.example.before, scale);
  side($("after"), `With the change: ${options.changes[change()].toLowerCase()}`, r.example.after, scale);
  const filing = options.filings[asked.company];
  $("filing").replaceChildren(
    el("tr", {}, el("th", {}, asked.company), el("th", {}, "2024"), el("th", {}, "2025")),
    ...Object.entries(filing.rows).map(([name, [a, b]]) => el("tr", {}, el("td", {}, name), el("td", {}, String(a)), el("td", {}, String(b)))),
  );
  $("notes").replaceChildren(...filing.notes.map((note) => el("li", {}, note)));
}

$("replay").onclick = () => {
  cancelAnimationFrame(frame);
  const { before, after } = shownResult.example;
  const scale = Math.max(before.end_s, after.end_s);
  const began = performance.now();
  const tick = (time) => {
    const now = Math.max(0, (time - began) / 1000);
    paint($("before"), before, scale, now);
    paint($("after"), after, scale, now);
    if (now < scale) frame = requestAnimationFrame(tick);
  };
  tick(began);
};

const TOUR = [
  { question: "q28", change: "side", source: "ok", text: "1 of 4. Steps 1 and 2 now run at the same time. Below: the first word comes sooner and no right answer is lost, so the decision is to release." },
  { question: "q39", change: "skip", source: "ok", text: "2 of 4. Now step 4, the check, is skipped. Faster still, but question 39 got worse: the answer can no longer tell which figure is 2025’s. Compare the two answers below." },
  { question: "q1", change: "side", source: "once", text: "3 of 4. The report’s notes fail to load once. See the row “Answers with a part missing”: one step after another, some questions run out of time to try again. Side by side, none do." },
  { text: "4 of 4. That is the whole check. Try any change and source yourself." },
];
let stop = -1;

async function tourTo(index) {
  const step = TOUR[index];
  $("tourNext").disabled = true;
  if (step.question) {
    $("question").value = step.question;
    document.querySelector(`input[value=${step.change}]`).checked = true;
    $("source").value = step.source;
    chosen();
    if (!(await measure())) { $("tourNext").disabled = false; return; }
  }
  stop = index;
  $("tour").hidden = false;
  $("tourText").textContent = step.text;
  $("tourNext").textContent = index === TOUR.length - 1 ? "Close" : "Next";
  $("tourNext").disabled = false;
  $("tour").scrollIntoView({ behavior: "smooth" });
}

$("tourStart").onclick = () => tourTo(0);
$("tourNext").onclick = () => {
  if (stop === TOUR.length - 1) $("tour").hidden = true;
  else tourTo(stop + 1);
};
$("reset").onclick = () => {
  cancelAnimationFrame(frame);
  defaults();
  for (const id of ["result", "tour", "stale", "error"]) $(id).hidden = true;
  window.scrollTo(0, 0);
};
$("form").onsubmit = async (event) => {
  event.preventDefault();
  if (await measure()) $("verdict").scrollIntoView({ behavior: "smooth" });
};
$("form").onchange = () => { chosen(); $("stale").hidden = $("result").hidden; };

start();
