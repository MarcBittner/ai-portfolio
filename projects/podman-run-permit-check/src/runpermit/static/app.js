"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};
let start = null;
let tour = 0;
let turn = 0;

const TOUR = [
  "Step 1 of 4. The reports team's program writes its log next to itself. Press “Check this request”.",
  "Step 2 of 4. The easy fix is to let it write there. Press “Try: let it write to /opt/report”.",
  "Step 3 of 4. Refused again: the program could now be rewritten. Press “Mend it” under “Program and system stay locked”.",
  "Step 4 of 4. Press “Mend it” under “Read-only file system”, then read the files below. That ends the tour.",
];

function showTour(step) {
  tour = step;
  $("tour").hidden = !step;
  if (step) $("tour-text").textContent = TOUR[step - 1];
}

const current = () => start.samples.find((s) => s.id === $("sample").value);
const readForm = () => Object.fromEntries(Object.keys(start.fields).map((k) => [k, $("f-" + k).value]));

function fillForm(values, mark = false) {
  for (const [key, value] of Object.entries(values)) {
    const input = $("f-" + key);
    input.closest("div").classList.toggle("changed", mark && input.value !== value);
    input.value = value;
  }
}

function clearResult() {
  turn += 1;
  $("result").replaceChildren();
  $("error").hidden = true;
  document.querySelectorAll("[aria-invalid]").forEach((n) => n.removeAttribute("aria-invalid"));
}

function pick(id) {
  $("sample").value = id;
  $("says").textContent = current().says;
  fillForm(current().form);
  clearResult();
}

function buildForm() {
  for (const [key, field] of Object.entries(start.fields)) {
    let input;
    if (key === "read_only") {
      input = el("select", {}, el("option", { value: "yes", textContent: "yes" }), el("option", { value: "no", textContent: "no" }));
    } else {
      input = el("input", { type: "text", maxLength: field.longest, autocomplete: "off", spellcheck: false });
    }
    input.id = "f-" + key;
    input.addEventListener("input", () => { input.closest("div").classList.remove("changed"); clearResult(); });
    $("form").append(el("div", {}, el("label", { htmlFor: input.id, textContent: field.label }), input));
  }
  $("form").addEventListener("submit", (e) => { e.preventDefault(); check(); });
}

function refusalCard(r, form) {
  const card = el("article", { className: "refusal" }, el("h3", { textContent: r.title }), el("p", { textContent: r.why }));
  if (r.lines.length) {
    card.append(el("div", { className: "hint", textContent: "The line that mends it:" }), el("pre", { textContent: r.lines.join("\n") }));
  }
  const buttons = el("div", { className: "buttons" });
  const mend = el("button", { textContent: "Mend it", disabled: !r.mend });
  mend.addEventListener("click", () => apply(r.mend, r.rule, false));
  buttons.append(mend);
  if (r.easy) {
    const easy = el("button", { textContent: r.easy_label });
    easy.addEventListener("click", () => apply(r.easy, r.rule, true));
    buttons.append(easy);
  }
  card.append(buttons);
  if (r.no_mend) card.append(el("p", { className: "hint", textContent: r.no_mend }));
  return card;
}

function fileCard(title, says, text) {
  return el("article", { className: "file" }, el("h3", { textContent: title }), el("p", { className: "hint", textContent: says }), el("pre", { textContent: text }));
}

function show(answer) {
  const box = $("result");
  const broken = answer.refusals.length;
  const verdict = el("div", { className: "verdict " + (answer.passed ? "passed" : "refused") });
  verdict.tabIndex = -1;
  if (answer.passed) {
    verdict.append(el("h2", { textContent: "Passed: it may run" }),
      el("p", { textContent: "All " + start.rules.length + " rules hold, and Podman, the tool that would run it, accepted the service file." }));
  } else if (answer.generator_error) {
    verdict.append(el("h2", { textContent: "Refused by Podman" }), el("p", { textContent: "Podman could not read the service file:" }),
      el("pre", { textContent: answer.generator_error }));
  } else {
    verdict.append(el("h2", { textContent: "Refused: " + broken + " of " + start.rules.length + " rules broken" }),
      el("p", { textContent: "Press “Mend it” on a rule, or change the form and check again." }));
  }
  box.replaceChildren(verdict, ...answer.refusals.map((r) => refusalCard(r, readForm())));
  if (answer.passed) {
    box.append(
      fileCard("The service file", "Called Quadlet: a short .container file that systemd, Linux's service manager, runs.", answer.file),
      fileCard("What Podman made of it", "The full systemd unit, written just now by Podman's generator. Nothing was started.", answer.unit),
      fileCard("The Ansible playbook", "Steps that the automation tool Ansible runs to put the file on a server.", answer.playbook));
  }
  verdict.scrollIntoView({ behavior: "smooth", block: "nearest" });
  verdict.focus({ preventScroll: true });
}

async function check() {
  clearResult();
  const mine = turn;
  $("check").disabled = true;
  try {
    const response = await fetch("/api/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(readForm()) });
    const answer = await response.json();
    if (mine !== turn) return;
    if (!response.ok) {
      $("form-box").open = true;
      $("error").textContent = answer.message;
      $("error").hidden = false;
      const input = $("f-" + answer.field);
      if (input) { input.setAttribute("aria-invalid", "true"); input.focus(); }
      return;
    }
    show(answer);
    if (tour === 1 && $("sample").value === "reports") showTour(2);
  } catch {
    $("error").textContent = "The server did not answer. Press “Check this request” again.";
    $("error").hidden = false;
  } finally {
    $("check").disabled = false;
  }
}

async function apply(form, rule, easy) {
  const step = tour;
  fillForm(form, true);
  await check();
  if (step === 2 && easy) showTour(3);
  else if (step === 3 && rule === "appfolder") showTour(4);
  else if (step === 4 && rule === "readonly") showTour(0);
}

async function main() {
  start = await (await fetch("/api/start")).json();
  for (const s of start.samples) $("sample").append(el("option", { value: s.id, textContent: s.team + ": " + s.program }));
  buildForm();
  for (const r of start.rules) $("rules").append(el("li", {}, el("b", { textContent: r.title + ". " }), r.says));
  $("score").textContent = "Test requests with the answer written beforehand: " + start.score.right + " of " + start.score.of +
    " answered as written, counted by this server.";
  pick(start.samples[0].id);
  $("sample").addEventListener("change", () => { pick($("sample").value); showTour(0); });
  $("check").addEventListener("click", check);
  $("reset").addEventListener("click", () => { pick(start.samples[0].id); $("form-box").open = false; showTour(0); window.scrollTo(0, 0); });
  $("tour-start").addEventListener("click", () => { pick(start.samples[0].id); showTour(1); });
  $("tour-close").addEventListener("click", () => showTour(0));
}

main();
