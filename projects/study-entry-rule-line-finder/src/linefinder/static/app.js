"use strict";
const $ = (s) => document.querySelector(s);
const NAMES = { fits: "Fits", not_fit: "Does not fit", nurse: "Nurse must look" };
const MARK = { met: ["✓ Met", "fits"], not_met: ["✗ Not met", "not_fit"], ask: ["? Ask", "nurse"] };
const RULES = { age: "Age", diabetes: "Type 2 diabetes", hba1c: "HbA1c (blood sugar)", ldl: "LDL cholesterol",
  egfr: "eGFR (kidneys)", bmi: "BMI (weight for height)", glp1: "No recent GLP-1 medicine", mi: "No recent heart attack" };
const UNITS = { hba1c: ["%", "mmol/mol"], ldl: ["mg/dL", "mmol/L"], egfr: ["mL/min/1.73m2"], bmi: ["kg/m2"] };
const LAB_NAMES = { hba1c: "HbA1c", ldl: "LDL cholesterol", egfr: "eGFR", bmi: "BMI" };
const DX = { t2d: "type 2 diabetes", t1d: "type 1 diabetes", prediabetes: "prediabetes" };
const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const TOUR = [
  ["Step 1 of 4. Patient 44 needs a nurse: a note says a medicine stopped \"over the summer\".", "Open patient 44"],
  ["Step 2 of 4. Under the GLP-1 rule, pick \"Stopped on\", keep the date and press Save answer. Or let the tour do it.", "Save that answer"],
  ["Step 3 of 4. Now loosen one rule: accept an HbA1c up to 180 days old, and see who moves.", "Change 90 to 180 days"],
  ["Step 4 of 4. Each person who moved is listed with the line that moved them. Reset sample data undoes it all.", "Close the tour"],
];

let study, result, answers = [], open = null, filter = "nurse", tourStep = null;

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "onclick") node.addEventListener("click", v); else node.setAttribute(k, v);
  }
  node.append(...kids.filter((k) => k !== null && k !== undefined && k !== false));
  return node;
}
const who = (id) => "Patient " + Number(id.slice(2));
const shown = (iso) => {
  const parts = iso.split("-").map(Number);
  const month = parts[1] ? MONTHS[parts[1] - 1] : "";
  return [parts[2], month, parts[0]].filter(Boolean).join(" ");
};
const inputs = () => [...document.querySelectorAll("[data-rule]")];
const rulesNow = () => Object.fromEntries(inputs().map((i) => [i.dataset.rule, i.value === "" ? null : Number(i.value)]));

function fail(message) {
  $("#error").textContent = message;
  $("#error").hidden = !message;
  if (message) $("#error").scrollIntoView({ block: "center" });
}

async function check() {
  fail("");
  let response;
  try {
    response = await fetch("/api/check", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ rules: rulesNow(), answers }) });
  } catch { fail("The server could not be reached. Try again."); return false; }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const first = Array.isArray(body.detail) ? body.detail[0] : null;
    const field = first && first.loc && first.loc[1] === "rules" && first.loc[2];
    const text = first ? first.msg.replace("Value error, ", "") : "The request was refused.";
    fail(field ? "A rule has a number outside what is allowed, or is empty. " + text : text);
    return false;
  }
  result = await response.json();
  render();
  return true;
}

function lineText(line) {
  if (line.kind === "Observation") return ["Lab result", `${LAB_NAMES[line.code]} ${line.value} ${line.unit}`];
  if (line.kind === "Condition") {
    if (line.code === "mi") {
      if (line.refuted) return ["History", "No heart attack reported"];
      return ["Diagnosis", "Heart attack" + (line.onset ? ", " + shown(line.onset) : "")];
    }
    return ["Diagnosis", DX[line.code]];
  }
  if (line.kind === "MedicationStatement") {
    const drug = line.drug === "glp1" ? "GLP-1 medicine" : line.drug;
    const said = { never: "never taken", taking: "taking", stopped: "stopped" + (line.ended ? " " + shown(line.ended) : "") };
    return ["Medicine", `${drug}: ${said[line.status]}`];
  }
  return ["Note", line.text];
}

function lineBox(line, cited) {
  const [type, text] = lineText(line);
  const body = el("span", {});
  const facts = line.kind === "Note" ? (result.facts[open] || {})[line.n] || [] : [];
  const quote = facts.length ? facts[0].quote : "";
  const at = quote ? text.indexOf(quote) : -1;
  if (at >= 0) body.append(text.slice(0, at), el("mark", {}, quote), text.slice(at + quote.length));
  else body.append(text);
  return el("div", { class: "line" + (cited ? " cited" : "") },
    el("b", {}, `Line ${line.n} · ${shown(line.date)} · ${line.nurse ? "Nurse answer" : type}: `), body);
}

