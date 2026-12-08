import { REVISIONS } from "./data";
import { Run } from "./engine";
import { groundingProblem } from "./llm";
import { judge, reachableExits, setbacks, travelFt } from "./rules";
import { Finding, Revision, Verdict } from "./types";
import { diff, review } from "./workflow";

export interface EvalClass { name: string; what: string; total: number; passed: number; failures: string[] }

const noSleep = async () => {};
const fresh = (key: string, faults = {}) => new Run(key, faults, noSleep);
const rev = (id: string) => REVISIONS.find((r) => r.id === id)!;
const key = (f: Pick<Finding, "rule" | "element" | "verdict">) => `${f.rule} ${f.element} ${f.verdict}`;

/** Expected values below were worked out by hand from the sample code text, not produced by the code under test. */
const JUDGE_CASES: [string, number, number, "min" | "max", Verdict][] = [
  ["door 32.00 in vs 32 min", 32, 32, "min", "pass"],
  ["door 31.99 in vs 32 min", 31.99, 32, "min", "judgment"],
  ["door 31.00 in vs 32 min", 31, 32, "min", "violation"],
  ["height 35.0 ft vs 35 max", 35, 35, "max", "pass"],
  ["height 35.6 ft vs 35 max", 35.6, 35, "max", "judgment"],
  ["height 36.0 ft vs 35 max", 36, 35, "max", "violation"],
  ["height 20 ft vs 35 max", 20, 35, "max", "pass"],
  ["corridor 42 in vs 44 min", 42, 44, "min", "violation"],
  ["corridor 43.5 in vs 44 min", 43.5, 44, "min", "judgment"],
  ["corridor 48 in vs 44 min", 48, 44, "min", "pass"],
  ["slope 1:8 vs 1:12 max", 0.125, 1 / 12, "max", "violation"],
  ["slope 0.08475 vs 1:12 max", 0.08475, 1 / 12, "max", "judgment"],
  ["slope 1:12 vs 1:12 max", 1 / 12, 1 / 12, "max", "pass"],
  ["1 exit vs 2 min", 1, 2, "min", "violation"],
  ["2 exits vs 2 min", 2, 2, "min", "pass"],
];

const GEOM_REV: Revision = {
  id: "T", label: "t", lot: { x: 0, y: 0, w: 50, h: 100 }, building: { x: 10, y: 20, w: 30, h: 40 }, heightFt: 20,
  rooms: [{ id: "X", name: "X", x: 0, y: 0, w: 6, h: 8, use: "business" }, { id: "C", name: "C", x: 6, y: 0, w: 10, h: 8, use: "corridor" }],
  doors: [{ id: "d1", a: "X", b: "C", x: 6, y: 0, clearIn: 36 }, { id: "d2", a: "C", b: "outside", x: 12, y: 8, clearIn: 36 }], ramps: [],
};

/** Hand-derived: Rev A has 9 findings, Rev B has 3 (one carried over, one new, one softened to a judgment call). */
const EXPECT: Record<string, string[]> = {
  A: ["Z-1 building violation", "Z-2 building west side violation", "E-2 C1 violation", "E-3 R4 violation", "E-3 R6 violation", "E-4 R6 violation", "A-1 D4 violation", "A-2 R3 violation", "A-3 Entrance ramp violation"],
  B: ["Z-4 building violation", "A-1 D4 violation", "A-3 Entrance ramp judgment"],
};

const WANT = [true, true, false, false, false, false];
const SAID = [
  "Door D4 is 30 in clear but the minimum is 32 in.",
  "D4 measures 30 and must be at least 32.",
  "Door D4 is too narrow.",
  "Door D4 is 30 in, the minimum is 36 in.",
  "Door D4 is 30 in clear, the minimum is 32 in, and the fine is 500.",
  "",
];

