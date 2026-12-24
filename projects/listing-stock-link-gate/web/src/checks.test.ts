import { describe, expect, it } from "vitest";
import { check, fromBarcode, fromTitle, readCount, type Listing, type Sku } from "./checks";

/* Worked out by hand. A bar weighs 45 g, so twelve weigh 540 g. A parcel may weigh 5% less than its goods, or up to
   10% and 30 g more: one bar 43 to 79 g, twelve bars 513 to 624 g. */
const bar = (id: string, variant: string): Sku => ({
  id, family: "Oat Bar", words: ["oat bar"], variant, variantWords: [variant.toLowerCase()], name: `Oat Bar ${variant}`,
  barcode: `1-${id}`, caseBarcode: `9-${id}`, caseQty: 12, grams: 45, price: 2.5, onHand: 500,
});
const skus: Sku[] = [bar("CHOC", "Chocolate"), bar("BERRY", "Berry"), bar("NUT", "Nut"),
  { id: "SACHET", family: "Hydration", words: ["hydration"], variant: "", variantWords: [], name: "Hydration Sachets 30 Count",
    barcode: "1-SACHET", grams: 210, price: 29, onHand: 80 }];
const listing = (x: Partial<Listing>): Listing => ({ id: "L1", channel: "Web", title: "Oat Bar Chocolate", barcode: "1-CHOC", grams: 50, price: 2.5, sold: 0, ...x });
const states = (l: Listing, recipe: Record<string, number>) =>
  Object.fromEntries(check(l, recipe, skus).map((c) => [c.name, c.state]));

describe("what the barcode says", () => {
  it("one unit for a unit barcode, a full case for a case barcode, nothing for an unknown one", () => {
    expect(fromBarcode(listing({}), skus)).toEqual({ CHOC: 1 });
    expect(fromBarcode(listing({ barcode: "9-CHOC" }), skus)).toEqual({ CHOC: 12 });
    expect(fromBarcode(listing({ barcode: "777" }), skus)).toBeNull();
    expect(fromBarcode(listing({ barcode: "" }), skus)).toBeNull();
  });
});

it("finds a barcode whose first zero a spreadsheet dropped", () => {
  const zero = [{ ...skus[0], barcode: "08500", caseBarcode: "108500" }];
  expect(fromBarcode(listing({ barcode: "8500" }), zero)).toEqual({ CHOC: 1 });
  expect(fromBarcode(listing({ barcode: "108500" }), zero)).toEqual({ CHOC: 12 });
  expect(fromBarcode(listing({ barcode: "000" }), zero)).toBeNull();
});

describe("how many the title says", () => {
  it.each([
    ["Oat Bar Chocolate", 1], ["Oat Bar Chocolate 12 Pack", 12], ["Oat Bar Chocolate, Pack of 6", 6], ["Case of 24 Oat Bar", 24],
    ["2x Oat Bar Berry", 2], ["Oat Bar Berry x 3", 3], ["Twin pack Oat Bar", 2], ["A dozen Oat Bar", 12], ["Oat Bar 45 g", 1],
    ["Hydration Sachets 30 Count", 1], ["Hydration Sachets 30 Count, 2 Pack", 2],
    ["Oat Bar Variety (4 Chocolate, 4 Berry, 4 Nut)", 12], ["Oat Bar Chocolate Family Stash", null], ["Oat Bar bulk box", null],
    ["Oat Bar Chocolate, two boxes of six", null], ["Oat Bar 12 Pack, case of 2", null],
  ])("%s", (title, n) => expect(readCount(title, skus)).toBe(n));
});

describe("the four checks", () => {
  it("a plain single passes them all", () => {
    expect(states(listing({}), { CHOC: 1 })).toEqual({ weight: "agrees", count: "agrees", variant: "agrees", price: "agrees" });
  });
  it("a 12 pack under the barcode of one bar: weight, count and price are against one, and for twelve", () => {
    const l = listing({ title: "Oat Bar Chocolate 12 Pack", grams: 575, price: 27 });
    expect(states(l, { CHOC: 1 })).toEqual({ weight: "against", count: "against", variant: "agrees", price: "against" });
    expect(states(l, { CHOC: 12 })).toEqual({ weight: "agrees", count: "agrees", variant: "agrees", price: "agrees" });
  });
  it("the weight limits are 43 and 79 g for one bar", () => {
    const at = (grams: number) => states(listing({ grams }), { CHOC: 1 }).weight;
    expect([42, 43, 79, 80].map(at)).toEqual(["against", "agrees", "agrees", "against"]);
  });
  it("the barcode of a sister flavour: only the variant check sees it", () => {
    expect(states(listing({ title: "Oat Bar Berry" }), { CHOC: 1 })).toEqual(
      { weight: "agrees", count: "agrees", variant: "against", price: "agrees" });
  });
  it("missing data is no answer, not a yes", () => {
    const l = listing({ title: "Oat Bar Family Stash", grams: null, price: null });
    expect(states(l, { CHOC: 1 })).toEqual({ weight: "silent", count: "silent", variant: "silent", price: "silent" });
  });
  it("a set is only right when each flavour is in it", () => {
    const l = listing({ title: "Oat Bar Variety (4 Chocolate, 4 Berry, 4 Nut)", barcode: "", grams: 570, price: 28 });
    expect(states(l, { CHOC: 4, BERRY: 4, NUT: 4 }).variant).toBe("agrees");
    expect(states(l, { CHOC: 12 }).variant).toBe("against");
    expect(states(l, { CHOC: 6, BERRY: 3, NUT: 3 }).count).toBe("against");
  });
});

describe("what the title says", () => {
  it("reads one product with a count, and a set part by part", () => {
    expect(fromTitle(listing({ title: "Oat Bar Berry 6 Pack" }), skus)).toEqual({ BERRY: 6 });
    expect(fromTitle(listing({ title: "Oat Bar Variety (4 Chocolate, 4 Berry, 4 Nut)" }), skus)).toEqual({ CHOC: 4, BERRY: 4, NUT: 4 });
  });
  it("uses the weight when the title hints at more than one without a number", () => {
    expect(fromTitle(listing({ title: "Oat Bar Chocolate Family Stash", grams: 570 }), skus)).toEqual({ CHOC: 12 });
    expect(fromTitle(listing({ title: "Oat Bar Chocolate Family Stash", grams: null }), skus)).toBeNull();
  });
  it("gives up on a flavour it cannot tell", () => {
    expect(fromTitle(listing({ title: "Oat Bar" }), skus)).toBeNull();
    expect(fromTitle(listing({ title: "Garden hose" }), skus)).toBeNull();
  });
});
