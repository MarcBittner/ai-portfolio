"use strict";
const $ = (id) => document.getElementById(id);
const GROUPS = {
  stopped: { mark: "\u2716", word: "Stopped" },
  unknown: { mark: "?", word: "Cannot be judged" },
  fine: { mark: "\u2714", word: "Fine" },
};
let shown = null;

// Text only ever enters the page as text, never as markup.
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

async function ask(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "The server answered " + response.status + ".");
  }
  return response.json();
}

function fail(error) {
  $("error").textContent = error.message + " Press the button again.";
  $("error").hidden = false;
}

async function run() {
  const rule = Number($("rule").value);
  $("go").disabled = true;
  $("error").hidden = true;
  try {
    const data = await ask("/api/test", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ rule }) });
    draw(data);
    $("sentence").focus({ preventScroll: true });
    $("sentence").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    fail(error);
  } finally {
    $("go").disabled = false;
  }
}

function draw(data) {
  shown = data.rule;
  $("sentence").textContent = data.sentence;
  $("groups").replaceChildren(...Object.entries(GROUPS).map(([verdict, g]) => {
    const rows = data.rows.filter((r) => r.verdict === verdict);
    if (!rows.length) return null;
    return el("div", { class: verdict },
      el("h3", {}, el("span", { class: "mark", "aria-hidden": "true" }, g.mark), el("span", { class: "word" }, g.word), " (" + rows.length + ")"),
      ...rows.map((r) => card(data.rule, r)));
  }).filter(Boolean));
  const c = data.check, x = c.exam;
  let text = "Checked against answers written by hand first: " + c.written_right + " of " + c.written + " right.";
  if (x.total) {
    text += " On " + x.total + " new plans it had never seen: " + x.right + " right, " + x.wrong + " wrong (" + x.wrong_fine +
      " of them a wrong \u201cfine\u201d), " + x.left + " left to a person.";
  }
  $("check").textContent = text;
  $("result").hidden = false;
}

function card(rule, r) {
  const head = el("button", { type: "button", "aria-expanded": "false" },
    el("span", { class: "name" }, r.name), el("span", { class: "team" }, r.team), el("span", { class: "cloud" }, r.cloud),
    el("span", { class: "reason" }, r.reason));
  const node = el("div", { class: "row " + r.verdict, id: "row-" + r.id }, head);
  head.addEventListener("click", () => toggle(rule, r.id, node));
  return node;
}

async function toggle(rule, id, node) {
  const head = node.firstChild;
  const open = node.querySelector(".detail");
  if (open) {
    open.remove();
    head.setAttribute("aria-expanded", "false");
    return;
  }
  if (node.dataset.busy) return;
  node.dataset.busy = "1";
  try {
    const d = await ask("/api/row/" + rule + "/" + id);
    node.append(detail(d));
    head.setAttribute("aria-expanded", "true");
  } catch (error) {
    fail(error);
  } finally {
    delete node.dataset.busy;
  }
}

function table(headings, rows) {
  return el("div", { class: "box" }, el("table", {},
    el("tr", {}, ...headings.map((h) => el("th", {}, h))),
    ...rows.map((cells) => el("tr", {}, ...cells.map((c) => el("td", {}, c))))));
}

function pretty(value) {
  try {
    const parsed = JSON.parse(value);
    if (parsed && typeof parsed === "object") return el("pre", {}, JSON.stringify(parsed, null, 1));
  } catch (error) { /* plain text */ }
  return String(value);
}

function diff(file) {
  const pre = el("pre", {});
  for (const line of file.lines) {
    const tone = line[0] === "+" ? "add" : line[0] === "-" ? "del" : "";
    pre.append(el("span", { class: tone }, line + "\n"));
  }
  return el("div", {}, el("p", { class: "small" }, file.file), el("div", { class: "box" }, pre));
}