const record = (id) => study.records.find((r) => r.id === id);
const verdictOf = (id) => result.results.find((r) => r.id === id);
const linesOf = (id) => record(id).lines.concat(verdictOf(id).added);
const tag = (v) => el("span", { class: "tag " + v }, NAMES[v]);
const reason = (r) => {
  const first = r.rules.find((x) => x.status === "not_met") || r.rules.find((x) => x.status === "ask");
  return first ? `${RULES[first.id]}: ${first.why}` : "All 8 rules met.";
};

function render() {
  $("#results").hidden = $("#work").hidden = false;
  $("#apply").disabled = false;
  $("#apply-why").textContent = "";
  $("#go").textContent = "Check 60 records again";
  $("#counts").replaceChildren(...Object.keys(NAMES).map((v) =>
    el("button", { "aria-pressed": String(filter === v), onclick: () => { filter = filter === v ? null : v; render(); } },
      el("b", { class: v }, String(result.results.filter((r) => r.verdict === v).length)), NAMES[v])));

  const s = result.score;
  const list = (ids) => ids.length ? ` (${ids.map(who).join(", ")})` : "";
  $("#score").replaceChildren(
    el("b", {}, `Against ${s.total} labels written before the matching code: ${s.right} right. `),
    `Wrongly let in, the worst mistake: ${s.wrongly_in.length}${list(s.wrongly_in)}. Wrongly turned away: ${s.wrongly_out.length}${list(s.wrongly_out)}. `
    + `Sent to a nurse: ${s.sent_to_nurse}, of which ${s.needless_nurse.length} did not need it. `,
    el("span", { class: "small" }, "Counted with the starting rules and no nurse answers. One author wrote records, labels and rules, so this shows the code does what was meant, not how it would do on real records."));

  renderMoves();
  const rows = result.results.filter((r) => !filter || r.verdict === filter);
  $("#list-title").textContent = `${filter ? NAMES[filter] : "Everyone"}: ${rows.length}`;
  $("#list").replaceChildren(...rows.map((r) => el("tr", { class: r.id === open ? "open" : "" },
    el("td", {}, el("button", { onclick: () => show(r.id) }, who(r.id))), el("td", {}, tag(r.verdict)), el("td", {}, reason(r)))));
  if (open) renderDetail();
  const read = { live: "A live model read them on this server.", recorded: "The answers shown are recorded ones, made while this was built.",
    recorded_after_failure: "The live model failed, so the recorded answers are shown." };
  $("#reader").textContent = read[result.notes_read_by];
}

function renderMoves() {
  const box = $("#moves");
  const changed = inputs().filter((i) => Number(i.value) !== study.rules[i.dataset.rule]);
  box.hidden = !result.moved.length && !changed.length && !answers.length;
  box.replaceChildren(el("h2", {}, `Moved since the first check: ${result.moved.length}`),
    ...(result.moved.length ? [] : [el("p", {}, "Your change moved nobody.")]),
    ...result.moved.map((m) => {
      const lines = linesOf(m.id);
      return el("div", { class: "rule" },
        el("button", { onclick: () => show(m.id) }, who(m.id)), " ", tag(m.from), " → ", tag(m.to),
        ...m.because.flatMap((rule) => [el("p", {}, `${RULES[rule.id]}: ${rule.why}`),
          ...rule.lines.map((n) => { const was = open; open = m.id; const node = lineBox(lines[n - 1], true); open = was; return node; })]));
    }));
}

