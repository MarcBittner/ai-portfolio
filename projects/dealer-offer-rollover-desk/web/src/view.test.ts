import { describe, expect, it } from "vitest";
import type { Desk, Row } from "./types";
import { busy, cited, dealerLine, firstFilter, headline, list, publishable } from "./view";

const row = (o: Partial<Row>): Row => ({
  dealer: "a", stock: "1", vin: "", year: 2026, model: "Tarn", trim: "Core", state: "Ready", error: "TooLow",
  live: null, next: null, holds: [], takeDown: false, reason: "", loss: 0, job: null, ...o,
});
const desk = (rows: Row[]): Desk => ({
  version: 1, revision: 2, adDate: "2026-12-28", newRevision: false, events: [], rows,
  dealers: ["a", "b"].map((id) => ({ id, name: id, city: "", region: "West", mode: "normal", lastResult: "" })),
});

describe("what the publish button sends", () => {
  it("leaves out holds, and adds the ones that must come down only when asked", () => {
    const d = desk([row({}), row({ stock: "2", state: "Held" }), row({ stock: "3", state: "Held", takeDown: true }), row({ stock: "4", state: "Gone" })]);
    expect(publishable(d, false, "").map((r) => r.stock)).toEqual(["1", "4"]);
    expect(publishable(d, true, "").map((r) => r.stock)).toEqual(["1", "3", "4"]);
  });
  it("leaves out a whole dealer whose last delivery is unconfirmed", () => {
    const d = desk([row({ job: "unconfirmed" }), row({ stock: "2" }), row({ dealer: "b" })]);
    expect(publishable(d, true, "").map((r) => r.dealer)).toEqual(["b"]);
    expect(publishable(d, true, "a")).toEqual([]);
    expect(dealerLine(d, d.dealers[0]).site).toBe("1 unconfirmed");
  });
});

describe("the first screen", () => {
  it("puts the most expensive wrong number first", () => {
    expect(list([row({ loss: 10 }), row({ stock: "2", loss: 900 })], "low", "").map((r) => r.stock)).toEqual(["2", "1"]);
  });
  it("counts a held offer that is too low, and stays honest when only holds are left", () => {
    expect(headline(desk([row({ loss: 500 }), row({ stock: "2", state: "Held", loss: 250 })])).title).toContain("2 vehicles");
    expect(headline(desk([row({ loss: 500 })])).text).toContain("$500");
    expect(headline(desk([row({ state: "Held", error: "NotShown" })])).title).toContain("apart from 1 hold");
    expect(headline(desk([row({ state: "Right", error: "None" })])).title).toBe("Every dealer site matches revision 2.");
  });
  it("reads which programs an old offer was built on", () => {
    expect(cited("$1. Programs 26-102, 26-112. Ends January 4, 2027. Military may qualify.")).toEqual(["26-102", "26-112"]);
    expect(cited("$1. Stock 9.")).toEqual([]);
  });
  it("moves on to the next open question", () => {
    expect(firstFilter([row({ state: "Held", error: "TooHigh" })])).toBe("held");
    expect(firstFilter([])).toBe("right");
    expect(busy(desk([row({ job: "unconfirmed" })]))).toBe(false);
  });
});