function detail(d) {
  const box = el("div", { class: "detail" },
    el("h4", {}, "The promise"), el("p", {}, d.promise),
    el("h4", {}, "What " + d.cloud + " needs for it"), el("ul", {}, ...d.needs.map((n) => el("li", {}, n))));
  if (d.not_read.length) box.append(el("p", {}, "Not read by this rule: " + d.not_read.join(", ")));
  if (d.verdict === "fine") {
    box.append(el("h4", {}, "The lines of the plan that were read"));
    box.append(d.evidence.length
      ? table(["Address", "Attribute", "Value"], d.evidence.map((e) => [e.address, e.attribute, pretty(e.value)]))
      : el("p", {}, "This service has nothing the promise is about."));
    return box;
  }
  const first = d.deciding[0];
  box.append(el("h4", {}, "The line of the plan that decides"),
    table(["Address", "Attribute", "Value"], [[first.address, first.attribute, pretty(first.value)]]));
  if (first.also) box.append(table(["Read together with", "Attribute", "Value"], [[first.also.address, first.also.attribute, String(first.also.value)]]));
  if (first.note) box.append(el("p", {}, "Read from the plan's references: " + first.note));
  if (d.deciding.length > 1) {
    box.append(el("h4", {}, "Also in the way"), el("ul", {}, ...d.deciding.slice(1).map((f) => el("li", {}, f.reason + " (" + f.address + ", " + f.attribute + ")"))));
  }
  box.append(el("h4", {}, "The way out"), ...[...new Set(d.deciding.map((f) => f.way_out))].map((w) => el("p", {}, w)));
  if (d.fix) {
    box.append(el("h4", {}, "The team's Terraform, before and after"), ...d.fix.files.map(diff));
    const n = d.fix.lines.length;
    box.append(el("p", {}, d.fix.verdict === "fine"
      ? "Terraform planned the fixed version: it passes, and only " + (n === 1 ? "this 1 line" : "these " + n + " lines") + " of the plan " + (n === 1 ? "differs." : "differ.")
      : "Terraform planned the fixed version: it does not pass yet."));
    box.append(table(["Address", "Attribute", "Before", "After"],
      d.fix.lines.map((l) => [l.address, l.attribute, l.old === null ? (l.attribute === "policy" ? "no such statement" : "not set") : pretty(l.old), l.new === null ? (l.attribute === "policy" ? "that statement is removed" : "gone") : pretty(l.new)])));
  }
  if (d.note) {
    const text = el("p", { class: "note" }, d.note);
    const button = el("button", { type: "button", class: "primary copy" }, "Copy the note for this team");
    button.addEventListener("click", () => copy(text, button));
    box.append(el("h4", {}, "For the " + d.team + " team"), text, button);
  }
  return box;
}

async function copy(text, button) {
  try {
    await navigator.clipboard.writeText(text.textContent);
    button.textContent = "Copied";
  } catch (error) {
    const range = document.createRange();
    range.selectNodeContents(text);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    button.textContent = "Selected: press Ctrl+C or hold to copy";
  }
}

const STEPS = [
  { text: "1 of 4. One new rule, 16 services. Press Next to test the chosen rule on all of them.", act: run },
  { text: "2 of 4. The first line is the answer. Press Next to open the first service that is not fine.",
    act: async () => {
      const node = document.querySelector("#groups .row");
      if (node && !node.querySelector(".detail")) await toggle(shown, node.id.slice(4), node);
      if (node) node.scrollIntoView({ behavior: "smooth" });
    } },
  { text: "3 of 4. The line that decides, the fix Terraform planned again, and a note to copy for the team. Press Next for the choice of rule.",
    act: async () => $("rule").scrollIntoView({ behavior: "smooth", block: "center" }) },
  { text: "4 of 4. Choose another rule and test again: other services stop, and the first line moves." },
];
let step = -1;

function tour(n) {
  step = n;
  $("tour").hidden = n < 0;
  if (n < 0) return;
  $("tour-text").textContent = STEPS[n].text;
  $("tour-next").textContent = n === STEPS.length - 1 ? "Finish" : "Next";
}

$("go").addEventListener("click", run);
// A result always belongs to the rule in the menu, so another choice clears it.
$("rule").addEventListener("change", () => { $("result").hidden = true; });
$("reset").addEventListener("click", () => {
  $("rule").value = "1";
  $("result").hidden = true;
  $("error").hidden = true;
  $("groups").replaceChildren();
  tour(-1);
  scrollTo(0, 0);
});
$("tour-start").addEventListener("click", () => tour(0));
$("tour-close").addEventListener("click", () => tour(-1));
$("tour-next").addEventListener("click", async () => {
  const current = STEPS[step];
  const next = step + 1 < STEPS.length ? step + 1 : -1;
  $("tour-next").disabled = true;
  if (current.act) await current.act();
  $("tour-next").disabled = false;
  if (step >= 0) tour(next);
});
