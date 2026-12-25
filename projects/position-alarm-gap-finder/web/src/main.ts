import { alarmReason, sweepChart, traceChart } from "./charts";
import {
  type Batch, type Cell, describe, FAULTS, faultOf, gap, GROWTHS, middle, moreTrips, num, outcome, type Point, readLog, type Reply, type Request, REQUIREMENTS, type Row, rows, type Run,
  SCALE_LIMITS, type Scenario, SETTING, type Settings, sizes, START_TESTS, type Test, testCase, TODAY, untested, writeLog,
} from "./model";
import "./style.css";

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const STORE = "position-alarm-gap-finder";
const SWEEP_SIZES = 25, SWEEP_RUNS = 100, GRID_RATES = [0.02, 0.04, 0.05, 0.06, 0.08, 0.1, 0.12, 0.15, 0.2, 0.5];

let settings: Settings = { ...TODAY }, tests: Test[] = [...START_TESTS];
let results = new Map<string, Batch>(), sweep: { fault: number; points: Point[]; settings: Settings } | null = null;
let chosen: number | null = null, trace: { run: Run; scenario: Scenario | null; seed: number; again: boolean; limit: number } | null = null;
let offer: Settings | null = null, resize = 0;

// ---- the filter runs in a worker, one request after the other
let worker: Worker, count = 0;
const waiting = new Map<number, { resolve: (r: Reply) => void; reject: (e: Error) => void }>();
function startWorker() {
  worker = new Worker(new URL("./filter.worker.ts", import.meta.url), { type: "module" });
  worker.onmessage = (e) => {
    const w = waiting.get(e.data.id);
    waiting.delete(e.data.id);
    if (e.data.error) w?.reject(new Error(e.data.error)); else w?.resolve(e.data.reply);
  };
  worker.onerror = () => { for (const w of waiting.values()) w.reject(new Error("the filter stopped")); waiting.clear(); };
}
function ask<T extends Reply>(request: Request): Promise<T> {
  return new Promise((resolve, reject) => {
    waiting.set(++count, { resolve: resolve as (r: Reply) => void, reject });
    worker.postMessage({ id: count, request });
  });
}
const batch = (scenario: Scenario, runs: number, s = settings, search = false) => ask<Batch>({ kind: "batch", settings: s, scenario, runs, search });

/** One piece of work at a time. A newer one makes the older one stop at its next step. */
class Stopped extends Error {}
let job = 0;
async function work(name: string, steps: (check: (done?: string) => void) => Promise<void>) {
  const mine = ++job;
  $("error").hidden = true;
  const check = (done = "") => { if (mine !== job) throw new Stopped(); $("progress").textContent = `${name}${done && `: ${done}`}...`; };
  try {
    check();
    await steps(check);
  } catch (e) {
    if (e instanceof Stopped) return;
    if (!results.size) $("headline").textContent = "The filter did not start.";
    $("error").textContent = `The filter could not run: ${(e as Error).message}. Reload the page to try again.`;
    $("error").hidden = false;
  }
  if (mine === job) { $("progress").textContent = ""; render(); }
}

const runs = () => Number($<HTMLSelectElement>("runs").value);
async function runTests(check: (done?: string) => void) {
  const fresh = new Map<string, Batch>();
  for (const [i, t] of tests.entries()) {
    check(`test ${i + 1} of ${tests.length}`);
    fresh.set(t.id, await batch(t.scenario, runs()));
  }
  check();
  results = fresh;
  if (trace?.scenario) {
    const { scenario, seed } = trace;
    trace = { run: await ask<Run>({ kind: "run", settings, scenario, seed }), scenario, seed, again: true, limit: settings.alertLimit };
  } else if (trace) await judgeRows(trace.run.rows);
}
const doTests = () => work("Running the tests", runTests);

async function runSweep(check: (done?: string) => void) {
  const f = faultOf(Number($<HTMLSelectElement>("fault").value)), points: Point[] = [];
  for (const [i, size] of sizes(f.from, f.to, SWEEP_SIZES).entries()) {
    check(`size ${i + 1} of ${SWEEP_SIZES}`);
    points.push({ size, batch: await batch({ fault: f.fault, size: size * f.scale, ...f.base }, SWEEP_RUNS) });
  }
  check();
  sweep = { fault: f.fault, points, settings };
  const worst = gap(points)?.worst;
  chosen = null;
  if (worst) await show(worst.size);
}
const doSweep = () => work("Looking between the tests", runSweep);

