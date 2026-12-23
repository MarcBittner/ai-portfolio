import { describe, expect, it } from "vitest";
import type { Store } from "./types";
import { percent, share, totals } from "./view";

const store = (up: number, fault: number, silent: number) =>
  ({ up_minutes: up, fault_minutes: fault, silent_minutes: silent, baskets: 10, late: 1 }) as Store;

describe("view", () => {
  it("weights fleet uptime by minutes heard and ignores silence", () => {
    expect(totals([store(400, 80, 0), store(80, 0, 400)])).toEqual({ uptime: 85.7, baskets: 20, late: 2, silent: 400 });
  });
  it("says unknown when nothing was heard", () => {
    expect(percent(totals([store(0, 0, 480)]).uptime)).toBe("unknown");
    expect(share(240)).toBe(50);
  });
});
