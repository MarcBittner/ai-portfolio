export interface Settings { gate: number; growth: number; scaleLimit: number; rejectTime: number; alertLimit: number; timeToAlarm: number; sigmas: number }
export interface Scenario { fault: number; size: number; start: number; length: number; gapStart: number; gapLength: number }
export interface Batch { runs: number; missed: number; alarms: number; p95: number; worst: number; delay: number; seed: number; missedCouldBe: number; alarmsCouldBe: number }
export interface Run { missed: boolean; alarmAt: number; worst: number; rows: Float64Array }
export type Request =
  | { kind: "batch"; settings: Settings; scenario: Scenario; runs: number; search?: boolean }
  | { kind: "run"; settings: Settings; scenario: Scenario; seed: number }
  | { kind: "log"; rows: Float64Array; limit: number; time: number };
export type Reply = Batch | Run;

export interface Test { id: string; scenario: Scenario; found?: boolean }

export const TODAY: Settings = { gate: 4, growth: 0, scaleLimit: 5, rejectTime: 1, alertLimit: 1, timeToAlarm: 0.5, sigmas: 5 };

export const SETTING: { key: keyof Settings; label: string; unit: string; min: number; max: number; step: number }[] = [
  { key: "growth", label: "Bound grows while one position source is left", unit: "m/s", min: 0, max: 1, step: 0.005 },
  { key: "scaleLimit", label: "Largest wheel correction still believed", unit: "% of speed", min: 0.1, max: 20, step: 0.05 },
  { key: "gate", label: "Throw a reading away beyond", unit: "sigmas", min: 1, max: 20, step: 0.1 },
  { key: "rejectTime", label: "Alarm after a source is thrown away for", unit: "s", min: 0.1, max: 30, step: 0.1 },
  { key: "sigmas", label: "Width of the claimed bound", unit: "sigmas", min: 1, max: 10, step: 0.5 },
  { key: "alertLimit", label: "Alert limit", unit: "m", min: 0.2, max: 10, step: 0.1 },
  { key: "timeToAlarm", label: "Time to alarm", unit: "s", min: 0, max: 10, step: 0.1 },
];

const base = { start: 22, length: 26, gapStart: 20, gapLength: 30 };
/** Faults with the range a sweep covers. `scale` turns the shown number into the size the filter bench takes. */
export const FAULTS = [
  { fault: 1, name: "UWB drift", unit: "m/s", from: 0.01, to: 1, scale: 1, base },
  { fault: 2, name: "UWB jump", unit: "m", from: 0.1, to: 5, scale: 1, base: { ...base, length: 20 } },
  { fault: 3, name: "Wheel slip", unit: "% of speed", from: 1, to: 60, scale: 0.01, base: { ...base, length: 3 } },
  { fault: 4, name: "Lidar matches the wrong bay", unit: "m", from: 0.1, to: 5, scale: 1, base: { ...base, start: 36, length: 10, gapLength: 12 } },
];
export const faultOf = (n: number) => FAULTS.find((f) => f.fault === n)!;

export const START_TESTS: Test[] = [
  { id: "T1", scenario: { fault: 0, size: 0, start: 0, length: 0, gapStart: 20, gapLength: 12 } },
  { id: "T2", scenario: { fault: 1, size: 0.02, ...base } },
  { id: "T3", scenario: { fault: 1, size: 0.5, ...base } },
  { id: "T4", scenario: { fault: 2, size: 3, ...faultOf(2).base } },
  { id: "T5", scenario: { fault: 3, size: 0.3, ...faultOf(3).base } },
  { id: "T6", scenario: { fault: 4, size: 2.5, ...faultOf(4).base } },
];

export const num = (v: number) => String(+v.toPrecision(2));
export function describe(s: Scenario): string {
  if (!s.fault) return `Normal trip, ${num(s.gapLength)} s without lidar`;
  const f = faultOf(s.fault);
  return `${f.name}, ${num(s.size / f.scale)}${f.unit.startsWith("%") ? "" : " "}${f.unit}`;
}