async function show(size: number) {
  const f = faultOf(sweep!.fault), p = sweep!.points.find((x) => x.size === size)!;
  chosen = size;
  await showRun({ fault: f.fault, size: size * f.scale, ...f.base }, p.batch.seed, sweep!.settings);
}
async function showRun(scenario: Scenario, seed: number, s = settings) {
  trace = { run: await ask<Run>({ kind: "run", settings: s, scenario, seed }), scenario, seed, again: false, limit: s.alertLimit };
}

function addWorst() {
  const f = faultOf(sweep!.fault), worst = untested(gap(sweep!.points)!, tests, sweep!.fault);
  if (!worst) return;
  action = () => {}; // a second quick press must not add a second test
  const scenario = { fault: f.fault, size: worst.size * f.scale, ...f.base };
  tests = [...tests, { id: `T${Math.max(...tests.map((t) => Number(t.id.slice(1)))) + 1}`, scenario, found: true }];
  $("copied").textContent = "";
  offer = null; cells.grid = [];
  return doTests();
}

const cells: { grid: Cell[][]; pick: [number, number] | null } = { grid: [], pick: null };
const find = () => work("Trying settings", async (check) => {
  cells.grid = GROWTHS.map(() => SCALE_LIMITS.map(() => "todo"));
  cells.pick = null;
  offer = null;
  const drift = faultOf(1).base;
  // Fault-free first: settings that stop good vehicles are out after a few trips.
  const all = [...tests.map((t) => t.scenario), ...GRID_RATES.map((size) => ({ fault: 1, size, ...drift }))];
  let done = 0;
  for (const [i, growth] of GROWTHS.entries()) {
    for (const [j, scaleLimit] of SCALE_LIMITS.entries()) {
      check(`${++done} of ${GROWTHS.length * SCALE_LIMITS.length}`);
      const s = { ...settings, growth, scaleLimit };
      let cell: Cell = "pass";
      for (const trips of [40, 300]) {
        for (const scenario of all) {
          if (cell !== "pass") break;
          const b = await batch(scenario, trips, s, true);
          if (scenario.fault ? b.missed : b.alarms || b.p95 > 0.3) cell = scenario.fault ? "miss" : "alarm";
          check(`${done} of ${GROWTHS.length * SCALE_LIMITS.length}`);
        }
      }
      cells.grid[i][j] = cell;
      renderGrid();
    }
  }
  cells.pick = middle(cells.grid);
  if (cells.pick) offer = { ...settings, growth: GROWTHS[cells.pick[0]], scaleLimit: SCALE_LIMITS[cells.pick[1]] };
});
const today = () => { settings = { ...TODAY }; offer = null; cells.grid = []; renderSettings(); return doTests(); };
const useOffer = () => {
  settings = offer!;
  offer = null;
  $<HTMLSelectElement>("fault").value = "1";
  renderSettings();
  return work("Checking the new settings", async (check) => { await runTests(check); await runSweep(check); });
};

// ---- drawing
const cell = (text: string, tag = "td", cls = "") => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e; };
const line = (...cs: HTMLElement[]) => { const e = document.createElement("tr"); e.append(...cs); return e; };
const same = (a: Settings, b: Settings) => JSON.stringify(a) === JSON.stringify(b);

let action: () => unknown = () => {};
function say(tone: "" | "good" | "bad", headline: string, detail: string, button = "", act: () => unknown = () => {}) {
  $("verdict").className = `verdict ${tone}`;
  $("headline").textContent = headline;
  $("detail").textContent = detail;
  $("next").hidden = !button;
  $("next").textContent = button;
  action = act;
}

