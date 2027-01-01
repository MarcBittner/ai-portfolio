"use strict";
const $ = (id) => document.getElementById(id);
let runs = [];
let result = null;
let summary = null;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function ask(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(`The server answered ${response.status}.`);
  return response.json();
}

function problem(error) {
  $("problem").textContent = `That did not work. ${error.message} Please try again.`;
  $("problem").hidden = false;
}

function showSteps() {
  const run = runs.find((r) => r.key === $("run").value);
  $("steps").replaceChildren(...run.steps.map((s) => {
    const item = el("li", undefined, s.passed ? "" : "failed");
    item.append(el("b", s.name), el("span", `${s.passed ? "passed" : "✕ failed"}: ${s.value}`));
    return item;
  }));
}

function choose() {
  result = null;
  $("result").hidden = true;
  $("problem").hidden = true;
  showSteps();
}

async function find() {
  $("find").disabled = true;
  $("problem").hidden = true;
  const key = $("run").value;
  try {
    const [answer, totals] = await Promise.all([
      ask(`/api/runs/${key}/check`, { method: "POST" }),
      summary || ask("/api/summary"),
    ]);
    if (key !== $("run").value) return;
    result = answer;
    summary = totals;
    render(key);
    $("sentence").focus({ preventScroll: true });
    $("result").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    problem(error);
  } finally {
    $("find").disabled = false;
  }
}

function render(key) {
  $("result").hidden = false;
  $("sentence").textContent = result.sentence;
  $("sentence").className = result.answer === "cannot" ? "" : "bad";
  $("goes-to").textContent = result.goes_to;
  $("evidence").replaceChildren(...result.evidence.map((line) => el("li", line)));
  $("note").href = `/api/runs/${key}/note.txt`;
  $("recording").href = `/api/runs/${key}/recording.bin`;
  $("strip").replaceChildren(...result.moments.map((m) => el("i", undefined, m.red ? "red" : "")));
  const marks = result.moments.map((m, i) => {
    const cell = el("span");
    const first = m.red && (i === 0 || !result.moments[i - 1].red);
    if (first) cell.textContent = "▼";
    cell.style.gridColumn = String(i + 1);
    cell.style.gridRow = "1";
    return cell;
  });
  $("marks").replaceChildren(...marks);
  $("moment").value = result.moment;
  showMoment();
  showSummary();
}

function shown() {
  const m = Number($("moment").value);
  const asRecorded = m === result.moment && result.replayed;
  return { m, asRecorded, p: asRecorded ? result.replayed : result.moments[m] };
}

function showMoment() {
  const { m, asRecorded, p } = shown();
  const what = p.two ? `two computers commanded for ${p.two.toFixed(1)} ms` : `the valve waited ${p.wait.toFixed(1)} ms`;
  const text = `Cut ${(m / 10).toFixed(1)} ms into the cycle: ${what}. ${p.red ? "✕ Test fails." : "✓ Test passes."}`;
  $("moment-text").textContent = text;
  $("moment-text").className = p.red ? "bad" : "";
  $("moment").setAttribute("aria-valuetext", text);
  $("back").disabled = m === result.moment;
  let label = "The same build with a bench that keeps its promises.";
  if (asRecorded) label = "The red run played again, with what the bench really did.";
  else if (m === result.moment) label = "The recording cannot be replayed, so this shows a bench that keeps its promises.";
  $("picture-label").textContent = label;
  draw(p);
}