export const REQUIREMENTS = {
  "LOC-1": "Without a fault, 95% of position errors are within 0.30 m",
  "LOC-2": "Without a fault, fewer than 1% of trips raise an alarm",
  "LOC-3": "Past the alert limit, the alarm comes in time; fewer than 1% of faulty trips miss it",
};
export type Mark = "Pass" | "Fail" | "Not shown yet";
export interface Row { test: Test; requirement: keyof typeof REQUIREMENTS; seen: string; could: string; mark: Mark }

/** A clean count is not enough: with few runs a bad rate can hide, so the highest rate that still fits must be under 1%. */
export function markRate(failures: number, runs: number, couldBe: number): Mark {
  if (couldBe < 0.01) return "Pass";
  return failures / runs >= 0.01 ? "Fail" : "Not shown yet";
}
export const percent = (v: number) => `${v >= 0.1 ? Math.round(v * 100) : +(v * 100).toFixed(2)}%`;

export function rows(test: Test, b: Batch): Row[] {
  if (test.scenario.fault) {
    return [{ test, requirement: "LOC-3", seen: `${b.missed} of ${b.runs} missed`, could: percent(b.missedCouldBe), mark: markRate(b.missed, b.runs, b.missedCouldBe) }];
  }
  return [
    { test, requirement: "LOC-1", seen: `95% within ${b.p95.toFixed(2)} m`, could: "", mark: b.p95 <= 0.3 ? "Pass" : "Fail" },
    { test, requirement: "LOC-2", seen: `${b.alarms} of ${b.runs} alarmed`, could: percent(b.alarmsCouldBe), mark: markRate(b.alarms, b.runs, b.alarmsCouldBe) },
  ];
}

export function sizes(from: number, to: number, count: number): number[] {
  return Array.from({ length: count }, (_, i) => +(from * (to / from) ** (i / (count - 1))).toPrecision(2));
}

export interface Point { size: number; batch: Batch }
/** The widest run of neighbouring sizes with missed alarms, and the size inside it with the largest error. */
export interface Gap { from: number; to: number; worst: Point; points: Point[] }
export function gap(points: Point[]): Gap | null {
  let best: Point[] = [], run: Point[] = [];
  for (const p of points) {
    run = p.batch.missed ? [...run, p] : [];
    if (run.length > best.length) best = run;
  }
  if (!best.length) return null;
  return { from: best[0].size, to: best.at(-1)!.size, worst: worstOf(best), points: best };
}
const worstOf = (points: Point[]) => points.reduce((a, b) => (b.batch.worst > a.batch.worst ? b : a));
/** The worst size of the gap that has no test yet. */
export function untested(hole: Gap, tests: Test[], fault: number): Point | null {
  const f = faultOf(fault), left = hole.points.filter((p) => !tests.some((t) => t.scenario.fault === fault && t.scenario.size === p.size * f.scale));
  return left.length ? worstOf(left) : null;
}
export const moreTrips = (now: number) => [300, 1000].find((n) => n > now) ?? null;

/** What happened on one trip. `fault` is false when nothing was wrong with the sensors. */
export function outcome(run: Run, limit: number, fault: boolean): string {
  const { rows: r, alarmAt } = run;
  if (run.missed) return alarmAt < 0 ? "The alarm was missed." : "The alarm came too late.";
  if (alarmAt < 0) return Math.abs(r[r.length - 3]) > limit ? "The log ends past the alert limit, before the time to alarm ran out. It cannot be judged." : "No alarm, and none was needed.";
  if (!fault) return "False alarm: nothing was wrong on this trip.";
  for (let i = 0; i < r.length && r[i] <= alarmAt; i += 4) if (Math.abs(r[i + 1]) > limit) return "The alarm came in time.";
  return "The alarm came before the error passed the alert limit.";
}