function renderVerdict(all: Row[]) {
  const bad = all.filter((r) => r.mark === "Fail"), open = all.filter((r) => r.mark === "Not shown yet");
  const current = sweep && same(sweep.settings, settings) ? sweep : null;
  const hole = current && gap(current.points);
  if (offer) return say("", "Settings found that pass each test and leave no gap in the ten drift rates tried.", `Let the bound grow by ${offer.growth} m/s while one position source is left, and stop believing wheel corrections above ${offer.scaleLimit}%.`, "Use these settings", useOffer);
  const shown = hole && bad.some((r) => r.test.scenario.fault === current.fault);
  if (hole && !shown && untested(hole, tests, current.fault)) {
    const f = faultOf(current.fault);
    return say("bad", `Up to ${hole.worst.batch.worst.toFixed(1)} m in the wrong place, and no alarm in time.`,
      `${f.name} from ${hole.from} to ${hole.to} ${f.unit} gets past the filter. No test shows it.`, tests.some((t) => t.scenario.fault === f.fault && t.scenario.size === hole.worst.size * f.scale) ? "Add the next worst as a test" : "Add the worst one as a test", addWorst);
  }
  if (bad.length) {
    if (cells.grid.length && !cells.pick && !cells.grid.flat().includes("todo")) {
      return say("bad", `None of the ${cells.grid.flat().length} combinations passes. Still failing: ${bad.map((r) => r.test.id).join(", ")}.`,
        "These two settings are not enough. Change another one below, or change the sensors.", "Back to today's settings", today);
    }
    const quiet = bad.every((r) => r.requirement === "LOC-3"), slow = quiet && bad.every((r) => r.test.scenario.fault === 1);
    return say("bad", `${bad.length} of ${all.length} checks ${bad.length === 1 ? "fails" : "fail"}: ${bad.map((r) => r.test.id).join(", ")}.`,
      slow ? "The filter follows a slow error and takes it for a wrong wheel size. Two settings can catch that, and both cost something: too tight, and good vehicles stop."
        : quiet ? "The position was past the alert limit and no alarm came in time. The search tries two of the settings below."
        : "With these settings good vehicles stop, or the position is not accurate enough.", "Find settings that pass", find);
  }
  if (open.length) {
    const more = moreTrips(runs()), which = `${open.length} of ${all.length} checks`;
    if (!more) return say("", `${which} ${open.length === 1 ? "is" : "are"} too close to 1% to call: ${open.map((r) => r.test.id).join(", ")}.`, `With ${runs()} trips the real rate could still be 1% or more, so the check does not pass.`, "Find settings that pass", find);
    return say("", `${which} saw too few trips to pass.`, "The real rate could still be 1% or more. Take more trips for each test.", `Take ${more} trips for each test`, () => { $<HTMLSelectElement>("runs").value = String(more); return doTests(); });
  }
  if (hole) return say("bad", `All ${all.length} checks pass, but some sizes of ${faultOf(current.fault).name} still miss alarms.`, "Each of those sizes has a test, and its rate is under 1%. The red points show where they are.", "Find settings that pass", find);
  const drift = tests.filter((t) => t.scenario.fault === 1).map((t) => t.scenario.size).sort((a, b) => a - b).map(num);
  const rates = [drift.slice(0, -1).join(", "), drift.at(-1)].join(" and ");
  if (current && current.fault !== 1 && !tests.some((t) => t.found)) return say("", `No gap at the ${SWEEP_SIZES} sizes of ${faultOf(current.fault).name} tried.`, `UWB drift is tested at ${rates} m/s. What happens in between is not tested.`, "Look at UWB drift", () => { $<HTMLSelectElement>("fault").value = "1"; return doSweep(); });
  if (current) return say("good", `All ${all.length} checks pass, and no gap at the ${SWEEP_SIZES} sizes of ${faultOf(current.fault).name} tried.`, "A gap narrower than the steps between those sizes could still be there. Hardware in the loop and track tests come next.");
  return say("", `All ${all.length} checks pass.`, `UWB drift is tested at ${rates} m/s. What happens in between is not tested.`, "Look between the tests", doSweep);
}

function render() {
  const all = tests.flatMap((t) => (results.has(t.id) ? rows(t, results.get(t.id)!) : []));
  if (!all.length) return;
  renderVerdict(all);
  save();
  const head = document.createElement("thead"), body = document.createElement("tbody");
  head.append(line(...["Test", "What happens", "Requirement", "Seen", "Could be", "Result", ""].map((t) => cell(t, "th"))));
  body.append(...all.map((r) => {
    const see = cell("");
    if (r.requirement !== "LOC-2") {
      const b = document.createElement("button");
      b.type = "button"; b.className = "quiet"; b.textContent = "Show worst trip";
      b.onclick = () => work("Driving one trip", async () => { chosen = null; await showRun(r.test.scenario, results.get(r.test.id)!.seed); }).then(() => $("tracebox").scrollIntoView({ block: "start" }));
      see.append(b);
    }
    return line(cell(r.test.id), cell(describe(r.test.scenario)), cell(r.requirement), cell(r.seen), cell(r.could && `up to ${r.could}`), cell(r.mark, "td", `mark ${r.mark.split(" ")[0]}`), see);
  }));
  $("tests").replaceChildren(head, body);
  $<HTMLTextAreaElement>("case").value = tests.filter((t) => t.found).map((t) => testCase(t, settings)).join("\n\n");
  $("casebox").hidden = !tests.some((t) => t.found);
  renderSweep();
  renderTrace();
  renderGrid();
}

