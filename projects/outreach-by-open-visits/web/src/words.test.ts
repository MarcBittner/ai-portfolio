import { expect, test } from "vitest";
import type { Board, Trade } from "./api.ts";
import { answer, headline, percent, sortTalks, spareFor, swap } from "./words.ts";

const trade = (t: Partial<Trade>): Trade => ({
  trade: "heating", due: 80, wave: 11, fill: 5, short: 0, line: 0, keep: 1, next: 0.11, curve: [], shares: [],
  now: { too_many: 0.08, yes: 2.7, turned_away: 0.1, empty: 2 }, all: { too_many: 0.91, yes: 9.7, turned_away: 4.8, empty: 0 }, ...t,
});
const board = (t: Partial<Trade>, b: Partial<Board> = {}): Board => ({ trades: [trade(t)], people: [], talks: [], visits: [], waves: 0, pending: false, can_answer: false, ...b });

test("the first screen says how many to text and what texting all would do", () => {
  expect(headline(board({}))).toBe("5 visits are open and 80 homeowners are due. Text 11 now, not all 80.");
  expect(answer(board({}))).toBe("If all 80 get a text, about 10 say yes, and about 5 of them hear that the week is full.");
});
test("later states", () => {
  const talk = { closed: false } as Board["talks"][number];
  expect(headline(board({ wave: 0 }, { pending: true, talks: [talk] }))).toBe("1 text is out. The agent waits for the answers.");
  expect(headline(board({ line: 2, fill: 0, wave: 0, short: 2 }, { waves: 1 }))).toBe("2 homeowners said yes, and there is no visit for them.");
  expect(headline(board({ fill: 0, wave: 0, short: 1 }, { waves: 1 }))).toBe("1 homeowner was promised a visit that is gone.");
  expect(headline(board({ fill: 1, wave: 0 }, { waves: 1 }))).toBe("1 visit is still open, but one more text would pass your limit.");
  expect(headline(board({ fill: 0, wave: 0 }, { waves: 1, talks: [talk] }))).toBe("The week is full. The agent texts nobody else.");
  expect(headline(board({ fill: 1, wave: 0 }, { waves: 1, can_answer: true, talks: [{ ...talk, status: "moved" }] }))).toBe("1 homeowner waits for a time, and a visit is open again.");
  expect(headline(board({ due: 0, wave: 0 }))).toContain("nobody is left");
  expect(headline(board({ due: 3, wave: 3 }))).toBe("5 visits are open. All 3 homeowners who are due can be texted now.");
});
test("percent never rounds a chance away", () => {
  expect([0, 0.004, 0.079, 0.995, 1].map(percent)).toEqual(["0%", "under 1%", "8%", "over 99%", "100%"]);
});
test("urgent answers come first, then the ones a person must handle", () => {
  const t = (status: string, urgent = false) => ({ status, urgent, wave: 1 });
  expect(sortTalks([t("texted"), t("booked"), t("person"), t("person", true), t("line")]).map((x) => x.status + x.urgent))
    .toEqual(["persontrue", "linefalse", "personfalse", "bookedfalse", "textedfalse"]);
});
test("reasons move up and down and stay inside the list", () => {
  expect(swap(["a", "b", "c"], 1, -1)).toEqual(["b", "a", "c"]);
  expect(swap(["a", "b"], 0, -1)).toEqual(["a", "b"]);
});
test("only the office may give away a visit kept for emergencies, and only when one is open", () => {
  const open = { trade: "heating", by: "", out: false } as Board["visits"][number];
  const b = board({ fill: 0, wave: 0, short: 1 }, { waves: 1, visits: [open] });
  expect(spareFor(b)?.trade).toBe("heating");
  expect(answer(b)).toContain("You may");
  expect(spareFor({ ...b, visits: [{ ...open, out: true }] })).toBeUndefined();
  expect(spareFor(board({ fill: 0, wave: 0, short: 1, line: 1 }, { visits: [open] }))).toBeUndefined();
});
