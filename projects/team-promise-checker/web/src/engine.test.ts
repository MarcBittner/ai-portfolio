import { expect, test } from "vitest";
import { apply, chanceOf, costs, soloSkills, forecast, HORIZON, moves, path, percent, rank, schedule } from "./engine";
import { sample } from "./sample";
import type { Person, Task, Team } from "./types";

const person = (name: string, skills: string[], over: Partial<Person> = {}): Person => ({
  name, role: "", skills: Object.fromEntries(skills.map((s) => [s, "can" as const])), support: 0, supportSkill: "", awayFrom: 0, awayDays: 0, goal: "", ...over,
});
const task = (id: string, project: string, skill: string, days: number, needs: string[] = []): Task => ({ id, project, title: id, skill, days, needs, optional: false });
const team = (people: Person[], tasks: Task[], over: Partial<Team> = {}): Team => ({
  today: "2026-06-15", people, tasks, meetings: 0,
  projects: [{ id: "A", name: "A", promised: 10, to: "" }, { id: "B", name: "B", promised: 10, to: "" }],
  history: Array.from({ length: 8 }, (_, i) => ({ title: `${i}`, estimate: 4, actual: 4 })), ...over,
});
const exact = () => 1;
const at = (t: Team, id: string) => { const s = schedule(t, exact).find((x) => x.task === id)!; return [s.person, s.start, s.end]; };

test("one person does one thing at a time, the first project first", () => {
  const t = team([person("Ira", ["x"])], [task("b", "B", "x", 3), task("a", "A", "x", 4)]);
  expect(at(t, "a")).toEqual(["Ira", 0, 4]);
  expect(at(t, "b")).toEqual(["Ira", 4, 7]);
});

test("support and meetings slow the work, leave stops it", () => {
  // Half of each day is left: 4 days of work take 8.
  expect(at(team([person("Ira", ["x"], { support: 0.3 })], [task("a", "A", "x", 4)], { meetings: 0.2 }), "a")).toEqual(["Ira", 0, 8]);
  // Away on days 2, 3 and 4: two days before, two after.
  expect(at(team([person("Ira", ["x"], { awayFrom: 2, awayDays: 3 })], [task("a", "A", "x", 4)]), "a")).toEqual(["Ira", 0, 7]);
});

test("a learner takes half as long again and only when nobody better is free", () => {
  const ben = person("Ben", []); ben.skills.x = "learning";
  const t = team([ben, person("Ira", ["x"])], [task("a", "A", "x", 4), task("b", "B", "x", 4)]);
  expect(at(t, "a")).toEqual(["Ira", 0, 4]);
  expect(at(t, "b")).toEqual(["Ben", 0, 6]);
});

test("a lesson takes both people and the learner can only start after it", () => {
  const t = team([person("Ira", ["x"]), person("Ben", [])], [
    { ...task("teach", "A", "x", 3), teach: { teacher: "Ira", learner: "Ben" } }, task("a", "A", "x", 4), task("b", "B", "x", 4)]);
  t.people[1].skills.x = "learning";
  t.projects[0].promised = 9;
  expect(at(t, "a")).toEqual(["Ira", 0, 4]);
  expect(at(t, "teach")).toEqual(["Ira", 4, 7]);
  // Ira takes b on day 7 at normal speed, before the learner is asked.
  expect(at(t, "b")).toEqual(["Ira", 7, 11]);
  t.tasks[0].days = 5;
  const late = team(t.people, [t.tasks[0], task("a", "B", "x", 4), task("c", "B", "x", 4)]);
  expect(at(late, "teach")).toEqual(["Ira", 0, 5]);
  expect(at(late, "a")).toEqual(["Ira", 5, 9]);
  expect(at(late, "c")).toEqual(["Ben", 5, 11]);
});

test("a task waits for what it needs, also across projects", () => {
  const t = team([person("Ira", ["x"]), person("Ben", ["y"])], [task("a", "A", "y", 2, ["b"]), task("b", "B", "x", 5)]);
  expect(at(t, "a")).toEqual(["Ben", 5, 7]);
});

