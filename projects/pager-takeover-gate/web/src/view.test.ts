import { describe, expect, it } from "vitest";
import { problem } from "./api";
import type { Board, Result } from "./types";
import { calls, clock, headline, nextUp, pageOf, seeWhy, ticks, verdict, withMonitor } from "./view";

const result = (name: string, ready: boolean): Result => ({
  name, about: "", team: "", tier: 1, limit: 10, hours: 1, ready, incidents: [], pages: 0, false_pages: 0, nights: [],
  chat: 0, notes: [], marks: [], blockers: ready ? [] : [{ kind: "x", text: "First.", line: 1 }, { kind: "y", text: "Second.", line: 2 }],
});
const board = (missed: number): Board => ({
  services: [], minutes: 1, days: 1, from: "", to: "", totals: { incidents: 12, missed, pages: 19 },
  plan: { take: ["a"], left: { b: "No room." }, hours: 0, nights: 0, next: [], allowed_nights: 0, people: 4, round_the_clock: true },
});

describe("what the board says", () => {
  it("tells history from a what-if", () => {
    expect(headline(board(5), "sample")).toBe("The pager rang 19 times. In 5 of 12 incidents nobody was paged in time.");
    expect(headline(board(0), "edited")).toContain("would have rung 19 times, and in time for all 12");
  });
  it("never says of a reader's own data that the pager rang", () => {
    expect(headline(board(5), "own")).toBe("The pager would have rung 19 times. In 5 of 12 incidents nobody would be paged in time.");
    expect(headline({ ...board(0), totals: { incidents: 0, missed: 0, pages: 0 } }, "own")).toContain("no incident to test");
  });
  it("counts the calls from people, not the incidents a monitor told late", () => {
    const inc = (status: "missed" | "paged", reported_by: string, phone_minutes: number) =>
      ({ id: "I", summary: "", start: 0, end: 1, when: "", lasted: 1, minutes: null, monitors: [], status, reported_by, phone_minutes });
    const services = [{ ...result("a", false), incidents: [inc("missed", "community", 41), inc("missed", "monitor", 90), inc("paged", "community", 95)] }];
    expect(calls({ ...board(2), services })).toBe("In 1 incident people had to call, 41 minutes after the start.");
    expect(calls(board(0))).toBe("");
  });
  it("gives each service one verdict with its reason", () => {
    expect(verdict(board(5), result("a", true)).tone).toBe("take");
    expect(verdict(board(5), result("a", true)).why).toContain("no incident has tested it");
    expect(verdict(board(5), result("b", true)).why).toBe("No room.");
    expect(verdict(board(5), result("c", false)).why).toBe("First. And 1 more.");
  });
});

it("names the buttons of the guided path as the README does", () => {
  expect(seeWhy("med-pass")).toBe("See why med-pass is not ready");
  expect(nextUp("INC-2152")).toBe("Next: INC-2152");
});

it("opens the board for a broken address", () => {
  expect(pageOf("#%")).toBe("");
  expect(pageOf("#med-pass")).toBe("med-pass");
});

describe("adding a monitor to the file", () => {
  const block = (n: number) => `# INC-1: why\nresource "datadog_monitor" "api_inc_1" {\n  x = ${n}\n  y {\n    z = 1\n  }\n}\n`;
  it("appends it, and replaces an older version of itself", () => {
    const once = withMonitor("locals {\n}\n", block(1));
    expect(once).toBe(`locals {\n}\n\n${block(1)}`);
    expect(withMonitor(once, block(2))).toBe(`locals {\n}\n\n${block(2)}`);
  });
  it("starts an empty file cleanly", () => expect(withMonitor("", block(1))).toBe(block(1)));
});

it("reads the clock across midnight", () => expect(clock("2026-08-19T23:50", 15)).toBe("00:05"));
it("spaces the axis in round steps", () => expect(ticks(1900)).toEqual([0, 500, 1000, 1500]));
it("turns a validation error into one line", () => {
  expect(problem({ detail: [{ loc: ["body", "roster", "sre"], msg: "too small" }] }, 422)).toBe("roster sre: too small");
  expect(problem({ detail: [{ loc: ["body", "services", 0, "terraform"], type: "string_too_long", ctx: { max_length: 40000 }, msg: "" }] }, 422))
    .toBe("The terraform text is too long. The limit is 40,000 characters.");
  expect(problem(null, 500)).toContain("500");
});
