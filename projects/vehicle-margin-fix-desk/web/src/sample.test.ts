import { describe, expect, it } from "vitest";
import { build, table, type TableKey } from "./engine/parse";
import { RULES } from "./engine/rules";
import { allPlans, findPlan, look, reasons, testFirst } from "./engine/plan";
import { load, sample } from "./state";
import { edgeLines, foundText, names, note, pct, verdict } from "./words";

const make = (change: (t: ReturnType<typeof sample>["tables"]) => void = () => {}, rules = {}) => {
  const s = sample();
  change(s.tables);
  return build(s.tables, { ...RULES, ...rules });
};
const v = make().vehicle!;
const fails = (ids: number[], w = v) => look(w, ids).reqs.filter((r) => !r.ok).map((r) => r.key);
const all = v.fixes.map((_, i) => i);

describe("the sample tells the story the page promises", () => {
  it("does not close as built, and taking every ask breaks launch mass and the date", () => {
    expect(fails([])).toEqual(["dv", "gas"]);
    expect(fails(all)).toEqual(["wet"]);
    expect(look(v, all).finish).toBe(31);
    expect(verdict(look(v, all), v.rules).text).toContain("5 days late");
  });
  it("the solar string alone cures gas time and breaks heat", () => {
    expect(fails([2])).toEqual(["dv", "heat"]);
  });
  it("finds the nozzle and the restack, ready on day 21, each with its reason", () => {
    const plans = allPlans(v), found = findPlan(plans);
    expect(names(found.plan.fixes)).toBe("Longer thruster nozzle and Restack the electrolyser");
    expect(found.plan.finish).toBe(21);
    expect(foundText(found, plans, v.rules)).toContain("128 combinations checked");
    const why = reasons(v, found.plan);
    expect(why[0].breaks.map((r) => r.key)).toEqual(["dv"]);
    expect(why[4].breaks.map((r) => r.key)).toEqual(["gas"]);
  });
  it("says the meter calibration pays for itself, and how often it spares the nozzle", () => {
    const plans = allPlans(v), plan = findPlan(plans).plan;
    const [t, ...rest] = testFirst(v, plans, plan);
    expect(rest).toEqual([]);
    expect(t.test.test).toBe("Calibrate the flow meter");
    expect(names(t.small.fixes)).toBe("Restack the electrolyser");
    expect(Math.round(t.odds.small * 100)).toBe(30);
  });
  it("one low hot-fire, or the run that was left out, moves the answer to another set", () => {
    const old = findPlan(allPlans(v)).plan.ids;
    for (const change of [
      (t: { runs: string }) => { t.runs += "HF-07,3.93,1.262,yes,\n"; },
      (t: { runs: string }) => { t.runs = t.runs.replace(",no,", ",yes,"); },
    ]) {
      const w = make(change).vehicle!;
      expect(fails(old, w)).toEqual(["dv"]);
      const next = findPlan(allPlans(w));
      expect(next.kind).toBe("ships");
      expect(next.plan.ids).toEqual([2, 4, 5, 6]);
    }
  });
  it("a note carries the runs left out and the limits", () => {
    const text = note(v, look(v, [0, 4]), [], []);
    expect(text).toContain("HF-03 (Left out by the test lead: cold start)");
    expect(edgeLines({ input: "isp", now: 326.56, low: 325.68, lowBreaks: "dv" })).toEqual(["Isp from the hot-fires goes below 325.7 s (now 326.6): delta-v fails"]);
  });
});

describe("what a reader puts in", () => {
  const bad = (k: TableKey, csv: string) => make((t) => { t[k] = csv; }).errors[k]!.join(" ");
  it("names the line and the column", () => {
    expect(bad("runs", "run,thrust_n,flow_g_s,counted\nA,4,1.2,yes\nB,x,1.2,yes\nC,4,0,maybe")).toMatch(/Line 3: thrust_n is "x", not a number.*Line 4: flow_g_s is 0.*Line 4: counted is "maybe"/);
    expect(bad("runs", "")).toContain("empty");
    expect(bad("masses", "part,weight\na,1")).toContain("Missing: item, kg, basis");
  });
  it("refuses too few runs, too many fixes, and an electrolyser that beats physics", () => {
    expect(bad("runs", "run,thrust_n,flow_g_s,counted\nA,4,1.2,yes\nB,4,1.2,yes")).toContain("At least 3");
    const line = (n: number) => `f${n},a,b,1,1,0,0,0,0,0,0,0`;
    expect(bad("fixes", `${sample().tables.fixes.split("\n")[0]}\n${[1, 2, 3, 4, 5, 6, 7, 8].map(line).join("\n")}`)).toContain("limit is 7");
    expect(bad("cells", "run,watts,water_g_h,counted\nA,100,100,yes\nB,100,100,yes\nC,100,100,yes")).toContain("at least 4.41");
    expect(bad("fixes", sample().tables.fixes.replace("-0.4", "-3"))).toContain("below 4.41");
  });
  it("takes tabs, quotes and a spreadsheet's line ends", () => {
    expect(table("masses", 'item\tkg\tbasis\r\n"Tank, main"\t5\tWeighed\r\n').rows).toEqual([{ item: "Tank, main", kg: 5, basis: "weighed" }]);
    expect(table("masses", "item,kg,basis\nTank,5,drawn\ntank,5,drawn").errors).toEqual(['Line 3: "tank" is in the table twice.']);
  });
  it("works with no fixes at all", () => {
    const w = make((t) => { t.fixes = t.fixes.split("\n")[0]; }).vehicle!;
    expect(findPlan(allPlans(w)).kind).toBe("none");
  });
  it("starts from the sample when what the browser kept is broken", () => {
    for (const raw of [null, "", "{}", '{"tables":{"runs":""},"rules":{}}']) expect(load(raw)).toEqual(sample());
    const s = { ...sample(), picked: ["Load 9 kg more water"] };
    expect(load(JSON.stringify(s))).toEqual(s);
  });
});

it("never shows a chance as meeting a bar it misses", () => {
  expect(pct(0.8996)).toBe("89%");
  expect(pct(0.9)).toBe("90%");
  expect(pct(0.9999)).toBe("over 99%");
});
