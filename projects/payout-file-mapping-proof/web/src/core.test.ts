import { describe, expect, it } from "vitest";
import { apart, decode, nextAction } from "./core";
import type { Check, Found, Reading, Search } from "./core";

const r = (o: Partial<Reading> = {}): Reading => ({ columns: {}, decimal: ",", date_order: "dmy", unit: "iso", sign: "type", fee: "subtract", rows: "settled", repeats: "keep", types: {}, statuses: {}, confirmed: false, ...o });
const c = (state: Check["state"]) => ({ state }) as Check;

describe("next action", () => {
  it("follows the state of the proof", () => {
    const two = { found: [{}, {}] } as Search;
    expect(nextAction(c("off"), null, false, r())).toBe("search");
    expect(nextAction(c("unread"), null, false, r({ types: { X: "?" } }))).toBe("decide");
    expect(nextAction({ ...c("unread"), lacking: true }, null, false, r({ types: { X: "?" } }))).toBe("columns");
    expect(nextAction(c("ask"), two, false, r())).toBe("answer");
    expect(nextAction(c("ask"), null, false, r())).toBe("search");
    expect(nextAction(c("ready"), null, false, r())).toBe("load");
    expect(nextAction(c("ready"), null, true, r())).toBe("next");
  });
});

it("says only what differs between two readings", () => {
  const words = { rows: { all: "All rows", settled: "Settled rows" }, repeats: { keep: "Keep", reference: "First" }, unit: { iso: "Cents" } };
  const f = [{ reading: r() }, { reading: r({ rows: "all", repeats: "reference" }) }] as Found[];
  expect(apart(f, words as never)).toEqual(["Settled rows. Keep.", "All rows. First."]);
});

it("reads an old Windows export", () => {
  expect(decode(new Uint8Array([0x47, 0x65, 0x62, 0xfc, 0x68, 0x72]).buffer)).toBe("Gebühr");
  expect(decode(new TextEncoder().encode("Gebühr").buffer as ArrayBuffer)).toBe("Gebühr");
});