function renderSweep() {
  $("sweepnumbers").hidden = !sweep;
  if (!sweep) { $("sweepchart").replaceChildren(); return; }
  const f = faultOf(sweep.fault), hole = gap(sweep.points), old = !same(sweep.settings, settings);
  $("sweeptext").textContent = (old ? "This chart was made with other settings. Look again to bring it up to date. " : "")
    + (hole ? `Red: at least one of ${SWEEP_RUNS} trips was off by more than the alert limit with no alarm in time. Green lines are your tests. Press a size to see its worst trip.`
      : `No missed alarm in ${SWEEP_RUNS} trips at each of ${SWEEP_SIZES} sizes. Green lines are your tests.`);
  const tested = tests.filter((t) => t.scenario.fault === f.fault).map((t) => ({ id: t.id, size: t.scenario.size / f.scale }));
  sweepChart($("sweepchart"), sweep.points, tested, sweep.settings.alertLimit, f, chosen, (p) => work("Driving one trip", () => show(p.size)));
  $("sweeptable").replaceChildren(line(...[`${f.name}, ${f.unit}`, "Missed alarms", "Largest error before an alarm", ""].map((t) => cell(t, "th"))),
    ...sweep.points.map((p) => line(cell(String(p.size)), cell(`${p.batch.missed} of ${p.batch.runs}`), cell(`${p.batch.worst.toFixed(2)} m`), showButton(p))));
}

function showButton(p: Point) {
  const td = cell(""), b = document.createElement("button");
  b.type = "button"; b.className = "quiet"; b.textContent = "Show worst trip";
  b.onclick = () => work("Driving one trip", () => show(p.size));
  td.append(b);
  return td;
}

function renderTrace() {
  $("tracebox").hidden = !trace;
  if (!trace) return;
  const { run, scenario, again, limit } = trace;
  $("tracetitle").textContent = scenario ? `${again ? "The same trip, run again" : "Worst trip"}: ${describe(scenario)}` : "Your log";
  $("tracetext").textContent = `${outcome(run, limit, scenario?.fault !== 0)} Largest error ${run.alarmAt < 0 ? "" : "before the alarm "}${run.worst.toFixed(2)} m.`
    + (run.alarmAt >= 0 ? ` Alarm at ${run.alarmAt.toFixed(1)} s${scenario ? `: ${alarmReason(run)}` : ""}.` : "");
  traceChart($("trace"), run, limit, scenario);
  $("download").hidden = !scenario;
}

function renderGrid() {
  $("gridbox").hidden = !cells.grid.length;
  if (!cells.grid.length) return;
  const passing = cells.grid.flat().filter((c) => c === "pass").length;
  $("gridtext").textContent = cells.grid.flat().includes("todo") ? "Combinations marked ... are not tried yet." : cells.pick
    ? `${passing} of ${GROWTHS.length * SCALE_LIMITS.length} combinations pass. The framed one has the most passing neighbours, so it leaves the most room.`
    : "No combination passes. Change another setting, such as the alert limit, or change the sensors.";
  const word = { pass: "passes", miss: "misses", alarm: "false alarm", todo: "..." };
  const over = cell("Largest wheel correction still believed", "th") as HTMLTableCellElement;
  over.colSpan = SCALE_LIMITS.length;
  $("grid").replaceChildren(line(cell("", "th"), over), line(cell("Bound growth, m/s", "th"), ...SCALE_LIMITS.map((s) => cell(`${s}%`, "th"))),
    ...GROWTHS.map((g, i) => line(cell(String(g), "th"), ...SCALE_LIMITS.map((_, j) => cell(word[cells.grid[i][j]], "td", `${cells.grid[i][j]}${cells.pick?.[0] === i && cells.pick[1] === j ? " chosen" : ""}`)))));
}

