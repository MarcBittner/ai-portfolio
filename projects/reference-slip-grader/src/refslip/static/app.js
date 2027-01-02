"use strict";
const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const state = { plate: "slips", cups: [], marks: null };
let request = 0;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
  node.append(...children);
  return node;
}

function shape(parent, tag, attrs, text) {
  const node = document.createElementNS(NS, tag);
  Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
  if (text) node.textContent = text;
  parent.append(node);
  return node;
}

async function load(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`The page could not load its data (${response.status}).`);
  return response.json();
}

function fail(error) {
  $("error").textContent = error.message + " Press the button again.";
  $("error").hidden = false;
}

function draw() {
  const svg = $("plot");
  const width = svg.clientWidth || 340;
  const height = svg.clientHeight || 232;
  svg.replaceChildren();
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  const x = (p) => 28 + ((p - 1) / 95) * (width - 38);
  const y = (s) => 8 + ((100 - s) / 100) * (height - 32);
  for (const s of [0, 25, 75, 100]) {
    shape(svg, "line", { class: "grid", x1: 28, x2: width - 6, y1: y(s), y2: y(s) });
    shape(svg, "text", { x: 22, y: y(s) + 4, "text-anchor": "end" }, String(s));
  }
  shape(svg, "text", { x: 22, y: y(50) + 4, "text-anchor": "end", class: "limit-label" }, "50");
  shape(svg, "line", { class: "limit", x1: 28, x2: width - 6, y1: y(50), y2: y(50) });
  shape(svg, "text", { x: width - 8, y: y(50) - 7, "text-anchor": "end", class: "limit-label" }, "limit 50");
  shape(svg, "text", { x: width - 8, y: height - 6, "text-anchor": "end" }, "reading order, cup 1 to 96 →");

  const refs = state.cups.filter((c) => c.kind === "reference");
  if (!refs.length) return;
  shape(svg, "polyline", { class: "ref-line", points: refs.map((c) => `${x(c.position)},${y(c.strength)}`).join(" ") });
  for (const c of state.cups) {
    const cx = x(c.position), cy = y(c.strength);
    if (c.kind === "unknown") shape(svg, "circle", { class: "unknown", cx, cy, r: width < 500 ? 2.4 : 3.5 });
    else if (c.kind === "known") shape(svg, "rect", { class: "known", x: cx - 3, y: cy - 3, width: 6, height: 6 });
    else shape(svg, "path", { class: "reference", d: `M${cx} ${cy - 5}L${cx + 5} ${cy}L${cx} ${cy + 5}L${cx - 5} ${cy}Z` });
  }
  const middle = refs[4];
  shape(svg, "text", { class: "ref-label", x: x(middle.position), y: y(middle.strength) + 19, "text-anchor": "middle" }, "reference cups");

  const marks = state.marks;
  $("ring-key").hidden = !marks;
  if (!marks) return;
  const ringed = marks.open.length ? marks.open : marks.close;
  $("ring-key").hidden = !ringed.length;
  $("ring-text").textContent = marks.open.length ? `open: cups ${ringed.join(", ")}` : `too close to call: cup ${ringed.join(", ")}`;
  for (const c of state.cups.filter((c) => ringed.includes(c.position))) {
    shape(svg, "circle", { class: "ring", cx: x(c.position), cy: y(c.strength), r: 7 });
  }
}

const listed = (cups) => (cups.length ? cups.join(", ") : "none");

function ruleList(result, rules) {
  return el("ol", { class: "rules" }, ...result.rules.map((r, i) =>
    el("li", { class: r.ok ? "ok" : "bad" },
      el("span", { class: "mark", "aria-label": r.ok ? "kept" : "broken" }, r.ok ? "✓" : "✗"),
      el("span", {}, r.text, el("span", { class: "rule-name" }, `Rule ${r.n}: ${rules[i].rule}`)))));
}

function verdictWord(result) {
  return { pass: "Passes", fail: "Fails", unreadable: "Could not be read" }[result.verdict];
}

function card(a, rules, fresh) {
  const said = a.answer;
  const repeat = said.repeat === null ? "none" : said.repeat === fresh ? "a fresh reference cup" : `cup ${said.repeat}`;
  return el("article", { class: `card ${a.verdict}` },
    el("h2", {}, `${a.title}: ${a.short}`),
    el("p", { class: "verdict" }, verdictWord(a)),
    el("p", { class: "small" }, `Names above the limit: ${listed(said.above)}. First choice: ${said.first_choice ?? "none"}. ` +
      `Open: ${listed(said.open)}. One more reading: ${repeat}.`),
    ruleList(a, rules),
    el("details", {}, el("summary", {}, "Instruction it was given"), el("p", { class: "small" }, a.instruction)));
}

