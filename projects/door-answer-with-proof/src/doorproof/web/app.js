"use strict";
const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const VERDICT = { yes: "Yes.", no: "No.", cannot_tell: "Cannot be told yet." };
let floor;
let turn = 0; // an answer that arrives after the question or a tick changed is dropped

function el(tag, attrs = {}, ...children) {
  const node = tag === "svg" || tag === "rect" || tag === "image" || tag === "text"
    ? document.createElementNS(SVG, tag) : document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

const current = () => floor.questions.find((q) => q.id === $("question").value);
const ticked = () => [...document.querySelectorAll("#evidence input:checked")].map((box) => box.value);

// The picture, or a part of it, with numbered boxes drawn over the places.
function drawing(sourceId, marks, view) {
  const source = floor.sources[sourceId];
  const [x, y, w, h] = view || [0, 0, source.width, source.height];
  const svg = el("svg", { viewBox: `${x} ${y} ${w} ${h}`, role: "img", "aria-label": source.title });
  svg.append(el("image", { href: `/evidence/${sourceId}.png`, width: source.width, height: source.height }));
  const stroke = Math.max(2, w / 160);
  for (const { box, number } of marks) {
    const [x1, y1, x2, y2] = box;
    svg.append(el("rect", { x: x1, y: y1, width: x2 - x1, height: y2 - y1, fill: "none", stroke: "#d9480f",
      "stroke-width": stroke }));
    const size = stroke * 6;
    const tx = Math.max(x, x1 - size);
    const ty = Math.max(y, y1 - size);
    svg.append(el("rect", { x: tx, y: ty, width: size, height: size, fill: "#d9480f" }));
    const label = el("text", { x: tx + size / 2, y: ty + size * 0.76, fill: "#fff", "text-anchor": "middle",
      "font-size": size * 0.75, "font-weight": "700" });
    label.textContent = number;
    svg.append(label);
  }
  return svg;
}

// A window on the picture around the boxes, wide enough to see where on it they are.
function around(sourceId, marks) {
  const source = floor.sources[sourceId];
  const xs = marks.flatMap((m) => [m.box[0], m.box[2]]);
  const ys = marks.flatMap((m) => [m.box[1], m.box[3]]);
  const w = Math.min(source.width, Math.max(420, Math.max(...xs) - Math.min(...xs) + 80));
  const h = Math.min(source.height, Math.max(w * 0.5, Math.max(...ys) - Math.min(...ys) + 80));
  const place = (values, size, limit) =>
    Math.min(Math.max(0, (Math.min(...values) + Math.max(...values) - size) / 2), limit - size);
  return [place(xs, w, source.width), place(ys, h, source.height), w, h];
}

function large(sourceId, marks) {
  $("large-title").textContent = floor.sources[sourceId].title;
  $("large-body").replaceChildren(drawing(sourceId, marks));
  $("large").showModal();
}

function figure(sourceId, proofs, number) {
  const marks = proofs.filter((p) => p.box).map((p) => ({ box: p.box, number }));
  const reads = proofs.map((p) => `“${p.read}”`).join(", ");
  const title = sourceId in floor.sources ? floor.sources[sourceId].title : "A source that does not exist";
  const caption = el("figcaption", {}, `${title}. Read there: ${reads}`);
  if (!marks.length || !(sourceId in floor.sources)) return el("figure", {}, caption);
  const button = el("button", { type: "button", "aria-label": `Show all of ${title}` },
    drawing(sourceId, marks, around(sourceId, marks)));
  button.addEventListener("click", () => large(sourceId, marks));
  return el("figure", {}, button, caption);
}

function show(result) {
  const out = [el("p", { class: "verdict" }, VERDICT[result.verdict])];
  if (result.verdict === "cannot_tell") out.push(el("p", {}, `What is missing: ${result.missing}`));
  result.statements.forEach((statement, i) => {
    const words = el("div", {}, el("p", {}, el("span", { class: "num" }, String(i + 1)),
      el("span", { class: "words" }, statement.text)));
    if (!statement.ok) words.append(el("p", { class: "why" }, `Struck out: ${statement.reason}.`));
    const bySource = Map.groupBy
      ? Map.groupBy(statement.proofs, (p) => p.source)
      : statement.proofs.reduce((m, p) => m.set(p.source, [...(m.get(p.source) || []), p]), new Map());
    const proofs = el("div", { class: "proofs" }, ...[...bySource].map(([s, list]) => figure(s, list, i + 1)));
    out.push(el("div", { class: statement.ok ? "statement" : "statement struck" }, words, proofs));
  });
  const who = { recorded: "Recorded answer of a Claude model", live: `Live answer of ${result.model}`,
    rule: "Answered by a fixed rule, no model" }[result.source];
  const checked = result.statements.length
    ? ` Code checked ${result.statements.length} sentences and struck out ${result.struck}.` : "";
  out.push(el("p", { class: "hint" }, `${who}.${checked} ${result.note}`));
  if (current().id === "rating" || current().id === "framelabel") {
    out.push(el("p", { class: "hint" }, "A fire rating such as 90 MIN is how many minutes a door is made to hold back a fire."));
  }
  $("answer").replaceChildren(...out);
}

function say(message) {
  $("answer").hidden = false;
  $("answer").replaceChildren(el("p", {}, message));
}

async function ask() {
  const mine = ++turn;
  say("Looking…");
  try {
    const response = await fetch("/api/ask", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ question: current().id, evidence: ticked() }) });
    const body = await response.json();
    if (mine !== turn) return;
    if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "The request was refused.");
    show(body);
    $("answer").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    if (mine === turn) say(`No answer: ${error.message} Press Ask to try again.`);
  }
}

