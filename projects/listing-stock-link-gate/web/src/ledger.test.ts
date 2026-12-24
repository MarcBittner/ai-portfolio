import { describe, expect, it } from "vitest";
import type { Listing, Sku } from "./checks";
import { NEW, SKUS } from "./sample";
import { link, parsePaste, sellable, shortfall, stock, undo, type Entry } from "./ledger";

const sku = (id: string, onHand: number): Sku => ({ id, family: id, words: [id], variant: "", variantWords: [], name: id, barcode: id, grams: 45, price: 1, onHand });
const skus = [sku("CHOC", 500), sku("BERRY", 90)];
const l: Listing = { id: "L1", channel: "Web", title: "12 pack", barcode: "CHOC", grams: 575, price: 27, sold: 20, linked: { CHOC: 1 } };

describe("putting a wrong link right", () => {
  it("20 sales of a 12 pack counted as singles left the count 220 too high", () => {
    expect(shortfall(l, { CHOC: 12 })).toEqual({ CHOC: 220 });
    const log = link([], l, { CHOC: 12 }, "");
    expect(stock(skus, log)).toMatchObject({ CHOC: 280, BERRY: 90 });
    expect(sellable({ CHOC: 12 }, stock(skus, log))).toBe(23);
  });
  it("a wrong flavour gives units back to one and takes them from the other", () => {
    expect(shortfall(l, { BERRY: 1 })).toEqual({ CHOC: -20, BERRY: 20 });
  });
  it("a listing that was never linked took nothing off the count", () => {
    expect(shortfall({ ...l, linked: undefined }, { CHOC: 12 })).toEqual({ CHOC: 240 });
  });
  it("a set sells only as often as its scarcest part allows", () => {
    expect(sellable({ CHOC: 4, BERRY: 4 }, { CHOC: 500, BERRY: 90 })).toBe(22);
    expect(sellable({ CHOC: 1 }, { CHOC: -3 })).toBe(0);
  });
  it("undo adds an entry and brings the count back; linking twice counts once", () => {
    let log: Entry[] = link([], l, { CHOC: 12 }, "");
    expect(link(log, l, { CHOC: 12 }, "")).toBe(log);
    log = link(log, l, { CHOC: 6 }, "");
    expect(stock(skus, log).CHOC).toBe(500 - 100);
    log = undo(log, "L1");
    expect(stock(skus, log).CHOC).toBe(500);
    expect(log).toHaveLength(4);
    expect(undo(log, "L1")).toBe(log);
  });
});

describe("pasted listings", () => {
  it("reads quoted titles and leaves empty cells empty", () => {
    const { rows, errors } = parsePaste('title,barcode,grams,price,sold\n"Oat Bar, 12 Pack",CHOC,575,27,8\nOat Bar,,,,\n');
    expect(errors).toEqual([]);
    expect(rows[0]).toMatchObject({ title: "Oat Bar, 12 Pack", barcode: "CHOC", grams: 575, price: 27, sold: 8 });
    expect(rows[1]).toMatchObject({ barcode: "", grams: null, price: null, sold: 0 });
  });
  it("reads tabs from a spreadsheet and columns in another order", () => {
    expect(parsePaste("Barcode\tTitle\nCHOC\tOat Bar").rows[0]).toMatchObject({ title: "Oat Bar", barcode: "CHOC" });
  });
  it("names the line and the column that are wrong and keeps the good lines", () => {
    const { rows, errors } = parsePaste("title,grams,sold\nOat Bar,heavy,1\n,50,1\nSoap,100,-2\nTea,20,1");
    expect(rows.map((r) => r.title)).toEqual(["Tea"]);
    expect(errors).toEqual(["Line 2: grams must be a number, not \"heavy\".", "Line 3: the title is empty.", "Line 4: sold must be a whole number of 0 or more."]);
  });
  it("needs a title column and takes 200 lines at most", () => {
    expect(parsePaste("a,b\n1,2").errors[0]).toMatch(/title/);
    expect(parsePaste("").errors[0]).toMatch(/title/);
    const many = parsePaste("title\n" + "Oat Bar\n".repeat(201));
    expect(many.rows).toHaveLength(200);
    expect(many.errors[0]).toMatch(/200/);
  });
});

it("the first sample listing: 61 sales, 11 bars short each time, 1840 becomes 1169", () => {
  expect(stock(SKUS, link([], NEW[0], { "OAT-CHOCOL": 12 }, ""))["OAT-CHOCOL"]).toBe(1169);
});
