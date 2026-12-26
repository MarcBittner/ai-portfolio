import { expect, test } from "vitest";
import type { View } from "./api";
import { idOf, mark, toAsk, verdict } from "./view";

test("marks every place, keeps the text whole and survives odd characters", () => {
  const text = "Aged out. She aged out (twice).";
  const pieces = mark(text, ["aged out", "aged", "(twice)."]);
  expect(pieces.map((p) => p.text).join("")).toBe(text);
  expect(pieces.filter((p) => p.marked).map((p) => p.text)).toEqual(["Aged out", "aged out", "(twice)."]);
  expect(mark("plain", [""])).toEqual([{ text: "plain", marked: false }]);
});

const base = { name: "Kit", partnerName: "Fund", checked: true, danger: false, takenAt: null, blockers: [], lines: [], notRead: [], send: null, prototype: { findings: [] } } as unknown as View;
const sent = (state: string, more = {}) => ({ ...base, send: { state, partnerName: "Fund", key: "HO-1", same: true, withdrawn: [], removed: [], textSent: "Hi", ...more } }) as unknown as View;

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

test("a partner that said no is the headline until another partner is picked", () => {
  const v = { ...base, checked: true, danger: false, noFit: null, blockers: [], lines: [], partnerName: "Fund", send: { state: "Refused", partnerName: "Fund", problem: "Fund said no: Closed.", withdrawn: [], removed: [] } } as unknown as View;
  expect(verdict(v, "checked").title).toBe("Fund said no.");
  expect(verdict({ ...v, partnerName: "Other" }, "checked").title).not.toContain("said no");
});

test("a finished removal is confirmed at the top", () => {
  const v = { ...base, checked: true, danger: false, send: { state: "Delivered", partnerName: "Fund", withdrawn: [], removed: ["Age"], textSent: "x" } } as unknown as View;
  expect(verdict(v, "checked").title).toBe("Fund removed it.");
  expect(verdict(v, "checked").detail).toContain("age");
});

test("a part nobody read is named before the approval", () => {
  const v = { ...base, checked: true, danger: false, noFit: null, blockers: [], lines: [], send: null, notRead: ["a", "b"], partnerName: "Fund" } as unknown as View;
  expect(verdict(v, "checked").detail).toContain("could not read 2 sentences");
});

test("a broken address opens the first request", () => {
  expect(idOf("#%")).toBe("");
  expect(idOf("#dez")).toBe("dez");
});
