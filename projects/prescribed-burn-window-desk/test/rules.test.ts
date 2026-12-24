import { describe, expect, it } from "vitest";
import { pickAfternoon } from "../server/nws";
import { assess } from "../server/rules";
import { RECEPTORS, UNITS } from "../server/seed";

const unit = UNITS[0]!;
const good = { tempF: 58, rh: 31, windMph: 8, windDir: "W" as const };

describe("prescription window", () => {
  it("flags smoke when the school is downwind", () => {
    const a = assess(unit, good, RECEPTORS);
    expect(a.verdict).toBe("smoke");
    expect(a.smoke.map((s) => s.receptor)).toContain("Pine Valley School");
  });
  it("is in prescription with nothing downwind", () => expect(assess(unit, good, []).verdict).toBe("in"));
  it("limits are inclusive", () => expect(assess(unit, { ...good, rh: unit.rhMin, windMph: unit.windMax }, []).verdict).toBe("in"));
  it.each([["tempF", 90], ["rh", 5], ["windMph", 30]])("fails on %s", (key, value) => {
    expect(assess(unit, { ...good, [key]: value }, []).verdict).toBe("out");
  });
  it("fails on a wind direction outside the prescription", () => expect(assess(unit, { ...good, windDir: "E" }, []).verdict).toBe("out"));
});

describe("weather service reading", () => {
  const period = { startTime: "2027-03-02T13:00:00-07:00", temperature: 55, windSpeed: "5 to 10 mph", windDirection: "WNW", relativeHumidity: { value: 28 } };
  it("takes the 1 pm hour and the upper wind speed", () => expect(pickAfternoon([period], "2027-03-02")).toEqual({ hour: 13, tempF: 55, rh: 28, windMph: 10, windDir: "NW" }));
  it("takes the next hour once 1 pm has passed", () => expect(pickAfternoon([{ ...period, startTime: "2027-03-02T15:00:00-07:00" }], "2027-03-02").hour).toBe(15));
  it("says when the day is missing", () => expect(() => pickAfternoon([period], "2027-03-09")).toThrow(/no afternoon hour/));
});
