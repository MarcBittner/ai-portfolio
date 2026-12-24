import { describe, expect, it } from "vitest";
import { clock, diffKind, holds, hourTicks, line, mins, runs } from "./view";

describe("view", () => {
  it("writes clock times, also past midnight", () => {
    expect([0, 750, 1140, 1450].map(clock)).toEqual(["12:00 am", "12:30 pm", "7:00 pm", "12:10 am"]);
  });
  it("finds every run of failing minutes", () => {
    expect(runs([false, true, true, false, true])).toEqual([[1, 2], [4, 4]]);
    expect(runs([])).toEqual([]);
  });
  it("puts ticks on whole hours inside the window", () => expect(hourTicks(1050, 100)).toEqual([1080, 1140]));
  it("draws a path point by point", () => expect(line([1, 2], (i) => i * 10, (v) => v)).toBe("M0.0 1.0L10.0 2.0"));
  it("tells the parts of a diff apart", () =>
    expect(["--- a/x", "+++ b/x", "@@ -1 +1 @@", "-old", "+new", " same"].map(diffKind)).toEqual(["file", "file", "at", "del", "add", ""]));
  it("does not state the end of the search as a limit", () => expect([130, 300].map(holds)).toEqual(["130%", "300% or more"]));
  it("does not round a short failure down to nothing", () => expect([0, 0.25, 19.5].map(mins)).toEqual(["0", "under 1", "20"]));
});
