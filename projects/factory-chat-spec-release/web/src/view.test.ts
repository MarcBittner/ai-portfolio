import { describe, expect, it } from "vitest";
import type { Evaluation, Item } from "./types";
import { addMessage, addSample, around, decide, focus, nextReply, nextStep, restore, undo } from "./view";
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

it("opens the row a half-read message is about", () => {
  const ev = { rows: [{ field: "version" }, { field: "material", factory: { msg: "m5" } }], changes: [], to_read: [{ msg: "m5" }] } as unknown as Evaluation;
  expect(focus(ev, null)?.field).toBe("material");
});

it("takes back the last reply or decision, one at a time", () => {
  const a = decide(addSample(item, "factory"), { kind: "read", msg: "m2" });
  const b = undo(a);
  expect([b.decisions, b.messages.length, nextReply(b, "factory")?.text]).toEqual([[], 2, "two"]);
  const c = undo(b);
  expect([c.messages, nextReply(c, "factory")?.text]).toEqual([item.messages, "one"]);
  expect(undo(c)).toBe(c);
});

it("lets the model read again after a reload cut it off", () => {
  const saved = JSON.stringify({ tab: "t", open: 0, items: [{ messages: [{ id: "m1", trBy: "wait" }] }] });
  expect(restore(saved)?.items[0].messages[0].trBy).toBeUndefined();
});

it("names the next step for each state", () => {
  const ev = (state: string, row?: object) =>
    ({ state, blockers: row || state === "read" ? ["x"] : [], rows: row ? [{ blocks: true, ...row }] : [] }) as unknown as Evaluation;
  expect(nextStep(ev("hold", { status: "changed", ask: "factory" })).key).toBe("n_send");
  expect(nextStep(ev("hold", { status: "changed", ask: "client" })).key).toBe("n_send_c");
  expect(nextStep(ev("hold", { status: "over", ask: "factory" }))).toEqual({ key: "n_decide", to: "evidence" });
  expect(nextStep(ev("hold", { status: "check", ask: null })).key).toBe("n_read");
  expect(nextStep(ev("read")).key).toBe("n_read");
  expect(nextStep(ev("save")).key).toBe("n_release");
  expect(nextStep(ev("released")).key).toBe("n_sheet");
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
