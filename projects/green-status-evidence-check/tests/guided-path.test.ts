import { describe, expect, it } from "vitest";
import { milestones } from "../src/data.js";
import { forecast } from "../src/forecast.js";
import { smallestCut } from "../src/plan.js";
import { evidence, metrics } from "../src/review.js";
import { checkLabel, slipLabel } from "../web/labels.js";

const m = milestones[0];

describe("the steps in the README", () => {
  it("name the buttons as they are", () => {
    expect(checkLabel(m.team)).toBe("Check Assessment");
    expect(slipLabel(m.platform!, false)).toBe("Slip Platform to February 22, 2027");
  });
  it("show the numbers the README gives", () => {
    const chance = (changes: string[], platformSlipped: boolean) => forecast(m, { changes, platformSlipped }).chance;
    const first = smallestCut(m, { changes: [], platformSlipped: false })!.changes;
    const second = smallestCut(m, { changes: first, platformSlipped: true })!.changes;
    expect(first).toEqual(["district-report", "report-export"]);
    expect(second).toEqual(["adaptive", "report-export"]);
    expect([chance([], false), chance(first, false), chance(first, true), chance(second, true)]).toEqual([32, 89, 16, 88]);
    expect(evidence(m).percentBySize).toBe(48);
  });
  it("matches four measures counted by hand from the records", () => {
    expect(metrics(m)).toEqual({ cycleDays: 8.5, predictability: 70, failedDeploys: 4, deploys: 10, escaped: 4 });
  });
});
