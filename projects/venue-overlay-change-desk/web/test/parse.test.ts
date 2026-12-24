import { describe, expect, it } from "vitest";
import { parsePlan, parseRequests, planTable, requestTable } from "../src/core/parse";
import { sample } from "../src/core/sample";

const head = "Id\tName\tKind\tUse\tX\tY\tWidth\tDepth\tHeight\n";
const field = "F\tField\tfield\t\t100\t100\t100\t50\t0\n";

describe("pasted tables", () => {
  it("survive a round trip", () => {
    const p = sample();
    expect(parsePlan(planTable(p.plan))).toEqual({ value: p.plan, errors: [] });
    expect(parseRequests(requestTable(p.requests), p.plan).value).toEqual(p.requests);
  });
  it("accept commas, quotes and columns in another order", () => {
    const { value, errors } = parsePlan('kind,id,name,x,y,width,depth\nfield,F,"Court, main","1,000",0,50,40\n');
    expect(errors).toEqual([]);
    expect(value[0]).toMatchObject({ name: "Court, main", x: 1000, h: 0, use: "" });
  });
  it("name the line and the reason", () => {
    const { errors } = parsePlan(head + field + "T\tTent\ttent\t\t0\t0\tabc\t10\t0\nF\tAgain\tyurt\t\t0\t0\t10\t10\t0\n");
    expect(errors.join("\n")).toMatch(/Line 3.*Width/);
    expect(errors.join("\n")).toMatch(/Line 3.*Use/);
    expect(errors.join("\n")).toMatch(/Line 4.*yurt/);
  });
  it("need one field, and stands clear of its sides", () => {
    expect(parsePlan(head).errors.join()).toMatch(/one field/);
    expect(parsePlan(head + field + "S\tStand\tstand\t\t110\t110\t20\t20\t0").errors.join()).toMatch(/S.*side of the field/);
  });
  it("refuse a change to an item that is not on the plan", () => {
    const plan = parsePlan(head + field).value;
    const h = "Request\tFrom\tPriority\tTitle\tAction\tItem\tX\n";
    expect(parseRequests(h + "R1\tTV\tMust\tMove it\tchange\tZ\t5", plan).errors.join()).toMatch(/Line 2.*Z/);
    expect(parseRequests(h + "R1\tTV\tMust\tMove it\tchange\tF\t5", plan).value[0].ops).toEqual([{ action: "change", id: "F", to: { x: 5 } }]);
    expect(parseRequests(h + "R1\tTV\tMust\tMove it\tchange\tF\t", plan).errors.join()).toMatch(/changes nothing/);
  });
});
