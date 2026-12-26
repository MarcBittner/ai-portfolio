import { expect, test } from "vitest";
import type { Answer, Job, Week } from "./types";
import { blocks, headline, late, withEvent } from "./view";

const week = { jobs: [], people: [], windows: [{ day: "Sat", hours: 6, systems: ["any"] }, { day: "Tue", hours: 4, systems: ["any"] }], reserve: 20 } as Week;

test("windows follow the day they are in, whatever their order in the table", () => {
  expect(blocks(week)).toEqual(["Mon", "Tue", "Tue window", "Wed", "Thu", "Fri", "Sat window"]);
});

test("a job is late after its day, not on it, and always when it has no slot", () => {
  const job = { due: "Thu" } as Job;
  expect(late(job, { person: "A", block: "Thu window" })).toBe(false);
  expect(late(job, { person: "A", block: "Fri" })).toBe(true);
  expect(late(job)).toBe(true);
  expect(late({ due: "later" } as Job)).toBe(false);
});

test("the same person cannot be out twice", () => {
  const first = withEvent([], { type: "away", person: "A", until: "Mon" });
  expect(withEvent(first, { type: "away", person: "A", until: "Fri" })).toEqual([{ type: "away", person: "A", until: "Fri" }]);
  expect(withEvent(first, { type: "away", person: "B", until: "Fri" })).toHaveLength(2);
});

test("the headline counts in words that fit the number", () => {
  expect(headline({ dated: 18, kept: 17 } as Answer)).toBe("1 of 18 dates breaks this week");
  expect(headline({ dated: 18, kept: 18 } as Answer)).toBe("All 18 dates hold this week");
  expect(headline({ dated: 1, kept: 1 } as Answer)).toBe("The one date holds this week");
  expect(headline({ dated: 1, kept: 0 } as Answer)).toBe("The one date breaks this week");
});
