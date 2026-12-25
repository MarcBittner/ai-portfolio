import { expect, test } from "vitest";
import { best, indexOf, lastDays, lateness, run, waiting } from "./engine";
import { sample } from "./sample";
import { fromTables, toTables } from "./tables";

test("a program comes back from its tables as it went out", () => {
  const p = sample();
  const back = fromTables(...toTables(p), p.start);
  expect(lateness(back, [])).toEqual(new Map(back.initiatives.map((i, n) => [i.id, [...lateness(p, []).values()][n]])));
  expect(back.options.map((o) => [o.label, o.kind, o.lead, o.amount, o.cost_k, o.uses, o.decider])).toEqual(
    p.options.map((o) => [o.label, o.kind, o.lead, o.amount, o.cost_k, o.uses, o.decider]));
  expect(back.initiatives.map((i) => i.update)).toEqual(p.initiatives.map((i) => i.update));
});

const HEAD = "initiative,task,days,after,promised,week_costs_k";
test.each([
  ["", "is empty"],
  ["x,y\n1,2", "Missing: initiative, task, days"],
  [`${HEAD}\nA,Build,x,,,`, "Line 2: days"],
  [`${HEAD}\nA,Build,3,,,\nA,Launch,2,Bild,2027-02-01,10`, "Line 3: there is no task 'Bild'"],
  [`${HEAD}\nA,Build,3,,,`, "A has no line with a promised date"],
  [`${HEAD}\nA,Build,3,,2027-01-20,1\nA,Launch,3,,2027-01-21,1`, "Line 3: A already has a promised date"],
  [`${HEAD}\nA,Build,3,,soon,1`, "Line 2: promised"],
  [`${HEAD}\nA,Build,3,,2027-02-30,1`, "Line 2: promised"],
  [`${HEAD}\nA,Build,3,Launch,,\nA,Launch,3,Build,2027-01-21,1`, "circle"],
  [`${HEAD}\nA,Build,3,,2027-01-20,1\nA,Build,3,,,`, "Line 3: the task 'Build' is there twice"],
  [`${HEAD}\nA,Build,3`, "Line 2 has 3 cells"],
  [`${HEAD}\nA,${"B".repeat(121)},3,,2027-01-20,1`, "Line 2: names can have at most 120 characters"],
  [`${HEAD}\nA,"Build,3,,2027-01-20,1`, "quote"],
])("a wrong table gets its line and a reason: %s", (tasks, says) => {
  expect(() => fromTables(tasks, "", "2027-01-11")).toThrow(says);
});

test("options are checked against the tasks", () => {
  const tasks = `${HEAD}\nA,Build,9,,,\nA,Launch,1,Build,2027-01-20,50`;
  const o = "task,action,decision,decider,lead,amount,cost_k\n";
  expect(() => fromTables(tasks, `${o}Built,cut,x,y,1,2,3`, "2027-01-11")).toThrow("Options, line 2: there is no task 'Built'");
  expect(() => fromTables(tasks, `${o}Build,pray,x,y,1,2,3`, "2027-01-11")).toThrow("cut, help or skip");
  expect(() => fromTables(tasks, `${o}Launch,skip,x,y,1,,3`, "2027-01-11")).toThrow("skips");
  expect(fromTables(tasks, `${o}Build,cut,x,y,1,2,3`, "2027-01-11").options).toHaveLength(1);
  expect(() => fromTables(tasks, "", "2027-01-12")).toThrow("Monday");
});

test("the sample: five launches will miss, four are worth saving, and news from support moves the gym launch", () => {
  const p = sample();
  const late = [...lateness(p, [])].filter(([, d]) => d > 0).map(([i]) => i);
  expect(late).toEqual(["coding-agents", "booking-assistant", "tee-pricing", "voice-notes", "fault-forecast"]);
  const b = best(p, [], 0);
  expect([...b.late].filter(([, d]) => d > 0).map(([i]) => i)).toEqual(["fault-forecast"]);
  // The one spare reviewer goes to the coding agents; the recordings get the outside one.
  expect(b.options.sort()).toEqual(["lend-access", "outside-voice", "pilot-gateway", "standard-terms"]);
  expect(Math.min(...[...lastDays(p, [], b.options, 0).values()].map((d) => d!))).toBe(2);
  const news = { kind: "news" as const, task: "help-articles", day: 0, add: indexOf(p.start, "2027-01-29") - run(p, []).get("help-articles")! };
  expect(lateness(p, [news]).get("ticket-answers")).toBeLessThanOrEqual(0);
  expect(best(p, [news], 0).options).toContain("booking-articles");
});

test("the largest program that is allowed is answered in a few seconds", () => {
  const tasks = Array.from({ length: 100 }, (_, n) => `I${n % 20},T${n},5,${n >= 20 ? `T${n - 20}` : ""},${n >= 80 ? "2027-02-05,50" : ","}`);
  const options = Array.from({ length: 8 }, (_, n) => `T${n},cut,d${n},x,1,3,5`);
  const p = fromTables(`${HEAD}\n${tasks.join("\n")}`, `task,action,decision,decider,lead,amount,cost_k\n${options.join("\n")}`, "2027-01-11");
  const from = performance.now();
  const b = best(p, [], 0);
  lastDays(p, [], b.options, 0);
  waiting(p, [], 0, 14);
  expect(b.options).toHaveLength(8);
  expect(performance.now() - from).toBeLessThan(8000);
});
