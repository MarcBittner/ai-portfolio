import { describe, expect, it } from "vitest";
import type { Evaluation, Item } from "./types";
import { addMessage, addSample, around, decide, focus, nextReply, restore } from "./view";
import { words } from "./words";

const item = {
  sku: "A", messages: [{ id: "m1", side: "client", date: "", text: "x" }], decisions: [],
  replies: { factory: [{ side: "factory", date: "", text: "one", tr: "" }, { side: "factory", date: "", text: "two", tr: "" }], client: [] },
} as unknown as Item;

describe("work in the tab", () => {
  it("plays sample replies in order, then has none left", () => {
    const a = addSample(item, "factory");
    const b = addSample(a, "factory");
    expect(b.messages.map((m) => [m.id, m.text])).toEqual([["m1", "x"], ["m2", "one"], ["m3", "two"]]);
    expect(nextReply(b, "factory")).toBeUndefined();
    expect(addSample(b, "factory")).toBe(b);
  });

  it("keeps message ids unique after a gap", () => {
    const gap = { ...item, messages: [{ id: "m9", side: "client", date: "", text: "x" }] } as Item;
    expect(addMessage(gap, { side: "us", date: "", text: "y" }).messages[1].id).toBe("m10");
  });

  it("replaces a decision on the same subject only", () => {
    let i = decide(item, { kind: "route", field: "thickness", to: "client" });
    i = decide(i, { kind: "route", field: "stone", to: "client" });
    i = decide(i, { kind: "route", field: "thickness", to: "factory" });
    expect(i.decisions).toEqual([{ kind: "route", field: "stone", to: "client" }, { kind: "route", field: "thickness", to: "factory" }]);
  });

  it("does not trust broken saved work", () => {
    expect(restore("{oops")).toBeNull();
    expect(restore('{"tab":"t","items":[{}],"open":3}')).toBeNull();
    expect(restore(null)).toBeNull();
  });
});

it("cuts a message around the value and survives a bad position", () => {
  expect(around("镀层1微米。", { start: 2, end: 5 })).toEqual(["镀层", "1微米", "。"]);
  expect(around("ab", { start: 1, end: 9 })).toEqual(["ab", "", ""]);
});

it("opens the first blocking row unless one was picked", () => {
  const ev = { rows: [{ field: "a", blocks: false }, { field: "b", blocks: true }], changes: [] } as unknown as Evaluation;
  expect(focus(ev, null)?.field).toBe("b");
  expect(focus(ev, "a")?.field).toBe("a");
});

it("has every text in both languages with the same blanks", () => {
  for (const [key, [en, zh]] of Object.entries(words)) {
    expect(en && zh, key).toBeTruthy();
    expect((zh.match(/\{\w+\}/g) ?? []).sort(), key).toEqual((en.match(/\{\w+\}/g) ?? []).sort());
  }
});