function stale() {
  turn += 1;
  if (!$("answer").hidden) say("You changed the evidence. Press Ask again.");
}

function evidence() {
  $("asked").textContent = current().text;
  $("evidence").replaceChildren(...current().evidence.map((id) => {
    const source = floor.sources[id];
    const open = el("button", { type: "button", "aria-label": `Show ${source.title} large` },
      el("img", { src: `/evidence/${id}.png`, alt: "" }));
    open.addEventListener("click", () => large(id, []));
    const box = el("input", { type: "checkbox", value: id });
    box.checked = true;
    const card = el("div", { class: "thumb", "data-source": id }, open, el("label", {}, box, source.title));
    box.addEventListener("change", () => { card.classList.toggle("off", !box.checked); stale(); });
    return card;
  }));
}

function firstVisit() {
  turn += 1;
  $("question").selectedIndex = 0;
  $("answer").hidden = true;
  $("answer").replaceChildren();
  if ($("large").open) $("large").close();
  const details = document.querySelector("#score details");
  if (details) details.open = false;
  evidence();
  endTour();
  window.scrollTo(0, 0);
}

const STEPS = [
  ["1 of 4. The question asks about the fire door. Press to ask it with all the evidence.", "Ask", async () => {
    $("question").selectedIndex = 0;
    evidence();
    await ask();
  }],
  ["2 of 4. Each sentence has its proof beside it. Now take away the picture of the door label.",
    "Untick it and ask again", async () => {
      const box = document.querySelector('#evidence input[value="stair_label"]');
      if (box && box.checked) box.click();
      await ask();
    }],
  ["3 of 4. Without the label there is no guess. See how often it is right.", "Show the test", async () => {
    $("tests").scrollIntoView({ behavior: "smooth", block: "start" });
  }],
  ["4 of 4. Counted over 40 test questions, some of which cannot be answered on purpose.", "Close", async () => {}],
];
let step = 0;

function tour(n) {
  step = n;
  document.body.classList.add("touring");
  $("tour").hidden = false;
  $("tour-text").textContent = STEPS[n][0];
  $("tour-next").textContent = STEPS[n][1];
}

function endTour() {
  $("tour").hidden = true;
  document.body.classList.remove("touring");
}

async function nextStep() {
  const [, , action] = STEPS[step];
  $("tour-next").disabled = true;
  await action();
  $("tour-next").disabled = false;
  if (step + 1 < STEPS.length) tour(step + 1);
  else endTour();
}

function showScore({ score }) {
  const counts = [
    ["right", "right"], ["wrong", "wrong"], ["rightly_not_answered", "rightly not answered"],
    ["wrongly_not_answered", "wrongly not answered"],
  ].map(([key, name]) => el("div", {}, el("strong", {}, String(score[key])), name));
  const names = { right: "right", wrong: "wrong", rightly_not_answered: "rightly not answered",
    wrongly_not_answered: "wrongly not answered" };
  const titles = ["Question", "Given", "Expected", "Answered", "Result"];
  const rows = score.rows.map((r) => el("tr", {}, ...[r.question, r.given.join("; "), VERDICT[r.expected],
    VERDICT[r.got], names[r.outcome]].map((text, i) => el("td", { "data-name": titles[i] }, text))));
  const head = el("tr", {}, ...titles.map((h) => el("th", {}, h)));
  $("score").replaceChildren(
    el("p", { class: "hint" }, `${score.questions} test questions, written before the code that checks the answers. ` +
      `${score.without_evidence} of them cannot be answered from what is given.`),
    el("div", { class: "counts" }, ...counts),
    el("p", {}, `In those answers, ${score.boxes_over_half} of ${score.boxes} proof boxes cover the right place (overlap of half or more). ` +
      `Average share of overlap: ${Math.round(score.mean_overlap * 100)} %. ` +
      `Sentences crossed out for lack of proof: ${score.statements_struck}.`),
    el("details", {}, el("summary", {}, `All ${score.questions} test questions`),
      el("div", { class: "scroll" }, el("table", {}, el("thead", {}, head), el("tbody", {}, ...rows)))),
  );
}

async function start() {
  try {
    floor = await (await fetch("/api/floor")).json();
    $("question").replaceChildren(...floor.questions.map((q) => el("option", { value: q.id }, q.text)));
    evidence();
    $("question").addEventListener("change", () => {
      turn += 1;
      $("answer").hidden = true;
      evidence();
    });
    $("ask").addEventListener("click", ask);
    $("reset").addEventListener("click", firstVisit);
    $("start-tour").addEventListener("click", () => tour(0));
    $("tour-next").addEventListener("click", nextStep);
    showScore(await (await fetch("/api/test-set")).json());
  } catch {
    say("The page could not load its data. Reload to try again.");
  }
}

start();