test("the one with fewer skills goes first, so the only holder of another skill stays free", () => {
  const t = team([person("Ira", ["x", "y"]), person("Ben", ["x"])], [task("a", "A", "x", 5), task("b", "B", "y", 2)]);
  expect(at(t, "a")[0]).toBe("Ben");
  expect(at(t, "b")).toEqual(["Ira", 0, 2]);
});

test("the chance is the share of runs that end in time", () => {
  // Half of past work took twice its estimate: 4 days end on day 4 or day 8, promised for day 5.
  const t = team([person("Ira", ["x"])], [task("a", "A", "x", 4)], {
    history: [...Array(4).fill({ title: "", estimate: 2, actual: 2 }), ...Array(4).fill({ title: "", estimate: 2, actual: 4 })],
  });
  t.projects[0].promised = 5;
  const c = forecast(t).byProject.A.chance!;
  expect(c).toBeGreaterThan(0.42); expect(c).toBeLessThan(0.58);
});

test("work nobody can do, or that waits in a circle, is named and gets no date", () => {
  const t = team([person("Ira", ["x"])], [task("a", "A", "z", 1), task("b", "B", "x", 1, ["c"]), task("c", "B", "x", 1, ["b"])]);
  const f = forecast(t);
  expect(f.stuck.sort()).toEqual(["a", "b", "c"]);
  expect(f.byProject.A).toMatchObject({ chance: 0, likely: HORIZON });
});

test("sample: customer access waits for a task of the last project, and pulling it forward helps", () => {
  const now = forecast(sample);
  expect(chanceOf(now, "mcp")).toBeLessThan(0.5);
  expect(now.byProject.mcp.blockers[0].person).toBe("Ira");
  const pull = moves(sample).find((m) => m.id === "pull:licence-model")!;
  expect(chanceOf(forecast(pull.team), "mcp")).toBeGreaterThan(chanceOf(now, "mcp") + 0.1);
});

test("sample: no single move saves each promise, a few together do", () => {
  const good = 0.8;
  let t = sample;
  let first = rank(t, good)[0];
  expect(first.safe).toBeLessThan(3);
  let steps = 0;
  while (first.safe < 3 && steps < 4) { t = first.team; steps++; first = rank(t, good)[0]; }
  expect(steps).toBeGreaterThanOrEqual(1); expect(steps).toBeLessThanOrEqual(3);
});

test("a move never changes the team it starts from, and never drops support work", () => {
  const before = JSON.stringify(sample);
  const load = (t: Team) => Math.round(t.people.reduce((n, p) => n + p.support, 0) * 100);
  for (const m of moves(sample)) expect(load(m.team)).toBe(load(sample));
  expect(JSON.stringify(sample)).toBe(before);
});

test("the same team gives the same answer twice", () => {
  expect(forecast(sample)).toEqual(forecast(structuredClone(sample)));
});

test("moves are replayed on edited data, and one that no longer fits is left out", () => {
  const ids = ["first:licence", "drop:slides"];
  const done = apply(sample, ids);
  expect(done.labels.length).toBe(2);
  expect(done.team.projects[0].id).toBe("licence");
  expect(done.team.tasks.some((t) => t.id === "slides")).toBe(false);
  const edited = structuredClone(sample);
  edited.tasks.find((t) => t.id === "slides")!.optional = false;
  expect(apply(edited, ids)).toMatchObject({ labels: ['Put "Licences per dataset" first'], dropped: ["drop:slides"] });
});

test("stopping a project keeps the tasks another project needs", () => {
  const t = moves(sample).find((m) => m.id === "pause:licence")!.team;
  expect(t.tasks.find((x) => x.id === "licence-model")!.project).toBe("mcp");
  expect(t.tasks.some((x) => x.id === "licence-move")).toBe(false);
});

test("a skill with one holder is named with the work behind it", () => {
  // Licence rules 5, contracts 4, licence check 4.
  expect(soloSkills(sample)).toContainEqual({ skill: "access rights", person: "Ira", tasks: 3, days: 13 });
});

