import { describe, expect, it } from "vitest";
import { problem } from "./api";
import type { Board, Result } from "./types";
import { clock, headline, ticks, verdict, withMonitor } from "./view";

const result = (name: string, ready: boolean): Result => ({
  name, about: "", team: "", tier: 1, limit: 10, hours: 1, ready, incidents: [], pages: 0, false_pages: 0, nights: [],
  chat: 0, notes: [], marks: [], blockers: ready ? [] : [{ kind: "x", text: "First.", line: 1 }, { kind: "y", text: "Second.", line: 2 }],
});
const board = (missed: number): Board => ({
  services: [], minutes: 1, days: 1, from: "", to: "", totals: { incidents: 12, missed, pages: 19, longest: 70 },
  plan: { take: ["a"], left: { b: "No room." }, hours: 0, nights: 0, next: [], allowed_nights: 0, people: 4, round_the_clock: true },
});

describe("what the board says", () => {
  it("tells history from a what-if", () => {
    expect(headline(board(5), false)).toBe("The pager rang 19 times. In 5 of 12 incidents nobody was paged in time.");
    expect(headline(board(0), true)).toContain("would have rung 19 times, and in time for all 12");
  });
  it("gives each service one verdict with its reason", () => {
    expect(verdict(board(5), result("a", true)).tone).toBe("take");
    expect(verdict(board(5), result("b", true)).why).toBe("No room.");
    expect(verdict(board(5), result("c", false)).why).toBe("First. And 1 more.");
  });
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
  expect(problem(null, 500)).toContain("500");
});
