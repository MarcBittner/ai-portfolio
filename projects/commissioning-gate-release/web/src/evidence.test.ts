import { describe, expect, it } from "vitest";
import { judge, workFor } from "./evidence";
import { gatewayReload, small } from "./fixture";
import type { Data, Point } from "./types";

const set = (d: Data, id: string, more: Partial<Point>) => Object.assign(d.points.find((p) => p.id === id)!, more);
const kinds = (d: Data, id: string) => judge(d, "G1").findings.get(id)!.map((f) => f.kind);
const ready = (d: Data) => judge(d, "G1").tests.filter((t) => t.ready).map((t) => t.test.id);

describe("what counts as proof", () => {
  it("lets a gate go at 80% reported when the open point is in no test", () => {
    const j = judge(small(), "G1");
    expect(j.reported).toBeCloseTo(0.8);
    expect(ready(small())).toEqual(["T1", "T2", "T3"]);
    expect(j.notNeeded).toEqual(["X.LUX"]);
  });

  it("a change without a compare voids every check behind it, whatever its record names", () => {
    const d = small(); d.changes = [gatewayReload];
    expect(ready(d)).toEqual([]);
    expect(judge(d, "G1").reported).toBeCloseTo(0.8);
    expect(kinds(d, "A.POS")).toEqual(["changed"]);
  });

  it("with a compare it voids only what was touched, and later tests still wait", () => {
    const d = small(); d.changes = [{ ...gatewayReload, compare: true }];
    expect(ready(d)).toEqual(["T1"]);
    const j = judge(d, "G1");
    expect(j.tests[1].gaps).toEqual(["B.KW"]);
    expect(j.tests[2]).toMatchObject({ gaps: [], waitsFor: ["T2"], ready: false });
  });

  it("a change before the check, or on a part that is not in the path, voids nothing", () => {
    const d = small(); d.changes = [{ ...gatewayReload, madeOn: "2027-01-04" }, { ...gatewayReload, id: "C2", on: "P2" }];
    expect(kinds(d, "A.KW")).toEqual([]);
    expect(kinds(d, "B.POS")).toEqual(["changed"]);
  });

  it("on the same day the check counts only if its time shows it came later", () => {
    const d = small(); d.changes = [{ ...gatewayReload, madeOn: "2027-01-05 10:00" }];
    expect(kinds(d, "A.KW")).toEqual(["changed"]);
    expect(judge(d, "G1").findings.get("A.KW")![0].text).toBe("Checked on 2027-01-05, the day C1 changed GW1. No times show that the check came later.");
    set(d, "A.KW", { checkedOn: "2027-01-05 11:00" });
    expect(kinds(d, "A.KW")).toEqual([]);
  });

  it("recomputes a signed pass from its readings: 10 kW is allowed on a span of 1000", () => {
    const d = small();
    set(d, "A.KW", { field: "400", screen: "410" });
    expect(kinds(d, "A.KW")).toEqual([]);
    set(d, "A.KW", { field: "400", screen: "411" });
    expect(kinds(d, "A.KW")).toEqual(["disagree"]);
    set(d, "A.KW", { field: "400", screen: "40" });
    expect(judge(d, "G1").findings.get("A.KW")![0].text).toContain("factor of 10");
    set(d, "A.POS", { field: "open", screen: "closed" });
    expect(kinds(d, "A.POS")).toEqual(["disagree"]);
  });

  it("refuses a value read at zero, a pass without readings and an open failure", () => {
    const d = small();
    set(d, "A.KW", { field: "0", screen: "0" });
    expect(kinds(d, "A.KW")).toEqual(["zero"]);
    set(d, "A.KW", { field: "", screen: "" });
    expect(kinds(d, "A.KW")).toEqual(["noReadings"]);
    set(d, "A.KW", { result: "fail", field: "400", screen: "400" });
    expect(kinds(d, "A.KW")).toEqual(["failed"]);
  });

  it("needs a certificate held on the day of the check, or a second signature that has one", () => {
    const d = small();
    set(d, "A.KW", { signedBy: "Tom" });
    expect(kinds(d, "A.KW")).toEqual(["signer"]);
    set(d, "A.KW", { cosignedBy: "Ann" });
    expect(kinds(d, "A.KW")).toEqual([]);
    set(d, "A.KW", { cosignedBy: "" });
    d.people[1].certified = [{ lane: "PLC", since: "2027-01-11" }];
    expect(kinds(d, "A.KW")).toEqual(["signer"]);
    d.people[1].certified = [{ lane: "PLC", since: "2027-01-05" }];
    expect(kinds(d, "A.KW")).toEqual([]);
  });

  it("two parts on one address leave the points of both unproven", () => {
    const d = small(); d.parts[2].address = " 10.0.0.2 ";
    expect(kinds(d, "A.KW")).toEqual(["clash"]);
    expect(kinds(d, "B.KW")).toEqual(["clash"]);
  });
});

describe("the work to close the gaps, by hand", () => {
  const hours = (d: Data) => { const j = judge(d, "G1"); return workFor(d, j, j.tests.flatMap((t) => t.gaps)).hours; };
  it("rechecks: 2 set-ups and 4 checks of an hour are 6 hours", () => {
    const d = small(); d.changes = [gatewayReload];
    expect(hours(d)).toEqual({ PLC: 6 });
  });
  it("one wrong scale on a controller is one correction, two failures are two", () => {
    const d = small();
    set(d, "A.KW", { screen: "40" });
    expect(hours(d)).toEqual({ PLC: 1 + 1 + 2 });
    set(d, "B.KW", { result: "fail" }); set(d, "B.POS", { result: "fail" });
    expect(hours(d)).toEqual({ PLC: 4 + 1 + 2 + 4 });
  });
  it("still counts a wrong scale that a later change hides", () => {
    const d = small(); d.changes = [{ ...gatewayReload, on: "P1", touched: [], compare: false }];
    set(d, "A.KW", { screen: "40" });
    expect(hours(d)).toEqual({ PLC: 1 + 2 + 2 });
  });
  it("one address clash is one network correction and a recheck of both controllers", () => {
    const d = small(); d.parts[2].address = "10.0.0.2";
    expect(hours(d)).toEqual({ PLC: 6, OT: 2 });
  });
});
