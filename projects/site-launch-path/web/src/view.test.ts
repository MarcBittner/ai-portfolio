import { describe, expect, it } from "vitest";
import type { Task } from "./types";
import { addDays, slip, state, update } from "./view";

const task = { key: "zoning", sequence: 2, done: false, blocked: null, expected: null, waiting_on: [] } as unknown as Task;

describe("view", () => {
  it("words the slip", () => {
    expect([slip(3), slip(-1), slip(0)]).toEqual(["3 days late", "1 day early", "on the target date"]);
  });
  it("adds days across a month end", () => expect(addDays("2026-01-30", 3)).toBe("2026-02-02"));
  it("describes a task", () => {
    expect(state(task)).toBe("ready");
    expect(state({ ...task, blocked: "noise study" })).toBe("blocked: noise study");
  });
  it("numbers an update after the last one applied, with a date only for delays", () => {
    expect(update("PHX-01", task, "delayed", "2026-02-02", 7)).toMatchObject({ sequence: 3, expected: "2026-02-02" });
    expect(update("PHX-01", task, "approved", "2026-02-02", 8)).not.toHaveProperty("expected");
  });
});
