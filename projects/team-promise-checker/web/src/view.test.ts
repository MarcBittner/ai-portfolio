import { expect, test } from "vitest";
import { decision, headline, why } from "./App";
import { sample } from "./sample";
import { compute } from "./worker";

test("the note says which dates hold, what to offer instead and what the changes cost", () => {
  const before = compute({ base: sample, ids: [], good: 0.8 });
  expect(decision(sample, before, 0.8)).toMatch(/MCP\), 7 Aug: 1% chance\. Offer 28 Aug instead, or change more\./);
  expect(why(before.now, sample, "mcp")).toBe("Ira, for 48 of the 53 days. 3 of these tasks are for other projects.");

  const after = compute({ base: sample, ids: ["first:licence", "drop:peer-set"], good: 0.8 });
  const note = decision(sample, after, 0.8);
  expect(note.match(/We keep the date/g)).toHaveLength(3);
  expect(note).toContain("Deal feed clean-up: ends about 5 working days later");

  const nobody = structuredClone(sample);
  nobody.tasks[0].skill = "design";
  expect(why(compute({ base: nobody, ids: [], good: 0.8 }).now, nobody, "screens")).toBe('No end: "Replace the chart library" cannot be finished in this plan.');
  expect(decision(nobody, compute({ base: nobody, ids: [], good: 0.8 }), 0.8)).toContain("New analytics screens, 31 Jul: 0% chance. No date can be offered as planned.");

  const stopped = compute({ base: sample, ids: ["pause:licence"], good: 0.8 });
  expect(decision(sample, stopped, 0.8)).toContain("Licences per dataset, 21 Aug: stopped. To be told today: Sales, for the autumn renewals.");
});

test("a wait for leave is said, not hidden", () => {
  const away = structuredClone(sample);
  away.people[0].awayDays = 10;
  expect(why(compute({ base: away, ids: ["first:licence", "drop:peer-set"], good: 0.8 }).now, away, "mcp")).toBe("Ira, for 32 of the 47 days. 2 of these tasks are for other projects. 10 more days are leave of Ira.");
});

test("the headline calls a promise at risk, not broken, when its chance is below the wanted one", () => {
  expect([[1, 3], [2, 3], [3, 3], [0, 3], [0, 1], [1, 1], [0, 0]].map(([safe, total]) => headline(safe, total))).toEqual([
    "2 of 3 promises are at risk", "1 of 3 promises is at risk", "All 3 promises are likely to hold", "All 3 promises are at risk", "The promise is at risk", "The promise is likely to hold", "No project has a promised date yet"]);
});

test("sample: the steps in the README give the chances it names", () => {
  const chances = (base: typeof sample, ids: string[]) => { const { now } = compute({ base, ids, good: 0.8 }); return ["screens", "mcp", "licence"].map((id) => Math.round(now.byProject[id].chance! * 100)); };
  expect(chances(sample, [])).toEqual([85, 1, 1]);
  expect(chances(sample, ["first:licence"])[1]).toBe(75);
  const away = structuredClone(sample);
  away.people[0].awayDays = 10;
  expect(chances(away, ["first:licence", "drop:peer-set"])).toEqual([85, 5, 100]);
});
