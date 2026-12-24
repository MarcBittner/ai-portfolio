import { describe, expect, it } from "vitest";
import type { Fault, Home, Surface } from "./types";
import { FRESH, hopStates, money, restore, sameCause, span, tabOf } from "./view";

const surface = (id: Surface["id"], state: Surface["state"]): Surface =>
  ({ id, state, label: id, ver: 1, status: "for_sale", price: 1, since: null, wrong_s: 0 });
const home = (name: string, hop: Fault["hop"], cause: string, wrong: string[]): Home => ({
  home: name, address: null, verdict: "wrong", gone: true, harm: "", wrong_s: 1, plan: [], late_message: null, lines: [],
  truth: { ver: 2, status: "pending", price: 1, at: "08:00:00" },
  faults: [{ hop, cause, title: "", text: "", evidence: [] }],
  surfaces: (["search", "page", "dashboard"] as const).map((id) => surface(id, wrong.includes(id) ? "wrong" : "right")),
});

describe("the path from the feed to the screens", () => {
  it("blames the first broken step and marks the rest as copies", () => {
    expect(hopStates(home("a", "store", "late_overwrite", ["search", "page", "dashboard"])))
      .toEqual({ feed: "right", store: "broke", index: "copied", page: "copied" });
    expect(hopStates(home("a", "index", "failed_write", ["search"])))
      .toEqual({ feed: "right", store: "right", index: "broke", page: "right" });
  });
  it("groups homes by step and cause", () => {
    const a = home("a", "store", "late_overwrite", []), b = home("b", "store", "late_overwrite", []);
    const c = home("c", "index", "late_overwrite", []);
    expect(sameCause([a, b, c, { ...b, home: "d", verdict: "right" }], a).map((h) => h.home)).toEqual(["a", "b"]);
  });
});

it("reads the screen from the address and ignores anything else", () => {
  expect([tabOf("#change"), tabOf("#homes"), tabOf(""), tabOf("#nope")]).toEqual(["change", "homes", null, null]);
});

describe("saved work", () => {
  it("survives a reload and ignores damage", () => {
    const saved = { ...FRESH, target: 120, actions: [{ type: "repair" as const, homes: ["a"] }] };
    expect(restore(JSON.stringify(saved))).toEqual(saved);
    for (const bad of [null, "{", "3", '{"actions":1}']) expect(restore(bad)).toEqual(FRESH);
  });
});

it("writes money and time the way people read them", () => {
  expect([money(525000), money(null), span(75), span(2154), span(7500)])
    .toEqual(["$525,000", "No price in the log", "75 s", "35 min", "2 h 5 min"]);
});
