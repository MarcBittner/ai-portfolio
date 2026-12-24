import { describe, expect, it } from "vitest";
import { readCompare } from "./compare";
import { gatewayReload, small } from "./fixture";

const read = (text: string) => { const d = small(); d.changes = [gatewayReload]; return readCompare(d, d.changes[0], text); };

describe("reading a program compare", () => {
  it("takes the changed points, also when the record did not name them", () => {
    expect(read("Compare of GW1\n~ B.KW scale\n~ A.KW address 40001 -> 40003")).toMatchObject({ ok: true, touched: ["A.KW", "B.KW"], unnamed: ["A.KW"] });
  });
  it("an internal tag voids every point of its equipment", () => {
    expect(read("GW1\n+ A.TIMER added")).toMatchObject({ ok: true, touched: ["A.KW", "A.POS", "B.KW"], internal: ["A.TIMER"] });
  });
  it("a tag of unknown equipment, another controller or an empty report proves nothing", () => {
    expect(read("GW1\n~ B.KW\n~ ZZ.TOP")).toMatchObject({ ok: false });
    expect(read("GW10\n~ B.KW")).toMatchObject({ ok: false });
    expect(read("GW1\nno idea")).toMatchObject({ ok: false });
    expect(read("")).toMatchObject({ ok: false });
  });
  it("refuses a report that was cut off, and a changed line without a mark that cannot be traced", () => {
    expect(read("GW1\n~ B.KW\n3 tags changed")).toMatchObject({ ok: false });
    expect(read("GW1\n~ B.KW\n1 tag changed")).toMatchObject({ ok: true });
    expect(read("GW1\n~ B.KW\nZZ.TOP register 1 -> 2")).toMatchObject({ ok: false });
    expect(read("GW1\n~ B.KW\nA.KW register 1 -> 2")).toMatchObject({ ok: true, touched: ["A.KW", "B.KW"] });
  });
  it("keeps a point void when the record names it and the report does not", () => {
    expect(read("GW1\n~ A.KW")).toMatchObject({ ok: true, touched: ["A.KW", "B.KW"], unnamed: ["A.KW"], missing: ["B.KW"] });
  });
  it("does not take A.KW out of a longer name", () => {
    expect(read("GW1\n~ B.KW\n; see AA.KW2")).toMatchObject({ ok: true, touched: ["B.KW"] });
  });
});
