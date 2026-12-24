import { describe, expect, it } from "vitest";
import type { Advice, Option } from "./types";
import { byCategory, costLines, officesCsv, placeLabels, ranked, readNumber, savingLine, shortlist, sturdiest, usableScenario, usd } from "./view";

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

it("keeps names apart where offices sit close together", () => {
  const marks = [
    { name: "Raleigh", x: 795, y: 353, r: 13 }, { name: "Nashville", x: 657, y: 364, r: 12 }, { name: "Knoxville", x: 707, y: 363, r: 10 },
    { name: "Chattanooga", x: 685, y: 386, r: 10 }, { name: "Huntsville", x: 663, y: 395, r: 11 }, { name: "Birmingham", x: 662, y: 422, r: 11 },
  ];
  const at = placeLabels(marks);
  const boxes = marks.map((m) => {
    const l = at.get(m.name)!, w = m.name.length * 9, x = m.x + l.x;
    const left = l.anchor === "start" ? x : l.anchor === "end" ? x - w : x - w / 2;
    return [left, m.y + l.y - 13, left + w, m.y + l.y + 3];
  });
  for (const [i, a] of boxes.entries())
    for (const b of boxes.slice(i + 1)) expect(a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]).toBe(false);
});

it("names the sturdier city when the advised one holds less often", () => {
  const options = [option("B", 100), option("D", 150), option("A", 900)];
  const stress = { contenders: ["B", "D", "A"], score: [2, 5, 0], cases: Array(7).fill(null) } as never;
  expect(sturdiest(stress, options, advice({ equal: ["D"] }))).toBe(
    "D holds in 5 of 7 cases, B in 2. D costs $50 a year more today, inside your threshold: hire in D first.");
  const same = { contenders: ["B", "D"], score: [5, 5], cases: Array(7).fill(null) } as never;
  expect(sturdiest(same, options, advice({ equal: ["D"] }))).toBe("The advice holds in 5 of 7 cases, as often as any other candidate.");
});

it("adds the cost lines up to the yearly cost", () => {
  const o = { cost: { seats: 100, partner: 20, mileage: 3, ship: 1, desk: 7, lost: 9 } } as Option;
  expect(costLines(o).map((l) => l.value)).toEqual([100, 20, 3, 1, 124, 7, 9, 16]);
});

it("ignores saved settings it cannot use", () => {
  expect(usableScenario({})).toBe(false);
  expect(usableScenario({ offices: [], team: [], playbook: {}, rules: { load: 85 }, tickets_csv: null, leaver: null })).toBe(false);
  expect(usableScenario(null)).toBe(false);
});