function renderSettings() {
  $("settings").replaceChildren(...SETTING.map((d) => {
    const label = document.createElement("label"), input = document.createElement("input"), unit = document.createElement("span");
    Object.assign(input, { type: "number", min: String(d.min), max: String(d.max), step: "any", value: String(settings[d.key]) });
    unit.textContent = `${d.unit}, today ${TODAY[d.key]}`;
    input.onchange = () => {
      const v = Number(input.value);
      if (input.value === "" || !(v >= d.min && v <= d.max)) {
        unit.textContent = `Enter ${d.min} to ${d.max}. Still using ${settings[d.key]}.`;
        unit.style.color = "var(--red)";
        return;
      }
      settings = { ...settings, [d.key]: v };
      offer = null; cells.grid = [];
      renderSettings();
      void doTests();
    };
    label.append(d.label, input, unit);
    return label;
  }));
}

function save() { try { localStorage.setItem(STORE, JSON.stringify({ settings, tests })); } catch { /* storage is off */ } }
function restore() {
  try {
    const kept = JSON.parse(localStorage.getItem(STORE) ?? "null");
    const fine = kept && SETTING.every((d) => kept.settings[d.key] >= d.min && kept.settings[d.key] <= d.max)
      && kept.tests.length >= START_TESTS.length && kept.tests.every((t: Test) => /^T\d+$/.test(t.id) && [0, 1, 2, 3, 4].includes(t.scenario.fault) && Object.values(t.scenario).every(Number.isFinite));
    if (fine) { settings = kept.settings; tests = kept.tests; }
  } catch { /* unreadable: start from the sample */ }
}

async function judgeRows(log: Float64Array) {
  const { alertLimit: limit, timeToAlarm: time } = settings;
  trace = { run: await ask<Run>({ kind: "log", rows: log, limit, time }), scenario: null, seed: 0, again: false, limit };
}
async function judge(text: string) {
  $("logerror").hidden = true;
  try {
    const log = readLog(text);
    chosen = null;
    await judgeRows(log);
    renderTrace();
    $("tracebox").scrollIntoView({ block: "start" });
  } catch (e) {
    if (trace && !trace.scenario) { trace = null; renderTrace(); } // the last log's answer is not about these lines
    $("logerror").textContent = (e as Error).message;
    $("logerror").hidden = false;
  }
}

$("next").onclick = () => action();
$("sweep").onclick = doSweep;
$("find").onclick = find;
$("runs").onchange = doTests;
$("today").onclick = today;
$("judge").onclick = () => judge($<HTMLTextAreaElement>("log").value);
$<HTMLInputElement>("file").onchange = async (e) => {
  const input = e.target as HTMLInputElement, file = input.files?.[0];
  if (!file) return;
  if (file.size > 5_000_000) { $("logerror").textContent = "The file is larger than 5 MB. Cut it to the part you want judged."; $("logerror").hidden = false; return; }
  const text = await file.text();
  $<HTMLTextAreaElement>("log").value = text.length > 200_000 ? "" : text;
  input.value = "";
  await judge(text);
};
$("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([writeLog(trace!.run.rows)], { type: "text/csv" }));
  a.download = "trip-log.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$("copy").onclick = async () => {
  const box = $<HTMLTextAreaElement>("case");
  try { await navigator.clipboard.writeText(box.value); $("copied").textContent = "Copied."; } catch { box.select(); $("copied").textContent = "Selected. Press Ctrl+C to copy."; }
};
$("reset").onclick = () => {
  settings = { ...TODAY }; tests = [...START_TESTS]; results = new Map(); sweep = null; trace = null; chosen = null; offer = null; cells.grid = []; cells.pick = null;
  $<HTMLSelectElement>("runs").value = "300"; $<HTMLSelectElement>("fault").value = "1"; $<HTMLTextAreaElement>("log").value = "";
  $("logerror").hidden = true; $("sweeptext").textContent = "";
  renderSettings();
  void doTests();
  scrollTo({ top: 0 });
};
addEventListener("resize", () => { clearTimeout(resize); resize = setTimeout(() => { if (results.size) { renderSweep(); renderTrace(); } }, 150); });

$("fault").append(...FAULTS.map((f) => new Option(f.name, String(f.fault))));
$("requirements").append(...Object.entries(REQUIREMENTS).map(([id, text]) => cell(`${id}: ${text}`, "li")));
startWorker();
restore();
renderSettings();
void doTests();
