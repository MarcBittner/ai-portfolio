import { describe, expect, it } from "vitest";
import type { Assessment, Option, Queue } from "./types";
import { inOrder, place, points, pts, said, scale } from "./view";
import { wrongHours } from "./Week";

const o = (key: string, status: Option["status"], closes = 0, low = closes, high = closes) =>
  ({ key, status, closes, low, high, like_yes: status === "not_tested" ? null : 1, said_for: 0 }) as Option;

describe("cause rows", () => {
  it("keeps the requested course on top and puts the strongest cause next", () => {
    const rows = inOrder([o("time", "not_tested"), o("guidance", "shown", 3), o("tool", "shown", 14), o("course", "ruled_out"), o("skill", "ruled_out")]);
    expect(rows.map((r) => r.key)).toEqual(["course", "tool", "guidance", "skill", "time"]);
  });
  it("keeps every range and the gap line inside the drawing", () => {
    const s = scale({ gap: 16, options: [o("course", "ruled_out", 0, -3, 1), o("tool", "shown", 23, 21, 26)] } as unknown as Assessment);
    for (const x of [-3, 0, 16, 26]) expect(s.at(x)).toBeGreaterThanOrEqual(0);
    expect(s.at(26)).toBeLessThanOrEqual(100);
  });
  it("prints no negative zero and one point", () => expect([pts(-0.04), points(1), points(-2.5)]).toEqual(["0", "1 point", "2.5 points"]));
});

describe("place in the queue", () => {
  const q = { assessments: [{ id: "a", held: false }, { id: "b", held: true, design_hours: 260 }, { id: "c", held: false }],
    items: [{ id: "a", hours: 60, fits: false }, { id: "b", hours: 260, fits: null }, { id: "c", hours: 0, fits: null }] } as unknown as Queue;
  it("says what waits and why", () => {
    expect([place(q, "a"), place(q, "b"), place(q, "c")]).toEqual(["60 h, waits", "260 h after the fix", "0 h"]);
  });
});

describe("words", () => {
  it("counts statements, not people", () => {
    expect(said({ said_for: 4, said_against: 0 } as Option)).toBe("Interviews: 4 statements say this is a cause");
    expect(said({ said_for: 1, said_against: 2 } as Option)).toBe("Interviews: 1 statement says this is a cause, 2 say it is not");
    expect(said({ said_for: 0, said_against: 1 } as Option)).toBe("Interviews: 1 says it is not");
  });
  it("stops hours that are empty, broken or too small before they are sent", () => {
    for (const t of ["", " ", "1.5", "-3", "abc", "100001"]) expect(wrongHours("capacity_hours", t)).not.toBe("");
    expect([wrongHours("capacity_hours", "0"), wrongHours("job_aid_hours", "0"), wrongHours("job_aid_hours", "8")]).toEqual(["", "needs a whole number from 1 to 2,000", ""]);
  });
});
