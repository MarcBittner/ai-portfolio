import { describe, expect, it } from "vitest";
import { changes, doseNews, headline, news } from "./story";
import { nextId, portsText, readPorts, readReadings, readingsText } from "./table";
import type { Answer, Dose, Judged } from "./types";

const answer = (doses: Dose[], days = 2, extra: Partial<Answer> = {}): Answer => ({
  month: 3, bad_sensors: [], readings: [], believed: null,
  ports: [{ name: "Santos", temp: 26, limit: "high", growth: 9, days, soonest: 1, latest: 4, readings: 1, ships: 1 }],
  plans: [{ ship: "Borealis", cost: 1000, risk: 0.1, units: 4, budget: 8, timer: 2000, timer_dose: "low", untreated: 9000, untreated_risk: 0.5,
    stays: doses.map((dose, i) => ({ port: ["Santos", "Tema"][i], month: 3, days: 4, sea: 5, dose, limit: "high", slime: 9, untreated: 40, other: { off: 1, low: 1, medium: 1, high: null } })) }],
  ...extra,
});
const reading = (x: Partial<Judged>): Judged => ({ id: "R1", ship: "Aster", port: "Santos", month: 3, days: 6, slime: 64, source: "sensor", state: "used", why: "", expected: 40, low: 13, high: 88, ...x });

describe("what a reading did", () => {
  it("lists changed doses, the raised one first", () => {
    const list = changes(answer(["high", "low"]), answer(["medium", "high"]));
    expect(doseNews(list)).toEqual(["Borealis: Tema from low to high, Santos from high to medium."]);
  });
  it("does not compare two different voyages", () => {
    const after = answer(["off", "off"]);
    after.plans[0].stays[0].days = 9;
    expect(changes(answer(["high", "low"]), after)).toEqual([]);
  });
  it("says when nothing had to change", () => {
    const n = news(answer(["high"], 2.44), answer(["high"], 1.4), reading({}));
    expect(n.title).toBe("The forecast learned, and the plans stand");
    expect(n.lines[1]).toBe("Barnacles can settle at Santos after about 1.4 days at rest. Before this reading it was 2.4 days.");
  });
  it("says what a held reading would have cost", () => {
    const a = answer(["medium", "low"], 2, { believed: { id: "R1", ship: "Borealis", doses: ["high", "off"], loss: 18680.7 } });
    const n = news(a, a, reading({ state: "held", slime: 97 }));
    expect(n.tone).toBe("held");
    expect(n.lines[2]).toContain("Santos high, Tema off");
    expect(n.lines[2]).toContain("$18,681 more");
  });
  it("says it plainly when the plan saves nothing", () => {
    expect(headline([{ timer: 1000, cost: 1000 }])).toBe("This plan costs the same as one dose in every port");
    expect(headline([{ timer: 2000, cost: 1000 }, { timer: 500, cost: 500 }])).toBe("These 2 plans cost $1,000 less than the same dose in every port");
  });
  it("names the sensor a diver found wrong", () => {
    const a = answer(["medium"], 2, { readings: [reading({ state: "dropped" }), reading({ id: "R0", state: "dropped" })] });
    const n = news(a, a, reading({ id: "R2", source: "diver" }));
    expect(n.tone).toBe("settled");
    expect(n.lines[1]).toContain("2 sensor readings from Aster");
  });
});

describe("pasted tables", () => {
  it("reads what it writes", () => {
    const r = readReadings("ship,port,month,days,slime,source\nAster,Santos,3,6,64%,\nAster;Santos;3;6;40;Diver");
    expect(r.map((x) => [x.slime, x.source])).toEqual([[64, "sensor"], [40, "diver"]]);
    expect(readReadings(readingsText(r))).toEqual(r);
    const p = readPorts("Santos,24,3,2,1,low");
    expect(readPorts(portsText(p))).toEqual(p);
  });
  it.each([["", "no reading"], ["Aster,Santos,3", "Line 1: needs"], ["ship,port,month,days,slime\nAster,Santos,3,x,9", "Line 2: days must be a number"], ["A,B,3,4,5,guess", "sensor"]])(
    "refuses %j", (text, why) => expect(() => readReadings(text)).toThrow(why));
  it("refuses an unknown dose", () => expect(() => readPorts("Santos,24,3,2,1,huge")).toThrow("strongest dose"));
  it("finds a free number", () => expect(nextId([{ ...reading({ id: "R2" }) }])).toBe("R3"));
});
