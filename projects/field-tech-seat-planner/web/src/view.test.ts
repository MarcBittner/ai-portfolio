import { describe, expect, it } from "vitest";
import type { Advice, Option } from "./types";
import { byCategory, officesCsv, placeLabels, ranked, readNumber, savingLine, shortlist, usd } from "./view";

const option = (city: string | null, yearly: number, fails: string[] = []) => ({ city, yearly, fails }) as Option;
const advice = (x: Partial<Advice>) => ({ kind: "move", passes: true, city: "B", reference: "A", equal: [], blocked: null, saving: 0, ...x }) as Advice;

describe("options", () => {
  const all = [option("A", 50), option("B", 40), option("C", 10, ["full"]), option(null, 90), option("D", 60)];
  it("puts a refused option last even when it is the cheapest", () => {
    expect(ranked(all).map((o) => o.city)).toEqual(["B", "A", "D", null, "C"]);
  });
  it("keeps the refused option in the short list so the reason stays visible", () => {
    const a = advice({ blocked: { city: "C", saving: 30, why: "full" } });
    expect(shortlist(all, a).map((o) => o.city)).toEqual(["B", "A", null, "C"]);
  });
});

it("says less or more in the right direction", () => {
  expect(savingLine(advice({ saving: 1200 }))).toBe("$1,200 a year less than refilling in A.");
  expect(savingLine(advice({ saving: -1200 }))).toBe("$1,200 a year more than refilling in A.");
  expect(usd(-5.4)).toBe("-$5");
});

it("does not claim the checks passed when none did", () => {
  expect(savingLine(advice({ city: "A", passes: false }))).toContain("breaks a limit");
});

it("moves a map name aside when the place above is taken", () => {
  const at = placeLabels([{ name: "South", x: 100, y: 100, r: 10 }, { name: "North", x: 100, y: 80, r: 8 }]);
  expect(at.get("South")!.anchor).not.toBe("middle");
  expect(at.get("North")!.anchor).toBe("middle");
});

it("waits for a usable number", () => {
  expect(readNumber("", 0, 10)).toBeNull();
  expect(readNumber("11", 0, 10)).toBeNull();
  expect(readNumber("1.5", 0, 10, true)).toBeNull();
  expect(readNumber("7", 0, 10, true)).toBe(7);
});

it("adds a category across offices", () => {
  const need = (tickets: number) => ({ categories: { AV: { tickets, hours: tickets, route: "hands" } } }) as never;
  expect(byCategory([need(2), need(3)])).toEqual([{ category: "AV", tickets: 5, hours: 5, route: "hands" }]);
});

it("quotes an office name that holds a comma", () => {
  expect(officesCsv([{ office: "Reno, NV", people: 5, lat: 1, lon: 2 }])).toContain('"Reno, NV",5,1,2');
});
