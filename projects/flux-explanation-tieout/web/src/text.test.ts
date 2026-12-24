import { expect, test } from "vitest";
import type { Account } from "./api";
import { headline, memo, money, signed } from "./text";

const fees = {
  account: "6100 Professional fees", prior: 4100000, current: 6994000, change: 2894000, why_needed: "change", status: "ready",
  result: { ok: true, unexplained: 24000, drivers: [{ party: "Tally", change: -1860000, text: "Nothing from Tally this month, $18,600 less." }] },
  questions: [{ party: "Tally", question: "?", answer: "Contract ended." }],
} as unknown as Account;

test("money keeps cents only when there are some", () => {
  expect([money(2894000), money(-5), signed(125010)]).toEqual(["$28,940", "-$0.05", "+$1,250.10"]);
});

test("the headline says what stands in the way", () => {
  expect(headline(fees)).toBe("Professional fees is up $28,940. The explanation holds.");
  expect(headline({ ...fees, status: "todo", why_needed: "netting" })).toContain("cancel out");
  expect(headline({ ...fees, change: 0, status: "quiet" })).toBe("Professional fees did not change. Nothing to explain.");
});

test("the memo names the person's reason as a person's, and the open rest", () => {
  const text = memo([fees], "2026-10", "2026-11");
  expect(text).toContain("November against October");
  expect(text).toContain("-$18,600  Nothing from Tally this month, $18,600 less. Reason given by the reviewer: Contract ended.");
  expect(text).toContain("+$240  Not explained, below the limit.");
});

test("a refused draft never reaches the memo", () => {
  const bad = { ...fees, status: "refused", result: { ...fees.result!, ok: false } } as Account;
  expect(memo([bad], "2026-10", "2026-11")).not.toContain("Tally");
  expect(memo([bad], "2026-10", "2026-11")).toContain("Draft refused.");
});