const SVG = "http://www.w3.org/2000/svg";
function draw(p) {
  const W = Math.max(280, $("picture").clientWidth), H = 300, left = 46, right = 8;
  const from = -12, to = 52;
  const x = (t) => left + ((t - from) / (to - from)) * (W - left - right);
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Computer A falls silent, computer B counts and takes over, and the time the valve waited.");
  const add = (tag, attrs, text) => {
    const node = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    svg.append(node);
    return node;
  };
  const label = (tx, y, text, attrs = {}) => add("text", { x: tx, y, "font-size": 12, fill: "#16202b", ...attrs }, text);
  const inside = (t) => t >= from && t <= to;
  const line = (x1, y1, x2, y2, stroke, width = 1, dash = "") =>
    add("line", { x1, y1, x2, y2, stroke, "stroke-width": width, "stroke-dasharray": dash });
  const dot = (t, y, colour) => add("circle", { cx: x(t), cy: y, r: 4.5, fill: colour });
  const box = (t, y, colour) => add("rect", { x: x(t) - 4, y: y - 4, width: 8, height: 8, fill: colour });

  label(2, 44, "A");
  label(2, 94, "B");
  line(x(from), 40, x(to), 40, "#d5dbe1");
  line(x(from), 90, x(to), 90, "#d5dbe1");
  for (const [t, kind] of p.a) {
    if (!inside(t)) continue;
    if (kind === 1) dot(t, 40, "#1747a6");
    else if (kind === 2) box(t, 40, "#1747a6");
    else {
      add("circle", { cx: x(t), cy: 40, r: 6, fill: "none", stroke: "#1747a6", "stroke-width": 1.5 });
      dot(t, 40, "#1747a6");
    }
  }
  for (const [t, silent] of p.looks) {
    if (!inside(t)) continue;
    line(x(t), 85, x(t), 95, "#52606d", 1.5);
    if (silent > 0) label(x(t), 80, String(silent), { "text-anchor": "middle", "font-weight": 700 });
  }
  if (p.takeover !== null && inside(p.takeover)) {
    label(x(p.takeover) - 2, 66, "B takes over", { "text-anchor": "middle", "font-weight": 700 });
  }
  for (const t of p.b) if (inside(t)) box(t, 90, "#7a3e9d");
  line(x(0), 14, x(0), 262, "#16202b", 2, "5 4");
  label(x(0) + 4, 16, "power cut", { "font-weight": 700 });

  // The valve: the bar grows for as long as no command arrives.
  const base = 262, scale = 2.5;
  const y = (wait) => base - Math.min(wait, 52) * scale;
  label(x(0) + 6, 122, "valve: ms without a command", { "font-weight": 600 });
  for (let i = 0; i + 1 < p.valve.length; i += 1) {
    const a = p.valve[i][0], b = p.valve[i + 1][0], wait = b - a;
    const s = Math.max(a, from), e = Math.min(b, to);
    if (e <= s) continue;
    const colour = wait > 40 ? "#b3261e" : "#1d6b43";
    add("polygon", {
      points: `${x(s)},${base} ${x(s)},${y(s - a)} ${x(e)},${y(e - a)} ${x(e)},${base}`,
      fill: colour, "fill-opacity": 0.25, stroke: colour, "stroke-width": 1.5,
    });
    if (wait > 12 && b <= to) label(x(b) - 3, y(wait) - 5, `${wait.toFixed(1)} ms`, { "text-anchor": "end", fill: colour, "font-weight": 700 });
  }
  const firstB = p.valve.find((v) => v[1] === "B");
  const lastA = [...p.valve].reverse().find((v) => v[1] === "A");
  if (p.two > 0 && firstB && lastA) {
    add("rect", { x: x(firstB[0]), y: 130, width: x(lastA[0]) - x(firstB[0]), height: base - 130, fill: "#b3261e", "fill-opacity": 0.35 });
    label(x(firstB[0]) - 4, 142, "two in command", { "text-anchor": "end", fill: "#b3261e", "font-weight": 700 });
  }
  line(x(from), y(40), x(to), y(40), "#b3261e", 1.5, "3 3");
  label(2, y(40) + 4, "40 ms", { fill: "#b3261e" });
  line(x(from), base, x(to), base, "#52606d");
  for (let t = -10; t <= 50; t += 10) {
    line(x(t), base, x(t), base + 4, "#52606d");
    label(x(t), base + 17, String(t), { "text-anchor": "middle", fill: "#52606d" });
  }
  label(W - right, H - 2, "ms after the power cut", { "text-anchor": "end", fill: "#52606d" });
  $("picture").replaceChildren(svg);
}

const ROWS = { some: "software, some moments", every: "software, every time", bench: "bench", both: "both", recorder: "recorder lost records" };
const COLUMNS = { some: "some moments", every: "every time", bench: "bench", both: "both", cannot: "cannot tell" };

function table(node, head, rows) {
  const tr = (cells, tag) => {
    const row = el("tr");
    row.append(...cells.map((c) => (c instanceof Node ? c : el(tag, String(c)))));
    return row;
  };
  node.replaceChildren(tr(head, "th"), ...rows.map((r) => tr(r, "td")));
}