function show(id) {
  open = id;
  render();
  $("#detail").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function save(answer) {
  const before = answers;
  answers = answers.filter((a) => !(a.patient === answer.patient && a.rule === answer.rule)).concat(answer);
  if (!await check()) { answers = before; return false; }
  return true;
}

function question(rule) {
  const id = open, box = el("div", { class: "ask" });
  const say = (extra) => save({ patient: id, rule, ...extra });
  const button = (go) => el("button", { onclick: go }, "Save answer");
  if (UNITS[rule]) {
    const value = el("input", { type: "number", step: "0.1", "aria-label": "New result" });
    const unit = el("select", { "aria-label": "Unit" }, ...UNITS[rule].map((u) => el("option", {}, u)));
    box.append(el("div", {}, `Nurse question: what is today's ${LAB_NAMES[rule]} result?`),
      el("div", { class: "bar" }, value, unit, button(() => {
        if (!value.value) return fail("Type the result first.");
        say({ choice: "value", value: Number(value.value), unit: unit.value });
      })));
    return box;
  }
  const options = { diabetes: [["t2d", "Type 2"], ["t1d", "Type 1"], ["prediabetes", "Prediabetes"]],
    glp1: [["stopped", "Stopped on"], ["never", "Never took one"], ["takes", "Takes one now"]],
    mi: [["none", "Never had one"], ["had", "Had one on"]] }[rule];
  const ask = { diabetes: "which type of diabetes?", glp1: "any GLP-1 medicine, and when did it stop?", mi: "any heart attack, and when?" }[rule];
  const choice = el("select", { "aria-label": "Answer" }, ...options.map(([v, t]) => el("option", { value: v }, t)));
  const when = el("input", { type: "date", max: study.screening_day, value: tourStep === 1 && id === "P-44" ? "2026-06-15" : "", "aria-label": "Date" });
  const dated = () => { when.hidden = !["stopped", "had"].includes(choice.value); };
  choice.addEventListener("change", dated);
  dated();
  box.append(el("div", {}, `Nurse question: ${ask}`), el("div", { class: "bar" }, choice, when,
    button(() => say({ choice: choice.value, date: when.hidden ? null : when.value || null }))));
  return box;
}

function renderDetail() {
  const r = verdictOf(open), rec = record(open), lines = linesOf(open);
  $("#detail").replaceChildren(
    el("h2", {}, `${who(open)} · ${rec.sex === "F" ? "woman" : "man"} · `, tag(r.verdict)),
    ...r.rules.map((rule) => {
      const [text, cls] = MARK[rule.status];
      const answered = answers.find((a) => a.patient === open && a.rule === rule.id);
      return el("div", { class: "rule" },
        el("h3", {}, el("span", { class: "tag " + cls }, text), " ", RULES[rule.id]), el("p", {}, rule.why),
        ...rule.lines.map((n) => lineBox(lines[n - 1], true)),
        rule.status === "ask" && question(rule.id),
        answered && el("div", { class: "bar" }, el("button", { onclick: () => {
          answers = answers.filter((a) => a !== answered); check(); } }, "Undo this answer")));
    }),
    el("details", {}, el("summary", {}, `The whole record: ${lines.length} lines over ${Number(lines.at(-1).date.slice(0, 4)) - Number(lines[0].date.slice(0, 4)) + 1} calendar years`),
      ...lines.map((line) => lineBox(line, false))));
}

function tour(step) {
  tourStep = step;
  $("#tour").hidden = step === null;
  if (step !== null) {
    $("#tour-text").textContent = TOUR[step][0];
    $("#tour-next").textContent = TOUR[step][1];
  }
  document.documentElement.style.scrollPaddingTop = step === null ? "" : `${$("#tour").offsetHeight + 8}px`;
}

async function tourNext() {
  if (tourStep === 0) { filter = "nurse"; tour(1); show("P-44"); $("#detail .ask").scrollIntoView({ behavior: "smooth", block: "center" }); }
  else if (tourStep === 1) { open = "P-44"; if (await save({ patient: "P-44", rule: "glp1", choice: "stopped", date: "2026-06-15" })) tour(2); }
  else if (tourStep === 2) {
    $('[data-rule="hba1c_days"]').value = 180;
    mark();
    if (await check()) { tour(3); $("#moves").scrollIntoView({ behavior: "smooth" }); }
  } else tour(null);
}

function mark() {
  for (const i of inputs()) i.classList.toggle("changed", Number(i.value) !== study.rules[i.dataset.rule]);
}

function reset() {
  for (const i of inputs()) i.value = study.rules[i.dataset.rule];
  mark();
  answers = []; result = null; open = null; filter = "nurse";
  fail("");
  tour(null);
  $("#results").hidden = $("#work").hidden = true;
  $("#apply").disabled = true;
  $("#apply-why").textContent = "Check the records first.";
  $("#go").textContent = "Check 60 records";
  $("#detail").replaceChildren(el("p", { class: "small" }, "Open a patient to see each rule and the line behind it."));
  window.scrollTo(0, 0);
}

async function start() {
  $("#go").disabled = true;
  study = await (await fetch("/api/study")).json();
  $("#go").disabled = false;
  $("#day").textContent = shown(study.screening_day);
  reset();
  for (const i of inputs()) i.addEventListener("input", mark);
  $("#go").addEventListener("click", async () => {
    const first = !result;
    if (await check() && first) { tour(0); $("#tour").scrollIntoView({ behavior: "smooth", block: "start" }); }
  });
  $("#apply").addEventListener("click", async () => {
    if (!await check()) return;
    if ($("#moves").hidden) $("#apply-why").textContent = "No number was changed. Change one above, then press again.";
    else $("#moves").scrollIntoView({ behavior: "smooth" });
  });
  $("#reset").addEventListener("click", reset);
  $("#tour-next").addEventListener("click", tourNext);
}
start().catch(() => fail("The study could not be loaded. Reload the page."));
