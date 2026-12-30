const $ = id => document.getElementById(id);
const pct = v => (100 * v).toFixed(1) + "%";
const points = v => (v > 0 ? "+" : "") + (100 * v).toFixed(1);
const small = p => p < 0.001 ? "below 0.001" : p.toFixed(3);
let last = null;

async function call(path, body) {
  const r = await fetch(path, body && {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const d = await r.json();
  if (!r.ok) throw new Error(d.error);
  return d;
}

function add(parent, tag, text, cls) {
  const e = document.createElement(tag);
  if (text) e.textContent = text;
  if (cls) e.className = cls;
  parent.append(e);
  return e;
}

const words = {holds: ["Holds", "holds"], weak: ["Depends on a few tasks", "weak"], "not shown": ["Not shown", "none"]};

function card(row, scale) {
  const c = add($("cards"), "div", "", "card");
  add(c, "h3", row.outcome);
  const [label, cls] = words[row.verdict];
  add(c, "span", label, "verdict " + cls);
  for (const arm of row.arms) {
    const [lo, hi] = arm.interval;
    add(c, "div", `${arm.condition}: ${arm.events} of ${arm.trials} = ${pct(arm.rate)} (${pct(lo)} to ${pct(hi)})`);
    const bar = add(c, "div", "", "bar");
    const span = add(bar, "i");
    span.style.left = pct(lo / scale);
    span.style.width = pct((hi - lo) / scale);
    add(bar, "b").style.left = pct(arm.rate / scale);
  }
  add(c, "div", `Gap: ${points(row.difference)} points (${points(row.interval[0])} to ${points(row.interval[1])}), adjusted p ${small(row.p_adjusted)}.`);
  add(c, "div", row.task_interval
    ? `Redrawing whole tasks: ${points(row.task_interval[0])} to ${points(row.task_interval[1])} points. Higher on ${row.tasks_higher} of ${row.tasks} tasks, lower on ${row.tasks_lower}.`
    : "Only one task, so the gap cannot be checked across tasks.");
}

function stale() { last = null; $("result").hidden = true; $("grader-out").textContent = ""; }

async function run() {
  $("error").textContent = "";
  stale();
  $("run").disabled = true;
  try {
    last = await call("/api/analyse", {trials: $("trials").value});
  } catch (e) {
    $("error").textContent = e.message;
    return;
  } finally {
    $("run").disabled = false;
  }
  const [a, b] = last.conditions;
  const held = last.results.filter(r => r.verdict === "holds").length;
  $("summary").textContent = `${last.trials} runs. Gaps are "${b}" minus "${a}". ${held} of ${last.results.length} gaps hold.`;
  $("cards").replaceChildren();
  const scale = Math.min(1, Math.max(...last.results.flatMap(r => r.arms.map(x => x.interval[1]))) * 1.05);
  last.results.forEach(r => card(r, scale));
  $("outcome").replaceChildren(...last.results.map((r, i) => new Option(r.outcome, i)));
  $("result").hidden = false;
}

const number = id => $(id).value.trim() === "" ? null : Number($(id).value);

async function correct() {
  const out = $("grader-out");
  out.className = "";
  if (!last) await run();
  if (!last) return;
  const [x, y] = last.results[$("outcome").value].arms;
  const body = {x0: x.events, n0: x.trials, x1: y.events, n1: y.trials};
  for (const k of ["caught", "real", "flagged", "clean"]) body[k] = number(k);
  try {
    const d = await call("/api/grader", body);
    const [lo, hi] = d.interval;
    out.textContent = `Corrected rates: ${pct(d.corrected[0])} and ${pct(d.corrected[1])} (graded: ${pct(d.raw[0])} and ${pct(d.raw[1])}). Corrected gap ${points(d.difference)} points, ${points(lo)} to ${points(hi)}. ` +
      (lo > 0 || hi < 0 ? "The gap survives the grader's mistakes." : "With the grader's mistakes counted, the gap could be zero.");
  } catch (e) {
    out.textContent = e.message;
    out.className = "bad";
  }
}

async function plan() {
  const out = $("plan-out");
  out.className = "";
  out.textContent = "Simulating…";
  try {
    const d = await call("/api/plan", {base: number("base"), other: number("other"), power: number("power")});
    out.textContent = `${d.per_condition} independent runs in each setting.` +
      (d.simulated_power === null ? " Too many to simulate here." : ` In ${d.runs} simulated studies of that size the gap was detected ${pct(d.simulated_power)} of the time.`) +
      " Repeats of one task count for less than one run each.";
  } catch (e) {
    out.textContent = e.message;
    out.className = "bad";
  }
}

async function restore() {
  $("trials").value = (await call("/api/sample")).trials;
  $("error").textContent = "";
  stale();
}

$("run").onclick = run;
$("correct").onclick = correct;
$("plan").onclick = plan;
$("reset").onclick = restore;
$("trials").oninput = stale;

const steps = [
  ["setup", "These are 480 made-up runs: 30 tasks, each in two settings. Press Check the gap."],
  ["result", "Each card shows both rates with their uncertainty. A gap holds only if it passes the test and survives redrawing whole tasks."],
  ["grader", "A program labelled these runs and can be wrong. Press Correct the rates."],
  ["planner", "Before the next study, press Count the runs needed to see how big it must be."],
];
let step = 0;
function clearFocus() { document.querySelectorAll(".focus").forEach(e => e.classList.remove("focus")); }
function guide() {
  const [target, text] = steps[step];
  $("tour").hidden = false;
  $("tour-text").textContent = `${step + 1} of ${steps.length}. ${text}`;
  $("tour-next").textContent = step === steps.length - 1 ? "Finish" : "Next";
  clearFocus();
  if (!$(target).hidden) { $(target).classList.add("focus"); $(target).scrollIntoView({behavior: "smooth", block: "start"}); }
}
function endTour() { $("tour").hidden = true; clearFocus(); }
$("tour-start").onclick = () => { step = 0; guide(); };
$("tour-next").onclick = async () => {
  if (++step >= steps.length) return endTour();
  if (step === 1 && !last) await run();
  guide();
};
$("tour-end").onclick = endTour;

restore();