function show(data) {
  $("summary").textContent = data.summary;
  $("cards").replaceChildren(...data.answers.map((a) => card(a, data.rules, data.fresh)));
  $("raw").replaceChildren(...data.answers.map((a) =>
    el("div", {}, el("p", { class: "small" }, `${a.title}, readings "${data.plate === "slips" ? "Reference slips" : "Reference holds"}"`),
      el("pre", {}, a.raw))));
  const moved = data.moved;
  $("moved").hidden = !moved;
  $("moved").replaceChildren();
  if (moved) {
    $("moved").append(el("p", {}, moved.line), el("p", {}, moved.earlier),
      el("details", {}, el("summary", {}, `The earlier answer graded on these readings: ${verdictWord(moved.old)}`),
        ruleList(moved.old, data.rules)),
      el("p", { class: "small" }, moved.cause));
  }
  $("results").hidden = false;
  state.marks = data.marks;
  draw();
}

async function grade() {
  const mine = ++request;
  $("grade").disabled = true;
  $("error").hidden = true;
  try {
    const data = await load(`/api/grade?plate=${state.plate}`);
    if (mine !== request) return;
    show(data);
    (data.moved ? $("moved") : $("summary")).scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    fail(error);
  } finally {
    $("grade").disabled = false;
  }
}

async function choose(plate) {
  const mine = ++request;
  state.plate = plate;
  state.marks = null;
  document.querySelectorAll("#plates button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.plate === plate)));
  $("results").hidden = true;
  $("raw").replaceChildren(el("p", { class: "small" }, "Press Grade both answers to load them."));
  $("error").hidden = true;
  try {
    const data = await load(`/api/plate?plate=${plate}`);
    if (mine !== request) return;
    state.cups = data.cups;
    draw();
  } catch (error) {
    fail(error);
  }
}

const SHAPES = [["even", "Even fall"], ["half", "From half time"], ["step", "One sudden step"], ["none", "No fall"]];

function table(count, column) {
  const rows = [];
  for (const right of [true, false]) {
    rows.push(el("tr", { class: "group" }, el("th", { colspan: "5" }, right ? "Right answers that failed" : "Wrong answers that passed")));
    for (const row of count.rows.filter((r) => r.right === right)) {
      rows.push(el("tr", {}, el("td", {}, row.label), ...SHAPES.map(([key]) =>
        el("td", {}, row[column][key] ? `${row[column][key][0]} of ${row[column][key][1]}` : "not asked"))));
    }
  }
  const head = el("tr", {}, el("th", {}, "Answer"), ...SHAPES.map(([, name]) => el("th", {}, name)));
  return el("div", { class: "scroll" }, el("table", {}, el("thead", {}, head), el("tbody", {}, ...rows)));
}

async function showCount() {
  if (!$("often").open || $("count").childElementCount) return;
  try {
    const count = await load("/api/count");
    $("count").replaceChildren(
      el("p", {}, count.weakest),
      el("p", { class: "small" }, `Counted on ${count.date} on ${count.counted} made-up plates that the grader's three settings never saw. ` +
        `${count.set_aside} more were set aside before grading, because a cup that depends on the explanation lay within the noise of the limit: ` +
        `two careful experts could differ there. "not asked" means those plates cannot pose that answer.`),
      el("h3", {}, "This grader"), table(count, "grader"),
      el("h3", {}, "For comparison: one fixed list, made by dividing by the reference"), table(count, "fixed_list"));
  } catch (error) {
    fail(error);
  }
}

const TOUR = [
  { spot: "figure", text: "Each mark is one cup, in the order read. The diamonds were all filled at 50, yet they fall.", next: "Next" },
  { spot: "grade", text: "Two recorded answers wait. Grade them by the five rules.", next: "Grade both answers", act: grade },
  { spot: "plates", text: "Now change the one thing: the same cups, read with a reference that holds.", next: "Reference holds", act: () => choose("holds") },
  { spot: "grade", text: "Grade again and read what moved.", next: "Grade and close the tour", act: grade },
];
let step = -1;

function tour(n) {
  document.querySelectorAll(".spot").forEach((node) => node.classList.remove("spot"));
  step = n;
  const on = n >= 0 && n < TOUR.length;
  $("tour").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  $("tour-text").textContent = `Step ${n + 1} of ${TOUR.length}. ${TOUR[n].text}`;
  $("tour-next").textContent = TOUR[n].next;
  $(TOUR[n].spot).classList.add("spot");
  $(TOUR[n].spot).scrollIntoView({ block: "nearest" });
}

async function tourNext() {
  const current = step;
  $("tour-next").disabled = true;
  if (TOUR[current].act) await TOUR[current].act();
  $("tour-next").disabled = false;
  if (step === current) tour(current + 1);
}

document.querySelectorAll("#plates button").forEach((b) => b.addEventListener("click", () => choose(b.dataset.plate)));
$("grade").addEventListener("click", grade);
$("often").addEventListener("toggle", showCount);
$("tour-start").addEventListener("click", async () => { await choose("slips"); tour(0); });
$("tour-next").addEventListener("click", tourNext);
$("tour-close").addEventListener("click", () => tour(-1));
$("reset").addEventListener("click", () => {
  tour(-1);
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  window.scrollTo(0, 0);
  choose("slips");
});
window.addEventListener("resize", draw);
choose("slips");
