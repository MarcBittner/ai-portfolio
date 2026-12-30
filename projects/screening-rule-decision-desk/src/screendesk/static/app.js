"use strict";
const $ = (id) => document.getElementById(id);
const NAMES = {
  min_years: "Minimum years licensed", serious_window_months: "Serious violation window (months)",
  lookback_months: "Look back (months)", speeding_points: "Points per moving violation",
  crash_points: "Points per preventable crash", max_gap_months: "Allowed job gap (months)",
  clear_score: "Score to clear", review_score: "Score to review",
};
let defaults = {}, last = null;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function fill(values) {
  for (const [k, v] of Object.entries(values)) $("r-" + k).value = v;
}

async function post(url, body) {
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(Object.entries(data).map(([k, v]) => `${NAMES[k] || k}: ${[].concat(v).join(" ")}`).join("; "));
  return data;
}

async function screen() {
  const body = {};
  for (const k of Object.keys(defaults)) body[k] = $("r-" + k).value;
  $("error").textContent = "";
  try {
    last = await post("api/screen", body);
    draw();
  } catch (e) {
    $("error").textContent = e.message;
  }
}

function draw() {
  $("counts").replaceChildren(...Object.entries(last.counts).map(([k, n]) => el("span", `${n} ${k}`, "chip " + k)));
  $("moved").textContent = last.moved ? `${last.moved} applications moved from their outcome under the starting rules.` : "No application moved from its outcome under the starting rules.";
  const rows = last.queue.filter((d) => !$("only-moved").checked || d.was !== d.outcome);
  $("queue").replaceChildren(...rows.map((d) => {
    const li = el("li"), det = el("details"), sum = el("summary");
    sum.append(el("strong", d.ref), el("span", d.outcome, "chip " + d.outcome), el("span", `score ${d.score}`));
    if (d.was !== d.outcome) sum.append(el("span", `was ${d.was}`, "was"));
    const why = el("ul");
    for (const s of d.stops) why.append(el("li", "Stops it: " + s));
    for (const p of d.points) why.append(el("li", `${p.what}: minus ${p.points}`));
    if (!why.children.length) why.append(el("li", "Nothing counted against it."));
    det.append(sum, why);
    li.append(det);
    return li;
  }));
}

async function measure() {
  const data = await post("api/queries", {});
  $("ways").hidden = false;
  $("ways").tBodies[0].replaceChildren(...data.ways.map((w) => {
    const tr = el("tr");
    tr.append(el("td", w.way), el("td", w.queries), el("td", w.ms));
    return tr;
  }));
}

const STEPS = [
  ["rules-box", "These are the decision rules. They live on the server, which checks every value you send."],
  ["queue-box", "60 made-up applications, ranked: clear first, then review, then decline. Open one to see why."],
  ["rules-box", "Press “Try stricter rules”, then press Next."],
  ["queue-box", "The counts changed, and each moved application says what it was before. Nothing is saved for other visitors."],
  ["speed-box", "Press “Measure queries” to compare one query per row, prefetch_related and a cache."],
];
let step = -1;

function show(n) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  step = n;
  if (n < 0 || n >= STEPS.length) { $("tip").hidden = true; step = -1; return; }
  const [id, text] = STEPS[n];
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start", behavior: "smooth" });
  $("tip-text").textContent = `${n + 1} of ${STEPS.length}. ${text}`;
  $("next").textContent = n === STEPS.length - 1 ? "Finish" : "Next";
  $("tip").hidden = false;
}

async function start() {
  defaults = (await (await fetch("api/rules")).json()).defaults;
  $("rules").append(...Object.keys(defaults).map((k) => {
    const label = el("label", NAMES[k]), input = el("input");
    input.type = "number";
    input.id = "r-" + k;
    label.append(input);
    return label;
  }));
  fill(defaults);
  $("apply").onclick = screen;
  $("rules").onsubmit = (e) => { e.preventDefault(); screen(); };
  $("strict").onclick = () => { fill({ ...defaults, min_years: 3, speeding_points: 20, lookback_months: 60 }); screen(); };
  $("reset").onclick = () => { fill(defaults); screen(); };
  $("only-moved").onchange = draw;
  $("measure").onclick = measure;
  $("tour").onclick = () => show(0);
  $("next").onclick = () => show(step + 1);
  $("stop").onclick = () => show(-1);
  await screen();
}

start();