function showSummary() {
  const w = summary.weekend, t = summary.trial, r = t.rerun;
  const top = w.top;
  $("weekend").textContent = `This weekend: ${w.runs} red runs took ${w.hours} bench hours with their reruns. ` +
    `${w.bench_runs} were the bench's own fault, ${top.runs} of them one ${top.part} on bench ${top.bench_no}. ` +
    `Repairing that gives back the most: ${top.hours} hours.`;
  const names = { software: "our software", both: "both", cannot: "cannot tell" };
  const parts = w.parts.map((p) => [p.kind === "bench" ? `${p.part}, bench ${p.bench_no}` : names[p.kind], p.runs, p.hours]);
  table($("parts"), ["where the runs went", "red runs", "bench hours"], [...parts, ["all", w.runs, w.hours]]);

  $("trial-lead").textContent = `${t.runs} made-up red runs with a known cause: ${t.right} answered right, ` +
    `${t.no_answer} left as "cannot tell", ${t.wrong.length} wrong. Software faults blamed on the bench: ${t.software_blamed_on_bench}. ` +
    "The runs come from the same simulator as the replays, so this shows the rule is applied right, not that a real bench would give these figures.";
  const rows = Object.keys(ROWS).map((truth) => [ROWS[truth], ...Object.keys(COLUMNS).map((a) => {
    const right = a === truth || (truth === "recorder" && a === "cannot");
    return el("td", String(t.table[truth][a]), right ? "right" : "");
  })]);
  table($("trial"), ["true ↓ answer →", ...Object.values(COLUMNS)], rows);
  $("wrong").textContent = t.wrong.length
    ? "Wrong: " + t.wrong.map((x) => `build ${x.build} cut at ${x.moment_ms} ms, was ${ROWS[x.true]}, answered ${COLUMNS[x.answer]}`).join("; ") + "."
    : "No wrong answer in these runs. Shaded cells are right answers.";
  $("rerun").replaceChildren(
    el("li", `Rule: run it again up to three times, green once means fine. It waved through ${r.software_waved_through} of ${r.software_faults} real software faults and used ${r.hours} bench hours on reruns.`),
    el("li", `This page asks for a new bench run only when it cannot tell: ${t.replay_hours} bench hours.`),
    el("li", `Where the rule wins: it cleared ${r.bench_cleared} of ${r.bench_runs} bench faults and ${r.lost_cleared} of ${r.lost_runs} runs with lost records without anyone reading a log.`),
  );
}

const TOUR = [
  ["find", "Press Find the cause. The run is played again four ways."],
  ["sentence", "The first sentence says whose fault it is. The three lines under it say why."],
  ["moment-text", "Move the slider to cut the power at another moment. Red is a failed test."],
  ["note", "Download the note for the team that gets it. That is the whole job."],
];
function tour(step) {
  document.querySelectorAll(".tour").forEach((n) => n.remove());
  if (step >= TOUR.length) return;
  const box = el("div", undefined, "tour");
  box.append(el("p", `Step ${step + 1} of ${TOUR.length}. ${TOUR[step][1]}`));
  const last = step === TOUR.length - 1;
  const next = el("button", last ? "Close" : "Next");
  next.addEventListener("click", async () => {
    if (step === 0 && !result) await find();
    if (step === 0 && !result) return;
    tour(step + 1);
  });
  box.append(next);
  if (!last) {
    const stop = el("button", "Stop the tour");
    stop.addEventListener("click", () => tour(TOUR.length));
    box.append(stop);
  }
  const target = $(TOUR[step][0]);
  const anchor = target.closest("p.downloads") || target;
  anchor.before(box);
  box.scrollIntoView({ block: step === 1 ? "start" : "nearest", behavior: "smooth" });
}

function reset() {
  tour(TOUR.length);
  $("run").value = runs[0].key;
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  choose();
  window.scrollTo(0, 0);
}

async function start() {
  try {
    runs = await ask("/api/runs");
  } catch (error) {
    problem(error);
    return;
  }
  $("run").replaceChildren(...runs.map((r) => {
    const option = el("option", r.label);
    option.value = r.key;
    return option;
  }));
  $("run").value = runs[0].key;
  choose();
  $("run").addEventListener("change", () => { tour(TOUR.length); choose(); });
  $("find").addEventListener("click", find);
  $("moment").addEventListener("input", showMoment);
  $("back").addEventListener("click", () => { $("moment").value = result.moment; showMoment(); });
  $("tour-start").addEventListener("click", () => { reset(); tour(0); });
  $("reset").addEventListener("click", reset);
  window.addEventListener("resize", () => { if (result) showMoment(); });
}
start();
