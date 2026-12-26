import { expect, it } from "vitest";
import type { Cause, Result } from "./api.ts";
import { answer, bars, headline, notice, setLoad, usd } from "./words.ts";

const result = (crm: number, billing: number, wrong: number, all = 44) => ({
  totals: { crm, billing, ledger: billing }, firms: { all, wrong, agree: all - wrong }, causes: [], agents: [], loads: [], written: [], booked_month: "2026-09",
}) as Result;

it("the headline says when a small gap hides wrong firms", () => {
  expect(headline(result(44767, 44532.86, 20))).toBe("CRM and billing are only 0.5% apart on monthly revenue. But 20 of 44 firms are wrong.");
  expect(headline(result(39201.86, 44532.86, 9))).toBe("CRM and billing are 12% apart on monthly revenue. 9 of 44 firms are wrong.");
  expect(headline(result(100, 100, 0, 3))).toBe("CRM and billing agree on monthly revenue, firm by firm.");
  expect(headline(result(0, 0, 0, 0))).toBe("No firm has a running subscription on this day.");
  expect(headline(result(100, 100, 2, 3))).toBe("CRM and billing give the same monthly revenue. But 2 of 3 firms are wrong.");
  expect(headline(result(100, 0, 1, 1))).toBe("CRM has $100 of monthly revenue, billing has none. 1 of 1 firms is wrong.");
});

it("says that the gap grew because the errors no longer cancel", () => {
  expect(answer(result(39201.86, 44532.86, 9), result(44767, 44532.86, 20)))
    .toBe("11 more firms are right, and the gap grew from $234 to $5,331. The errors had hidden each other in the total.");
  expect(answer(result(100, 90, 1), result(100, 50, 3))).toBe("2 more firms are right, and the gap went from $50 to $10.");
  expect(answer(result(100, 90, 1), null)).toBe("Agents work firm by firm, so they would act on the wrong numbers.");
  expect(answer(result(100, 99, 1), null)).toContain("The errors hide each other");
});

it("money", () => expect([usd(1234.5), usd(-1650, true), usd(20, true), usd(0.4)]).toEqual(["$1,235", "−$1,650", "+$20", "$0.40"]));

it("the bars of the bridge start where the last one ended", () => {
  const cause = (amount: number) => ({ amount, leg: "crm" }) as Cause;
  const b = bars(100, [cause(-40), cause(20)]);
  expect(b).toEqual([{ from: 60, to: 100 }, { from: 60, to: 80 }]);
});

it("a notice names the firms, the values, the owner and the day it is due", () => {
  const text = notice({
    id: "seats", title: "Number of seats differs", leg: "crm", who: "crm", owner: "Sales operations", fix_days: 5, amount: 2079,
    firms: [{ id: "A102", firm: "Tollgate Law", amount: 2079, note: "", crm: { seats: "9" }, billing: { seats: "30" }, sent: null, days: null, escalate: false }],
  }, "2026-10-05 08:00");
  for (const part of ["Sales operations", "Tollgate Law (A102)", "seats: CRM 9, billing 30", "10 October 2026"]) expect(text).toContain(part);
});

it("moves one load into the past", () => {
  expect(setLoad("system,loaded_at\ncrm,2026-10-05 05:10\nbilling,2026-10-05 04:40\n", "billing", "2026-10-02 04:40"))
    .toBe("system,loaded_at\ncrm,2026-10-05 05:10\nbilling,2026-10-02 04:40\n");
});

it("a load that is late comes first, whatever changed before it", () => {
  const r = { ...result(100, 90, 1), loads: [{ system: "billing", loaded_at: "", problem: "the billing load is 56 hours old, and its contract allows 12", owner: "Billing" }] };
  expect(answer(r, result(100, 50, 3))).toBe("Agents that read billing are stopped: the billing load is 56 hours old, and its contract allows 12.");
});

it("a second notice names the first one and gives no new days", () => {
  const firm = { id: "A141", firm: "Cobble & Vine", amount: -594, note: "", crm: {}, billing: {}, sent: "2026-09-28" as string | null, days: 7, escalate: true };
  const cause: Cause = { id: "not_billed", title: "Sold, but never billed", leg: "crm", who: "billing", owner: "Billing", fix_days: 3, amount: -594, firms: [firm] };
  const again = notice(cause, "2026-10-05 08:00");
  expect(again).toContain("First told on 28 September 2026, due by 1 October 2026");
  expect(again).not.toContain("8 October");
  expect(again).toContain("no billing record");
  expect(notice({ ...cause, firms: [{ ...firm, sent: null }] }, "2026-10-05 08:00")).toContain("at the source by 8 October 2026");
});
