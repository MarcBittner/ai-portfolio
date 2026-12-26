import { expect, test } from "vitest";
import type { View } from "./api";
import { mark, toAsk, verdict } from "./view";

test("marks every place, keeps the text whole and survives odd characters", () => {
  const text = "Aged out. She aged out (twice).";
  const pieces = mark(text, ["aged out", "aged", "(twice)."]);
  expect(pieces.map((p) => p.text).join("")).toBe(text);
  expect(pieces.filter((p) => p.marked).map((p) => p.text)).toEqual(["Aged out", "aged out", "(twice)."]);
  expect(mark("plain", [""])).toEqual([{ text: "plain", marked: false }]);
});

const base = { name: "Kit", partnerName: "Fund", checked: true, danger: false, takenAt: null, blockers: [], lines: [], send: null, prototype: { findings: [] } } as unknown as View;
const sent = (state: string, more = {}) => ({ ...base, send: { state, partnerName: "Fund", key: "HO-1", same: true, withdrawn: [], textSent: "Hi", ...more } }) as unknown as View;

test("danger wins over everything once checked", () => {
  expect(verdict({ ...sent("Delivered"), danger: true }, "checked").title).toContain("danger");
});

test("an unknown send says the person was told nothing, and a changed one cannot be repeated", () => {
  expect(verdict(sent("Unknown"), "checked").detail).toContain("told nothing");
  expect(verdict(sent("Unknown", { same: false }), "checked").detail).toContain("cannot be sent again");
});

test("a yes taken back after delivery is still open", () => {
  expect(verdict(sent("Delivered", { withdrawn: ["Health"] }), "checked").tone).toBe("ask");
});

test("a lost send whose facts changed goes back to approval", () => {
  expect(verdict(sent("NotReceived", { same: false }), "checked").title).toContain("can go");
});

test("only a needed fact that is known and has no yes becomes a question", () => {
  const line = (kind: string, more = {}) => ({ kind, ruling: "Ask", required: true, agreed: false, shown: "x", ...more });
  const v = { ...base, noFit: null, lines: [line("Care"), line("School", { shown: "Not said" }), line("Age", { ruling: "Goes" })] } as unknown as View;
  expect(toAsk(v).map((l) => l.kind)).toEqual(["Care"]);
  expect(toAsk({ ...v, danger: true })).toEqual([]);
});
