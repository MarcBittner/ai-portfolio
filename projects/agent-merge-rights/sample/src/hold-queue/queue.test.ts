import { describe, expect, it, vi } from "vitest";
import { expectedWait, join, keepCompany, leave, next, position } from "./queue";

const T0 = 1_700_000_000_000;

describe("hold queue", () => {
  it("adds a caller once", () => {
    const queue = join([], "a", "normal", T0);
    expect(queue).toHaveLength(1);
    expect(join(queue, "a", "normal", T0)).toHaveLength(1);
  });

  it("takes the caller who waited longest", () => {
    const queue = join(join([], "a", "normal", T0), "b", "normal", T0 + 5_000);
    expect(next(queue, T0 + 10_000)?.callId).toBe("a");
    expect(position(queue, "b", T0 + 10_000)).toBe(2);
  });

  it("lets a caller leave", () => {
    expect(leave(join([], "a", "normal", T0), "a")).toEqual([]);
  });

  it("estimates a wait", () => {
    expect(expectedWait(4, 0, 60_000)).toBeGreaterThan(0);
  });

  it("talks to callers who wait", () => {
    const speaker = { say: vi.fn(), offerCallback: vi.fn() };
    keepCompany(join([], "a", "normal", T0), T0 + 40_000, speaker);
    expect(speaker.say).toHaveBeenCalled();
  });
});