export const GROWTHS = [0, 0.02, 0.04, 0.05, 0.06, 0.065, 0.07, 0.08];
export const SCALE_LIMITS = [0.3, 0.4, 0.45, 0.5, 0.55, 0.6, 0.8, 5];
export type Cell = "pass" | "miss" | "alarm" | "todo";
/** Among the settings that pass, the one with most passing neighbours: a small change in the vehicle should not end it. */
export function middle(grid: Cell[][]): [number, number] | null {
  let best: [number, number] | null = null, most = -1;
  grid.forEach((line, i) => line.forEach((cell, j) => {
    if (cell !== "pass") return;
    let near = 0;
    for (const a of [-1, 0, 1]) for (const b of [-1, 0, 1]) near += grid[i + a]?.[j + b] === "pass" ? (a && b ? 1 : 2) : 0;
    if (near > most) { most = near; best = [i, j]; }
  }));
  return best;
}

export class LogError extends Error {}
export const MOST_ROWS = 50_000;
/** time, true position, estimated position, claimed bound, alarm (0 or 1); comma, semicolon or tab. */
export function readLog(text: string): Float64Array {
  const out: number[] = [];
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/);
  let last = -Infinity;
  lines.forEach((line, i) => {
    if (!line.trim() || line.startsWith("#")) return;
    const cells = line.split(/[,;\t]/).map((c) => c.trim());
    if (!out.length && cells.length >= 5 && cells.slice(0, 4).every((c) => c !== "" && Number.isNaN(Number(c)))) return; // the heading
    const alarm = { "0": 0, "1": 1, false: 0, true: 1 }[cells[4]?.toLowerCase()];
    const [t, truth, estimate, bound] = cells.slice(0, 4).map((c) => (c === "" ? NaN : Number(c)));
    if (cells.length !== 5) throw new LogError(`Line ${i + 1} has ${cells.length} ${cells.length === 1 ? "cell" : "cells"}, not 5.`);
    if (![t, truth, estimate, bound].every(Number.isFinite)) throw new LogError(`Line ${i + 1}: the first four cells must be numbers.`);
    if (alarm === undefined) throw new LogError(`Line ${i + 1}: alarm must be 0 or 1.`);
    if (t <= last) throw new LogError(`Line ${i + 1}: time must go up from line to line.`);
    last = t;
    out.push(t, estimate - truth, bound, alarm);
    if (out.length > MOST_ROWS * 4) throw new LogError(`The log has more than ${MOST_ROWS} lines. Cut it to the part you want judged.`);
  });
  if (out.length < 8) throw new LogError("The log needs at least two lines of data.");
  return Float64Array.from(out);
}
export function writeLog(rows: Float64Array): string {
  const lines = ["time_s,true_m,estimated_m,bound_m,alarm"];
  for (let i = 0; i < rows.length; i += 4) lines.push(`${rows[i].toFixed(2)},0,${rows[i + 1].toFixed(4)},${rows[i + 2].toFixed(4)},${rows[i + 3] ? 1 : 0}`);
  return lines.join("\n");
}

export const ALARMS = ["", "claimed bound past the alert limit", "UWB thrown away too long", "lidar thrown away too long", "wheel sensor thrown away too long", "wheel correction not believable"];

export function testCase(test: Test, s: Settings): string {
  const c = test.scenario, f = faultOf(c.fault);
  return [
    `Test ${test.id}: ${describe(c)}`,
    `Verifies: LOC-3. ${REQUIREMENTS["LOC-3"]}.`,
    `Start: vehicle at 10 m/s, position known, lidar and UWB both in use.`,
    `Steps: 1. At ${c.gapStart} s remove lidar matches for ${c.gapLength} s. 2. At ${c.start} s apply: ${f.name} of ${num(c.size / f.scale)} ${f.unit}, for ${c.length} s.`,
    `Pass: the position is not more than ${s.alertLimit} m off for longer than ${s.timeToAlarm} s without an alarm.`,
    `Simulation: 300 runs, no miss.`,
    `Hardware in the loop: replay the same fault into the real sensor inputs. Record message delay, which this simulation does not model.`,
    `Track: one run at walking speed with a surveyed reference, to confirm that the fault is injected as described.`,
  ].join("\n");
}
