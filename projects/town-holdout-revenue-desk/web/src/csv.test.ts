import { describe, expect, it } from "vitest";
import { example } from "./example";
import { analyse } from "./engine";
import { HOUSE, samples } from "./sample";
import { parseCsv, readBilling, readDataset, writeAnswers, writeBilling, writeTowns } from "./csv";

const towns = "town,pair,arm,slots_filled_before\nElm,1,change,40\nOak,1,holdout,42";
const billing = "id,date,town,business,product,type,amount\n1,2026-07-03,Elm,\"Bo, Inc\",listing,charge,39.00\n2,2026-08-03,Oak,b2,listing,refund,$39";
const change = { ...example().change, product: "listing" };

describe("the reader's own files", () => {
  it("reads quoted commas, a byte order mark and Windows line ends", () => {
    expect(parseCsv('\ufeffa,b\r\n"x, ""y""",2\r\n')).toEqual([["a", "b"], ['x, "y"', "2"]]);
  });

  it("reads three files into one test", () => {
    const { data, errors } = readDataset(change, towns, billing, 'business,answer\n"Bo, Inc",steady calls');
    expect(errors).toEqual([]);
    expect(data!.rows[0]).toMatchObject({ business: "Bo, Inc", cents: 3900 });
    expect(data!.answers["Bo, Inc"]).toBe("steady calls");
  });

  it("names every bad line and loads nothing", () => {
    const { data, errors } = readDataset(change, towns, billing + "\n3,2026-02-30,Elm,b,listing,charge,5\n4,2026-08-01,Ash,b,listing,charge,5\n5,2026-08-01,Elm,b,listing,gift,5\n6,2026-08-01,Elm,b,listing,charge,-5\n1,2026-08-01,Elm,b,listing,charge,5", "");
    expect(data).toBeNull();
    expect(errors.join("\n")).toMatch(/line 4: .*date[\s\S]*line 5: .*Ash[\s\S]*line 6: .*gift[\s\S]*line 7: .*amount[\s\S]*line 8: .*id 1/);
  });

  it("refuses a file with the wrong columns, an unclosed quote or a pair with two change towns", () => {
    expect(readBilling("a,b\n1,2", new Set(["Elm"])).errors[0]).toMatch(/columns/);
    expect(readDataset(change, 'town,pair,arm\n"Elm,1,change', billing, "").errors[0]).toMatch(/quote/);
    expect(readDataset(change, towns + "\nAsh,1,change,10", billing, "").errors[0]).toMatch(/pair 1/);
  });

  it("reads back the files it lets you download", () => {
    const { data } = samples()[0];
    expect(readDataset(data.change, writeTowns(data), writeBilling(data), writeAnswers(data))).toEqual({ data, errors: [] });
  });

  it("ships a worked example that loads and gets a call", () => {
    const e = example();
    const { data, errors } = readDataset(e.change, e.towns, e.billing, e.answers);
    expect(errors).toEqual([]);
    // Every change town gains one $39 buyer who stays: 39 less 1.13 and 0.30 is $37.57, x 12 x 900 towns.
    const a = analyse(data!, HOUSE, {});
    expect(a.whole.mean).toBeCloseTo((39 * (1 - 0.029) - 0.3) * 12 * 900, 4);
    expect(a.call.kind).toBe("ship");
  });
});
