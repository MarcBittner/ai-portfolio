"use strict";
const $ = (id) => document.getElementById(id);
let data, current = null, checked = [], history_ = [];

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  if (!res.ok) throw new Error("The server did not accept that. Try again.");
  return res.json();
}

const fail = (box, message) => box.replaceChildren(el("p", message, "problem"));

function options(select, items) {
  select.replaceChildren(new Option("Choose one", ""), ...Object.entries(items).map(([v, t]) => new Option(t, v)));
}

function choose(id) {
  current = id;
  checked = [];
  const s = data[id];
  document.querySelectorAll("#scenarios button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === id));
  $("alert").textContent = s.page;
  $("budget").textContent = `Target ${s.slo}% success. Failing ${s.error_rate}% burns the error budget ${s.budget.burn} times too fast: a full 30-day budget lasts ${s.budget.hours_to_empty} hours.`;
  $("checks").replaceChildren(...s.checks.map((c) => {
    const b = el("button", `${c.label} (${c.minutes} min)`);
    b.type = "button";
    b.dataset.id = c.id;
    b.setAttribute("aria-pressed", "false");
    b.onclick = () => look(c.id);
    return b;
  }));
  $("seen").replaceChildren();
  options($("cause"), s.causes);
  options($("action"), s.actions);
  $("known").value = $("change").value = "";
  $("feedback").replaceChildren();
}

function look(id) {
  if (checked.includes(id)) return;
  checked.push(id);
  const c = data[current].checks.find((x) => x.id === id);
  document.querySelector(`#checks button[data-id="${id}"]`).setAttribute("aria-pressed", "true");
  const card = el("div", undefined, "card");
  card.append(el("h3", `${checked.length}. ${c.label}`), el("p", c.shows));
  $("seen").append(card);
}

async function send() {
  const box = $("feedback");
  if (!current) return fail(box, "Pick an incident first.");
  if (!$("cause").value || !$("action").value) return fail(box, "Choose a cause and a first action.");
  let r;
  try { r = await api("/api/review", { scenario: current, checked, cause: $("cause").value, action: $("action").value, known: $("known").value, change: $("change").value }); } catch (e) { return fail(box, e.message); }
  history_.push({ scenario: current, missed: r.marks.filter((m) => !m.good).map((m) => m.habit) });
  history_ = history_.slice(-30);
  const card = el("div", undefined, "card");
  card.append(el("p", `${r.score} of ${r.of} habits shown`, "score"), el("p", `Time spent looking: ${r.minutes} minutes.`, "clocks"));
  r.marks.forEach((m) => {
    card.append(el("h3", (m.good ? "✓ " : "✗ ") + m.title, m.good ? "ok" : "problem"), el("p", m.note));
  });
  card.append(el("h3", "Practise next"), el("p", r.next_drill), el("h3", "How a team would prevent it"), el("p", r.prevention));
  box.replaceChildren(card);
  $("plan").replaceChildren();
}

async function notes() {
  const box = $("plan");
  if (!history_.length) return fail(box, "Finish a drill first, then ask for notes.");
  try {
    const r = await api("/api/plan", { attempts: history_ });
    box.replaceChildren(el("pre", r.text));
  } catch (e) { fail(box, e.message); }
}

function reset() {
  current = null;
  checked = [];
  history_ = [];
  document.querySelectorAll("#scenarios button").forEach((b) => b.setAttribute("aria-pressed", "false"));
  $("alert").textContent = "Pick an incident to start.";
  $("budget").textContent = "";
  ["checks", "seen", "feedback", "plan"].forEach((id) => $(id).replaceChildren());
  options($("cause"), {});
  options($("action"), {});
  $("known").value = $("change").value = "";
  showStep(-1);
}

function tourFill() {
  if (current !== "checkout") { choose("checkout"); look("cpu"); look("database"); }
  $("cause").value = "pool";
  $("action").value = "scale";
  $("known").value = "The connection pool was full.";
  $("change").value = "Be more careful.";
}

const STEPS = [
  ["pick", "A learner is paged. The alert and the error budget say how urgent it is.", () => choose("checkout")],
  ["look", "They check server CPU first, then the database. Each result appears here.", () => { look("cpu"); look("database"); }],
  ["decide", "They pick the right cause but choose to add servers, and write a vague prevention line.", tourFill],
  ["feedback", "The coach marks each habit and says why, then names one thing to practise.", send],
  ["notes", "Across drills, the notes give a coach the agenda for the next session. Now try an incident yourself.", notes],
];
let step = -1;

async function showStep(n) {
  document.querySelectorAll(".spot").forEach((x) => x.classList.remove("spot"));
  step = n;
  const open = n >= 0 && n < STEPS.length;
  $("tour").hidden = !open;
  document.body.classList.toggle("touring", open);
  if (!open) return;
  const [id, text, act] = STEPS[n];
  $("tour-text").textContent = `${n + 1} of ${STEPS.length}. ${text}`;
  $("tour-next").textContent = n === STEPS.length - 1 ? "Done" : "Next";
  $("tour-next").disabled = true;
  if (act) await act();
  $("tour-next").disabled = false;
  $(id).classList.add("spot");
  $(id).scrollIntoView({ block: "start" });
}

async function init() {
  try { data = await api("/api/start"); } catch (e) { return fail($("feedback"), e.message); }
  $("scenarios").replaceChildren(...Object.entries(data).map(([id, s]) => {
    const b = el("button", s.title);
    b.type = "button";
    b.dataset.id = id;
    b.onclick = () => choose(id);
    return b;
  }));
  reset();
  $("send").onclick = send;
  $("make").onclick = notes;
  $("reset").onclick = reset;
  $("tour-start").onclick = () => showStep(0);
  $("tour-next").onclick = () => showStep(step + 1);
  $("tour-close").onclick = () => showStep(-1);
}
init();