test("what a change costs is read from the two forecasts", () => {
  const a = team([person("Ira", ["x"])], [task("a", "A", "x", 4), task("b", "B", "x", 4)], { projects: [{ id: "A", name: "A", promised: 5, to: "" }, { id: "B", name: "B", promised: null, to: "" }] });
  const b = moves(a).find((m) => m.id === "first:B")!.team;
  expect(costs(a, forecast(a), forecast(b))).toEqual([{ project: "A", text: "chance falls from 100% to 0%" }]);
});

test("the path runs back through the queue, not only through the needs", () => {
  const t = team([person("Ira", ["x"])], [task("a", "A", "x", 4), task("b", "B", "x", 4)]);
  expect(path(schedule(t, exact), t.tasks, "B").map((s) => s.task)).toEqual(["a", "b"]);
});

test("a chance is only called 0% or 100% when each run agreed", () => {
  expect([0, 0.002, 0.5, 0.998, 1].map(percent)).toEqual(["0%", "<1%", "50%", ">99%", "100%"]);
});

test("the reason for putting a project first names the task that others wait for", () => {
  expect(moves(sample).find((m) => m.id === "first:licence")!.why).toContain('"Check the client\'s licence on each call" in "Data access for clients\' AI tools (MCP)" waits for its "Licence rules per dataset"');
});

test("work that never ends keeps no promise, however late the date", () => {
  const t = team([person("Ira", ["x"])], [task("a", "A", "z", 1)]);
  t.projects[0].promised = HORIZON + 20;
  expect(forecast(t).byProject.A.chance).toBe(0);
});

test("a wait for somebody on leave is not blamed on the task they finished before", () => {
  // Ira ends a on day 2 and is away on days 4 to 8; b is ready on day 5 and starts on day 9.
  const t = team([person("Ira", ["x"], { awayFrom: 4, awayDays: 5 }), person("Ben", ["y"])], [task("a", "A", "x", 2), task("c", "B", "y", 5), task("b", "B", "x", 1, ["c"])]);
  const b = schedule(t, exact).find((s) => s.task === "b")!;
  expect(b).toMatchObject({ ready: 5, start: 9, waitedFor: null, after: "c" });
  expect(path(schedule(t, exact), t.tasks, "B").map((s) => s.task)).toEqual(["c", "b"]);
});

test("a lesson that waited for the learner names the learner's task", () => {
  const t = team([person("Ira", ["x"]), person("Ben", ["y"])], [task("own", "A", "y", 5), { ...task("teach", "A", "x", 3), teach: { teacher: "Ira", learner: "Ben" } }, task("short", "A", "x", 4)]);
  expect(schedule(t, exact).find((s) => s.task === "teach")).toMatchObject({ start: 5, waitedFor: "own" });
});

test("a lesson takes time but is not part of what a project promised", () => {
  const t = team([person("Ira", ["x"]), person("Ben", [])], [task("a", "A", "x", 4), { ...task("teach", "A", "x", 3), teach: { teacher: "Ira", learner: "Ben" } }]);
  expect(forecast(t).byProject.A.likely).toBe(4);
  expect(path(schedule(t, exact), t.tasks, "A").map((s) => s.task)).toEqual(["a"]);
});

test("the date to offer has at least the chance that was asked for", () => {
  for (const good of [0.5, 0.8, 0.95]) {
    const offer = forecast(sample, good).byProject.mcp.offer;
    const t = structuredClone(sample);
    t.projects[1].promised = offer;
    expect(forecast(t).byProject.mcp.chance).toBeGreaterThanOrEqual(good);
    t.projects[1].promised = offer - 1;
    expect(forecast(t).byProject.mcp.chance).toBeLessThan(good);
  }
});

test("a project that loses its end is not called a number of days later", () => {
  const a = team([person("Ira", ["x"])], [task("a", "A", "x", 4)], { projects: [{ id: "A", name: "A", promised: null, to: "" }] });
  const b = structuredClone(a); b.tasks[0].skill = "z";
  expect(costs(a, forecast(a), forecast(b))).toEqual([{ project: "A", text: "gets no end date" }]);
});