export async function report(): Promise<EvalClass[]> {
  const out: EvalClass[] = [];
  const add = (name: string, what: string, cases: [string, boolean][]) =>
    out.push({ name, what, total: cases.length, passed: cases.filter((c) => c[1]).length, failures: cases.filter((c) => !c[1]).map((c) => c[0]) });

  add("verdicts", "pass, violation or judgment call at and around each limit", JUDGE_CASES.map(([n, m, r, op, want]) => [`${n}: want ${want}, got ${judge(m, r, op)}`, judge(m, r, op) === want]));

  const s = setbacks({ x: 0, y: 0, w: 50, h: 100 }, { x: 10, y: 20, w: 30, h: 40 });
  const t = travelFt(GEOM_REV, GEOM_REV.rooms[0]);
  add("geometry", "setbacks and walking distance on hand-measured shapes", [
    [`setbacks ${JSON.stringify(s)}`, s.front === 20 && s.rear === 40 && s.west === 10 && s.east === 10],
    [`walk X to the outside ${t}`, Math.abs(t - 15) < 1e-9],
    [`exits reachable from X ${reachableExits(GEOM_REV, "X")}`, reachableExits(GEOM_REV, "X") === 1],
  ]);

  const revCases: [string, boolean][] = [];
  for (const id of ["A", "B"]) {
    const got = (await review(fresh(`eval:${id}`), rev(id))).findings.map(key).sort();
    const want = [...EXPECT[id]].sort();
    revCases.push([`Rev ${id}: want ${want.length} findings, got ${got.length}; missing ${want.filter((w) => !got.includes(w))}; extra ${got.filter((g) => !want.includes(g))}`, JSON.stringify(got) === JSON.stringify(want)]);
  }
  add("revisions", "full review of both revisions against the hand-derived finding list", revCases);

  const a = await review(fresh("d:A"), rev("A"));
  const b = await review(fresh("d:B"), rev("B"));
  const d = diff(a, b);
  add("project memory", "what a resubmission fixed, carried over, added and softened", [
    [`resolved ${d.resolved.length}, want 7`, d.resolved.length === 7],
    [`persisting ${d.persisting.length}, want 1`, d.persisting.length === 1],
    [`added ${d.added.length}, want 1`, d.added.length === 1 && key(d.added[0]) === "Z-4 building violation"],
    [`changed ${d.changed.length}, want 1`, d.changed.length === 1 && d.changed[0].was === "violation"],
  ]);

  const clean = (await review(fresh("w:clean"), rev("A"))).findings.map(key).join("|");
  const flaky = await review(fresh("w:flaky", { "agent:zoning": 1, "agent:egress": 2, "agent:accessibility": 1 }), rev("A"));
  const down = await review(fresh("w:down", { "agent:egress": 99 }), rev("A"));
  const base = fresh("w:replay");
  await review(base, rev("A"));
  const replay = await review(base.resume(), rev("A"));
  const wf: [string, boolean][] = [
    ["flaky agents retried to the same findings", flaky.findings.map(key).join("|") === clean && flaky.events.some((e) => e.status === "retry")],
    ["an agent that stays down leaves the review INCOMPLETE", down.status === "INCOMPLETE" && down.notReviewed.join() === "egress"],
    ["the other agents' findings survive a failed agent", down.findings.length > 0 && down.findings.every((f) => f.agent !== "egress")],
    ["replaying a finished run executes no step", replay.events.length > 0 && replay.events.every((e) => e.status === "cached") && replay.findings.map(key).join("|") === clean],
  ];
  const keep = fresh("w:keep", { "agent:egress": 99 });
  await review(keep, rev("A"));
  const healed = await review(keep.resume(), rev("A"));
  wf.push(["resuming after the outage runs only the failed step", healed.status === "CORRECTIONS REQUIRED" && healed.events.filter((e) => e.status === "ok").map((e) => e.key).join() === "agent:egress"]);
  add("durable workflow", "retries, outage, replay and resume leave results unchanged", wf);

  const f = (await review(fresh("g"), rev("A"))).findings.find((x) => x.rule === "A-1")!;
  add("model sentence check", "a model sentence is used only if it states both numbers and invents none", SAID.map((text, i) => {
    const want = WANT[i];
    const problem = groundingProblem(text, f);
    return [`"${text}": want ${want ? "accept" : "reject"}, got ${problem ?? "accept"}`, (problem === null) === want];
  }));
  return out;
}

export const total = (r: EvalClass[]) => ({ cases: r.reduce((n, c) => n + c.total, 0), passed: r.reduce((n, c) => n + c.passed, 0) });
