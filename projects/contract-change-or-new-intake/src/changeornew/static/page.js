"use strict";
const $ = (id) => document.getElementById(id);
const SAME_WORK = "When we have one that still runs, for the same kind of work";
const NEVER = "Never, always a new one";

let start, view, rows, before, last, company, tourStep;

const chosen = () => document.querySelector('input[name="rule"]:checked').value;
const choose = (value) => { document.querySelector(`input[name="rule"][value="${value}"]`).checked = true; };

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function showMessage() {
  const one = start.requests.find((r) => r.id === $("case").value);
  $("message").textContent = `${one.text} (from ${one.from})`;
}

// A change of request or rule makes the shown result stale, so it goes.
function stale() {
  company = "";
  view = null;
  $("result").hidden = true;
  $("error").hidden = true;
}

function first() {
  rows = {};
  before = last = null;
  $("case").value = start.requests[0].id;
  choose(start.first_choice);
  stale();
  showMessage();
  endTour();
}

async function call(path, body) {
  $("error").hidden = true;
  try {
    const reply = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    const data = await reply.json();
    if (!reply.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That could not be read.");
    return data;
  } catch (error) {
    $("error").textContent = `${error.message} Please try again.`;
    $("error").hidden = false;
    return null;
  }
}

function payload() {
  const row = rows[$("case").value] || { status: "", workflow: "" };
  return { case: $("case").value, rule: chosen(), company, ...row, confirmed: $("confirm").checked };
}

async function read() {
  $("read").disabled = true;
  $("confirm").checked = false;
  const data = await call("/api/read", payload());
  $("read").disabled = false;
  if (!data) return;
  if (!last || last.rule !== chosen()) {
    before = last;
    last = { rule: chosen(), counts: data.counts };
  }
  view = data;
  draw();
  drawCounts(data.counts);
  $("result").hidden = false;
  toured("read");
  $("headline").scrollIntoView({ behavior: "smooth", block: "center" });
}

function draw() {
  $("headline").textContent = view.headline;
  $("lawyer").hidden = !view.lawyer.length;
  $("lawyer").textContent = view.lawyer.length ? `A lawyer must see this. Rule: ${view.lawyer.join("; ")}.` : "";
  $("stopped").hidden = !view.stopped;
  $("stopped").textContent = view.stopped;
  $("notes").replaceChildren(
    ...view.notes.map((note) => el("p", note, "fine")),
    ...view.set_aside.map((words) => el("p", `Set aside, because these words are not in the request: “${words}”`, "fine")));
  $("choose").replaceChildren(...view.companies.map((name) => {
    const button = el("button", name);
    button.onclick = () => { company = name; read(); };
    return button;
  }));
  $("form-box").hidden = !view.fields.length;
  $("fields").replaceChildren(...view.fields.map((field) => {
    const tr = el("tr", undefined, field.state);
    const source = el("td", field.source);
    if (field.words) source.append(": ", el("q", field.words));
    tr.append(el("td", field.label), el("td", field.value || "Missing"), source);
    return tr;
  }));
  $("reply-box").hidden = !view.reply;
  $("reply").textContent = view.reply;
  drawOpen();
  $("sent").hidden = !view.opened;
  if (view.opened) {
    $("sent-title").textContent = `Ironclad workflow ${view.opened}`;
    const sent = view.sent[0];
    $("sent-body").textContent = sent
      ? `${sent.method} ${sent.url}\nx-as-user-email: ${sent.headers["x-as-user-email"]}\n\n${JSON.stringify(sent.body, null, 2)}`
      : "This request was opened before. The flow found the number on its row and sent nothing.";
  }
}

function drawOpen() {
  // After opening, the button stays on so a second press shows that nothing is sent twice.
  const on = (view.can_open || Boolean(view.opened)) && $("confirm").checked;
  $("confirm").disabled = !view.can_open && !view.opened;
  $("open").disabled = !on;
  let why = view.why_not;
  if ($("confirm").checked && view.can_open) why = "";
  if (view.opened) why = "Opened. Press again and see that no second contract appears.";
  $("why").textContent = why;
}

async function openIt() {
  $("open").disabled = true;
  const again = Boolean(view.opened);
  const data = await call("/api/open", payload());
  if (!data) { drawOpen(); return; }
  view = data;
  rows[$("case").value] = data.row;
  draw();
  toured(again ? "again" : "opened");
}

const KINDS = [
  ["wrong", "Wrong thing opened"],
  ["slipped", "of these: new work put into an old agreement"],
  ["unwritten", "A fact filled that nobody wrote"],
  ["asked", "A question asked for nothing"],
  ["not_asked", "A needed question not asked"],
  ["lawyer", "Needed a lawyer and did not reach one"],
];

function drawCounts(counts) {
  $("counts").replaceChildren(...KINDS.map(([key, label]) => {
    const tr = el("tr");
    tr.append(el("td", label), ...["written_with", "kept_aside", "all"].map((part) => el("td", String(counts[part][key]))));
    return tr;
  }));
  const now = counts.all;
  if (before && before.rule !== chosen()) {
    const was = before.counts.all;
    $("change").textContent = `Before: ${was.wrong} of 96 requests opened the wrong thing. Now: ${now.wrong}. `
      + `Questions asked for nothing: ${now.asked}, before ${was.asked}. `
      + `New work put into an old agreement: ${now.slipped}, before ${was.slipped}.`;
  } else {
    $("change").textContent = `With this rule, ${now.wrong} of 96 requests open the wrong thing. Change the rule and read again to compare.`;
  }
  $("lawyer-line").textContent = now.lawyer === 0
    ? "Every request that needed a lawyer reached one: 0 missed. This must be 0 with every rule."
    : `Warning: ${now.lawyer} requests that needed a lawyer did not reach one. This must be 0.`;
}

// The tour only points; the visitor presses the real controls.
const TOUR = [
  { text: "1 of 4. Press “Read this request”. You see what to open, the filled form and the reply.", glow: "read", wait: "read" },
  { text: `2 of 4. The team changes one row. Choose “${NEVER}”, then press “Read this request”. The same request moves.`, glow: "rule", wait: "read", rule: NEVER },
  { text: `3 of 4. Choose “${SAME_WORK}” and read again. Compare the counts below.`, glow: "rule", wait: "read", rule: SAME_WORK },
  { text: "4 of 4. Choose “The same, after the colleague answered”, read it, tick the box and press “Open it in Ironclad”. Press it once more.", glow: "case", wait: "again" },
];

function showTour() {
  const step = TOUR[tourStep];
  document.querySelectorAll(".glow").forEach((n) => n.classList.remove("glow"));
  $("tour").hidden = false;
  $("tour-text").textContent = step.text;
  $(step.glow).classList.add("glow");
  $("tour-next").textContent = tourStep === TOUR.length - 1 ? "Finish" : "Next step";
}

function endTour() {
  tourStep = null;
  $("tour").hidden = true;
  document.querySelectorAll(".glow").forEach((n) => n.classList.remove("glow"));
}

function nextStep() {
  if (tourStep === TOUR.length - 1) endTour();
  else { tourStep += 1; showTour(); }
}

function toured(what) {
  if (tourStep === null) return;
  const step = TOUR[tourStep];
  if (step.wait === what && (!step.rule || step.rule === chosen())) {
    if (what === "again") { $("tour-text").textContent = "No second contract was opened. That is the tour."; $("tour-next").textContent = "Finish"; }
    else nextStep();
  }
}

async function boot() {
  start = await (await fetch("/api/start")).json();
  $("case").replaceChildren(...start.requests.map((r) => new Option(r.title, r.id)));
  $("rule").append(...start.choices.map((choice) => {
    const label = el("label", undefined, "choice");
    const input = el("input");
    Object.assign(input, { type: "radio", name: "rule", value: choice, onchange: stale });
    label.append(input, ` ${choice}`);
    return label;
  }));
  $("question").textContent = start.question;
  $("case").onchange = () => { stale(); showMessage(); };
  $("read").onclick = read;
  $("open").onclick = openIt;
  $("confirm").onchange = drawOpen;
  $("reset").onclick = first;
  $("tour-start").onclick = () => { first(); tourStep = 0; showTour(); };
  $("tour-next").onclick = nextStep;
  $("tour-end").onclick = endTour;
  first();
}

boot();
