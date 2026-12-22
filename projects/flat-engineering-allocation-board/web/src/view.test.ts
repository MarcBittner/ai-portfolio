import { describe, expect, it } from "vitest";
import type { Forecast, Plan } from "./types";
import { headline, move, setLanes } from "./view";

const f = (on_track: number, idle_lanes: number): Forecast => ({ initiatives: [], on_track, total: 5, idle_lanes, single_owner: [] });
const plan: Plan = { people: { Ada: "quote" }, lanes: { quote: 4 } };

describe("view", () => {
  it("states misses and idle lanes", () => {
    expect(headline(f(3, 4))).toBe("2 of 5 initiatives will miss their date. 4 agent lanes are waiting on engineer review.");
    expect(headline(f(5, 0))).toBe("All 5 initiatives make their date.");
  });
  it("edits a copy of the plan and clamps lanes", () => {
    expect(move(plan, "Ada", "claims").people.Ada).toBe("claims");
    expect(plan.people.Ada).toBe("quote");
    expect(setLanes(plan, "quote", 9, 8).lanes.quote).toBe(8);
    expect(setLanes(plan, "quote", -1, 8).lanes.quote).toBe(0);
  });
});
