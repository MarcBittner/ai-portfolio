import { expect, test } from "vitest";
import { differs, money, ownCheckNote, totals, type Grant } from "./model";

const grant: Grant = {
  id: "G-1", name: "x", awarded: 10000000, scheduled: 9999900, posted: 9999900, reported: 9999900, brokenAt: "Awards to Payments",
};

test("money keeps cents", () => expect(money(9999900)).toBe("$99,999.00"));
test("totals add each column", () => expect(totals([grant, grant]).map((t) => t.cents)).toEqual([20000000, 19999800, 19999800, 19999800]));
test("only the hop that changed is marked", () => expect([0, 1, 2, 3].map((i) => differs(grant, i))).toEqual([false, true, false, false]));
test("only the services that have a check are said to pass one", () => {
  const checks = ["Payments", "Finance", "Reporting"].map((service) => ({ service, rule: "", passed: true }));
  expect(ownCheckNote(checks)).toBe("Payments, Finance and Reporting each pass their own check. Awards has none.");
});
