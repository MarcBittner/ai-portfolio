import { expect, test } from "vitest";
import { noteFacts } from "../Note";
import { advise, candidates, levers } from "./advise";
import { launch, quarter, team } from "./fixtures";
import { problem, run } from "./plan";
import { sample } from "./sample";
import { load, start } from "./saved";
import { headline } from "./words";
import type { Move } from "./types";

test("the search tries each move the form offers, up to four engineers", () => {
  const q = quarter({ teams: [team({ id: "t" }), team({ id: "u", engineers: 9, smallest: 0 })] });
  const counts = candidates(q).flatMap((m) => (m.kind === "people" && m.from === "u" ? [m.count] : []));
  expect(counts).toEqual([1, 2, 3, 4]);
});

// 24 engineer-weeks, 1 engineer. Three movers from week 3: 2 done, 22 left at 4 a week = 6 weeks, release 9-10.
test("three engineers are advised when two are too few", () => {
  const q = quarter({
    weeks: 10, maxMoves: 1, launches: [launch({ healthWeeks: 24 })],
    teams: [team({ engineers: 1 }), team({ id: "u", engineers: 6 })],
  });
  expect(run(q, [{ kind: "people", from: "u", to: "t", count: 2 }]).shipped).toBe(0);
  expect(advise(q).moves).toEqual([{ kind: "people", from: "u", to: "t", count: 3 }]);
});

test("a decision past the number of changes the quarter can absorb is refused, by hand too", () => {
  const q = { ...sample(), maxMoves: 1 };
  const first: Move = { kind: "stop", launch: "Symptom journal redesign" };
  const second: Move = { kind: "agents", team: "Cycle Insights" };
  expect(problem(q, [first], second)).toMatch(/absorb 1 change/);
  expect(run(q, [first, second]).refused).toHaveLength(1);
  expect(levers(q, [first], "Hormonal contraception view").find((l) => l.label.startsWith("Agents"))!.refused).toBe("");
});

test("the first lines say when a must-ship launch falls out of the quarter", () => {
  const q = sample();
  const o = run(q, [{ kind: "people", from: "Daily Experience", to: "Life Stages", count: 2 }]);
  expect(headline(q, o).sub).toMatch(/Irregular cycle estimates must ship and will not/);
  expect(headline(q, run(q, [])).sub).not.toMatch(/must ship/);
});

test("the facts for the note stay inside what the server accepts, for a full list of long names", () => {
  const launches = Array.from({ length: 20 }, (_, i) => launch({
    id: `${"x".repeat(57)}${i}`, healthWeeks: 1, review: { science: 8, clinical: 9, privacy: 9, regulatory: 9 },
  }));
  const q = quarter({ launches, teams: [team({ engineers: 4 })] });
  const f = noteFacts(q, [], run(q, []));
  expect(Math.max(...f.misses.map((m) => m.why.length))).toBeLessThanOrEqual(1500);
});

test("kept decisions that cannot be read are dropped, not shown as a blank page", () => {
  const kept = JSON.stringify({ ...start(), moves: [null, 3, { kind: "nonsense" }, { kind: "stop", launch: "Cycle phase service" }] });
  const s = load({ getItem: () => kept, setItem: () => {} });
  expect(s.moves).toEqual([{ kind: "stop", launch: "Cycle phase service" }]);
});
